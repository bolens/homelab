"""Reader facts from a genuine app restore; no lifecycle or publication grant.

The owning Parent must independently prove quiescence and controlled Native /
Worker successors. This object cannot establish either condition.
"""
import hashlib
import json
import os
from pathlib import Path
import threading
import weakref

_BINDINGS = weakref.WeakKeyDictionary()
_SEALS = weakref.WeakKeyDictionary()
DATABASES = ('database.sqlite', 'tasks.sqlite')


class Held(ValueError):
    pass


def need(value, reason):
    if not value:
        raise Held(reason)


def _functions(factory, projection):
    rows = []
    for namespace, names in (
            (globals(), ('need', '_functions', '_check_functions', '_physical_tail', '_original', 'bind_reader_backup')),
            (vars(ArchiveReaderBackup), ('close', 'reader_facts', 'immutable_vectors')),
            (vars(json), ('loads', 'dumps')),
            (vars(factory), ('_original', 'raw', '_projection', '_finish', '_primitive_original', '_primitive_call')),
            (vars(factory.BackupObservation), ('close', 'close_copies', 'current_scopes')),
            (vars(projection), ('_original',)),
            (vars(projection.ReaderRestoreProjection), ('close', 'mounts', 'child', 'host', 'original_host'))):
        for name in names:
            function = namespace[name]
            keywords = function.__kwdefaults__
            rows.append((namespace, name, function, function.__code__, function.__defaults__, keywords,
                         None if keywords is None else tuple(keywords.items())))
    return tuple(rows)


def _check_functions(rows):
    for namespace, name, function, code, defaults, keywords, values in rows:
        need(namespace.get(name) is function and function.__code__ is code and
             function.__defaults__ is defaults and function.__kwdefaults__ is keywords and
             (keywords is None or tuple(keywords.items()) == values), 'archive-appdata-original-functions')


def _physical_tail(row):
    fstat, lstat, names, open_fd, close_fd, flags = row[16]
    descriptors, namespaces = row[11]
    for path, descriptor, expected in descriptors:
        for current in (fstat(descriptor), lstat(path)):
            actual = ((current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns,
                       current.st_ctime_ns, current.st_mode, current.st_uid, current.st_gid, current.st_nlink)
                      if len(expected) == 9 else
                      (current.st_dev, current.st_ino, current.st_mode, current.st_uid, current.st_gid))
            if actual != expected:
                raise Held('archive-appdata-immutable-descriptor-tail')
    by_path = {path: (descriptor, expected) for path, descriptor, expected in descriptors}
    for path, expected in namespaces:
        descriptor, original = by_path[path]
        fresh = open_fd('.', flags, dir_fd=descriptor)
        try:
            current = fstat(fresh)
            if (current.st_dev, current.st_ino) != original[:2] or tuple(sorted(names(fresh))) != expected:
                raise Held('archive-appdata-immutable-namespace-tail')
        finally:
            try:
                current = fstat(fresh)
            except OSError:
                current = None
            if current is not None and (current.st_dev, current.st_ino) == original[:2]:
                close_fd(fresh)
    files, nodes, spaces = row[9]
    for path, expected in spaces:
        if tuple(sorted(names(path))) != expected:
            raise Held('archive-appdata-reader-namespace-tail')
    for path, expected in nodes:
        current = lstat(path)
        if (current.st_dev, current.st_ino, current.st_mode, current.st_uid, current.st_gid) != expected:
            raise Held('archive-appdata-reader-node-tail')
    for path, expected in files:
        current = lstat(path)
        if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns, current.st_ctime_ns,
                current.st_mode, current.st_uid, current.st_gid, current.st_nlink) != expected:
            raise Held('archive-appdata-reader-file-tail')
    # Namespace sampling precedes this final immutable-descriptor pass. Retain
    # the same expected tuples, including the distinct skeleton directory.
    for path, descriptor, expected in descriptors:
        for current in (fstat(descriptor), lstat(path)):
            actual = ((current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns,
                       current.st_ctime_ns, current.st_mode, current.st_uid, current.st_gid, current.st_nlink)
                      if len(expected) == 9 else
                      (current.st_dev, current.st_ino, current.st_mode, current.st_uid, current.st_gid))
            if actual != expected:
                raise Held('archive-appdata-final-descriptor-tail')


