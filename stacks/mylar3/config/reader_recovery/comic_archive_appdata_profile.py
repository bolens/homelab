"""Pure archive app-data scope derivation; no filesystem or lifecycle authority."""
import hashlib
import json
from pathlib import Path
import re
import stat


class Held(ValueError):
    pass


def need(value, reason):
    if not value:
        raise Held(reason)


def canonical(value):
    need(type(value) is str and Path(value).is_absolute() and str(Path(value)) == value and
         not value.startswith('//') and '..' not in Path(value).parts, 'appdata-profile-canonical-path')
    return Path(value)


def configuration_reference(ref, maximum):
    need(type(ref) is dict and set(ref) == {'path', 'sha256', 'signature9'}, 'appdata-profile-config-reference')
    canonical(ref['path'])
    need(type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}', ref['sha256']) is not None and
         type(ref['signature9']) is list and len(ref['signature9']) == 9 and
         all(type(value) is int and 0 <= value < 2**64 for value in ref['signature9']),
         'appdata-profile-config-reference-values')
    original = ref['signature9']
    need(stat.S_ISREG(original[5]) and original[8] == 1 and 0 < original[2] <= maximum and
         original[6] in (0, 1000) and original[5] & 0o022 == 0, 'appdata-profile-config-file')


def admit(value):
    need(type(value) is dict and set(value) == {'version', 'kind', 'native_config_ref', 'worker_config_ref'} and
         type(value['version']) is int and value['version'] == 2 and
         value['kind'] == 'archive-root-restic-appdata-v2', 'appdata-profile-schema')
    configuration_reference(value['native_config_ref'], 2 * 1024**2)
    configuration_reference(value['worker_config_ref'], 1024**2)


