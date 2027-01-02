"""Reader-only read-only mounts from a genuine Root app-data restore.

This mechanism grants no lifecycle, backup, Writer or publication authority.
"""
import os
from pathlib import Path
import stat
import threading
import time
import weakref

_BINDINGS = weakref.WeakKeyDictionary()
_SEALS = weakref.WeakKeyDictionary()
CHILD_ROOT = '/_reader_restored_v2'
DATABASES = ('database.sqlite', 'tasks.sqlite')


class Held(ValueError):
    pass


def need(value, reason):
    if not value:
        raise Held(reason)


def nine(value):
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, value.st_mode, value.st_uid, value.st_gid, value.st_nlink)


def five(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid)


def _original(value):
    seal = _SEALS.get(value)
    record = _BINDINGS.get(value)
    need(type(value) is ReaderRestoreProjection and type(record) is tuple and len(record) == 16,
         'reader-restore-original-projection')
    need(type(seal) is tuple and len(seal) == 3 and seal[0] is _BINDINGS and
         seal[1] is record and seal[2] is _SEALS, 'reader-restore-original-seal')
    need(record[0] is _BINDINGS and record[1] == (os.getpid(), threading.get_ident()),
         'reader-restore-original-owner')
    need(type(CHILD_ROOT) is str and CHILD_ROOT == record[15][0] and
         type(DATABASES) is tuple and DATABASES == record[15][1], 'reader-restore-original-policy')
    factory, backup, backup_seal, original_table, original_seals = record[2:7]
    need(factory._OBS is original_table and factory._SEALS is original_seals and
         original_seals.get(backup) is backup_seal, 'reader-restore-original-backup-registry')
    need(type(backup) is factory.BackupObservation, 'reader-restore-genuine-backup-type')
    closer, code, defaults, kwdefaults = record[14]
    need(factory.BackupObservation.close_copies is closer and closer.__code__ is code and
         closer.__defaults__ is defaults and closer.__kwdefaults__ is kwdefaults,
         'reader-restore-original-backup-closer')
    return record


class ReaderRestoreProjection:
    __slots__ = ('__weakref__',)

    def __init__(self, *args, **kwargs):
        raise Held('reader-restore-original-factory-required')

    def close(self):
        record = _original(self)
        seal = _SEALS.get(self)
        factory, backup = record[2:4]
        record[14][0](backup)
        output, skeleton_fd, skeleton9, leaves, parent_nodes, parent_fd, placeholders = record[7:14]
        need(nine(os.fstat(skeleton_fd)) == skeleton9 == nine(output.lstat()),
             'reader-restore-skeleton-original-FD')
        # Enumerate through a fresh descriptor relative to the original. Btrfs
        # may return an old first listing from a descriptor reused after writes.
        fresh = os.open('.', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                        dir_fd=skeleton_fd)
        try:
            need(nine(os.fstat(fresh)) == skeleton9, 'reader-restore-fresh-skeleton-FD')
            need(tuple(sorted(os.listdir(fresh))) == tuple(name for name, *_ in leaves),
                 'reader-restore-skeleton-namespace')
            need(nine(os.fstat(fresh)) == skeleton9, 'reader-restore-fresh-skeleton-close')
        finally:
            try:
                current = nine(os.fstat(fresh))
            except OSError:
                current = None
            if current is not None and current[:2] == skeleton9[:2] and stat.S_ISDIR(current[5]):
                os.close(fresh)
        for path, original in parent_nodes:
            need(five(os.lstat(path)) == original, 'reader-restore-original-parent')
        need(five(os.fstat(parent_fd)) == parent_nodes[0][1], 'reader-restore-original-parent-FD')
        for name, source, descriptor, original, digest in leaves:
            need(nine(os.fstat(descriptor)) == original == nine(Path(source).lstat()),
                 'reader-restore-original-leaf-FD')
        for name, descriptor, original in placeholders:
            need(nine(os.fstat(descriptor)) == original == nine((output / name).lstat()),
                 'reader-restore-original-placeholder-FD')
        closer, code, defaults, kwdefaults = record[14]
        need(_BINDINGS is record[0] and _BINDINGS.get(self) is record and
             _SEALS is seal[2] and _SEALS.get(self) is seal and
             factory._OBS is record[5] and factory._SEALS is record[6] and
             factory._OBS.get(backup) is record[4][0] and
             factory._SEALS.get(backup) is record[4] and
             factory.BackupObservation.close_copies is closer and closer.__code__ is code and
             closer.__defaults__ is defaults and closer.__kwdefaults__ is kwdefaults and
             type(CHILD_ROOT) is str and CHILD_ROOT == record[15][0] and
             type(DATABASES) is tuple and DATABASES == record[15][1] and
             time.monotonic() < record[4][0]['deadline'], 'reader-restore-final-projection-registry')
        return dict(kind='reader-only-readonly-restore-v2', backup_authority=False,
                    lifecycle_authority=False, publication_acceptance=False)

    def mounts(self):
        self.close()
        record = _original(self)
        child_root = record[15][0]
        return tuple([dict(host=str(record[7]), child=child_root, write=False)] +
                     [dict(host=source, child=child_root + '/' + name, write=False)
                      for name, source, *_ in record[10]])

    def child(self, host):
        self.close()
        record = _original(self)
        child_root = record[15][0]
        restore = str(record[2]._OBS[record[3]]['out'] / 'restore/reader_config')
        if str(host) == restore or str(host) == str(record[7]):
            return child_root
        for name, source, *_ in record[10]:
            if str(host) == source:
                return child_root + '/' + name
        return None

    def host(self, child):
        self.close()
        record = _original(self)
        child_root = record[15][0]
        if str(child) == child_root:
            return str(record[7])
        for name, source, *_ in record[10]:
            if str(child) == child_root + '/' + name:
                return source
        return None

    def original_host(self, host):
        self.close()
        record = _original(self)
        if str(host) == str(record[7]):
            return str(record[2]._OBS[record[3]]['out'] / 'restore/reader_config')
        return str(host)

    def release(self):
        """Consume only this projection's descriptors; retain borrowed restore FDs."""
        record = _original(self)
        del _BINDINGS[self]
        del _SEALS[self]
        owned = [(record[8], record[9]), *[(fd, original) for _, fd, original in record[13]]]
        for descriptor, original in owned:
            try:
                current = nine(os.fstat(descriptor))
            except OSError:
                continue
            if current[:2] == original[:2] and stat.S_IFMT(current[5]) == stat.S_IFMT(original[5]):
                os.close(descriptor)
        try:
            if five(os.fstat(record[12])) == record[11][0][1]:
                os.close(record[12])
        except OSError:
            pass