def _original(value):
    row = _BINDINGS.get(value)
    seal = _SEALS.get(value)
    need(type(row) is tuple and len(row) == 18 and type(value) is row[17][0] is ArchiveReaderBackup,
         'archive-appdata-original-observation')
    need(type(seal) is tuple and len(seal) == 3 and seal[0] is row and seal[1] is _BINDINGS and
         seal[2] is _SEALS and row[0] is _BINDINGS and row[1] is _SEALS,
         'archive-appdata-original-registry')
    need(row[2] == (os.getpid(), threading.get_ident()) and DATABASES == row[14],
         'archive-appdata-original-owner-policy')
    factory, backup, backup_seal, projection, view, view_seal = row[3:9]
    _check_functions(row[12])
    need(all(current is original for current, original in zip(
             (ArchiveReaderBackup, factory.BackupObservation, projection.ReaderRestoreProjection), row[17])) and
         all(current is original for current, original in zip(
             (factory._OBS, factory._SEALS, projection._BINDINGS, projection._SEALS), row[13])) and
         all(current is original for current, original in zip(
             (os.fstat, os.lstat, os.listdir, os.open, os.close), row[16][:5])),
         'archive-appdata-original-kernels-tables')
    need(factory._SEALS.get(backup) is backup_seal and projection._SEALS.get(view) is view_seal,
         'archive-appdata-original-factories')
    factory._original(backup, backup_seal)
    projected = projection._original(view)
    need(projected[2] is factory and projected[3] is backup,
         'archive-appdata-same-original-restore')
    return row


class ArchiveReaderBackup:
    __slots__ = ('__weakref__',)

    def __init__(self, *args, **kwargs):
        raise Held('archive-appdata-original-factory-required')

    def close(self):
        row = _original(self)
        projection, view = row[6:8]
        view_closer = next(function for namespace, name, function, *_ in row[12]
                           if name == 'close' and namespace.get('mounts') is projection.ReaderRestoreProjection.mounts)
        # The original projection closer already closes the genuine factory's
        # copies; avoid performing that full attribute pass twice.
        view_closer(view)
        # Reader stays stopped. Native and Worker preservation belong to the
        # owning operation and are deliberately not inferred by this mechanism.
        need(_original(self) is row and _BINDINGS.get(self) is row,
             'archive-appdata-final-observation')
        _physical_tail(row)
        return dict(backup_authority=False, lifecycle_authority=False,
                    publication_acceptance=False, native_worker_preservation=False)

    def reader_facts(self):
        row = _original(self)
        value = json.loads(row[10])
        # Decoding/export callbacks cannot refresh a source or restore witness.
        self.close()
        need(_original(self) is row, 'archive-appdata-original-facts-export')
        need(row[3]._projection(value) == row[15], 'archive-appdata-original-facts-value')
        _physical_tail(row)
        return value

    def immutable_vectors(self):
        """Root-only original descriptors/paths; never project these into a child."""
        row = _original(self)
        result = row[11]
        self.close()
        need(_original(self) is row, 'archive-appdata-original-vectors-export')
        _physical_tail(row)
        return result