def host(mounts, child):
    child = canonical(child)
    candidates = []
    for mount in mounts:
        destination = canonical(mount['Destination'])
        if child.is_relative_to(destination):
            candidates.append((len(destination.parts), mount, child.relative_to(destination)))
    need(bool(candidates), 'appdata-profile-existing-mount')
    depth = max(row[0] for row in candidates)
    selected = [row for row in candidates if row[0] == depth]
    need(len(selected) == 1, 'appdata-profile-ambiguous-mount')
    _, mount, relative = selected[0]
    need(mount['Type'] == 'bind' or mount['Type'] == 'volume' and mount.get('Driver') == 'local' and
         type(mount.get('Name')) is str and bool(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*', mount['Name'])),
         'appdata-profile-local-source')
    return canonical(mount['Source']) / relative


def tree(mounts, child):
    root = canonical(child)
    need(not any(canonical(mount['Destination']) != root and
                 canonical(mount['Destination']).is_relative_to(root) for mount in mounts),
         'appdata-profile-nested-application-mount')
    return host(mounts, child)


def worker_config_path(row):
    entry = row['Config']['Entrypoint']
    # Docker records a null Cmd when Compose sets only the entrypoint.
    command = [] if row['Config']['Cmd'] is None else row['Config']['Cmd']
    need(entry == ['python3', '/app/normalize.py'] and type(command) is list and
         (command in ([], ['--once'], ['--packs-only']) or len(command) == 2 and command[0] == '--config'),
         'appdata-profile-original-worker-command')
    need(row['Path'] == entry[0] and row['Args'] == entry[1:] + command,
         'appdata-profile-effective-worker-command')
    child = command[1] if len(command) == 2 else '/config/normalizer.json'
    return host(row['Mounts'], str(canonical(child)))


def _config_bytes(ref, data):
    need(type(data) is bytes and len(data) == ref['signature9'][2] and
         hashlib.sha256(data).hexdigest() == ref['sha256'], 'appdata-profile-original-config-bytes')


def derive(plan, baselines, native_bytes, worker_bytes):
    """The caller must supply original-bound current inspections and config bytes."""
    profile = plan['appdata_backup']
    admit(profile)
    _config_bytes(profile['native_config_ref'], native_bytes)
    _config_bytes(profile['worker_config_ref'], worker_bytes)
    native = baselines['held_native']['Mounts']
    reader = baselines['reader']['Mounts']
    worker = baselines['held_worker']
    native_root = tree(native, '/config')
    reader_root = tree(reader, '/config')
    data = host(native, plan['native']['data'])
    need(data.is_relative_to(native_root) and
         host(native, str(canonical(plan['native']['data']) / 'config.ini')) == Path(profile['native_config_ref']['path']) and
         Path(profile['native_config_ref']['path']).is_relative_to(native_root),
         'appdata-profile-covered-native-configuration')
    need(worker_config_path(worker) == Path(profile['worker_config_ref']['path']),
         'appdata-profile-original-worker-configuration')
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'appdata-profile-config-duplicate')
            value[key] = item
        return value
    try:
        cfg = json.loads(worker_bytes, object_pairs_hook=pairs,
                         parse_constant=lambda _: (_ for _ in ()).throw(Held('appdata-profile-config-number')))
    except (UnicodeError, ValueError, RecursionError):
        raise Held('appdata-profile-worker-JSON') from None
    need(type(cfg) is dict and type(cfg.get('mylar')) is dict, 'appdata-profile-worker-configuration')
    state = tree(worker['Mounts'], cfg.get('state', '/state'))
    need(host(worker['Mounts'], cfg['mylar'].get('config_dir', '/mylar')) == data and
         host(worker['Mounts'], cfg['writer_state']) == data / 'media-writer',
         'appdata-profile-shared-native-binding')
    roots = (native_root, state, reader_root)
    need(all(not left.is_relative_to(right) for left in roots for right in roots if left != right) and
         len(set(roots)) == 3, 'appdata-profile-independent-state-roots')
    scopes = [dict(role='native_config', root=str(native_root),
                   databases=[str(data.relative_to(native_root) / name) for name in ('mylar.db', 'workflow.sqlite')]),
              dict(role='worker_state', root=str(state), databases=[]),
              dict(role='reader_config', root=str(reader_root), databases=['database.sqlite', 'tasks.sqlite'])]
    ref = profile['worker_config_ref']
    external = None if any(Path(ref['path']).is_relative_to(root) for root in roots) else {
        'path': ref['path'], 'sha256': ref['sha256'], 'signature9': list(ref['signature9'])}
    return dict(scopes=scopes, external_configuration=external, backup_authority=False,
                lifecycle_authority=False, publication_acceptance=False)


def require_selected_configurations(plan, derived, original, primitive, native_bytes, worker_bytes, *, deadline):
    """Caller owns the original frame and pinned primitive throughout this check.

    Lexical coverage alone cannot establish that the actual media classifier
    includes a configuration file. This check grants no backup authority.
    """
    profile = plan['appdata_backup']
    admit(profile)
    files = dict(original[0])
    for key, content in (('native_config_ref', native_bytes), ('worker_config_ref', worker_bytes)):
        reference = profile[key]
        _config_bytes(reference, content)
        need(files.get(reference['path']) == tuple(reference['signature9']),
             'appdata-profile-original-configuration-frame')
        if key == 'worker_config_ref' and derived['external_configuration'] is not None:
            need(derived['external_configuration'] == reference, 'appdata-profile-original-external-configuration')
            continue
        scopes = [scope for scope in derived['scopes']
                  if Path(reference['path']).is_relative_to(Path(scope['root']))]
        need(len(scopes) == 1, 'appdata-profile-covered-configuration')
        scope = scopes[0]
        relative = str(Path(reference['path']).relative_to(scope['root']))
        need(not primitive.appdata_payload(scope['role'], relative, content[:16],
                 path=Path(reference['path']), original=reference['signature9'], deadline=deadline),
             'appdata-profile-excluded-configuration')