def bind_reader_restore(factory, backup, output, *, mounts=(), uid=1000, gid=1000):
    """Create only an empty skeleton; bind original restored leaves directly."""
    policy = (CHILD_ROOT, DATABASES)
    need(type(policy[0]) is str and policy[0] == '/_reader_restored_v2' and
         type(policy[1]) is tuple and policy[1] == ('database.sqlite', 'tasks.sqlite'),
         'reader-restore-fixed-policy')
    need(type(backup) is factory.BackupObservation, 'reader-restore-genuine-backup-type')
    state, backup_seal = factory._original(backup)
    need(state.get('restic') is not None, 'reader-restore-Restic-required')
    closer = factory.BackupObservation.close_copies
    closer_binding = (closer, closer.__code__, closer.__defaults__, closer.__kwdefaults__)
    closer(backup)
    need(type(uid) is int and type(gid) is int and
         (os.geteuid() == 0 or (uid, gid) == (os.geteuid(), os.getegid())), 'reader-restore-skeleton-owner')
    output = Path(output)
    need(output.is_absolute() and output.resolve() == output and not os.path.lexists(output),
         'reader-restore-exclusive-skeleton')
    roots = [Path(scope['root']) for scope in state['scopes']] + [state['out']]
    need(all(not output.is_relative_to(root) and not root.is_relative_to(output) for root in roots),
         'reader-restore-skeleton-outside-app-data')
    protected = (output, state['out'])
    protected_nodes = {(value.st_dev, value.st_ino)
                       for path in (state['out'], *state['out'].parents, output.parent, *output.parent.parents)
                       for value in (path.lstat(),)}
    protected_nodes.update((original[0], original[1])
                           for _, _, original, _ in state['restic']['restore_custody'])
    for mount in mounts:
        source, child = Path(mount['host']), Path(mount['child'])
        need(type(mount['host']) is str and str(source) == mount['host'] and source.is_absolute() and
             source.resolve() == source and type(mount['child']) is str and str(child) == mount['child'] and
             child.is_absolute() and not mount['child'].startswith('//') and '..' not in child.parts and
             type(mount['write']) is bool,
             'reader-restore-original-mount')
        need(not Path(policy[0]).is_relative_to(child) and not child.is_relative_to(policy[0]),
             'reader-restore-child-mount-shadow')
        if mount['write']:
            need(all(not path.is_relative_to(source) and not source.is_relative_to(path) for path in protected),
                 'reader-restore-no-writable-alias')
            original = source.lstat()
            need((original.st_dev, original.st_ino) not in protected_nodes, 'reader-restore-no-physical-writable-alias')
    parent_nodes = tuple((str(path), five(path.lstat())) for path in (output.parent, *output.parent.parents))
    parent = output.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.geteuid() and
         stat.S_IMODE(parent.st_mode) == 0o700, 'reader-restore-private-parent')
    reader = next(scope for scope in state['source_scopes'] if scope['name'] == 'reader_config')
    records = {row['path']: row for row in reader['records']}
    restore = state['out'] / 'restore/reader_config'
    custody = {path: (descriptor, tuple(original))
               for path, descriptor, original, _ in state['restic']['restore_custody']}
    leaves = []
    for name in policy[1]:
        need(name in records, 'reader-restore-required-database')
        need(name + '-journal' not in records and not os.path.lexists(restore / (name + '-journal')),
             'reader-restore-journal-absent')
        need((name + '-wal' in records) == (name + '-shm' in records), 'reader-restore-coherent-pair')
        for suffix in ('', '-wal', '-shm'):
            leaf = name + suffix
            if leaf not in records:
                continue
            source = restore / leaf
            need(str(source) in custody, 'reader-restore-original-born-leaf')
            descriptor, original = custody[str(source)]
            need(stat.S_ISREG(original[5]) and original[8] == 1 and original[6:8] == (uid, gid) and
                 stat.S_IMODE(original[5]) & stat.S_IRUSR and 0 <= original[2] <= 1024**3,
                 'reader-restore-readable-leaf')
            need(nine(os.fstat(descriptor)) == original == nine(source.lstat()),
                 'reader-restore-original-born-leaf-FD')
            leaves.append((leaf, str(source), descriptor, original, records[leaf]['sha256']))
    leaves = tuple(sorted(leaves))
    parent_fd = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    owned = []; published = False; value = None; binding = None
    try:
        need(five(os.fstat(parent_fd)) == parent_nodes[0][1], 'reader-restore-parent-original-open')
        os.mkdir(output.name, 0o700, dir_fd=parent_fd)
        born = nine(os.stat(output.name, dir_fd=parent_fd, follow_symlinks=False))
        skeleton_fd = os.open(output.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                              dir_fd=parent_fd)
        owned.append((skeleton_fd, born))
        need(nine(os.fstat(skeleton_fd)) == born == nine(output.lstat()), 'reader-restore-skeleton-birth')
        placeholders = []
        for name, *_ in leaves:
            descriptor = os.open(name, os.O_RDONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                                 0o000, dir_fd=skeleton_fd)
            original = nine(os.fstat(descriptor))
            owned.append((descriptor, original))
            need(original[2] == 0 and original[8] == 1 and stat.S_ISREG(original[5]) and
                 nine(os.stat(name, dir_fd=skeleton_fd, follow_symlinks=False)) == original,
                 'reader-restore-empty-placeholder')
            placeholders.append((name, descriptor, original))
        os.fchown(skeleton_fd, uid, gid)
        os.fchmod(skeleton_fd, 0o500)
        skeleton9 = nine(os.fstat(skeleton_fd))
        owned[0] = (skeleton_fd, skeleton9)
        value = object.__new__(ReaderRestoreProjection)
        binding = (_BINDINGS, (os.getpid(), threading.get_ident()), factory, backup, backup_seal,
                   factory._OBS, factory._SEALS, output, skeleton_fd, skeleton9, leaves,
                   parent_nodes, parent_fd, tuple(placeholders), closer_binding, policy)
        _BINDINGS[value] = binding
        _SEALS[value] = (_BINDINGS, binding, _SEALS)
        value.close()
        published = True
        return value
    finally:
        if not published:
            if value is not None and _BINDINGS.get(value) is binding:
                del _BINDINGS[value]
                _SEALS.pop(value, None)
            for descriptor, original in reversed(owned):
                try:
                    current = nine(os.fstat(descriptor))
                except OSError:
                    continue
                if current[:2] == original[:2] and stat.S_IFMT(current[5]) == stat.S_IFMT(original[5]):
                    os.close(descriptor)
            try:
                if five(os.fstat(parent_fd)) == parent_nodes[0][1]:
                    os.close(parent_fd)
            except OSError:
                pass