def bind_reader_backup(factory, backup, projection, view):
    """Caller pins both source modules; manifests and saved ACKs supply no proof."""
    policy = DATABASES
    kernels = (os.fstat, os.lstat, os.listdir, os.open, os.close,
               os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    classes = (ArchiveReaderBackup, factory.BackupObservation, projection.ReaderRestoreProjection)
    need(type(policy) is tuple and policy == ('database.sqlite', 'tasks.sqlite') and
         all(type(name) is str for name in policy), 'archive-appdata-fixed-reader-policy')
    need(type(backup) is factory.BackupObservation and type(view) is projection.ReaderRestoreProjection,
         'archive-appdata-original-typed-inputs')
    functions = _functions(factory, projection)
    state, backup_seal = factory._original(backup)
    projected = projection._original(view)
    need(projected[2] is factory and projected[3] is backup and state['restic'] is not None,
         'archive-appdata-genuine-same-backup')
    need(tuple(scope['role'] for scope in state['scopes']) in (
        ('native_config', 'worker_state', 'reader_config'),
        ('native_config', 'worker_state', 'reader_config', 'worker_configuration')),
        'archive-appdata-exact-source-roles')
    reader = next(scope for scope in state['source_scopes'] if scope['name'] == 'reader_config')
    root = Path(reader['path'])
    source = state['source']
    reader_frame = (tuple((path, stamp) for path, stamp in source[0]
                          if Path(path).is_relative_to(root)),
                    tuple((path, stamp) for path, stamp in source[1]
                          if Path(path).is_relative_to(root) or Path(path) in root.parents),
                    tuple((path, names) for path, names in source[2]
                          if Path(path).is_relative_to(root)))
    databases = {}
    for name in policy:
        key = 'reader_config:' + name
        need(key in state['databases'], 'archive-appdata-required-reader-SQL')
        databases['config:' + name] = state['databases'][key]
    witness = state['restic']
    binding = hashlib.sha256(json.dumps(dict(snapshot=witness['snapshot_id'],
        artifact=witness['artifact_sha256'], observation=state['digest']),
        sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    current_pairs = {name: {} for name in policy}
    for record in reader['records']:
        if record['kind'] != 'file':
            continue
        name = record['path']
        matches = [(database, name[len(database):]) for database in policy
                   if name in (database, database + '-wal', database + '-shm')]
        if not matches:
            continue
        database, suffix = matches[0]
        current_pairs[database][suffix] = dict(path=str(root / name),
            sha256=record['sha256'], signature9=list(record['stamp']))
    need(all('' in pair and (('-wal' in pair) == ('-shm' in pair))
             for pair in current_pairs.values()), 'archive-appdata-original-current-pairs')
    # Preserve the actual restored leaf identities born in the genuine projection.
    # A later producer may read these leaves but cannot recapture replacements.
    restored_pairs = {name: {} for name in policy}
    for name, source_path, descriptor, original, leaf_digest in projected[10]:
        matches = [(database, name[len(database):]) for database in policy
                   if name in (database, database + '-wal', database + '-shm')]
        need(len(matches) == 1, 'archive-appdata-original-reader-leaf')
        database, suffix = matches[0]
        restored_pairs[database][suffix] = dict(path=str(source_path), sha256=leaf_digest,
                                               signature9=list(original))
    need(all('' in pair and (('-wal' in pair) == ('-shm' in pair))
             for pair in restored_pairs.values()), 'archive-appdata-original-restored-pairs')
    facts = dict(version=2, kind='archive-reader-restic-facts-v2', source_root=str(root),
                 restore_root=str(state['out'] / 'restore/reader_config'),
                 source_records=reader['records'], databases=databases,
                 current_pairs=current_pairs, restore_pairs=restored_pairs,
                 snapshot_binding_sha256=binding, media_copies=0,
                 backup_authority=False, lifecycle_authority=False, publication_acceptance=False)
    expected = factory._projection(facts)
    tape = json.dumps(facts, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    need(factory._projection(json.loads(tape)) == expected, 'archive-appdata-original-facts-codec')
    # All app restore and snapshot descriptors remain Root-only. Preserve both
    # the real restore directory and the independent empty skeleton identities.
    descriptors = [(witness['snapshot_path'], witness['snapshot_fd'], tuple(witness['snapshot_signature9']))]
    descriptors += [(path, fd, tuple(stamp)) for path, fd, stamp, _ in witness['restore_custody']]
    descriptors += [(path, fd, tuple(stamp)) for path, fd, stamp in
                    (*witness['output_ancestors'], *witness['mount_custody'])]
    descriptors.append((str(projected[7]), projected[8], projected[9]))
    descriptors.append((projected[11][0][0], projected[12], projected[11][0][1]))
    descriptors += [(str(projected[7] / name), fd, stamp) for name, fd, stamp in projected[13]]
    namespaces = tuple((path, tuple(names)) for path, _, _, names in witness['restore_custody']
                       if names is not None)
    namespaces += ((str(projected[7]), tuple(name for name, *_ in projected[10])),)
    vectors = (tuple(descriptors), namespaces)
    _check_functions(functions)
    need(type(DATABASES) is tuple and DATABASES == policy and
         factory._SEALS.get(backup) is backup_seal and projection._original(view) is projected,
         'archive-appdata-original-bind-tail')
    need(all(current is original for current, original in zip(
             (os.fstat, os.lstat, os.listdir, os.open, os.close), kernels[:5])) and
         all(current is original for current, original in zip(
             (ArchiveReaderBackup, factory.BackupObservation, projection.ReaderRestoreProjection), classes)) and
         type(DATABASES) is tuple and DATABASES == policy, 'archive-appdata-original-entry-definitions')
    value = object.__new__(classes[0])
    row = (_BINDINGS, _SEALS, (os.getpid(), threading.get_ident()), factory, backup, backup_seal,
           projection, view, projection._SEALS[view], reader_frame, tape, vectors, functions,
           (factory._OBS, factory._SEALS, projection._BINDINGS, projection._SEALS), policy, expected,
           kernels, classes)
    _BINDINGS[value] = row
    _SEALS[value] = (row, _BINDINGS, _SEALS)
    try:
        value.close()
    except BaseException:
        _BINDINGS.pop(value, None)
        _SEALS.pop(value, None)
        raise
    return value
