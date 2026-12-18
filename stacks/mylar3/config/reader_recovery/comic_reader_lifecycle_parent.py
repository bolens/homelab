"""Source-only stopped-reader protocol parent; CLI cannot operate services.

Root installs and accepts real producers/image before calling run_operation.
Only this host parent owns engine access; children use inherited pipes.
"""
import ast
import gc
import signal
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import select
import shutil
import stat
import fcntl
import subprocess
import sys
import threading
import time
import weakref
import urllib.parse

NONE_NETWORK_SANDBOX_PARENT = '/var/run/docker/netns'

def _none_network_profile_bytes(value):
    """Use the exact Parent.encode JSON contract; reject unsupported snapshots."""
    try:
        return json.dumps(value,sort_keys=True,separators=(',', ':'),allow_nan=False).encode()
    except (TypeError,ValueError,OverflowError,RecursionError):
        return None

def none_network_started_static(original, current, cid):
    """Compare Parent.static dictionaries; callers retain all State/spec guards.

    Keep original created provenance. After the first accepted transition the
    caller must seal the complete post-start static and compare later rows
    exactly, never refresh it through this function.
    """
    keys = {'Id', 'Name', 'Image', 'Path', 'Args', 'Config', 'HostConfig', 'Mounts', 'NetworkSettings'}
    if (type(original) is not dict or type(current) is not dict
            or set(original) != keys or set(current) != keys
            or type(cid) is not str or re.fullmatch('[0-9a-f]{64}', cid) is None
            or original['Id'] != cid or current['Id'] != cid):
        return False
    original_bytes = _none_network_profile_bytes(original)
    current_bytes = _none_network_profile_bytes(current)
    if original_bytes is None or current_bytes is None:
        return False
    try:
        for row in (original, current):
            if (type(row['HostConfig']) is not dict or row['HostConfig']['NetworkMode'] != 'none'
                    or type(row['NetworkSettings']) is not dict
                    or type(row['NetworkSettings']['Networks']) is not dict
                    or set(row['NetworkSettings']['Networks']) != {'none'}
                    or type(row['NetworkSettings']['Networks']['none']) is not dict):
                return False
        if original_bytes == current_bytes:
            return True
        parent = NONE_NETWORK_SANDBOX_PARENT
        if (type(parent) is not str or not parent.startswith('/')
                or parent.endswith('/') or any(p in ('', '.', '..') for p in parent.split('/')[1:])):
            return False
        old, new = original['NetworkSettings'], current['NetworkSettings']
        if (original['HostConfig']['OomKillDisable'] is not False
                or 'OomKillDisable' not in current['HostConfig']
                or current['HostConfig']['OomKillDisable'] is not None):
            return False
        for old_value, new_value in (
                (old['Networks']['none']['EndpointID'], new['Networks']['none']['EndpointID']),
                (old['Networks']['none']['NetworkID'], new['Networks']['none']['NetworkID']),
                (old['SandboxID'], new['SandboxID'])):
            if old_value != '' or type(new_value) is not str or re.fullmatch('[0-9a-f]{64}', new_value) is None:
                return False
        if old['SandboxKey'] != '' or new['SandboxKey'] != parent + '/' + new['SandboxID'][:12]:
            return False
        expected = copy.deepcopy(original)
        expected['HostConfig']['OomKillDisable'] = None
        for field in ('EndpointID', 'NetworkID'):
            expected['NetworkSettings']['Networks']['none'][field] = new['Networks']['none'][field]
        expected['NetworkSettings']['SandboxID'] = new['SandboxID']
        expected['NetworkSettings']['SandboxKey'] = new['SandboxKey']
        return _none_network_profile_bytes(expected) == current_bytes
    except (KeyError, TypeError, ValueError):
        return False

def none_network_exited_static(running, current, cid):
    """Compare a retained running static to exact witnessed none teardown.

    This proves no exit/process state; the caller must independently verify the
    original owned process exit, unchanged StartedAt and its terminal profile.
    """
    if (not none_network_started_static(running, running, cid)
            or not none_network_started_static(current, current, cid)):
        return False
    running_bytes = _none_network_profile_bytes(running)
    current_bytes = _none_network_profile_bytes(current)
    if running_bytes is None or current_bytes is None:
        return False
    if running_bytes == current_bytes:
        return True
    try:
        old, new = running['NetworkSettings'], current['NetworkSettings']
        parent = NONE_NETWORK_SANDBOX_PARENT
        if (type(parent) is not str or not parent.startswith('/')
                or parent.endswith('/') or any(p in ('', '.', '..') for p in parent.split('/')[1:])
                or 'OomKillDisable' not in running['HostConfig']
                or running['HostConfig']['OomKillDisable'] is not None):
            return False
        for value in (old['Networks']['none']['EndpointID'], old['Networks']['none']['NetworkID'], old['SandboxID']):
            if type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None:
                return False
        if old['SandboxKey'] != parent + '/' + old['SandboxID'][:12]:
            return False
        if (new['Networks']['none']['EndpointID'] != '' or new['SandboxID'] != ''
                or new['SandboxKey'] != ''):
            return False
        expected = copy.deepcopy(running)
        expected['NetworkSettings']['Networks']['none']['EndpointID'] = ''
        expected['NetworkSettings']['SandboxID'] = ''
        expected['NetworkSettings']['SandboxKey'] = ''
        return _none_network_profile_bytes(expected) == current_bytes
    except (KeyError, TypeError, ValueError):
        return False

_CORES = weakref.WeakKeyDictionary()
_GENERATED = weakref.WeakKeyDictionary()
_PHASES = weakref.WeakKeyDictionary()
# Owned Native pause windows: [[action, start_ns, end_ns or None], ...].
_NATIVE_PAUSES = weakref.WeakKeyDictionary()
NATIVE_RELEASE_SECONDS = 30
# Owner -> Root-only app-data Restic state (CONTRACT-appdata-restic.md).
_APPDATA = weakref.WeakKeyDictionary()
_PROJECTORS = weakref.WeakKeyDictionary()
_OUTPUT_NODES = weakref.WeakKeyDictionary()
_ARCHIVE_TERMINAL_ROUNDS = weakref.WeakKeyDictionary()
_ARCHIVE_COMPLETION_LOCKS = weakref.WeakKeyDictionary()
_ARCHIVE_TERMINAL_SEALS = weakref.WeakKeyDictionary()
_DIALOGUES = weakref.WeakKeyDictionary()
_DIALOGUE_SEALS = weakref.WeakKeyDictionary()
_WORKER_MODULES = weakref.WeakKeyDictionary()
_WORKER_INTENTS = weakref.WeakKeyDictionary()
_WORKER_FUNCTIONS = weakref.WeakKeyDictionary()
_OBSERVER_OWNED = weakref.WeakKeyDictionary()
_OBSERVER_RELEASED = weakref.WeakKeyDictionary()
WORKER_OBSERVATION_ENABLED = False
WORKER_OBSERVATION_ORIGINALS = None
WORKER_OBSERVATION_IMAGE = None
WORKER_OBSERVATION_IMAGE_ORIGINAL = None
WORKER_VECTORS_SHA = '3fa569e80a8812de545ef71c31ea81f12518fb31454a5249f2605d099dd310d2'

DOCKER = ('pkexec', '/usr/bin/docker', '--host', 'unix:///run/docker.sock')
MAX = 64 * 1024**2
ROLES = frozenset(('stopped_runtime', 'backup_ack', 'backup_manifest',
                  'backup_acceptance', 'rows', 'schema', 'reviewed_plan',
                  'timestamp_evidence', 'custody'))
ARCHIVE_ROLES=frozenset(('stopped_runtime','backup_ack','backup_manifest','backup_acceptance','schema','reader_snapshot','archive_request','custody'))
FALSE_RIGHTS = ('publication_acceptance', 'reader_resume_authority')


class Held(ValueError):
    pass


def need(value, reason):
    if not value:
        raise Held(reason)


def environment(values):
    """Docker may reorder Env; preserve exact values and reject ambiguous keys."""
    if values is None:
        values = []
    need(type(values) is list, 'environment-list')
    result = {}
    for entry in values:
        need(type(entry) is str and '\0' not in entry, 'environment-entry')
        key, separator, value = entry.partition('=')
        need(separator == '=' and key and key not in result, 'environment-key')
        result[key] = value
    return result


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def reader_stopped_static(original, current, cid):
    """Derive one exact reader profile after its unpublished bridge is released."""
    keys={'Id','Name','Image','Path','Args','Config','HostConfig','Mounts','NetworkSettings'}
    if (type(original) is not dict or type(current) is not dict
            or set(original)!=keys or set(current)!=keys
            or type(cid) is not str or re.fullmatch('[a-f0-9]{64}',cid) is None
            or original['Id']!=cid or current['Id']!=cid):return False
    try:
        def packed(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)
        old=original['NetworkSettings'];new=current['NetworkSettings']
        if type(old) is not dict or type(new) is not dict:return False
        networks=old.get('Networks',{})
        if type(networks) is not dict:return False
        if not networks or set(networks)<= {'host','none'}:return packed(original)==packed(current)
        if len(networks)!=1:return False
        name,network=next(iter(networks.items()));host=original['HostConfig']
        if (type(network) is not dict or type(host) is not dict or type(original['Config']) is not dict
                or re.fullmatch('[a-f0-9]{64}',network.get('NetworkID','')) is None
                or host.get('NetworkMode') not in (name,network['NetworkID'])
                or host.get('PortBindings') or host.get('PublishAllPorts') is not False
                or type(old.get('Ports')) is not dict or any(value is not None for value in old['Ports'].values())
                or set(old['Ports'])!=set(original['Config'].get('ExposedPorts',{}))
                or re.fullmatch('[a-f0-9]{64}',old.get('SandboxID','')) is None
                or old.get('SandboxKey')!='/var/run/docker/netns/'+old['SandboxID'][:12]
                or re.fullmatch('[a-f0-9]{64}',network.get('EndpointID','')) is None
                or type(network.get('IPPrefixLen')) is not int or not 1<=network['IPPrefixLen']<=32
                or type(network.get('IPAddress')) is not str
                or re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,3}){3}',network['IPAddress']) is None
                or any(int(part)>255 for part in network['IPAddress'].split('.'))
                or re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}',network.get('MacAddress','')) is None):return False
        expected=json.loads(packed(original));released=expected['NetworkSettings']
        released['SandboxID']='';released['SandboxKey']='';released['Ports']={}
        endpoint=released['Networks'][name]
        endpoint.update(EndpointID='',IPAddress='',IPPrefixLen=0,MacAddress='')
        return packed(expected)==packed(current)
    except (KeyError,TypeError,ValueError,OverflowError,RecursionError):return False


def reader_resumed_static(original, current, cid):
    """Admit a fresh endpoint on the same unpublished IPv4 bridge only."""
    try:
        old=original['NetworkSettings'];new=current['NetworkSettings']
        networks=old.get('Networks',{})
        if not networks or set(networks)<= {'host','none'}:
            return reader_stopped_static(original,current,cid)
        if len(networks)!=1:return False
        name,endpoint=next(iter(networks.items()));resumed=new['Networks'][name]
        released=copy.deepcopy(original);network=released['NetworkSettings']
        network.update(SandboxID='',SandboxKey='',Ports={})
        network['Networks'][name].update(EndpointID='',IPAddress='',IPPrefixLen=0,MacAddress='')
        if not (reader_stopped_static(original,released,cid)
                and reader_stopped_static(current,released,cid)):return False
        prefix=endpoint['IPPrefixLen']
        if prefix!=resumed['IPPrefixLen'] or not 1<=prefix<=30:return False
        def ipv4(value):
            parts=value.split('.')
            if len(parts)!=4 or any(not p.isdecimal() or str(int(p))!=p or not 0<=int(p)<=255 for p in parts):raise ValueError()
            return sum(int(p)<<(24-8*i) for i,p in enumerate(parts))
        before=ipv4(endpoint['IPAddress']);after=ipv4(resumed['IPAddress'])
        mask=((1<<32)-1)^((1<<(32-prefix))-1);subnet=before&mask
        if after&mask!=subnet or after in (subnet,subnet|(~mask&0xffffffff)):return False
        gateway=endpoint['Gateway']
        if type(gateway) is not str:return False
        # An internal bridge may have no gateway. The paired stop comparison
        # above still requires the exact original gateway value after restart.
        if gateway!='':
            gateway=ipv4(gateway)
            if gateway&mask!=subnet or after==gateway:return False
        if any(endpoint.get(k) for k in ('GlobalIPv6Address','GlobalIPv6PrefixLen','IPv6Gateway')):return False
        configured=(endpoint.get('IPAMConfig') or {}).get('IPv4Address')
        if configured and (endpoint['IPAddress']!=configured or resumed['IPAddress']!=configured):return False
        mac=original['Config'].get('MacAddress')
        if mac and (endpoint['MacAddress']!=mac or resumed['MacAddress']!=mac):return False
        return all(value['MacAddress']!='00:00:00:00:00:00' and not int(value['MacAddress'][:2],16)&1 for value in (endpoint,resumed))
    except (KeyError,TypeError,ValueError,AttributeError,OverflowError,RecursionError):return False


def reader_resumed_profile(original, current, cid):
    try:
        keys=('Id','Name','Image','Path','Args','Config','HostConfig','Mounts','NetworkSettings')
        old={k:original[k] for k in keys};new={k:current[k] for k in keys};state=current['State']
        names={'Status','Running','Paused','Restarting','OOMKilled','Dead','Pid','ExitCode','Error','StartedAt','FinishedAt'}
        return (type(state) is dict and set(state) in (names,names|{'Health'})
                and reader_resumed_static(old,new,cid) and state['Status']=='running'
                and state['Running'] is True and type(state['Pid']) is int and state['Pid']>0
                and all(state[k] is False for k in ('Paused','Restarting','Dead','OOMKilled'))
                and state['Error']=='' and type(state['ExitCode']) is int and state['ExitCode']==0
                and type(state['FinishedAt']) is str and type(state['StartedAt']) is str
                and bool(state['StartedAt']) and state['StartedAt']!=original['State']['StartedAt'])
    except (KeyError,TypeError,ValueError):return False


def _make_none_network_profile_contract():
    # Import-time source ownership, shared by Parent and its admitted host helpers.
    source_globals = globals(); refusal = Held
    rows = tuple((name, source_globals[name], source_globals[name].__code__, source_globals[name].__globals__)
                 for name in ('_none_network_profile_bytes', 'none_network_started_static', 'none_network_exited_static', 'reader_stopped_static', 'reader_resumed_static', 'reader_resumed_profile'))
    modules = tuple((name, source_globals[name]) for name in ('json', 'copy', 're'))
    dependencies = tuple((module, name, getattr(module, name), getattr(getattr(module, name), '__code__', None))
                         for module, name in ((json, 'dumps'), (json, 'loads'), (copy, 'deepcopy'), (re, 'fullmatch')))
    prefix = NONE_NETWORK_SANDBOX_PARENT
    started, exited, reader_stopped, reader_resumed = rows[1][1], rows[2][1], rows[3][1], rows[5][1]
    public = (); token = object()
    def guard():
        if (globals() is not source_globals or type(source_globals.get('NONE_NETWORK_SANDBOX_PARENT')) is not str
                or source_globals['NONE_NETWORK_SANDBOX_PARENT'] != prefix
                or any(source_globals.get(name) is not module for name, module in modules)
                or any(source_globals.get(name) is not function or function.__code__ is not code
                       or function.__globals__ is not original_globals or original_globals is not source_globals
                       for name, function, code, original_globals in rows)
                or any(getattr(module, name, None) is not function or getattr(function, '__code__', None) is not code
                       for module, name, function, code in dependencies)
                or any(source_globals.get(name) is not function or function.__code__ is not code
                       or function.__globals__ is not source_globals for name, function, code in public)):
            raise refusal('none-network-original-profile-contract')
        return token
    guard_code = guard.__code__
    def checked_started(original, current, cid):
        if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
        guard()
        try:
            return started(original, current, cid)
        finally:
            if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
            guard()
    def checked_exited(original, current, cid):
        if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
        guard()
        try:
            return exited(original, current, cid)
        finally:
            if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
            guard()
    def checked_reader_stopped(original, current, cid):
        if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
        guard()
        try:return reader_stopped(original, current, cid)
        finally:
            if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
            guard()
    def checked_reader_resumed(original, current, cid):
        if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
        guard()
        try:return reader_resumed(original, current, cid)
        finally:
            if guard.__code__ is not guard_code:raise refusal('none-network-original-profile-contract')
            guard()
    public = tuple((name, function, function.__code__) for name, function in (
        ('none_network_profile_contract', guard),
        ('checked_none_network_started_static', checked_started),
        ('checked_none_network_exited_static', checked_exited),
        ('checked_reader_stopped_static', checked_reader_stopped),
        ('checked_reader_resumed_profile', checked_reader_resumed)))
    return guard, checked_started, checked_exited, checked_reader_stopped, checked_reader_resumed

none_network_profile_contract, checked_none_network_started_static, checked_none_network_exited_static, checked_reader_stopped_static, checked_reader_resumed_profile = _make_none_network_profile_contract()
del _make_none_network_profile_contract


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate-json')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(Held('number')))


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def nine(value):
    return [value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, value.st_mode, value.st_uid, value.st_gid, value.st_nlink]


def completion_fd_locked(fd, identity9):
    """Kernel custody of this process's original exclusive flock description."""
    try:
        z=os.fstat(fd)
        if (z.st_dev,z.st_ino)!=tuple(identity9[:2]):return False
        with open('/proc/self/fdinfo/'+str(fd),encoding='ascii') as stream:info=stream.read(4097)
        if len(info)>4096:return False
        # fdinfo selects this exact open file description. Its lock device is
        # the superblock device; Btrfs fstat instead reports a subvolume device.
        # The original fstat device/inode remains bound above and by check().
        identity=r'[0-9a-f]{2,8}:[0-9a-f]{2,8}:'+str(z.st_ino)
        pattern=r'lock:\s+\d+:\s+FLOCK\s+ADVISORY\s+WRITE\s+'+str(os.getpid())+r'\s+'+identity+r'\s+0\s+EOF'
        return any(re.fullmatch(pattern,line) for line in info.splitlines())
    except OSError:return False


class ArchiveCompletionExclusion:
    """Kernel exclusion only; never Writer, mutation or publication authority.

    Native remote observations finish before acquisition. Retained terminal
    facts still have to match; this does not refresh a snapshot after a race.
    """
    def __init__(self, frames, *, deadline=None, originals=(), _clock=time.monotonic, _pause=time.sleep):
        self.nodes, self.files = frames
        definitions=completion_definitions_guard;definition_code=definitions.__code__;definition_defaults=definitions.__defaults__
        definitions()
        need(deadline is None or type(deadline) in (int,float) and 0<deadline<float('inf'),
             'archive-completion-original-deadline')
        originals=tuple(copy.deepcopy(ref) for ref in originals)
        for ref in originals:read(ref,private=False)
        clock=_clock;pause=_pause
        close=type(self).close;close_code=close.__code__;close_defaults=close.__defaults__
        check=type(self).check;check_code=check.__code__;check_defaults=check.__defaults__
        def unchanged():
            need(completion_definitions_guard is definitions and definitions.__code__ is definition_code
                 and definitions.__defaults__ is definition_defaults,'archive-completion-original-definition-check')
            definitions()
            if deadline is not None:
                need(time.monotonic is clock and time.sleep is pause,'archive-completion-original-wait-clock')
                need(clock()<deadline,'archive-completion-acquisition-deadline')
        need(len(self.nodes)==1 and len(self.files)==2,'archive-completion-lock-frames')
        root, root5 = self.nodes[0]
        lock, lock9 = self.files[0]
        need(Path(lock)==Path(root)/'writer-v1.lock' and tuple(root5)[2:]==(stat.S_IFDIR|0o700,1000,1000)
             and tuple(lock9)[5:]==(stat.S_IFREG|0o600,1000,1000,1),'archive-completion-lock-original-role')
        self.fd = None;self.witness=None;acquired=False
        rootfd = os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            need(tuple(five(os.fstat(rootfd)))==tuple(root5),'archive-completion-lock-directory')
            fd=os.open('writer-v1.lock',os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=rootfd)
            self.fd=fd
            need(tuple(nine(os.fstat(fd)))==tuple(lock9),'archive-completion-lock-original-FD')
            while True:
                unchanged()
                need(tuple(five(os.fstat(rootfd)))==tuple(root5)
                     and tuple(five(os.lstat(root)))==tuple(root5),'archive-completion-lock-directory')
                need(tuple(nine(os.fstat(fd)))==tuple(lock9)
                     and tuple(nine(os.stat('writer-v1.lock',dir_fd=rootfd,follow_symlinks=False)))==tuple(lock9),
                     'archive-completion-lock-original-FD')
                for ref in originals:
                    need(nine(os.lstat(ref['path']))==list(ref['signature9']),'archive-completion-original-source-drift')
                try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:
                    if deadline is None:raise Held('archive-completion-native-writer-busy') from None
                    remaining=deadline-clock();need(remaining>0,'archive-completion-acquisition-deadline')
                    pause(min(.05,remaining));continue
                break
            acquired=True
            unchanged()
            self.witness=os.dup(fd);os.set_inheritable(self.witness,False)
            unchanged()
            need(type(self).check is check and check.__code__ is check_code
                 and check.__defaults__ is check_defaults,'archive-completion-original-check')
            check(self)
            for ref in originals:read(ref,private=False)
            unchanged()
        except BaseException:
            try:
                if not acquired and self.fd is not None:
                    fd,self.fd=self.fd,None;os.close(fd)
                else:
                    need(close.__code__ is close_code and close.__defaults__ is close_defaults,'archive-completion-original-close')
                    close(self)
            except BaseException:pass
            raise
        finally:
            primary=sys.exc_info()[0] is not None
            try:os.close(rootfd)
            except OSError:
                if not primary:
                    try:
                        need(close.__code__ is close_code and close.__defaults__ is close_defaults,'archive-completion-original-close')
                        close(self)
                    except BaseException:pass
                    raise

    def check(self, _kernel=completion_fd_locked, _code=completion_fd_locked.__code__):
        need(self.fd is not None and self.witness is not None and self.fd!=self.witness,'archive-completion-lock-closed')
        for path,value in self.nodes:
            need(tuple(five(nfs_lstat(path)))==tuple(value),'archive-completion-lock-node')
        for path,value in self.files:
            need(tuple(nine(nfs_lstat(path)))==tuple(value),'archive-completion-lock-file')
        value=self.files[0][1];z=os.fstat(self.fd)
        need(tuple(nine(z))==tuple(value) and os.pread(self.fd,64,0)==b'mylar-media-writer-v1\n',
             'archive-completion-lock-original-protocol')
        need(completion_fd_locked is _kernel and _kernel.__code__ is _code,'archive-completion-original-kernel-check')
        need(_kernel(self.fd,value) and _kernel(self.witness,value),'archive-completion-exclusive-lock-lost')

    def close(self, _kernel=completion_fd_locked, _code=completion_fd_locked.__code__):
        fd,witness=self.fd,self.witness
        self.fd=self.witness=None;error=None
        for owned in (fd,witness):
            if owned is None:continue
            try:
                need(_kernel.__code__ is _code,'archive-completion-cleanup-checker-changed')
                held=_kernel(owned,self.files[0][1])
                need(_kernel.__code__ is _code,'archive-completion-cleanup-checker-changed')
                if held:os.close(owned)
            except BaseException as current:
                if error is None:error=current
        if error is not None:raise error


def archive_completion_guard(owner, expected=None, _kernel=completion_fd_locked, _code=completion_fd_locked.__code__):
    need(completion_fd_locked is _kernel and _kernel.__code__ is _code,'archive-completion-original-kernel-check')
    record=_ARCHIVE_COMPLETION_LOCKS.get(owner)
    if expected is not None:need(record is expected,'archive-completion-original-registry')
    if record is None:return
    lock,fd,nodes,files,check,code,witness,close=record
    need(lock.fd==fd and lock.witness==witness and lock.nodes==nodes and lock.files==files
         and type(lock) is ArchiveCompletionExclusion and type(lock).check is check and check.__code__ is code,
         'archive-completion-original-lock-binding')
    check(lock)
    need(completion_fd_locked is _kernel and _kernel.__code__ is _code
         and _ARCHIVE_COMPLETION_LOCKS.get(owner) is record and lock.fd==fd and lock.witness==witness and lock.nodes==nodes and lock.files==files
         and type(lock).check is check and check.__code__ is code,
         'archive-completion-final-lock-binding')


_COMPLETION_DEFINITIONS = (ArchiveCompletionExclusion,ArchiveCompletionExclusion.__init__,
    ArchiveCompletionExclusion.__init__.__code__,ArchiveCompletionExclusion.check,
    ArchiveCompletionExclusion.check.__code__,ArchiveCompletionExclusion.check.__defaults__,
    archive_completion_guard,archive_completion_guard.__code__,archive_completion_guard.__defaults__,
    completion_fd_locked,completion_fd_locked.__code__,ArchiveCompletionExclusion.close,
    ArchiveCompletionExclusion.close.__code__,ArchiveCompletionExclusion.close.__defaults__,
    tuple(ArchiveCompletionExclusion.__init__.__kwdefaults__[name] for name in ('deadline','originals','_clock','_pause')))


def completion_definitions_guard(original=_COMPLETION_DEFINITIONS):
    need(ArchiveCompletionExclusion is original[0] and ArchiveCompletionExclusion.__init__ is original[1]
         and ArchiveCompletionExclusion.check is original[3] and archive_completion_guard is original[6]
         and completion_fd_locked is original[9] and ArchiveCompletionExclusion.close is original[11]
         and type(ArchiveCompletionExclusion.__init__.__kwdefaults__) is dict
         and len(ArchiveCompletionExclusion.__init__.__kwdefaults__)==4
         and all(type(name) is str for name in ArchiveCompletionExclusion.__init__.__kwdefaults__)
         and set(ArchiveCompletionExclusion.__init__.__kwdefaults__)=={'deadline','originals','_clock','_pause'},
         'archive-completion-original-definitions')
    need(all(ArchiveCompletionExclusion.__init__.__kwdefaults__[name] is value
             for name,value in zip(('deadline','originals','_clock','_pause'),original[14])),
         'archive-completion-original-definitions')
    current=(ArchiveCompletionExclusion,ArchiveCompletionExclusion.__init__,
        ArchiveCompletionExclusion.__init__.__code__,ArchiveCompletionExclusion.check,
        ArchiveCompletionExclusion.check.__code__,ArchiveCompletionExclusion.check.__defaults__,
        archive_completion_guard,archive_completion_guard.__code__,archive_completion_guard.__defaults__,
        completion_fd_locked,completion_fd_locked.__code__,ArchiveCompletionExclusion.close,
        ArchiveCompletionExclusion.close.__code__,ArchiveCompletionExclusion.close.__defaults__)
    need(all(value is expected for value,expected in zip(current,original[:14])),
         'archive-completion-original-definitions')


def five(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid]


def absolute(value):
    need(type(value) is str and value.startswith('/') and str(PurePosixPath(value)) == value
         and not any(x in value for x in ('\x00', '\n', '\r', ',', '\\'))
         and '..' not in PurePosixPath(value).parts, 'path-spelling')
    return Path(value)


def filesystem_absolute(value):
    """Read-only filesystem spelling; commas are not Docker mount syntax here."""
    need(type(value) is str and value.startswith('/') and str(PurePosixPath(value)) == value
         and not any(x in value for x in ('\x00', '\n', '\r', '\\'))
         and '..' not in PurePosixPath(value).parts, 'filesystem-path-spelling')
    return Path(value)


def configured_geometry(value, library, retention):
    """Validate captured production facts without reading or changing a path.

    This is a schema check, never filesystem or mutation admission. The owning
    Parent separately binds the original native mount and closes retained FDs.
    """
    need(type(value) is dict and set(value) == {'version', 'kind', 'common_root',
         'library', 'retention', 'source_mount', 'namespace'}
         and type(value['version']) is int and value['version'] == 3
         and value['kind'] == 'configured-common-root-nfs', 'archive-configured-schema')
    paths = {}
    for role in ('common_root', 'library', 'retention'):
        ref = value[role]
        need(type(ref) is dict and set(ref) == {'path', 'signature9'}, 'archive-configured-ref')
        paths[role] = absolute(ref['path']); stamp = ref['signature9']
        need(type(stamp) is list and len(stamp) == 9 and all(type(x) is int for x in stamp)
             and stat.S_ISDIR(stamp[5]), 'archive-configured-directory9')
    root, left, right = (paths[k] for k in ('common_root', 'library', 'retention'))
    need(str(left) == library and str(right) == retention and left.parent == root
         and right.parent == root and left != right
         and len({tuple(value[k]['signature9'][:2]) for k in paths}) == 3
         and len({value[k]['signature9'][0] for k in paths}) == 1,
         'archive-configured-direct-same-device')
    stamp = value['retention']['signature9']
    need(stat.S_IMODE(stamp[5]) == 0o700 and stamp[6:8] == [1000, 1000],
         'archive-configured-private-retention')
    mount = value['source_mount']
    need(type(mount) is dict and set(mount) == {'host', 'child', 'write'}
         and type(mount['write']) is bool and mount['write'] is True
         and mount['host'] == str(root), 'archive-configured-source-mount')
    absolute(mount['child'])
    names = value['namespace']
    need(type(names) is dict and 2 <= len(names) <= 4096, 'archive-configured-namespace-bound')
    for name, fact in names.items():
        need(type(name) is str and name not in ('', '.', '..') and '/' not in name
             and not any(c in name for c in ('\x00', '\n', '\r', '\\'))
             and type(fact) is list and len(fact) == 5 and all(type(x) is int for x in fact),
             'archive-configured-namespace-entry')
    for role in ('library', 'retention'):
        stamp = value[role]['signature9']
        need(names.get(paths[role].name) == [stamp[i] for i in (0, 1, 5, 6, 7)],
             'archive-configured-selected-namespace')


def configured_common_root(value, mounts, native_profile, library, retention):
    """Bind production geometry to existing native and helper mount authority."""
    configured_geometry(value, library, retention)
    mount = value['source_mount']; root = Path(mount['host']); child = Path(mount['child'])
    need(type(native_profile) is dict and type(native_profile.get('Mounts')) is list,
         'archive-configured-native-mounts')
    native = [row for row in native_profile['Mounts'] if row.get('Type') == 'bind'
              and row.get('Source') == str(root)]
    need(len(native) == 1 and native[0].get('Destination') == str(child)
         and native[0].get('RW') is True, 'archive-configured-existing-native-bind')
    need(type(mounts) is list and [row for row in mounts if row.get('host') == str(root)] == [mount],
         'archive-configured-exact-helper-bind')
    for rows, native_rows in ((mounts, False), (native_profile['Mounts'], True)):
        for row in rows:
            if native_rows:
                host = row.get('Source') if row.get('Type') == 'bind' else None
                destination = row.get('Destination')
                if row is native[0]:continue
            else:
                need(type(row) is dict and set(row) == {'host', 'child', 'write'}
                     and type(row['write']) is bool, 'archive-configured-helper-mount')
                host, destination = row['host'], row['child']
                if row == mount:continue
            for raw, base in ((host, root), (destination, child)):
                if raw is None:continue
                path = absolute(raw)
                need(not (path == base or base in path.parents or path in base.parents),
                     'archive-configured-no-alias-or-shadow')


def child_publication_geometry(value):
    """Project paths only; preserve captured identities and original host bind."""
    result=copy.deepcopy(value)
    if value['version']==3:
        host=Path(value['source_mount']['host']); child=Path(value['source_mount']['child'])
        for role in ('common_root','library','retention'):
            result[role]['path']=str(child/Path(value[role]['path']).relative_to(host))
    return result


def searchable_retention_geometry(geometry):
    """One schema predicate shared by probe birth, observation and cleanup."""
    if geometry.get('version')==3:
        configured_geometry(geometry,geometry['library']['path'],geometry['retention']['path'])
    else:
        need(geometry.get('version')==2 and geometry.get('kind')=='searchable-common-root-nfs',
             'nfs-probe-searchable-retention-geometry')
        retention=absolute(geometry['retention']['path'])
        need(retention.name=='R' and re.fullmatch('archive-publication-[a-f0-9]{64}',retention.parent.name) is not None,
             'nfs-probe-disposable-retention')


# Only this exact, explicitly bound geometry gets owner-principal reads.
_OWNER_READS = None
_OWNER_READ_FAILED = False
_OWNER_READ_SEALS = weakref.WeakKeyDictionary()
_OWNER_READ_POISON = weakref.WeakSet()


def _owner_dependencies_match(dependencies):
    for name, value, code, defaults, keywords, owner in dependencies:
        if owner.get(name) is not value or value.__code__ is not code or value.__defaults__ is not defaults:
            return False
        current = value.__kwdefaults__
        if keywords is None:
            if current is not None:return False
        elif type(current) is not dict or set(current) != {key for key, _ in keywords} or any(current[key] is not item for key, item in keywords):
            return False
    return True


class GeometryOwnerReads:
    """Finite read-only access to original disposable G/L/R, never a callback."""
    __slots__ = ('geometry', 'thread', 'poisoned', 'busy', 'handles', 'common_roots', 'nodes', 'root', 'source', 'code', 'seal', 'registry', '__weakref__')

    def __init__(self, geometry):
        production = type(geometry) is dict and geometry.get('version') == 3
        if production:
            configured_geometry(geometry, geometry['library']['path'], geometry['retention']['path'])
        else:
            need(type(geometry) is dict and set(geometry) == {'version', 'kind', 'common_root', 'library', 'retention'}
                 and type(geometry['version']) is int and geometry['version'] == 2
                 and geometry['kind'] == 'searchable-common-root-nfs', 'owner-read-geometry-v2')
        self.geometry = copy.deepcopy(geometry); self.thread = threading.get_ident()
        self.poisoned = False; self.busy = False; self.handles = {}; self.common_roots = []; self.nodes = {}
        self.root = absolute(geometry['common_root']['path'])
        if not production:
            need(self.root.name.startswith('archive-publication-') and digest(self.root.name.removeprefix('archive-publication-')),
                 'owner-read-disposable-root')
            for role, suffix in (('common_root', None), ('library', 'L'), ('retention', 'R')):
                ref = geometry[role]
                need(type(ref) is dict and set(ref) == {'path', 'signature9'}, 'owner-read-original-ref')
                path = absolute(ref['path']); v = ref['signature9']
                need((suffix is None and path == self.root or suffix is not None and path == self.root / suffix)
                     and type(v) is list and len(v) == 9 and all(type(x) is int for x in v)
                     and stat.S_ISDIR(v[5]) and stat.S_IMODE(v[5]) == (0o711 if suffix is None else 0o700)
                     and v[6:8] == [1000, 1000], 'owner-read-original-directory')
        self.source = dict(path=str(Path(__file__).absolute()), sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                           signature9=nine(os.lstat(__file__)))
        self.code = tuple((name, value, value.__code__) for name, value in type(self).__dict__.items() if hasattr(value, '__code__'))
        dependencies = tuple((name, globals()[name], globals()[name].__code__, globals()[name].__defaults__,
                              None if globals()[name].__kwdefaults__ is None else tuple(globals()[name].__kwdefaults__.items()), globals()) for name in
                             ('_owner_dependencies_match', 'configured_geometry', 'absolute', 'filesystem_absolute', 'digest', 'need', 'encode', 'read', '_read_original', 'parents', 'nfs_lstat', 'remote_control_vector', 'final', 'five', 'nine'))
        dependencies += tuple((name, value, code, value.__defaults__, None if value.__kwdefaults__ is None
                               else tuple(value.__kwdefaults__.items()), type(self).__dict__) for name, value, code in self.code)
        self.seal = (encode(self.geometry), encode(self.source), str(self.root), self.thread, self.code, dependencies, self.handles, self.nodes)
        self.registry = _OWNER_READ_SEALS; _OWNER_READ_SEALS[self] = self.seal
        try:
            for role in ('common_root', 'library', 'retention'):
                ref = geometry[role]; fd = self._run('directory', ref['path'])
                self.handles[fd] = (ref['path'], tuple(five(os.fstat(fd))))
                need(five(os.fstat(fd)) == [ref['signature9'][i] for i in (0, 1, 5, 6, 7)], 'owner-read-original-directory5')
            for node in self.root.parents:
                self.nodes[str(node)] = five(self._run('stat', str(node), ancestor=True))
            self.check()
        except BaseException:
            try:self.release()
            except BaseException:pass  # Constructor refusal remains primary.
            raise

    def contains(self, path):
        return type(path) is str and (path == str(self.root) or path.startswith(str(self.root) + '/'))

    def assert_root(self):
        seal = _OWNER_READ_SEALS.get(self)
        if seal is None or self.registry is not _OWNER_READ_SEALS or seal is not self.seal or self.handles is not seal[6] or self.nodes is not seal[7]:
            raise Held('owner-read-original-registry')
        dependency = seal[5][0]
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-read-original-dependencies')
        need(seal is not None and seal[:4] == (encode(self.geometry), encode(self.source), str(self.root), self.thread), 'owner-read-original-scope-seal')
        need(not _OWNER_READ_FAILED and self not in _OWNER_READ_POISON and not self.poisoned and not self.busy and threading.get_ident() == self.thread
             and os.getresuid() == (0, 0, 0) and os.getresgid() == (0, 0, 0)
             and os.getgroups() == [0], 'owner-read-root-custody')
        need(sys.gettrace() is None and sys.getprofile() is None and threading.active_count() == 1
             and len(os.listdir('/proc/self/task')) == 1, 'owner-read-single-untraced-thread')
        need(all(type(self).__dict__.get(name) is value and value.__code__ is code for name, value, code in seal[4]),
             'owner-read-original-code')
        need(nine(os.lstat(self.source['path'])) == self.source['signature9']
             and read(self.source, private=False) is not None, 'owner-read-source-closure')
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-read-final-dependencies')
        if not (self.registry is _OWNER_READ_SEALS and _OWNER_READ_SEALS.get(self) is seal is self.seal
                and self.handles is seal[6] and self.nodes is seal[7]
             and seal[:4] == (encode(self.geometry), encode(self.source), str(self.root), self.thread)
             and all(type(self).__dict__.get(name) is value and value.__code__ is code for name, value, code in seal[4])
             ):
            raise Held('owner-read-final-source-code-seal')

    def _run(self, operation, path, *, ancestor=False):
        global _OWNER_READ_FAILED
        # Arguments are primitive immutable values. No path protocols/callbacks,
        # semantic validators, GC, signal handlers or network run as owner UID.
        self.assert_root()
        need(type(operation) is str and operation in ('stat', 'stats', 'directory', 'names', 'file'), 'owner-read-operation')
        paths = path if operation == 'stats' else (path,)
        need(type(ancestor) is bool and type(paths) is tuple and 1 <= len(paths) <= 512
             and all(type(value) is str and str(filesystem_absolute(value)) == value
                     and (self.contains(value) or ancestor and value in {str(x) for x in self.root.parents}) for value in paths)
             and len(set(paths)) == len(paths), 'owner-read-fixed-scope')
        seal = _OWNER_READ_SEALS[self]
        blocked = signal.pthread_sigmask(signal.SIG_BLOCK, signal.valid_signals() - {signal.SIGKILL, signal.SIGSTOP})
        enabled = gc.isenabled(); gc.disable(); self.busy = True
        primary = None; result = None; fds = []
        try:
            # A signal handler could have started a thread since assert_root.
            # Repeat after handlers/GC are suppressed, directly before lowering.
            if sys.gettrace() is not None or sys.getprofile() is not None or threading.active_count() != 1 or len(os.listdir('/proc/self/task')) != 1:
                raise Held('owner-read-masked-single-untraced-thread')
            dependency = seal[5][0]
            if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
                raise Held('owner-read-masked-dependencies')
            if not (self.registry is _OWNER_READ_SEALS and _OWNER_READ_SEALS.get(self) is seal is self.seal
                and self.handles is seal[6] and self.nodes is seal[7]
                    and all(type(self).__dict__.get(name) is value and value.__code__ is code for name, value, code in seal[4])
                    and seal[:4] == (encode(self.geometry), encode(self.source), str(self.root), self.thread)):
                raise Held('owner-read-masked-original-seal')
            os.setresuid(-1, 1000, -1)
            if os.getresuid() != (0, 1000, 0) or os.getresgid() != (0, 0, 0) or os.getgroups() != [0]:
                raise Held('owner-read-switched-identity')
            samples = []; held_parent = None
            for path in paths:
                path_error = None
                try:
                    parts = path.split('/')[1:]
                    parent = tuple(parts[:-1])
                    if operation != 'stats' or held_parent != parent:
                        # Reuse only this invocation's initial sibling chain.
                        # Every leaf still gets the fresh complete walk below.
                        while fds:os.close(fds.pop())
                        fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC); fds.append(fd)
                        for part in parent:
                            fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd); fds.append(fd)
                        held_parent = parent
                    else:fd = fds[-1]
                    ancestors = tuple(fds)
                    if operation in ('stat', 'stats'):
                        result = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False) if parts[-1] else os.fstat(fd)
                    else:
                        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
                        flags |= os.O_NONBLOCK if operation == 'file' else os.O_DIRECTORY
                        leaf = os.open(parts[-1], flags, dir_fd=fd); fds.append(leaf)
                        before = os.fstat(leaf)
                        if operation == 'directory':
                            result = leaf; fds.pop()
                        elif operation == 'names':
                            names = []
                            with os.scandir(leaf) as entries:
                                for entry in entries:
                                    names.append(entry.name)
                                    if len(names) > 100000:raise Held('owner-read-namespace-bound')
                            result = (before, tuple(sorted(names)), os.fstat(leaf))
                        else:
                            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= MAX:
                                raise Held('owner-read-file-bound')
                            chunks = []; left = before.st_size
                            while left:
                                block = os.read(leaf, min(left, 1024**2))
                                if not block:raise Held('owner-read-short')
                                chunks.append(block); left -= len(block)
                            if os.read(leaf, 1):raise Held('owner-read-growth')
                            result = (b''.join(chunks), before, os.fstat(leaf), os.stat(parts[-1], dir_fd=fd, follow_symlinks=False))
                    # Fresh no-follow path walk must still reach every held ancestor.
                    fresh = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
                    try:
                        for index, original in enumerate(ancestors):
                            if index:
                                nxt = os.open(parts[index - 1], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fresh)
                                os.close(fresh); fresh = nxt
                            left = os.fstat(original); right = os.fstat(fresh)
                            if (left.st_dev, left.st_ino, left.st_mode, left.st_uid, left.st_gid) != (right.st_dev, right.st_ino, right.st_mode, right.st_uid, right.st_gid):
                                raise Held('owner-read-ancestor-FD-path5')
                    finally:os.close(fresh)
                except BaseException as exc:
                    path_error = exc
                finally:
                    if operation != 'stats' or path_error is not None:
                        while fds:
                            try:os.close(fds.pop())
                            except BaseException as exc:
                                if path_error is None:path_error = exc
                if path_error is not None:raise path_error
                samples.append(result)
            if operation == 'stats':result = tuple(samples)
        except BaseException as exc:
            primary = exc
        finally:
            while fds:
                try:os.close(fds.pop())
                except BaseException as exc:
                    if primary is None:primary = exc
            try:
                os.setresuid(-1, 0, -1)
                if os.getresuid() != (0, 0, 0) or os.getresgid() != (0, 0, 0) or os.getgroups() != [0]:
                    raise Held('owner-read-restore-identity')
            except BaseException as exc:
                self.poisoned = True; _OWNER_READ_POISON.add(self); _OWNER_READ_FAILED = True
                if primary is None:primary = exc
            self.busy = False
            # If restoration failed, do not enable callback-producing facilities.
            if not self.poisoned:
                if enabled:gc.enable()
                signal.pthread_sigmask(signal.SIG_SETMASK, blocked)
        if primary is not None:
            if operation == 'directory' and type(result) is int:os.close(result)
            raise primary
        try:self.assert_root()
        except BaseException:
            if operation == 'directory' and type(result) is int:os.close(result)
            raise
        return result

    def stat(self, path):
        value = self._run('stat', str(path)); need(not stat.S_ISLNK(value.st_mode), 'owner-read-no-symlink'); return value

    def control_vector(self, files, nodes):
        """One finite metadata closure; no reusable admission or cached result."""
        seal = _OWNER_READ_SEALS.get(self)
        if seal is None or _OWNER_READS is not self or self.registry is not _OWNER_READ_SEALS or self.seal is not seal:
            raise Held('owner-vector-original-registry')
        dependency = seal[5][0]
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-vector-original-dependencies')
        need(type(files) is tuple and type(nodes) is tuple and len(files) <= 512 and len(nodes) <= 512,
             'owner-vector-bound')
        expected = {}
        for rows, width in ((files, 9), (nodes, 5)):
            for row in rows:
                need(type(row) is tuple and len(row) == 2 and type(row[0]) is str
                     and type(row[1]) is tuple and len(row[1]) == width and all(type(value) is int for value in row[1]),
                     'owner-vector-primitive-fact')
                path, fact = row
                need(str(filesystem_absolute(path)) == path, 'owner-vector-canonical-path')
                need(stat.S_ISREG(fact[5]) and fact[8] == 1 and 0 <= fact[2] <= MAX if width == 9
                     else stat.S_ISDIR(fact[2]), 'owner-vector-fact-type')
                identity = tuple(fact[i] for i in (0, 1, 5, 6, 7)) if width == 9 else fact
                previous = expected.get(path)
                need(previous is None or previous[0] == identity
                     and (width != 9 or previous[1] is None or previous[1] == fact), 'owner-vector-conflicting-fact')
                expected[path] = (identity, fact if width == 9 else (previous[1] if previous else None))
        need(len(expected) <= 512, 'owner-vector-unique-bound')
        need(seal is not None and all(type(self).__dict__.get(name) is value and value.__code__ is code
                                     for name, value, code in seal[4]), 'owner-vector-original-code')
        methods = {name: value for name, value, _ in seal[4]}
        methods['check'](self)
        remote = tuple(path for path in expected if self.contains(path))
        actual = {path: os.lstat(path) for path in expected if path not in remote}
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-vector-pre-read-dependencies')
        if not (_OWNER_READS is self and self.registry is _OWNER_READ_SEALS and _OWNER_READ_SEALS.get(self) is seal is self.seal
                and self.handles is seal[6] and self.nodes is seal[7]
                and all(type(self).__dict__.get(name) is value and value.__code__ is code for name, value, code in seal[4])):
            raise Held('owner-vector-pre-read-code')
        if remote:
            values = methods['_run'](self, 'stats', remote)
            need(type(values) is tuple and len(values) == len(remote), 'owner-vector-result-bound')
            actual.update(zip(remote, values))
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-vector-post-read-dependencies')
        if not (_OWNER_READS is self and self.registry is _OWNER_READ_SEALS and _OWNER_READ_SEALS.get(self) is seal is self.seal
                and self.handles is seal[6] and self.nodes is seal[7]
                and all(type(self).__dict__.get(name) is value and value.__code__ is code for name, value, code in seal[4])):
            raise Held('owner-vector-post-read-code')
        methods['check'](self)
        for path, (identity, full) in expected.items():
            value = actual[path]
            need(tuple(five(value)) == identity and (full is None or tuple(nine(value)) == full),
                 'owner-vector-original-fact')
        methods['assert_root'](self)
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-vector-final-dependencies')
        if not (_OWNER_READS is self and self.registry is _OWNER_READ_SEALS and _OWNER_READ_SEALS.get(self) is seal is self.seal
                and self.handles is seal[6] and self.nodes is seal[7]
                and all(type(self).__dict__.get(name) is value and value.__code__ is code for name, value, code in seal[4])):
            raise Held('owner-vector-final-code')

    def names(self, path):
        self.check()
        before, names, after = self._run('names', str(path))
        need(nine(before) == nine(after) == nine(self.stat(path)) and len(names) <= 100000, 'owner-read-namespace-closure')
        self.check(); return names

    def directory(self, path):
        self.check()
        fd = self._run('directory', str(path)); self.handles[fd] = (str(path), tuple(five(os.fstat(fd)))); self.check(); return fd

    def read(self, ref):
        self.check()
        raw, before, after, current = self._run('file', ref['path'])
        need(nine(before) == nine(after) == nine(current) == ref['signature9']
             and hashlib.sha256(raw).hexdigest() == ref['sha256'], 'owner-read-original-file9-hash')
        self.check(); return raw

    def check(self):
        seal = _OWNER_READ_SEALS.get(self)
        if seal is None or self.registry is not _OWNER_READ_SEALS or seal is not self.seal or self.handles is not seal[6] or self.nodes is not seal[7]:
            raise Held('owner-check-original-registry')
        dependency = seal[5][0]
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-check-original-dependencies')
        need(type(self.handles) is dict and len(self.handles) <= 512 and type(self.nodes) is dict and len(self.nodes) <= 512,
             'owner-check-ledger-bound')
        need(all(type(fd) is int and fd >= 0 and type(row) is tuple and len(row) == 2 and type(row[0]) is str
                 and type(row[1]) is tuple and len(row[1]) == 5 and all(type(value) is int for value in row[1])
                 for fd, row in self.handles.items()), 'owner-check-handle-facts')
        need(all(type(path) is str and type(fact) is list and len(fact) == 5 and all(type(value) is int for value in fact)
                 for path, fact in self.nodes.items()), 'owner-check-ancestor-facts')
        handles = tuple(self.handles.items()); nodes = tuple((path, tuple(fact)) for path, fact in self.nodes.items())
        need({path for path, _ in nodes} == {str(path) for path in self.root.parents}, 'owner-check-exact-ancestors')
        geometry = tuple((self.geometry[role]['path'], tuple(self.geometry[role]['signature9']))
                         for role in ('common_root', 'library', 'retention'))
        expected = {}
        for path, fact in tuple(row for _, row in handles) + tuple((path, tuple(fact[i] for i in (0, 1, 5, 6, 7))) for path, fact in geometry):
            need(type(path) is str and str(filesystem_absolute(path)) == path and self.contains(path)
                 and stat.S_ISDIR(fact[2]), 'owner-check-fixed-directory')
            need(path not in expected or expected[path] == fact, 'owner-check-conflicting-path')
            expected[path] = fact
        need(len(expected) <= 512, 'owner-check-path-bound')
        methods = {name: value for name, value, _ in seal[4]}
        methods['assert_root'](self)
        for fd, (_, fact) in handles:
            need(tuple(five(os.fstat(fd))) == fact, 'owner-read-held-directory-FD5')
        paths = tuple(expected)
        values = methods['_run'](self, 'stats', paths)
        need(len(values) == len(paths) and all(tuple(five(value)) == expected[path] for path, value in zip(paths, values)),
             'owner-read-original-directory-path5')
        common, common_fact = geometry[0]
        before, names, after = methods['_run'](self, 'names', common)
        need(tuple(nine(before)) == tuple(nine(after)) == common_fact and set(names) == (set(self.geometry['namespace']) if self.geometry['version'] == 3 else {'L', 'R'}),
             'owner-read-original-common-namespace9')
        if self.geometry['version'] == 3:
            entries = tuple(self.geometry['namespace'].items())
            for offset in range(0, len(entries), 512):
                batch = entries[offset:offset + 512]
                observed = methods['_run'](self, 'stats', tuple(str(self.root / name) for name, _ in batch))
                need(all(five(actual) == original for actual, (_, original) in zip(observed, batch)),
                     'owner-read-original-configured-namespace5')
            before, names, after = methods['_run'](self, 'names', common)
            need(tuple(nine(before)) == tuple(nine(after)) == common_fact
                 and set(names) == set(self.geometry['namespace']), 'owner-read-final-configured-namespace9')
        ancestors = methods['_run'](self, 'stats', tuple(path for path, _ in nodes), ancestor=True)
        need(len(ancestors) == len(nodes) and all(tuple(five(value)) == fact for (_, fact), value in zip(nodes, ancestors)),
             'owner-read-original-ancestor5')
        methods['assert_root'](self)
        for fd, (_, fact) in handles:
            need(tuple(five(os.fstat(fd))) == fact, 'owner-read-final-held-FD5')
        need(self.handles is seal[6] and self.nodes is seal[7]
             and type(self.handles) is dict and len(self.handles) <= 512
             and type(self.nodes) is dict and len(self.nodes) <= 512, 'owner-read-original-ledger-objects')
        need(all(type(fd) is int and fd >= 0 and type(row) is tuple and len(row) == 2 and type(row[0]) is str
                 and type(row[1]) is tuple and len(row[1]) == 5 and all(type(value) is int for value in row[1])
                 for fd, row in self.handles.items()), 'owner-read-final-handle-facts')
        need(all(type(path) is str and type(fact) is list and len(fact) == 5 and all(type(value) is int for value in fact)
                 for path, fact in self.nodes.items()), 'owner-read-final-ancestor-facts')
        need(tuple(self.handles.items()) == handles
             and tuple((path, tuple(fact)) for path, fact in self.nodes.items()) == nodes,
             'owner-read-original-ledgers')
        if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
            raise Held('owner-check-final-dependencies')
        if not (self.registry is _OWNER_READ_SEALS and _OWNER_READ_SEALS.get(self) is seal is self.seal
                and self.handles is seal[6] and self.nodes is seal[7]
                and seal[:4] == (encode(self.geometry), encode(self.source), str(self.root), self.thread)
                and all(type(self).__dict__.get(name) is value and value.__code__ is code for name, value, code in seal[4])):
            raise Held('owner-check-final-seal')

    def release(self):
        error = None
        # These are real registered integer FDs, also retained by a late Parent
        # finalizer. Close its rows once before the remaining actor descriptors.
        for row in tuple(self.common_roots):
            try:close_common_root(row)
            except BaseException as exc:
                if error is None:error = exc
        for fd in tuple(self.handles):
            try:self.close_directory(fd)
            except BaseException as exc:
                if error is None:error = exc
        if error is not None:raise error

    def close_directory(self, fd):
        global _OWNER_READ_FAILED
        path, expected = self.handles[fd]; primary = None; same_inode = False
        try:
            actual = tuple(five(os.fstat(fd))); same_inode = actual[:2] == expected[:2]
            need(actual == expected, 'owner-read-release-owned-FD5')
        except BaseException as exc:primary = exc
        finally:
            # Close our retained inode even if its mode/owner drifted. A reused
            # foreign descriptor is not ours to close; poison instead.
            if same_inode:
                try:os.close(fd)
                except BaseException as exc:
                    if primary is None:primary = exc
            else:
                self.poisoned = True; _OWNER_READ_POISON.add(self); _OWNER_READ_FAILED = True
            self.handles.pop(fd, None)
        if primary is not None:raise primary


def bind_owner_reads(geometry):
    global _OWNER_READS
    need(not _OWNER_READ_FAILED, 'owner-read-process-poison')
    if os.geteuid() != 0 or geometry.get('version') not in (2, 3):return None
    need(_OWNER_READS is None, 'owner-read-no-scope-replacement')
    actor = GeometryOwnerReads(geometry); _OWNER_READS = actor; return actor


def release_owner_reads(actor):
    global _OWNER_READS
    if actor is not None:
        need(type(actor) is GeometryOwnerReads and _OWNER_READS is actor, 'owner-read-original-release')
        actor.release(); _OWNER_READS = None


def owner_root_guard():
    need(not _OWNER_READ_FAILED, 'owner-read-process-poison')
    if _OWNER_READS is not None:_OWNER_READS.assert_root()


def nfs_lstat(path):
    actor = _OWNER_READS; value = str(path)
    if actor is not None and actor.contains(value):
        actor.check(); result = actor.stat(value); actor.check(); return result
    return os.lstat(path)


def nfs_names(path):
    actor = _OWNER_READS
    if actor is not None:
        row = actor.handles.get(path) if type(path) is int else None
        value = row[0] if row is not None else (None if type(path) is int else str(path))
        if value is not None and actor.contains(value):return actor.names(value)
    return os.listdir(path)


def nfs_absent(path):
    try:nfs_lstat(path)
    except FileNotFoundError:return True
    return False


def nfs_directory(path):
    actor = _OWNER_READS; value = str(path)
    if actor is not None and actor.contains(value):return actor.directory(value)
    return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)


def nfs_canonical(path):
    actor = _OWNER_READS; value = str(path)
    if actor is None or not actor.contains(value):return path.resolve(strict=True) == path and all(not x.is_symlink() for x in (path, *path.parents))
    actor.check(); actor.stat(value); actor.check(); return True  # Full component walk uses O_DIRECTORY|O_NOFOLLOW.


def parents(path):
    result = {}
    for node in path.parents:
        value = nfs_lstat(node)
        need(stat.S_ISDIR(value.st_mode), 'ancestor-type')
        result[str(node)] = five(value)
    return result


def _read_original(ref, private, *, empty_stderr=False):
    need(type(ref) is dict and set(ref) == {'path', 'sha256', 'signature9'}
         and digest(ref['sha256']), 'ref-shape')
    path = absolute(ref['path']); expected = tuple(ref['signature9'])
    need(len(expected) == 9 and all(type(x) is int for x in expected)
         and stat.S_ISREG(expected[5]) and expected[8] == 1
         and (0 if empty_stderr else 1) <= expected[2] <= MAX
         and (not private or expected[6] == os.geteuid()
              and stat.S_IMODE(expected[5]) == 0o600), 'ref-attributes')
    actor = _OWNER_READS
    nodes = parents(path)
    if actor is not None and actor.contains(str(path)):
        need(not private or expected[6] == os.geteuid() and stat.S_IMODE(expected[5]) == 0o600, 'owner-read-private-policy')
        raw = actor.read(ref); final({}, nodes, ()); return raw
    nodes = parents(path)
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        need(five(os.fstat(fd)) == nodes['/'], 'root-FD')
        current = Path('/')
        for part in path.parts[1:-1]:
            current /= part
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            try:
                need(five(os.fstat(nxt)) == nodes[str(current)], 'parent-FD')
            except BaseException:
                os.close(nxt)
                raise
            os.close(fd); fd = nxt
        leaf = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
        try:
            need(tuple(nine(os.fstat(leaf))) == expected, 'leaf-FD')
            blocks = []; left = expected[2]
            while left:
                block = os.read(leaf, min(left, 1024**2))
                need(bool(block), 'read-short'); blocks.append(block); left -= len(block)
            raw = b''.join(blocks)
            need(hashlib.sha256(raw).hexdigest() == ref['sha256'], 'ref-hash')
            need(tuple(nine(os.fstat(leaf))) == expected, 'leaf-FD-final')
            final({str(path): expected}, nodes, ())
            return raw
        finally:
            os.close(leaf)
    finally:
        os.close(fd)



def read(ref, private=True):
    """Ordinary source/fact reads remain strictly nonempty."""
    return _read_original(ref, private)


def read_cohort_stderr(cohort_ref, ref):
    """Read only the exact empty private stderr of an original SourceCohort."""
    original = read(cohort_ref)
    cohort = decode(original)
    need(type(cohort) is dict and type(cohort.get('version')) is int
         and cohort['version'] == 1
         and cohort.get('kind') == 'approved-disposable-nfs-current-source-cohort'
         and type(cohort.get('logs')) is dict and set(cohort['logs']) == {'stdout','stderr'},
         'cohort-empty-stderr-document')
    pair = cohort['logs']['stderr']
    need(type(pair) is dict and set(pair) == {'path','sha256'}
         and type(ref) is dict and set(ref) == {'path','sha256','signature9'}
         and type(ref['signature9']) in (list,tuple) and len(ref['signature9']) == 9
         and all(type(value) is int for value in ref['signature9'])
         and ref['signature9'][2] == 0
         and pair == {key:ref[key] for key in ('path','sha256')}
         and ref['sha256'] == hashlib.sha256(b'').hexdigest(), 'cohort-empty-stderr-role')
    raw = _read_original(ref, True, empty_stderr=True)
    need(raw == b'' and read(cohort_ref) == original, 'cohort-empty-stderr-original')
    return raw


def remote_control_vector(files, nodes):
    """Batch eligible owner metadata once per closure; other facts stay scalar."""
    actor = _OWNER_READS
    if actor is None:return frozenset(), frozenset()
    seal = _OWNER_READ_SEALS.get(actor)
    need(seal is not None and actor.registry is _OWNER_READ_SEALS and actor.seal is seal,
         'remote-vector-original-registry')
    dependency = seal[5][0]
    if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
        raise Held('remote-vector-original-dependencies')
    need(all(type(actor).__dict__.get(name) is value and value.__code__ is code for name,value,code in seal[4]),
         'remote-vector-original-methods')
    methods = {name:value for name,value,_ in seal[4]}
    selected_files = tuple((path, tuple(value)) for path, value in files
        if methods['contains'](actor,path) and stat.S_ISREG(value[5]) and value[8] == 1 and 0 <= value[2] <= MAX)
    selected_nodes = tuple((path, tuple(value)) for path, value in nodes if methods['contains'](actor,path))
    # Preserve the existing scalar route for vectors beyond the actor's bound.
    if not (selected_files or selected_nodes) or len({path for path, _ in (*selected_files, *selected_nodes)}) > 512:
        return frozenset(), frozenset()
    if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
        raise Held('remote-vector-pre-read-dependencies')
    need(_OWNER_READS is actor and _OWNER_READ_SEALS.get(actor) is seal
         and actor.registry is _OWNER_READ_SEALS and actor.seal is seal
         and all(type(actor).__dict__.get(name) is value and value.__code__ is code for name,value,code in seal[4]),
         'remote-vector-pre-read-methods')
    methods['control_vector'](actor,selected_files,selected_nodes)
    return frozenset(path for path, _ in selected_files), frozenset(path for path, _ in selected_nodes)


def final(files, nodes, absent):
    """Raw kernel closure; caller freezes tuples before semantic callbacks."""
    def primitive(rows,width):
        if type(rows) is not dict or any(type(path) is not str or type(value) not in (list,tuple)
                or len(value)!=width or any(type(item) is not int for item in value) for path,value in rows.items()):
            raise Held('final-original-primitive-vectors')
        return tuple((path,tuple(value)) for path,value in rows.items())
    original_files = primitive(files,9)
    original_nodes = primitive(nodes,5)
    actor = _OWNER_READS
    checked_files = checked_nodes = frozenset()
    if actor is not None:
        seal = _OWNER_READ_SEALS.get(actor);need(seal is not None,'final-original-owner-seal')
        # Local source reads must not recurse into their own owner validation.
        # Select only from the original primitive scope, never actor.contains.
        root = seal[2];need(type(root) is str,'final-original-owner-scope')
        if any(path==root or path.startswith(root+'/') for path,_ in (*original_files,*original_nodes)):
            dependency = seal[5][0]
            if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
                raise Held('final-original-owner-dependencies')
            helper = next(value for name,value,*_ in seal[5] if name=='remote_control_vector')
            checked_files, checked_nodes = helper(original_files,original_nodes)
    for path, expected in original_nodes:
        if path in checked_nodes:continue
        z = nfs_lstat(path)
        if (z.st_dev, z.st_ino, z.st_mode, z.st_uid, z.st_gid) != tuple(expected):
            raise Held('ancestor-final')
    for path, expected in original_files:
        if path in checked_files:continue
        z = nfs_lstat(path)
        if (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns,
                z.st_mode, z.st_uid, z.st_gid, z.st_nlink) != tuple(expected):
            raise Held('file-final')
    for path in absent:
        try:
            nfs_lstat(path)
        except FileNotFoundError:
            continue
        raise Held('absence-final')
    # Scalar fallbacks can call owner/source checks. Reclose selected remote
    # facts after those callbacks rather than treating the first batch as cached.
    if actor is not None:
        if (_OWNER_READS is not actor or _OWNER_READ_SEALS.get(actor) is not seal
                or actor.registry is not _OWNER_READ_SEALS or actor.seal is not seal):
            raise Held('final-original-owner-seal')
        if checked_files or checked_nodes:
            need(helper(original_files,original_nodes)==(checked_files,checked_nodes),'final-original-batch-selection')
        if _OWNER_READ_SEALS.get(actor) is not seal or actor.registry is not _OWNER_READ_SEALS or actor.seal is not seal:
            raise Held('final-original-owner-seal')
    if (_OWNER_READS is not actor or primitive(files,9) != original_files or primitive(nodes,5) != original_nodes):
        raise Held('final-original-primitive-vectors')


def pinned_module(source):
    """Compile exactly the FD-checked buffer, never a second pathname read."""
    raw = read(source)
    spec = importlib.util.spec_from_loader('checked_parent_component_' + source['sha256'], loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = source['path']
    exec(compile(raw, source['path'], 'exec'), module.__dict__)
    read(source)
    return module


CHILD_CONTROL_PROJECTION_ENABLED = False
CHILD_CONTROL_SOURCE_SHA = None
_CHILD_TREES = weakref.WeakKeyDictionary()
_CONFIGURED_OVERLAYS = weakref.WeakKeyDictionary()
_CONFIGURED_OVERLAY_SEALS = weakref.WeakKeyDictionary()
_CONFIGURED_IMAGE_LABELS = weakref.WeakKeyDictionary()
_CONFIGURED_IMAGE_SEALS = weakref.WeakKeyDictionary()
BASE_ADMISSION_SHA = '8affc2931fe8dc624bad587b282b3000b64d2bf670e9927d0392344366713816'

def retention_original(path,library,device):
    """Finite directory facts only; operational admission also needs owning stop."""
    path=absolute(path);library=absolute(library)
    need(path!=library and path not in library.parents and library not in path.parents,'archive-retention-disjoint-library')
    original=tuple(nine(nfs_lstat(path)));source=tuple(five(nfs_lstat(library)));nodes=tuple(parents(path/'retained-child').items())
    need(type(device) is int and device>0 and original[0]==source[0]==device,'archive-retention-original-same-device')
    need(stat.S_ISDIR(original[5]) and original[6:8]==(1000,1000),'archive-retention-child-original-owner')
    need(stat.S_IMODE(original[5])==0o700 and original[:2]!=source[:2],'archive-retention-child-original-mode')
    need(not nfs_names(path),'archive-retention-selected-empty-namespace')
    final({},dict(nodes),())
    need(tuple(nine(nfs_lstat(path)))==original and tuple(five(nfs_lstat(library)))==source,'archive-retention-original-last9')
    return (str(path),original,str(library),source,nodes)


class RestoreMap:
    """Frozen paths of a Reader restore projection.

    Path lookups are frequent; rechecking the whole projection for each one
    would grow with paths times restored files. The projection itself is
    rechecked where it matters: when child mounts are built and at final closure.
    """
    def __init__(self, view, restore):
        rows = view.mounts()
        self.skeleton = rows[0]['host']; self.root = rows[0]['child']; self.restore = str(restore)
        self.leaves = {row['child']: row['host'] for row in rows[1:]}

    def child(self, host):
        host = str(host)
        if host in (self.restore, self.skeleton):return self.root
        return next((child for child, source in self.leaves.items() if source == host), None)

    def host(self, child):
        child = str(child)
        return self.skeleton if child == self.root else self.leaves.get(child)

    def original_host(self, host):
        return self.restore if str(host) == self.skeleton else str(host)


def appdata_paths(owner):
    """The frozen restore map of an owner's Restic backup, once bound."""
    state = _APPDATA.get(owner) if owner is not None else None
    return None if state is None else state.get('map')


class Paths:
    def __init__(self, mounts):
        need(type(mounts) is list and 1 <= len(mounts) <= 64, 'mount-bound')
        self.mounts = copy.deepcopy(mounts)
        self.owner = None
        for row in mounts:
            need(set(row) == {'host', 'child', 'write'} and type(row['write']) is bool, 'mount-shape')
            absolute(row['host']); absolute(row['child'])
        need(len({x['child'] for x in mounts}) == len(mounts), 'mount-duplicate')

    def child(self, host):
        if not self.plan13() and self.owner in _NFS_DATA_ROOTS:
            path=Path(host)
            if any(path==Path(root) or Path(root) in path.parents for root in _NFS_DATA_ROOTS[self.owner]):return str(path)
        if not self.plan13() and self.owner in _NFS_OUTPUT_PAIRS:
            original,physical,virtual,_=_NFS_OUTPUT_PAIRS[self.owner];path=Path(host)
            if path==Path(original) or Path(original) in path.parents:return str(Path(virtual)/path.relative_to(original))
        view = appdata_paths(self.owner)
        if view is not None:
            result = view.child(host)
            if result is not None:return result
        if self.owner is not None:
            tree = _CHILD_TREES.get(self.owner)
            need(tree is not None,'owning-child-tree')
            result = tree.child(host)
            if result is not None:return result
        path = absolute(str(host)); candidates = []
        for row in self.mounts:
            root = Path(row['host'])
            if path == root or root in path.parents:
                candidates.append((len(root.parts), row, path.relative_to(root)))
        need(bool(candidates), 'unmapped-host')
        depth = max(x[0] for x in candidates); selected = [x for x in candidates if x[0] == depth]
        need(len(selected) == 1, 'ambiguous-host')
        _, row, rest = selected[0]
        result = str(Path(row['child']) / rest)
        need(self.host(result) == str(path), 'shadowed-mount')
        return result

    def host(self, child):
        if not self.plan13() and self.owner in _NFS_DATA_ROOTS:
            path=Path(child)
            if any(path==Path(root) or Path(root) in path.parents for root in _NFS_DATA_ROOTS[self.owner]):return str(path)
        if not self.plan13() and self.owner in _NFS_OUTPUT_PAIRS:
            original,physical,virtual,_=_NFS_OUTPUT_PAIRS[self.owner];path=Path(child)
            if path==Path(virtual) or Path(virtual) in path.parents:return str(Path(physical)/path.relative_to(virtual))
        view = appdata_paths(self.owner)
        if view is not None:
            result = view.host(child)
            if result is not None:return result
        if self.owner is not None:
            tree = _CHILD_TREES.get(self.owner)
            path = Path(child)
            if path == tree.child_root or tree.child_root in path.parents:return tree.host(path)
        path = absolute(str(child)); candidates = []
        for row in self.mounts:
            root = Path(row['child'])
            if path == root or root in path.parents:
                candidates.append((len(root.parts), row, path.relative_to(root)))
        need(bool(candidates), 'unmapped-child')
        depth = max(x[0] for x in candidates); selected = [x for x in candidates if x[0] == depth]
        need(len(selected) == 1, 'ambiguous-child')
        _, row, rest = selected[0]
        return str(Path(row['host']) / rest)

    def plan13(self):
        plan=getattr(self.owner,'plan',{})
        return type(plan.get('version')) is int and plan['version']==13 and plan.get('kind')=='reviewed-archive-one-lifecycle-protocol'

    def nfs_roots(self):
        # This observer view never changes ordinary action/Birth mount spelling.
        owner=self.owner
        need(self.plan13() and type(owner) is LifecycleParent and owner.mapping is self
             and owner in _NFS_SOURCE_CONTEXTS and owner in _NFS_DATA_ROOTS,'nfs-plan13-owning-mapping')
        owner.left();active=decode(_NFS_SOURCE_CONTEXTS[owner][2]);ref=active['active_scope']
        need(ref['path'] in owner.files,'nfs-plan13-original-scope')
        nodes=parents(Path(ref['path']));original=tuple(owner.files[ref['path']])
        scope=decode(read(dict(ref,signature9=list(original))))
        roots=tuple(scope['forbidden_roots'])+(str(Path(active['parent_admission']['path']).parent),)
        need(_NFS_DATA_ROOTS[owner]==roots,'nfs-plan13-original-protected-roots')
        owner.left();final({ref['path']:original},nodes,())
        need(_NFS_DATA_ROOTS[owner]==roots,'nfs-plan13-final-protected-roots')
        return roots

    def nfs_child(self,host):
        roots=self.nfs_roots();path=absolute(str(host))
        if any(path==Path(root) or Path(root) in path.parents for root in roots):return str(path)
        if self.owner in _NFS_OUTPUT_PAIRS:
            original,physical,virtual,_=_NFS_OUTPUT_PAIRS[self.owner]
            if path==Path(original) or Path(original) in path.parents:return str(Path(virtual)/path.relative_to(original))
        return self.child(path)

    def nfs_host(self,child):
        roots=self.nfs_roots();path=absolute(str(child))
        if any(path==Path(root) or Path(root) in path.parents for root in roots):return str(path)
        if self.owner in _NFS_OUTPUT_PAIRS:
            original,physical,virtual,_=_NFS_OUTPUT_PAIRS[self.owner]
            if path==Path(virtual) or Path(virtual) in path.parents:return str(Path(physical)/path.relative_to(virtual))
        return self.host(path)

    def child_ref(self, value):
        if self.owner is not None:
            self.owner.left()
            return _CHILD_TREES[self.owner].projected(value)
        read(value)
        return {**value, 'path': self.child(value['path'])}

    def child_host_ref(self,value):
        # Physical copy ref for host-owned lease mounts; child_ref is virtual.
        need(self.owner is not None,'configured-child-host-ref-required')
        self.owner.left();tree=_CHILD_TREES[self.owner]
        child=tree.projected(value);host=tree.host(child['path'])
        result=dict(child,path=host);tree.check();return result

    def child_empty(self,name):
        need(self.owner is not None and name=='nfs-lease-empty-config','configured-child-empty-purpose')
        self.owner.left();tree=_CHILD_TREES[self.owner];path=tree.root/name
        need(nfs_absent(path),'configured-child-empty-exclusive')
        tree._mkdir(path);stamp=tuple(nine(nfs_lstat(path)));tree.check()
        need(not nfs_names(path),'configured-child-empty-namespace')
        z=nfs_lstat(path)
        if (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)!=stamp:raise Held('configured-child-empty-original9')
        return dict(path=str(path),signature9=list(stamp))

    def admit_nfs_empty(self,value):
        need(self.owner is not None,'nfs-empty-owning-parent')
        owner=self.owner;owner.left();session=_NFS_LIVE_SESSIONS.get(owner)
        need(session is not None,'nfs-empty-original-session-required');session.close()
        need(type(value) is dict and set(value)=={'path','signature9'} and value['path']==str(Path(session.output)/'lease-empty-config'),'nfs-empty-exact-derived-path')
        expected=tuple(value['signature9']);need(len(expected)==9 and all(type(v) is int for v in expected) and stat.S_ISDIR(expected[5]) and stat.S_IMODE(expected[5])==0o700 and expected[6:8]==(1000,1000),'nfs-empty-child-creator')
        host=absolute(self.host(value['path']));nodes=parents(host)
        fd=os.open(host,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            need(tuple(nine(os.fstat(fd)))==expected and tuple(nine(nfs_lstat(host)))==expected and not nfs_names(fd),'nfs-empty-original-FD9-namespace')
        finally:os.close(fd)
        session.close()
        if tuple(nine(nfs_lstat(host)))!=expected:raise Held('nfs-empty-original-final9')
        row=(value['path'],str(host),expected,tuple(nodes.items()),session,session.cid,session.original_pid,owner.plan['nonce'])
        need(owner not in _NFS_EMPTY_ROWS,'nfs-empty-no-rebaseline');_NFS_EMPTY_ROWS[owner]=row
        return dict(path=str(host),signature9=list(expected))

    def check_nfs_empty(self,value):
        need(self.owner is not None,'nfs-empty-owning-parent');owner=self.owner
        row=_NFS_EMPTY_ROWS.get(owner);need(row is not None,'nfs-empty-original-unbound')
        child,host,stamp,nodes,session,cid,pid,nonce=row
        need(value==dict(path=host,signature9=list(stamp)) and _NFS_LIVE_SESSIONS.get(owner) is session and (session.cid,session.original_pid,owner.plan['nonce'])==(cid,pid,nonce),'nfs-empty-original-session-ref')
        modules=_NFS_HOST_MODULES.get(owner);seal=_NFS_HOST_MODULE_SEALS.get(owner)
        need(type(modules) is dict and type(seal) is tuple and len(seal)==2,'nfs-empty-original-host-seal')
        module=modules.get('comic_nfs_parent_session.py')
        entries=[entry for entry in seal[1] if entry[0]=='comic_nfs_parent_session.py' and entry[1] is module]
        need(len(entries)==1 and type(session) is getattr(module,'RetainedChild',None),'nfs-empty-original-session-type')
        entry=entries[0];methods=[item for item in entry[3] if item[0] is type(session) and item[1]=='close']
        need(len(methods)==1,'nfs-empty-original-session-checker');kind,_,method,code,defaults,kwdefaults=methods[0]
        def binding():
            bound=session.close
            need(self.owner is owner and _NFS_EMPTY_ROWS.get(owner) is row
                 and _NFS_LIVE_SESSIONS.get(owner) is session
                 and _NFS_HOST_MODULES.get(owner) is modules and _NFS_HOST_MODULE_SEALS.get(owner) is seal
                 and tuple(modules.items())==seal[0] and any(value is entry for value in seal[1])
                 and modules.get('comic_nfs_parent_session.py') is module and module.RetainedChild is kind
                 and type(session) is kind and kind.close is method
                 and getattr(bound,'__self__',None) is session and getattr(bound,'__func__',None) is method
                 and method.__globals__ is module.__dict__ and method.__code__ is code
                 and method.__defaults__ is defaults and defaults is None and method.__kwdefaults__ is kwdefaults and kwdefaults is None
                 and (session.cid,session.original_pid,owner.plan['nonce'])==(cid,pid,nonce),
                 'nfs-empty-original-session-checker')
        binding();method(session);binding()
        need(not nfs_names(host),'nfs-empty-original-empty')
        for path,expected in nodes:
            z=nfs_lstat(path)
            if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=tuple(expected):raise Held('nfs-empty-original5')
        z=nfs_lstat(host)
        if (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)!=stamp:raise Held('nfs-empty-original9')
        binding()
        return dict(path=host,signature9=list(stamp))

    def nfs_probe_binding(self, fixture):
        if not self.plan13():return None
        owner=self.owner
        need(type(owner) is LifecycleParent and owner.mapping is self,'nfs-probe-retention-owning-mapping')
        owner.left();row=_ARCHIVE_COMMON_ROOTS.get(owner)
        need(row is not None and row[1]==owner.plan['publication_geometry'],'nfs-probe-original-retention-row')
        check_common_root(row);geometry=row[1]
        if geometry['version']==1 and geometry['kind']=='private-common-root-nfs':return None
        searchable_retention_geometry(geometry)
        retention=absolute(geometry['retention']['path']);root=absolute(fixture)
        # Retention belongs to the admitted identity-preserving NFS roots.
        # Observe that set once rather than re-entering both mapping wrappers.
        roots=self.nfs_roots()
        need(root.parent.parent==retention
             and re.fullmatch(r'\.comic-nfs-private-[a-f0-9]{32}',root.parent.name) is not None
             and re.fullmatch(r'\.comic-nfs-probe-[a-f0-9]{32}',root.name) is not None
             and any(retention==Path(path) or Path(path) in retention.parents for path in roots),
             'nfs-probe-exact-retention-descendant')
        stamp=geometry['retention']['signature9']
        result=dict(host_root=str(retention),child_root=str(retention),root5=[stamp[i] for i in (0,1,5,6,7)])
        check_common_root(row);owner.left();return result

    def admit_nfs_probe(self,value):
        need(self.owner is not None,'nfs-probe-owning-parent');owner=self.owner;owner.left()
        child_map,host_map=(self.nfs_child,self.nfs_host) if self.plan13() else (self.child,self.host)
        session=_NFS_LIVE_SESSIONS.get(owner);need(session is not None,'nfs-probe-original-session');session.close()
        need(type(value) is dict and set(value)=={'path','sha256','signature9'} and value['path']==str(Path(session.output)/'probe'/'probe-input.json') and digest(value['sha256']),'nfs-probe-exact-derived-input')
        stamp=tuple(value['signature9']);need(len(stamp)==9 and all(type(v) is int for v in stamp) and stat.S_ISREG(stamp[5]) and stat.S_IMODE(stamp[5])==0o600 and stamp[6:9]==(1000,1000,1) and 0<stamp[2]<=MAX,'nfs-probe-child-creator')
        host=absolute(host_map(value['path']));nodes=parents(host)
        fd=os.open(host,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            need(tuple(nine(os.fstat(fd)))==stamp and tuple(nine(nfs_lstat(host)))==stamp,'nfs-probe-original-FD9');raw=b''
            while len(raw)<stamp[2]:
                block=os.read(fd,min(65536,stamp[2]-len(raw)));need(bool(block),'nfs-probe-short-read');raw+=block
            need(hashlib.sha256(raw).hexdigest()==value['sha256'] and tuple(nine(os.fstat(fd)))==stamp,'nfs-probe-original-bytes')
        finally:os.close(fd)
        data=decode(raw);need(type(data) is dict and set(data)=={'version','kind','nonce','root','root9','source_parent9','target_parent9','device','mount','forbidden_roots','seconds'},'nfs-probe-input-schema')
        refs,_,active,probe,_=_NFS_SOURCE_CONTEXTS[owner];outer=decode(active);plan=decode(probe)
        fixture=str(Path(outer['parent_admission']['path'])/plan['fixture_name']);fixture_host=host_map(fixture)
        scope_ref=outer['active_scope'];scope=decode(read(dict(scope_ref,signature9=list(owner.files[scope_ref['path']]))))
        roots=scope['forbidden_roots'];need(type(roots) is list and 1<=len(roots)<=32 and len(roots)==len(set(roots)),'nfs-probe-original-protected-roots')
        need(type(data['version']) is int and data['version']==1 and data['kind']=='reviewed-disposable-hardlink-nfs-canary' and type(data['nonce']) is str and re.fullmatch('[a-f0-9]{64}',data['nonce']) is not None and type(data['seconds']) is int and data['seconds']==120,'nfs-probe-original-input-kind')
        need(data['root']==fixture and data['device']==plan['expected_device'] and data['mount']==plan['mount_identity'] and data['mount']['fstype']=='nfs4' and data['forbidden_roots']==roots,'nfs-probe-original-geometry')
        directories={fixture_host:tuple(data['root9']),str(Path(fixture_host)/'source'):tuple(data['source_parent9']),str(Path(fixture_host)/'target'):tuple(data['target_parent9'])}
        for path,original in directories.items():
            need(len(original)==9 and all(type(v) is int for v in original) and original[0]==plan['expected_device'] and stat.S_ISDIR(original[5]) and stat.S_IMODE(original[5])==0o700 and original[6:8]==(1000,1000) and tuple(nine(nfs_lstat(path)))==original,'nfs-probe-original-directory9')
        for root in roots:
            physical=host_map(root);need(not (Path(physical)==Path(fixture_host) or Path(physical) in Path(fixture_host).parents or Path(fixture_host) in Path(physical).parents),'nfs-probe-protected-overlap')
        cohort_ref=outer['source_cohort'];cohort=decode(read(dict(cohort_ref,signature9=list(owner.files[cohort_ref['path']]))))
        need(cohort['images']['selected']==owner.plan['selected_image'],'nfs-probe-original-cohort-image')
        sources=[]
        for key in ('probe','hardlink_kernel'):
            original=cohort['sources'][key];need(original['path'] in owner.files,'nfs-probe-source-original-membership')
            sources.append(self.child_host_ref(dict(original,signature9=list(owner.files[original['path']]))))
        # Source copies use Tree destinations even beneath protected data roots.
        virtual_sources=[self.child(row['path']) for row in sources]
        output=str(Path(session.output)/'probe');output_host=host_map(output)
        binding=self.nfs_probe_binding(fixture)
        bind_host,bind_child=(binding['host_root'],binding['child_root']) if binding is not None else (fixture_host,fixture)
        mounts=[[bind_host,bind_child,True],[bind_host,'/config',False],[output_host,output,True],*[ [r['path'],v,False] for r,v in zip(sources,virtual_sources) ],[str(host),value['path'],False],*[ [host_map(root),root,False] for root in roots ]]
        spec=dict(image=owner.plan['selected_image'],mounts=mounts,probe=virtual_sources[0],kernel=virtual_sources[1],input=value['path'],input_sha256=value['sha256'],probe_sha256=sources[0]['sha256'])
        if binding is not None:spec['binding']=binding
        session.close();need(owner not in _NFS_PROBE_ROWS,'nfs-probe-no-rebaseline')
        row=(copy.deepcopy(value),str(host),tuple(nodes.items()),tuple(directories.items()),session,session.cid,session.original_pid,owner.plan['nonce'],copy.deepcopy(spec))
        _NFS_PROBE_ROWS[owner]=row;_NFS_PROBE_SEALS[owner]=encode(dict(child=row[0],host=row[1],nodes=row[2],directories=row[3],cid=row[5],pid=row[6],nonce=row[7],spec=row[8]))
        self.check_nfs_probe(dict(path=str(host),sha256=value['sha256'],signature9=list(stamp)))
        return dict(path=str(host),sha256=value['sha256'],signature9=list(stamp))

    def check_nfs_probe(self,value):
        need(self.owner is not None,'nfs-probe-owning-parent');owner=self.owner
        row=_NFS_PROBE_ROWS.get(owner);need(row is not None,'nfs-probe-original-unbound')
        child,host,nodes,directories,session,cid,pid,nonce,spec=row
        original_tape=_NFS_PROBE_SEALS.get(owner)
        need(encode(dict(child=child,host=host,nodes=nodes,directories=directories,cid=cid,pid=pid,nonce=nonce,spec=spec))==original_tape,'nfs-probe-original-table')
        need(value==dict(path=host,sha256=child['sha256'],signature9=child['signature9']) and _NFS_LIVE_SESSIONS.get(owner) is session and (session.cid,session.original_pid,owner.plan['nonce'])==(cid,pid,nonce),'nfs-probe-original-session-reference')
        modules=_NFS_HOST_MODULES.get(owner)
        integrated=type(modules) is dict and 'comic_nfs_parent_session.py' in modules
        if integrated:
            modules=_NFS_HOST_MODULES.get(owner);seal=_NFS_HOST_MODULE_SEALS.get(owner)
            need(type(modules) is dict and type(seal) is tuple and len(seal)==2,'nfs-probe-original-host-seal')
            module=modules.get('comic_nfs_parent_session.py')
            entries=[entry for entry in seal[1] if entry[0]=='comic_nfs_parent_session.py' and entry[1] is module]
            need(len(entries)==1 and type(session) is getattr(module,'RetainedChild',None),'nfs-probe-original-session-type')
            entry=entries[0];methods=[item for item in entry[3] if item[0] is type(session) and item[1]=='close']
            need(len(methods)==1,'nfs-probe-original-session-checker');kind,_,method,code,defaults,kwdefaults=methods[0]
            context_original=_NFS_SOURCE_CONTEXTS.get(owner)
            need(type(context_original) is tuple and len(context_original)==5,'nfs-probe-original-context')
            context_refs,context_raws,active_original,probe_original,output_original=context_original
            source_seal=_NFS_SOURCE_SEALS.get(owner);absences=_NFS_EFFECTIVE_ABSENCES.get(owner)
            def context_values():
                need(_NFS_SOURCE_CONTEXTS.get(owner) is context_original
                     and context_original[0] is context_refs and context_original[1] is context_raws
                     and type(context_refs) is dict and type(context_raws) is dict
                     and all(type(key) is str and type(value) is dict for key,value in context_refs.items())
                     and all(type(key) is str and type(value) is bytes for key,value in context_raws.items())
                     and type(active_original) is bytes and type(probe_original) is bytes
                     and type(output_original) is str and type(source_seal) is bytes and type(absences) is bytes
                     and _NFS_SOURCE_SEALS.get(owner) is source_seal
                     and _NFS_EFFECTIVE_ABSENCES.get(owner) is absences,'nfs-probe-original-context')
                return (encode(context_refs),tuple(context_raws.items()),active_original,probe_original,output_original)
            context_tape=context_values()
            def binding():
                bound=session.close
                need(self.owner is owner and _NFS_PROBE_ROWS.get(owner) is row
                     and _NFS_LIVE_SESSIONS.get(owner) is session
                     and _NFS_HOST_MODULES.get(owner) is modules and _NFS_HOST_MODULE_SEALS.get(owner) is seal
                     and tuple(modules.items())==seal[0] and any(value is entry for value in seal[1])
                     and modules.get('comic_nfs_parent_session.py') is module and module.RetainedChild is kind
                     and type(session) is kind and kind.close is method
                     and getattr(bound,'__self__',None) is session and getattr(bound,'__func__',None) is method
                     and method.__globals__ is module.__dict__ and method.__code__ is code
                     and method.__defaults__ is defaults and defaults is None and method.__kwdefaults__ is kwdefaults and kwdefaults is None
                     and (session.cid,session.original_pid,owner.plan['nonce'])==(cid,pid,nonce),
                     'nfs-probe-original-session-checker')
            binding();method(session);binding()
            need(context_values()==context_tape,'nfs-probe-original-context-values')
        else:
            owner.left();session.close()
        scope_original=None;common_original=None
        # The input was admitted from the child's original UID1000 creator;
        # only its exact retained FD/path/hash is read here.
        fd=os.open(host,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            need(tuple(nine(os.fstat(fd)))==tuple(child['signature9']),'nfs-probe-original-current-FD9')
            raw=b''
            while len(raw)<child['signature9'][2]:
                block=os.read(fd,min(65536,child['signature9'][2]-len(raw)));need(bool(block),'nfs-probe-original-current-short');raw+=block
            need(hashlib.sha256(raw).hexdigest()==child['sha256'] and tuple(nine(os.fstat(fd)))==tuple(child['signature9']),'nfs-probe-original-current-bytes')
        finally:os.close(fd)
        if 'binding' in spec:
            if not integrated:need(spec['binding']==self.nfs_probe_binding(decode(raw)['root']),'nfs-probe-original-retention-binding')
            else:
                need(type(owner) is LifecycleParent and owner.mapping is self and self.plan13(),'nfs-probe-retention-owning-mapping')
                common_original=_ARCHIVE_COMMON_ROOTS.get(owner)
                need(common_original is not None and common_original[1]==owner.plan['publication_geometry'],'nfs-probe-original-retention-row')
                geometry=common_original[1]
                searchable_retention_geometry(geometry)
                active=decode(_NFS_SOURCE_CONTEXTS[owner][2]);ref=active['active_scope']
                need(ref['path'] in owner.files,'nfs-plan13-original-scope')
                scope_nodes=parents(Path(ref['path']));scope_stamp=tuple(owner.files[ref['path']])
                scope=decode(read(dict(ref,signature9=list(scope_stamp))))
                roots=tuple(scope['forbidden_roots'])+(str(Path(active['parent_admission']['path']).parent),)
                need(_NFS_DATA_ROOTS.get(owner)==roots,'nfs-plan13-original-protected-roots')
                retention=absolute(geometry['retention']['path']);fixture=absolute(decode(raw)['root'])
                need(fixture.parent.parent==retention
                     and re.fullmatch(r'\.comic-nfs-private-[a-f0-9]{32}',fixture.parent.name) is not None
                     and re.fullmatch(r'\.comic-nfs-probe-[a-f0-9]{32}',fixture.name) is not None
                     and any(retention==Path(path) or Path(path) in retention.parents for path in roots),
                     'nfs-probe-exact-retention-descendant')
                stamp=geometry['retention']['signature9']
                expected=dict(host_root=str(retention),child_root=str(retention),root5=[stamp[i] for i in (0,1,5,6,7)])
                need(spec['binding']==expected,'nfs-probe-original-retention-binding')
                scope_original=(ref['path'],scope_stamp,scope_nodes,roots,_NFS_SOURCE_CONTEXTS[owner])
        result=copy.deepcopy(spec)
        if not integrated:session.close()
        need(_NFS_PROBE_ROWS.get(owner) is row and encode(dict(child=child,host=host,nodes=nodes,directories=directories,cid=cid,pid=pid,nonce=nonce,spec=spec))==original_tape,'nfs-probe-final-original-table')
        owned_probe=session.probe_replies.probe
        started=owned_probe is not None and hasattr(owned_probe,'process') and owned_probe.process.started is True
        removed=_NFS_PROBE_REMOVED.get(owner)
        def phase():
            need(session.probe_replies.probe is owned_probe and _NFS_PROBE_REMOVED.get(owner) is removed
                 and (owned_probe is not None and hasattr(owned_probe,'process') and owned_probe.process.started is True)==started,
                 'nfs-probe-original-physical-phase')
        def physical():
            if integrated:phase()
            for path,original in nodes:
                z=nfs_lstat(path)
                if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=tuple(original):raise Held('nfs-probe-original-ancestor5')
            if removed is not None:
                need(owner.engine not in _NFS_REMOTE_WINDOWS and removed[0] is row
                     and removed[1] is session and removed[2] is owned_probe
                     and session.lease_replies.done is True and removed[4] is session.lease_replies.lease
                     and removed[4].channel.released is True and owned_probe.process.execution_sent is True
                     and hashlib.sha256(owned_probe.process.kernel_output).hexdigest()==removed[5],
                     'nfs-probe-cleanup-original-successful-release')
                for path in removed[6]:
                    if not nfs_absent(path):raise Held('nfs-probe-cleanup-owned-absence-drift')
            for path,original in directories:
                if removed is not None:
                    if not (path==removed[6][0] or Path(path).is_relative_to(removed[6][0])):
                        raise Held('nfs-probe-cleanup-no-foreign-directory')
                    if not nfs_absent(path):raise Held('nfs-probe-cleanup-directory-reappeared')
                    continue
                if nfs_absent(path):raise Held('nfs-probe-owned-directory-missing-before-cleanup-proof')
                z=nfs_lstat(path)
                actual=(z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid) if started else (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)
                expected=(original[0],original[1],original[5],original[6],original[7]) if started else original
                if actual!=expected:raise Held('nfs-probe-original-directory-transition')
            z=nfs_lstat(host)
            if (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)!=tuple(child['signature9']):raise Held('nfs-probe-original-final9')
            if removed is not None:
                if _NFS_PROBE_REMOVED.get(owner) is not removed or _NFS_PROBE_ROWS.get(owner) is not row:
                    raise Held('nfs-probe-cleanup-original-final-seal')
                for path in removed[6]:
                    if not nfs_absent(path):raise Held('nfs-probe-cleanup-final-absence')
        physical()
        if integrated:
            if scope_original is not None:
                path,stamp,scope_nodes,roots,context=scope_original
                final({path:stamp},scope_nodes,())
                need(_NFS_SOURCE_CONTEXTS.get(owner) is context and _NFS_DATA_ROOTS.get(owner)==roots
                     and _ARCHIVE_COMMON_ROOTS.get(owner) is common_original,'nfs-probe-final-retention-context')
                check_common_root(common_original)
            binding();method(session);binding()
            need(context_values()==context_tape,'nfs-probe-original-context-values')
            physical()
            if scope_original is not None:final({path:stamp},scope_nodes,())
            if common_original is not None:check_common_root(common_original)
            phase();binding()
            need(context_values()==context_tape,'nfs-probe-original-context-values')
            need(_NFS_PROBE_ROWS.get(owner) is row and _NFS_PROBE_SEALS.get(owner)==original_tape
                 and encode(dict(child=child,host=host,nodes=nodes,directories=directories,cid=cid,pid=pid,nonce=nonce,spec=spec))==original_tape,
                 'nfs-probe-final-original-table')
            if scope_original is not None:
                need(_NFS_SOURCE_CONTEXTS.get(owner) is context and _NFS_DATA_ROOTS.get(owner)==roots
                     and _ARCHIVE_COMMON_ROOTS.get(owner) is common_original,'nfs-probe-final-retention-context')
        return result

    def original_ref(self, value):
        if self.owner is not None:return _CHILD_TREES[self.owner].original(value)
        return dict(value,path=self.host(value['path']))

    def original_host(self, path):
        view = appdata_paths(self.owner)
        if view is not None and view.original_host(path) != str(path):return view.original_host(path)
        if self.owner is not None:return _CHILD_TREES[self.owner].original_host(path)
        return str(path)

    def private_scope(self, path, role):
        if self.owner is not None:
            self.owner.left()
            if self.owner in _ARCHIVE_COMMON_ROOTS and role=='retention_root':
                row=_ARCHIVE_COMMON_ROOTS[self.owner];check_common_root(row);need(str(path)==row[1]['retention']['path'],'archive-common-exact-retention');return str(path)
            return _CHILD_TREES[self.owner].scope(path,role)
        return str(path)

    def archive_retention_original(self,path):
        need(self.owner is not None,'archive-retention-owning-mapping-required')
        return self.owner.archive_retention_original(path)

    def scope_owner(self,path):
        if self.owner in _ARCHIVE_COMMON_ROOTS and str(path)==_ARCHIVE_COMMON_ROOTS[self.owner][1]['retention']['path']:check_common_root(_ARCHIVE_COMMON_ROOTS[self.owner]);return 1000
        if self.owner is not None:return _CHILD_TREES[self.owner].scope_owner(path)
        return os.geteuid()



def command_template(provider, phase, input_path):
    need(phase in ('backup', 'prepare', 'execute', 'verify-terminal') and digest(provider['sha256']), 'phase-command')
    return ['/lsiopy/bin/python3', '-I', '-B', str(absolute(provider['path'])),
            '--phase', phase, '--input', str(absolute(input_path)),
            '--input-sha256', '<INPUT_SHA256>', '--source-sha256', provider['sha256']]


def actual_command(template, input_sha):
    need(digest(input_sha) and template.count('<INPUT_SHA256>') == 1
         and template[-3] == '<INPUT_SHA256>', 'command-placeholder')
    need(all('<' not in x and '>' not in x for x in template if x != '<INPUT_SHA256>'), 'command-placeholder')
    return [input_sha if x == '<INPUT_SHA256>' else x for x in template]


def validate_ack(ack, phase, nonce, provider_sha):
    need(type(ack) is dict and set(ack) == {'nonce', 'phase', 'source_sha256', 'report',
                                         'publication_acceptance', 'reader_resume_authority'}, 'ACK-schema')
    need(ack['nonce'] == nonce and ack['phase'] == phase and ack['source_sha256'] == provider_sha
         and all(ack[key] is False for key in FALSE_RIGHTS), 'ACK-binding-or-grant')
    return copy.deepcopy(ack['report'])


def producer_inputs(value):
    need(type(value) is dict and set(value) == {'schema', 'reviewed_selection', 'timestamp_evidence'},
         'producer-input-roles')
    original = copy.deepcopy(value)
    files = {r['path']: tuple(r['signature9']) for r in original.values()}
    nodes = {}
    for r in original.values():
        nodes.update(parents(absolute(r['path'])))
    for r in original.values():
        read(r)
    final(files, nodes, ())
    return original


def static(row):
    return {key: copy.deepcopy(row[key]) for key in ('Id', 'Name', 'Image', 'Path', 'Args',
                                                   'Config', 'HostConfig', 'Mounts', 'NetworkSettings')}


def lifecycle_state(row):
    # Docker health probe logs/counters are observations, not incarnation facts.
    # No other lifecycle field is silently excluded or defaulted.
    value = row['State']
    names = ('Status', 'Running', 'Paused', 'Restarting', 'OOMKilled', 'Dead',
             'Pid', 'ExitCode', 'Error', 'StartedAt', 'FinishedAt')
    need(type(value) is dict and set(value) in (set(names), set(names) | {'Health'}),
         'lifecycle-state-fields')
    need(value['Status'] in ('created', 'running', 'paused', 'restarting', 'removing', 'exited', 'dead')
         and all(type(value[k]) is bool for k in ('Running', 'Paused', 'Restarting', 'OOMKilled', 'Dead'))
         and type(value['Pid']) is int and value['Pid'] >= 0
         and type(value['ExitCode']) is int
         and all(type(value[k]) is str for k in ('Error', 'StartedAt', 'FinishedAt')),
         'lifecycle-state-types')
    return tuple(value[k] for k in names)


def paused_lifecycle(row):
    """The owned-pause variant of an original running incarnation."""
    value = lifecycle_state(row)
    need(value[0] == 'running' and value[1] is True and value[2] is False, 'native-pause-original-running')
    return ('paused', True, True, *value[3:])


def same_runtime(first, second):
    names = {'Id','Name','Image','Path','Args','Config','HostConfig','Mounts','NetworkSettings','State'}
    need(type(first) is dict and type(second) is dict and names <= set(first) and names <= set(second),
         'lifecycle-inspect-shape')
    return static(first) == static(second) and lifecycle_state(first) == lifecycle_state(second)


def stopped(row):
    state = row['State']
    need(state['Running'] is False and state['Pid'] == 0 and state['Status'] == 'exited'
         and all(state.get(k) is False for k in ('Paused', 'Restarting', 'Dead', 'OOMKilled')), 'reader-not-stopped')
_NFS_ADAPTERS=weakref.WeakKeyDictionary()
_NFS_SOURCE_CONTEXTS=weakref.WeakKeyDictionary()
_NFS_SOURCE_SEALS=weakref.WeakKeyDictionary()
_NFS_HOST_MODULES=weakref.WeakKeyDictionary()
_NFS_HOST_MODULE_SEALS=weakref.WeakKeyDictionary()
_NFS_CHILD_SOURCE_ROWS=weakref.WeakKeyDictionary()
_NFS_PACKET_ROWS=weakref.WeakKeyDictionary()
_NFS_PACKET_SEALS=weakref.WeakKeyDictionary()
_NFS_OUTPUT_PAIRS=weakref.WeakKeyDictionary()
_NFS_DATA_ROOTS=weakref.WeakKeyDictionary()
_NFS_READONLY_ROOTS=weakref.WeakKeyDictionary()
_NFS_EFFECTIVE_ABSENCES=weakref.WeakKeyDictionary()
_NFS_CHILD_EPOCHS=weakref.WeakKeyDictionary()
_NFS_PROBE_SEALS=weakref.WeakKeyDictionary()
_NFS_LIVE_SESSIONS=weakref.WeakKeyDictionary()
_NFS_EMPTY_ROWS=weakref.WeakKeyDictionary()
_NFS_PROBE_ROWS=weakref.WeakKeyDictionary()
NFS_HOST_SOURCE_PINS={'comic_nfs_host_engine.py': '2be1792d03c57c72240a4eadf4711e60bf972222c14bbd89ce823a425aab65b2', 'comic_nfs_host_lease.py': 'a6caa696903b993ed4ee580a55a2573be4347969c75a8d45a29e5c15e9a927a0', 'comic_nfs_lease_session.py': '4d33efd43dae8eaf3f1bcaf1fbdf18299561858732af4291ca7e50d8dbabefaf', 'comic_nfs_host_probe.py': '3e5286835d76f3bc0c7ea243c0507ba0a759e46c5c20bb430369bc96acaa712c', 'comic_nfs_uid_child.py': '7149f9d97594c9ca84fb04cfd3b8cb45076aa5763e8bbbbee5a5846f1fbc4618', 'comic_nfs_parent_session.py': 'b92e0755a4c25ec66826aaed85e755e43d152943bd5a4957e23a16dd57e3e606', 'comic_negative_nfs_active_lifecycle.py': 'fe4642797e969d69f300b8eb4206a42295536bf2c4dfc6a1b635117dbbc8b615', 'comic_nfs_child_input_projection.py': '0ac693f437fe3940f99b8ad8276a069b9647ec42abe435c346fa91e55a5fcd02'}
# App-only Restic backup sources, loaded by the Root Parent for plans with
# `appdata_backup`. Generated pins: `make mylar-pins` keeps them current.
APPDATA_HOST_SOURCE_PINS={'comic_archive_appdata_profile.py': 'e2e76c0f5f0671ec540f9eb15b27b5bc38f25ba8d32a5810111fb42989f823b6', 'comic_retained_pack_backup.py': '8e89ad2d30f06374382070f3bd78fdcd2f108865d2db921fe4116cbd4b51148a', 'comic_appdata_restic_primitives.py': 'e485905718d52e232b49c3cf45b11e6634df2dce6c72528969b1046537ddffa6', 'comic_reader_restore_projection.py': 'a04f811798b22b495ee4296ed5d09c59cc697ebd40b015904657d432c0898c87', 'comic_archive_appdata_observation.py': '9ec6b984fe27b1331c9889a16430f1ae6c66acad7104b155c3449f43f61d6959'}
NFS_ACTIVE_SOURCE_SHA='04aa93c4ff79218687209cdb63cd082cd4c5af1f41e49939c8113e0896cb0b61'


def dialogue_register(engine,cid,process,streams,descriptors,end,original_pid):
    need(cid not in _DIALOGUES.get(engine,{}),'original-dialogue-exclusive')
    need(type(original_pid) is int and original_pid>0 and process.pid==original_pid and (process.stdin,process.stdout,process.stderr)==streams and all(v[1][2]&0o170000==0o010000 for v in descriptors),'original-created-dialogue-process')
    record=dict(process=process,streams=streams,descriptors=descriptors,pid=original_pid,
                owner_pid=os.getpid(),thread=threading.get_ident(),deadline=end)
    seal=(process,streams,descriptors,original_pid,record['owner_pid'],record['thread'],end)
    _DIALOGUES.setdefault(engine,{})[cid]=record;_DIALOGUE_SEALS.setdefault(engine,{})[cid]=seal
    return record

def dialogue_close(engine,cid):
    record=_DIALOGUES.get(engine,{}).get(cid);seal=_DIALOGUE_SEALS.get(engine,{}).get(cid)
    need(record is not None and seal is not None,'original-live-dialogue-registry')
    pid=os.getpid();thread=threading.get_ident();now=time.monotonic()
    for descriptor,expected in seal[2]:
        z=os.fstat(descriptor)
        if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=expected:raise Held('original-live-dialogue-FD')
    if (record['process'],record['streams'],record['descriptors'],record['pid'],record['owner_pid'],record['thread'],record['deadline'])!=seal or record['process'].pid!=seal[3] or (record['process'].stdin,record['process'].stdout,record['process'].stderr)!=seal[1] or pid!=seal[4] or thread!=seal[5] or now>=seal[6] or _DIALOGUES.get(engine,{}).get(cid) is not record or _DIALOGUE_SEALS.get(engine,{}).get(cid) is not seal:raise Held('original-live-dialogue-drift')
    return record


_NFS_REMOTE_WINDOWS=weakref.WeakKeyDictionary()
_NFS_READER_EPOCHS=weakref.WeakKeyDictionary()
_ARCHIVE_RETENTION=weakref.WeakKeyDictionary()
_ARCHIVE_RETENTION_ACTIVE=weakref.WeakKeyDictionary()
_NFS_LIBRARY_QUERIES=weakref.WeakKeyDictionary()
_NFS_LIBRARY_REPLIES=weakref.WeakKeyDictionary()
_NFS_PROBE_BIRTHS=weakref.WeakKeyDictionary()
_NFS_PROBE_LAUNCHES=weakref.WeakKeyDictionary()
_NFS_PROBE_REMOVED=weakref.WeakKeyDictionary()

def nfs_remote_guard(engine):
    owner_root_guard()
    # Even malformed or uncertain entries remain fail-closed until source-owned
    # physical release proof removes the original window registration.
    need(engine not in _NFS_REMOTE_WINDOWS,'nfs-no-remote-under-Writer')


# Source-owned fixed client, never caller-supplied code/argv. URL/key travel on
# stdin only. No app imports, mounts, policy, files or new network configuration.
NATIVE_LIBRARY_GET = """import json,sys,urllib.request,urllib.parse
try:
 raw=sys.stdin.buffer.read(65537);assert len(raw)<=65536
 value=json.loads(raw);assert set(value)=={'base','key','route','seconds'}
 base,key,route,seconds=(value[k]for k in('base','key','route','seconds'))
 assert type(base)is str and type(key)is str and 0<len(base)<=8192 and 0<len(key)<=8192
 assert route in('/api/v2/users/me','/api/v1/libraries')
 assert type(seconds)in(int,float)and 0<seconds<=30
 origin=urllib.parse.urlsplit(base);assert origin.scheme in('http','https')and origin.netloc and not origin.username and not origin.password and not origin.query and not origin.fragment
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*args,**kwargs):raise ValueError('fixed-library-redirect')
 opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
 request=urllib.request.Request(base.rstrip('/')+route,headers={'X-API-Key':key},method='GET')
 with opener.open(request,timeout=seconds)as response:
  result=response.read(8*1024**2+1)
 assert len(result)<=8*1024**2
 sys.stdout.buffer.write(result)
except Exception:
 sys.stderr.write('fixed-library-get-held\\n');raise SystemExit(2)from None
"""

def library_transport(base,reader,native):
    """Select once from original endpoint/role facts; never retry in another context."""
    host=urllib.parse.urlsplit(base).hostname
    networks=reader['NetworkSettings'].get('Networks',{})
    aliases={alias for row in networks.values() for alias in (row.get('Aliases') or [])}
    known=aliases|{reader['Name'].lstrip('/'),reader['Config'].get('Hostname')}
    if host not in known:return ('host-http-v1',())
    need(type(native) is dict and native['State']['Running'] is True,'library-native-original-required')
    native_ids={row.get('NetworkID') for row in native['NetworkSettings'].get('Networks',{}).values()}
    joined=tuple(sorted({row['NetworkID'] for row in networks.values()
                       if type(row.get('NetworkID')) is str and row['NetworkID']
                       and row['NetworkID'] in native_ids and host in (row.get('Aliases') or [])}))
    if joined:return ('native-exec-v1',joined)
    original=tuple(sorted({row['NetworkID']for row in networks.values()if type(row.get('NetworkID'))is str and row['NetworkID']and host in(row.get('Aliases')or[])}))
    need(bool(original),'library-original-alias-network-join')
    return ('reader-net-helper-v1',original)


def library_helper_created_to_exited(original,current,cid,reader):
    """Only the verified helper-container phase pair; never a role projection."""
    hostname=reader.get('Config',{}).get('Hostname')
    if not(digest(cid)and original.get('Id')==cid and current.get('Id')==cid
           and type(hostname)is str and bool(hostname)
           and original['Config'].get('Hostname')==cid[:12]
           and current['Config'].get('Hostname')==hostname
           and original['HostConfig'].get('OomKillDisable')is False
           and 'OomKillDisable'in current['HostConfig']
           and current['HostConfig']['OomKillDisable']is None):return False
    expected=copy.deepcopy(original)
    expected['Config']['Hostname']=hostname;expected['HostConfig']['OomKillDisable']=None
    return current==expected


def _worker_payload(fd, raw, end, check, write, ready, clock):
    """Transfer opaque payload only. This helper cannot commit a framed reply."""
    need(type(raw) is bytes and 0<len(raw)<=4*1024**2 and b'\n' not in raw,'worker-payload-framing')
    pending=memoryview(raw)
    while pending:
        check();remaining=end-clock()
        need(remaining>0 and bool(ready([],[fd],[],remaining)[1]),'worker-response-timeout')
        check()
        try:n=write(fd,pending[:65536])
        except BlockingIOError:continue
        need(type(n) is int and 0<n<=min(len(pending),65536),'worker-response-unknown')
        pending=pending[n:]


_DIALOGUE_KERNELS=(os.fstat,time.monotonic)
_WORKER_PIPE_KERNEL=(fcntl.fcntl,fcntl.F_GETFL,fcntl.F_GETPIPE_SZ,fcntl.F_SETPIPE_SZ,fcntl.F_SETFL,os.O_NONBLOCK)
_WORKER_IO_KERNEL=(os.read,os.write,select.select,os.getpid,threading.get_ident)

class ScopedDocker:
 """Exact argv only; private stderr never appears in public diagnostics."""
 def run(self,args,seconds):
  nfs_remote_guard(self)
  need(type(args) is list and bool(args) and (args[0] in ('inspect','stop','start','create','events')
       or len(args)==2 and args[0] in ('pause','unpause') and digest(args[1])
       or len(args)==3 and args[:2]==['volume','inspect'] and type(args[2]) is str
       and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*',args[2]) is not None),'engine-command')
  try:r=subprocess.run([*DOCKER,*args],capture_output=True,timeout=seconds,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
  except (OSError,subprocess.TimeoutExpired):raise Held('engine-ACK-unknown-no-replay') from None
  need(len(r.stdout)<=MAX and len(r.stderr)<=MAX and r.returncode==0,'engine-command-held');return r.stdout
 def canary(self,args,**kwargs):
  nfs_remote_guard(self)
  # Only the separately source-pinned diagnostic parent uses this transport.
  need(type(args) is list and (len(args)>len(DOCKER) and tuple(args[:len(DOCKER)])==DOCKER and args[len(DOCKER)] in ('create','inspect','start','exec')
       or args[:2]==['findmnt','--json']), 'nfs-engine-command')
  need(set(kwargs)<={'input','capture_output','timeout','check'} and kwargs.get('capture_output') is True
       and kwargs.get('check') is False and 0<kwargs.get('timeout',0)<=900,'nfs-engine-call-shape')
  # Root-squashed NFS private staging is searchable only by its owner.
  # Lower only the new findmnt process; the owning Parent retains Root custody.
  identity={'user':1000,'group':1000,'extra_groups':()} if args[:2]==['findmnt','--json'] else {}
  try:return subprocess.run(args,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'},**identity,**kwargs)
  except (OSError,subprocess.TimeoutExpired):raise Held('nfs-engine-ACK-unknown') from None
 def interactive(self,cid,handler,seconds,_kernel=_DIALOGUE_KERNELS):
  definition=ScopedDocker.interactive;definition_code=definition.__code__;definition_defaults=definition.__defaults__
  nfs_remote_guard(self)
  end=time.monotonic()+seconds
  try:p=subprocess.Popen([*DOCKER,'start','--attach','--interactive',cid],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
  except OSError:raise Held('child-start-ACK-unknown') from None
  original_streams=(p.stdin,p.stdout,p.stderr);original_pid=p.pid
  original_descriptors=tuple((stream.fileno(),tuple(five(os.fstat(stream.fileno())))) for stream in original_streams)
  original_record=dialogue_register(self,cid,p,original_streams,original_descriptors,end,original_pid);original_seal=_DIALOGUE_SEALS[self][cid]
  streams={p.stdout:'stdout',p.stderr:'stderr'};out=bytearray();err=bytearray();line=bytearray();ack=None
  try:
   while streams:
    need(time.monotonic()<end,'child-ACK-deadline')
    ready=select.select(list(streams),[],[],min(1,max(0,end-time.monotonic())))[0]
    if not ready:handler(None);continue
    for stream in ready:
     dialogue_close(self,cid);block=os.read(stream.fileno(),65536)
     if not block:del streams[stream];continue
     buf=out if streams[stream]=='stdout' else err;buf.extend(block);need(len(buf)<=MAX,'child-output-bound')
     if streams[stream]=='stderr':continue
     line.extend(block)
     while b'\n' in line:
      raw,_,remainder=line.partition(b'\n');line=bytearray(remainder);message=decode(raw)
      if message.get('type') in ('challenge', 'birth-commit', 'terminal-observation'):
       need(ack is None or message.get('type')=='challenge' and type(message.get('writer_session')) is dict and message['writer_session'].get('stage')=='leave','child-dialogue-after-final-ACK')
       response=handler(message,bytes(raw)) if message.get('type')=='terminal-observation' else handler(message)
       need(type(response) is bytes and response.endswith(b'\n') and len(response)<=MAX,'parent-fixed-response-bytes')
       pending=memoryview(response)
       while pending:
        need(time.monotonic()<end and select.select([],[original_descriptors[0][0]],[],max(0,end-time.monotonic()))[1],'parent-dialogue-release-timeout')
        if (_kernel is not _DIALOGUE_KERNELS or type(_kernel) is not tuple or len(_kernel)!=2
            or any(type(fn) is not type(len) for fn in _kernel) or _kernel[0].__name__!='fstat' or _kernel[0].__module__!='posix'
            or _kernel[1].__name__!='monotonic' or _kernel[1].__module__!='time'
            or os.fstat is not _kernel[0] or time.monotonic is not _kernel[1]
            or definition.__code__ is not definition_code or definition.__defaults__ is not definition_defaults
            or definition_defaults!=(_kernel,)):raise Held('original-dialogue-write-kernel-binding')
        if (_DIALOGUES.get(self,{}).get(cid) is not original_record or _DIALOGUE_SEALS.get(self,{}).get(cid) is not original_seal
            or (p.stdin,p.stdout,p.stderr)!=original_streams or p.pid!=original_pid):raise Held('original-dialogue-write-registry')
        if (original_record.get('process') is not original_seal[0] or original_record.get('streams') is not original_seal[1]
            or original_record.get('descriptors') is not original_seal[2]
            or any(type(original_record.get(key)) is not type(value) or original_record[key]!=value for key,value in zip(('pid','owner_pid','thread','deadline'),original_seal[3:]))):raise Held('original-dialogue-write-registry')
        for fd,fact in original_descriptors:
         z=_kernel[0](fd)
         if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=fact:raise Held('original-dialogue-write-FD')
        if os.fstat is not _kernel[0] or time.monotonic is not _kernel[1] or definition.__code__ is not definition_code or definition.__defaults__ is not definition_defaults:raise Held('original-dialogue-write-kernel-binding')
        if _kernel[1]()>=end:raise Held('original-dialogue-write-deadline')
        count=os.write(original_descriptors[0][0],pending[:4096])
        if count<=0:raise Held('parent-dialogue-release-partial-no-replay')
        pending=pending[count:]
      else:need(message.get('type')=='ACK' and ack is None,'child-output-protocol');ack=message['ack']
   need(not line and p.wait(timeout=max(0.001,end-time.monotonic()))==0 and ack is not None,'child-ACK-unknown')
   return ack
  except BaseException:
   # Do not stop/remove/replay an unknown Docker child or resume the reader.
   raise Held('child-uncertain-proof-retained') from None
  finally:
   for stream in original_streams:stream.close()
   _DIALOGUES.get(self,{}).pop(cid,None);_DIALOGUE_SEALS.get(self,{}).pop(cid,None)

 def probe_interactive(self,cid):
  nfs_remote_guard(self)
  need(type(cid) is str and digest(cid),'nfs-probe-original-CID')
  birth=_NFS_PROBE_BIRTHS.get(self,{}).get(cid)
  need(birth is not None,'nfs-probe-unregistered-birth')
  owner=birth[0];owner.check_nfs_probe_birth(cid)
  end=time.monotonic()+owner.left()
  launches=_NFS_PROBE_LAUNCHES.setdefault(self,{})
  need(cid not in launches,'nfs-probe-start-no-replay')
  launches[cid]=(birth,'start-ACK-pending')
  try:process=subprocess.Popen([*DOCKER,'start','--attach','--interactive',cid],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
  except OSError:raise Held('nfs-probe-start-ACK-unknown-no-replay') from None
  streams=(process.stdin,process.stdout,process.stderr)
  descriptors=tuple((v.fileno(),tuple(five(os.fstat(v.fileno())))) for v in streams)
  dialogue_register(self,cid,process,streams,descriptors,end,process.pid)
  owner.check_nfs_probe_birth(cid)
  need(launches.get(cid)==(birth,'start-ACK-pending'),'nfs-probe-original-launch-pending')
  launches[cid]=(birth,process,_DIALOGUE_SEALS[self][cid])
  return process

 def library_get(self,image,reader,route,body,seconds,guard,record,remaining):
  """One source-owned GET, no application mounts or replay; separate helper identity."""
  nfs_remote_guard(self)
  need(type(self)is ScopedDocker and type(image)is str and re.fullmatch(r'sha256:[a-f0-9]{64}',image)
       and type(reader)is dict and digest(reader.get('Id')) and reader['State']['Running']is True
       and route in('/api/v2/users/me','/api/v1/libraries') and type(body)is bytes and len(body)<=65536
       and type(seconds)in(int,float)and 0<seconds<=30 and callable(remaining),'library-helper-fixed-input')
  value=decode(body);need(set(value)=={'base','key','route','seconds'}and value['route']==route
       and value['seconds']==seconds,'library-helper-original-input')
  token=os.urandom(16).hex();name='reader-library-'+token;prefix='library-query-'+token
  end=time.monotonic()+seconds+30;sequence=0;program=NATIVE_LIBRARY_GET
  def note(kind,value):
   ref=record(prefix+'-'+kind+'.json',value)
   need(read(ref)==encode(value),'library-helper-durable-record')
  def command(args,data=None):
   nonlocal sequence
   nfs_remote_guard(self);guard();need(NATIVE_LIBRARY_GET==program,'library-helper-client-source')
   left=min(end-time.monotonic(),remaining());need(left>0,'library-helper-deadline');sequence+=1
   try:r=subprocess.run([*DOCKER,*args],input=data,capture_output=True,timeout=min(left,seconds+5 if args[0]=='start'else 15),env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
   except (OSError,subprocess.TimeoutExpired):
    note('unknown-'+str(sequence),dict(command=args[0],automatic_replay=False,publication_authority=False))
    raise Held('library-helper-command-unknown-no-replay')from None
   need(len(r.stdout)<=8*1024**2 and len(r.stderr)<=65536,'library-helper-output-bound')
   note('command-'+str(sequence),dict(command=args[0],returncode=r.returncode,stdout_sha256=hashlib.sha256(r.stdout).hexdigest(),stderr_sha256=hashlib.sha256(r.stderr).hexdigest()))
   if args[0]=='create'and r.returncode==0:
    actual=r.stdout.decode().strip();need(digest(actual),'library-helper-original-CID')
    note('create-ack',dict(container_id=actual,name=name,image=image,reader_id=reader['Id'],network_mode=mode,automatic_replay=False,publication_authority=False))
   guard();return r
  metadata=command(['image','inspect',image]);need(metadata.returncode==0,'library-helper-image-held');images=decode(metadata.stdout)
  need(type(images)is list and len(images)==1 and images[0]['Id']==image and images[0]['Os']=='linux'
       and images[0]['Architecture']=='amd64' and not images[0]['Config'].get('Volumes'),'library-helper-image-original')
  image_config=images[0]['Config'];environment(image_config.get('Env'));labels=image_config.get('Labels')or{}
  need(type(labels)is dict and 'com.homelab.reader.library-query'not in labels,'library-helper-label-collision')
  labels=dict(labels);labels['com.homelab.reader.library-query']=token
  cmd=['-I','-B','-S','-c',program];mode='container:'+reader['Id']
  args=['create','--pull','never','--name',name,'--label','com.homelab.reader.library-query='+token,
        '--interactive','--read-only','--network',mode,'--ipc','private','--user','1000:1000',
        '--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','32','--memory','256m',
        '--memory-swap','256m','--cpus','0.5','--no-healthcheck','--log-driver','none',
        '--workdir','/','--entrypoint','python3',image,*cmd]
  note('intent',dict(image=image,reader_id=reader['Id'],name=name,network_mode=mode,create_argv=args,command_sha256=hashlib.sha256(encode(args)).hexdigest(),automatic_replay=False,publication_authority=False))
  created=command(args);need(created.returncode==0,'library-helper-create-held');cid=created.stdout.decode().strip();need(digest(cid),'library-helper-original-CID')
  def inspect():
   r=command(['inspect',cid]);need(r.returncode==0,'library-helper-inspect-held');rows=decode(r.stdout)
   need(type(rows)is list and len(rows)==1 and rows[0]['Id']==cid,'library-helper-exact-owned');return rows[0]
  def check(row,status):
   c,h,s=row['Config'],row['HostConfig'],row['State']
   need(row['Id']==cid and row['Name']=='/'+name and row['Image']==image and c['Image']==image
        and c['User']=='1000:1000'and c['Entrypoint']==['python3']and c['Cmd']==cmd
        and c['WorkingDir']=='/'and c['OpenStdin']is True and c['Tty']is False
        and environment(c.get('Env'))==environment(image_config.get('Env'))and c.get('Labels')==labels
        and c.get('Healthcheck')=={'Test':['NONE']},'library-helper-command-profile')
   need(h['ReadonlyRootfs']is True and h['Privileged']is False and h['NetworkMode']==mode
        and h['IpcMode']=='private'and h['PidMode']==''and h['CapDrop']==['ALL']and not h.get('CapAdd')
        and h['SecurityOpt']==['no-new-privileges']and h['PidsLimit']==32
        and h['Memory']==h['MemorySwap']==256*1024**2 and h['NanoCpus']==500000000
        and h.get('RestartPolicy',{}).get('Name')in('','no')and h.get('AutoRemove')is False
        and h.get('LogConfig')=={'Type':'none','Config':{}}and h.get('PublishAllPorts')is False
        and all(not h.get(k)for k in('Binds','Mounts','Tmpfs','Devices','DeviceRequests','PortBindings'))
        and row['Mounts']==[]and not row['NetworkSettings'].get('Networks'),'library-helper-exact-isolation')
   need(s['Status']==status and s['Running']is False and s['Pid']==0
        and all(s.get(k)is False for k in('Paused','Restarting','Dead','OOMKilled'))
        and (status!='exited'or s['ExitCode']==0),'library-helper-exited-only')
  before=inspect();check(before,'created');original=static(before);note('created',before)
  note('start-intent',dict(container_id=cid,automatic_replay=False,publication_authority=False))
  reply=command(['start','--attach','--interactive',cid],body)
  need(reply.returncode==0,'library-helper-GET-held');after=inspect();check(after,'exited')
  terminal=static(after)
  need(terminal==original or library_helper_created_to_exited(original,terminal,cid,reader),'library-helper-original-static');note('terminal',after)
  # Only our exact successful exited helper can be removed. No stop/force/replay.
  final_row=inspect();check(final_row,'exited');need(static(final_row)==terminal,'library-helper-cleanup-original')
  removed=command(['rm',cid]);need(removed.returncode==0 and removed.stdout.strip()==cid.encode(),'library-helper-cleanup-ACK-unknown')
  absent=command(['inspect',cid]);error=absent.stderr.decode('utf-8').strip()
  need(absent.returncode==1 and error in('error: no such object: '+cid,'Error: No such object: '+cid,'Error: No such container: '+cid,
       'Error response from daemon: No such container: '+cid) and decode(absent.stdout)==[],'library-helper-cleanup-absence')
  note('cleanup',dict(container_id=cid,owned_exited_cleanup_verified=True,publication_authority=False))
  return reply.stdout

 def worker_interactive(self,cid,protocol,seconds,guard,_kernel=_DIALOGUE_KERNELS,_pipe=_WORKER_PIPE_KERNEL,_io=_WORKER_IO_KERNEL,_payload=_worker_payload,_payload_code=_worker_payload.__code__,_deadline=None):
  definition=ScopedDocker.worker_interactive;definition_code=definition.__code__;definition_defaults=definition.__defaults__
  def kernels():
   if (_kernel is not _DIALOGUE_KERNELS or type(_kernel) is not tuple or len(_kernel)!=2
       or any(type(fn) is not type(len) for fn in _kernel) or _kernel[0].__name__!='fstat' or _kernel[0].__module__!='posix'
       or _kernel[1].__name__!='monotonic' or _kernel[1].__module__!='time'
       or os.fstat is not _kernel[0] or time.monotonic is not _kernel[1]
       or _io is not _WORKER_IO_KERNEL or type(_io) is not tuple or len(_io)!=5
       or any(type(fn) is not type(len) for fn in _io)
       or any(current is not bound for current,bound in zip((os.read,os.write,select.select,os.getpid,threading.get_ident),_io))
       or tuple((fn.__module__,fn.__name__)for fn in _io)!=(('posix','read'),('posix','write'),('select','select'),('posix','getpid'),('_thread','get_ident'))
       or _pipe is not _WORKER_PIPE_KERNEL or type(_pipe) is not tuple or len(_pipe)!=6
       or type(_pipe[0]) is not type(len) or _pipe[0].__module__!='fcntl' or _pipe[0].__name__!='fcntl' or fcntl.fcntl is not _pipe[0]
       or _payload is not _worker_payload or _payload.__code__ is not _payload_code
       or ScopedDocker.worker_interactive is not definition or definition.__code__ is not definition_code
       or definition.__defaults__ is not definition_defaults or type(definition_defaults) is not tuple or len(definition_defaults)!=6
       or any(current is not expected for current,expected in zip(definition_defaults,(_kernel,_pipe,_io,_payload,_payload_code,None)))):
    raise Held('original-dialogue-write-kernel-binding')
  kernels();nfs_remote_guard(self)
  need(type(_deadline) in (int,float) and _deadline==_deadline and 0<_deadline<float('inf'),'worker-original-absolute-deadline')
  end=min(_kernel[1]()+seconds,_deadline)
  need(_kernel[1]()<end,'worker-original-ingress-deadline')
  try:p=subprocess.Popen([*DOCKER,'start','--attach','--interactive',cid],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
  except OSError:raise Held('worker-start-ACK-unknown') from None
  streams=(p.stdin,p.stdout,p.stderr)
  try:
   kernels();original_pid=p.pid;need(type(original_pid) is int and original_pid>0,'worker-original-process');captured=[]
   for stream in streams:
    fd=stream.fileno();kernels();need(type(fd) is int and fd>=0,'worker-original-descriptor')
    captured.append((fd,tuple(five(_kernel[0](fd)))))
   fds=tuple(captured);need(len({fd for fd,_ in fds})==3,'worker-original-distinct-descriptors')
   pipe_call=_pipe[0]
   try:pipe_call(fds[0][0],_pipe[3],65536)
   except OSError as error:
    if error.errno not in (1,22):raise
   pipe_capacity=pipe_call(fds[0][0],_pipe[2]);need(4096<=pipe_capacity<=65536,'worker-bounded-pipe-capacity')
   pipe_flags=pipe_call(fds[0][0],_pipe[1])|_pipe[5];pipe_call(fds[0][0],_pipe[4],pipe_flags)
   need(pipe_call(fds[0][0],_pipe[1])==pipe_flags,'worker-nonblocking-pipe')
  except BaseException:
   for stream in streams:
    try:stream.close()
    except BaseException:pass
   raise Held('worker-pipe-setup-held-no-replay') from None
  original_record=dialogue_register(self,cid,p,streams,fds,end,original_pid);original_seal=_DIALOGUE_SEALS[self][cid]
  def tail():
   kernels()
   if (_DIALOGUES.get(self,{}).get(cid) is not original_record or _DIALOGUE_SEALS.get(self,{}).get(cid) is not original_seal
       or type(original_record) is not dict or type(p.pid) is not int or p.pid!=original_pid
       or p.stdin is not streams[0] or p.stdout is not streams[1] or p.stderr is not streams[2]
       or original_record.get('process') is not original_seal[0] or original_record.get('streams') is not original_seal[1]
       or original_record.get('descriptors') is not original_seal[2]
       or any(type(original_record.get(key)) is not type(value) or original_record[key]!=value for key,value in zip(('pid','owner_pid','thread','deadline'),original_seal[3:]))):
    raise Held('original-dialogue-write-registry')
   if _io[3]()!=original_seal[4] or _io[4]()!=original_seal[5]:raise Held('original-dialogue-write-process')
   for fd,fact in fds:
    z=_kernel[0](fd)
    if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=fact:raise Held('original-dialogue-write-FD')
   if pipe_call(fds[0][0],_pipe[1])!=pipe_flags or pipe_call(fds[0][0],_pipe[2])!=pipe_capacity:raise Held('worker-original-pipe-state')
   kernels()
   if _kernel[1]()>=end:raise Held('worker-original-ingress-deadline')
  outputs={fds[1][0]:'stdout',fds[2][0]:'stderr'};line=bytearray();sizes={'stdout':0,'stderr':0};done=False;release_sent=False;frames=0
  def boundary(stage):
   tail()
   if release_sent and protocol.step==3:guard(final_pending=True,boundary=stage)
   else:guard(boundary=stage)
   tail()
  try:
   while outputs:
    tail();ready=_io[2](list(outputs),[],[],max(0,end-_kernel[1]()))[0];tail()
    need(bool(ready),'worker-dialogue-deadline')
    for fd in ready:
     tail();block=_io[0](fd,65536);tail()
     if not block:del outputs[fd];continue
     kind=outputs[fd];sizes[kind]+=len(block);need(sizes[kind]<=4*1024**2,'worker-output-bound')
     if kind=='stderr':continue
     line.extend(block);need(len(line)<=4*1024**2+1,'worker-frame-bound')
     if b'\n' not in line:continue
     raw,_,remainder=line.partition(b'\n');line.clear();frames+=1
     need(not done and frames<=4 and not remainder,'worker-unexpected-frame-tail')
     boundary('incoming');response=protocol.accept(bytes(raw));boundary('parsed')
     if response is None:done=True;continue
     need(type(response) is bytes and 0<len(response)<=4*1024**2 and b'\n' not in response,'worker-response-encoded')
     if protocol.step==3:need(response==protocol.release,'worker-original-release-response')
     _payload(fds[0][0],response,end,tail,_io[1],_io[2],_kernel[1])
     tail();need(bool(_io[2]([],[fds[0][0]],[],max(0,end-_kernel[1]()))[1]),'worker-response-timeout')
     # The receiver cannot act on payload before this single commit byte.
     boundary('commit')
     try:n=_io[1](fds[0][0],b'\n')
     except BlockingIOError:raise Held('worker-commit-unknown-no-replay') from None
     need(type(n) is int and n==1,'worker-commit-unknown-no-replay')
     if protocol.step==3:release_sent=True
   tail();need(done and not line and p.wait(timeout=max(.001,end-_kernel[1]()))==0,'worker-final-ACK-unknown')
   boundary('complete');return protocol.result
  except BaseException:raise Held('worker-uncertain-retain-proof-no-replay') from None
  finally:
   primary=sys.exc_info()[1];cleanup=[]
   for stream in streams:
    try:stream.close()
    except BaseException as error:cleanup.append(error)
   _DIALOGUES.get(self,{}).pop(cid,None);_DIALOGUE_SEALS.get(self,{}).pop(cid,None)
   if cleanup and primary is None:raise Held('worker-stream-cleanup-uncertain') from cleanup[0]
 def remove_observer(self,cid,original):
  nfs_remote_guard(self)
  # Only the parent can pass an actual freshly inspected exited owned profile.
  owned=_OBSERVER_OWNED.get(self,{}).get(cid);released=_OBSERVER_RELEASED.get(self,{}).get(cid)
  need(owned is not None and released is not None and len(released)==3 and type(original) is dict and encode(static(original))==released[2] and original.get('Id')==cid and original['State']['Status']=='exited' and original['State']['ExitCode']==0 and original['State']['Pid']==0 and original['Config']['Labels'].get('com.homelab.reader.worker-observer')==owned[0],'worker-owned-exited-cleanup')
  try:r=subprocess.run([*DOCKER,'rm',cid],capture_output=True,timeout=5,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
  except (OSError,subprocess.TimeoutExpired):raise Held('worker-cleanup-ACK-unknown') from None
  need(r.returncode==0 and len(r.stdout)<=4096 and len(r.stderr)<=4096,'worker-cleanup-ACK-held')



_ARCHIVE_SOURCE_GROUPS=weakref.WeakKeyDictionary()
_ARCHIVE_PUBLICATION_REQUESTS=weakref.WeakKeyDictionary()
_ARCHIVE_COMMON_ROOTS=weakref.WeakKeyDictionary()

class _CommonRoot(tuple):
    """Tuple-compatible custody with one descriptor owner and one close attempt."""
    def __new__(cls, fd, value, held, ancestors, actor):
        row = tuple.__new__(cls, (fd, value, held, ancestors))
        row.actor = actor; row.closed = False
        row.identities = tuple((handle, tuple(five(os.fstat(handle)))) for handle in (fd, *held))
        if actor is not None:
            need(all(handle in actor.handles and actor.handles[handle][1] == identity
                     for handle, identity in row.identities), 'archive-common-registered-FDs')
            actor.common_roots.append(row)
        return row


def _close_common_handles(handles, actor):
    first = None
    for fd in handles:
        try:
            if actor is not None:actor.close_directory(fd)
            else:os.close(fd)
        except BaseException as error:
            if first is None:first = error
    if first is not None:raise first


def admit_common_root(value,mounts,library,retention,other_roots,*,native_profile=None):
    """Plan13 only: one private NFS bind containing exactly library+retention."""
    production = type(value) is dict and value.get('version') == 3
    if production:
        configured_common_root(value, mounts, native_profile, library, retention)
        root=Path(value['common_root']['path']);left=Path(value['library']['path']);right=Path(value['retention']['path'])
        for role in ('common_root','library','retention'):
            ref=value[role];path=absolute(ref['path'])
            need(nfs_canonical(path) and nine(nfs_lstat(path))==ref['signature9'],
                 'archive-configured-original-directory9')
        need(set(nfs_names(root))==set(value['namespace']),'archive-configured-original-namespace')
        for name, original in value['namespace'].items():
            need(five(nfs_lstat(root/name))==original,'archive-configured-original-namespace5')
        need(all(not(root==Path(p) or root in Path(p).parents or Path(p) in root.parents) for p in other_roots),
             'archive-configured-other-scope-overlap')
    else:
        need(type(value) is dict and set(value)=={'version','kind','common_root','library','retention'} and type(value['version']) is int and (value['version'],value['kind']) in ((1,'private-common-root-nfs'),(2,'searchable-common-root-nfs')),'archive-common-schema')
        for role in ('common_root','library','retention'):
            ref=value[role];need(type(ref) is dict and set(ref)=={'path','signature9'},'archive-common-ref')
            path=absolute(ref['path']);need(nfs_canonical(path),'archive-common-canonical')
            v=ref['signature9'];need(type(v) is list and len(v)==9 and all(type(x) is int for x in v) and tuple(nine(nfs_lstat(path)))==tuple(v) and stat.S_ISDIR(v[5]) and stat.S_IMODE(v[5])==(0o711 if value['version']==2 and role=='common_root' else 0o700) and v[6:8]==[1000,1000],'archive-common-original-directory9')
        root=Path(value['common_root']['path']);left=Path(value['library']['path']);right=Path(value['retention']['path'])
        if value['version']==2:need(root.name.startswith('archive-publication-') and digest(root.name.removeprefix('archive-publication-')) and left==root/'L' and right==root/'R','archive-common-disposable-names')
        need(str(left)==library and str(right)==retention and left.parent==root and right.parent==root and left!=right and len({tuple(value[k]['signature9'][:2]) for k in ('common_root','library','retention')})==3 and len({value[k]['signature9'][0] for k in ('common_root','library','retention')})==1,'archive-common-exact-two-direct-children')
        need(set(nfs_names(root))=={left.name,right.name},'archive-common-exact-namespace')
        need(all(not(root==Path(p) or root in Path(p).parents or Path(p) in root.parents) for p in other_roots),'archive-common-other-scope-overlap')
        bound=[r for r in mounts if r['host']==str(root)]
        need(bound==[dict(host=str(root),child=str(root),write=True)],'archive-common-one-canonical-writable-bind')
        for row in mounts:
            if row is bound[0]:continue
            for raw in (row['host'],row['child']):
                path=Path(raw);need(not(path==root or root in path.parents or path in root.parents),'archive-common-no-nested-or-shadow-bind')
    actor = _OWNER_READS if _OWNER_READS is not None and _OWNER_READS.contains(str(root)) else None
    fd=nfs_directory(root)
    held=[];result=None
    try:
        for path in (left,right):held.append(nfs_directory(path))
        result=_CommonRoot(fd,copy.deepcopy(value),tuple(held),parents(root),actor)
        check_common_root(result);return result
    except BaseException as primary:
        try:
            if result is not None:close_common_root(result)
            else:_close_common_handles((fd,*held),actor)
        except BaseException as error:primary.common_root_close_failure=type(error).__name__
        raise

def close_common_root(row):
    need(type(row) is _CommonRoot, 'archive-common-original-descriptor-owner')
    if row.closed:return
    row.closed=True;first=None
    try:
        for fd,expected in row.identities:
            try:
                if row.actor is not None:
                    need(fd in row.actor.handles and row.actor.handles[fd][1]==expected,'archive-common-owned-registered-FD')
                    row.actor.close_directory(fd)
                else:
                    actual=tuple(five(os.fstat(fd)))
                    need(actual[:2]==expected[:2],'archive-common-release-owned-inode')
                    os.close(fd)
            except BaseException as error:
                if first is None:first=error
    finally:
        if row.actor is not None:row.actor.common_roots[:]=[other for other in row.actor.common_roots if other is not row]
    if first is not None:raise first

def check_common_root(row):
    fd,value,held,ancestors=row;root=Path(value['common_root']['path']);expected=tuple(value['common_root']['signature9'])
    if type(row) is _CommonRoot and row.actor is not None:
        actor=row.actor
        need(type(actor) is GeometryOwnerReads and actor is _OWNER_READS,'archive-common-original-owner')
        seal=_OWNER_READ_SEALS.get(actor)
        need(seal is not None and actor.registry is _OWNER_READ_SEALS and actor.seal is seal,
             'archive-common-original-owner')
        checker,code=next((method,code) for name,method,code in seal[4] if name=='check')
        paths=tuple(value[role]['path'] for role in ('common_root','library','retention'))
        facts=tuple(tuple(value[role]['signature9'][i] for i in (0,1,5,6,7)) for role in ('common_root','library','retention'))
        handles=(fd,*held);identities=tuple(zip(handles,facts))
        birth=decode(seal[0])
        need((value['version'],value['kind'])==(birth['version'],birth['kind'])
             and paths==tuple(birth[role]['path'] for role in ('common_root','library','retention'))
             and facts==tuple(tuple(birth[role]['signature9'][i] for i in (0,1,5,6,7)) for role in ('common_root','library','retention'))
             and expected==tuple(birth['common_root']['signature9']),'archive-common-original-owner-geometry')
        if value['version']==3:need(encode(value)==encode(birth),'archive-configured-original-owner-geometry')
        original_value=encode(value);original_nodes=encode(ancestors);original_roots=actor.common_roots
        path_facts=dict(zip(paths,facts));path_facts.update((path,tuple(fact)) for path,fact in ancestors.items())
        def close_row():
            need(actor is _OWNER_READS and actor.registry is _OWNER_READ_SEALS
                 and _OWNER_READ_SEALS.get(actor) is seal is actor.seal
                 and actor.handles is seal[6] and actor.nodes is seal[7]
                 and GeometryOwnerReads.check is checker and checker.__code__ is code,
                 'archive-common-original-checker')
            need(row.actor is actor and row.closed is False and actor.common_roots is original_roots
                 and any(item is row for item in original_roots)
                 and row.identities==identities and len(handles)==len(set(handles))==3
                 and all(type(handle) is int for handle in handles)
                 and encode(value)==original_value and encode(actor.geometry)==seal[0]
                 and encode(ancestors)==original_nodes==encode(actor.nodes)
                 and set(ancestors)=={str(path) for path in root.parents}
                 and all(actor.handles.get(handle)==(path,fact) for handle,path,fact in zip(handles,paths,facts)),
                 'archive-common-original-owner-row')
            need(tuple(nine(os.fstat(fd)))==expected
                 and all(tuple(five(os.fstat(handle)))==fact for handle,fact in identities),
                 'archive-common-original-owner-FDs')
        close_row()
        try:
            current={path:tuple(five(os.lstat(path))) for path in path_facts}
        except PermissionError:
            # Private ancestors retain the existing owner-principal path below.
            pass
        else:
            need(current==path_facts,'archive-common-original-owner-paths')
            checker(actor)
            close_row()
            # Close paths after the checker's trailing source callbacks, not
            # only the still-open FDs of directories that could be renamed.
            for path,fact in path_facts.items():
                need(tuple(five(os.lstat(path)))==fact,'archive-common-final-owner-paths')
            close_row()
            return
    need(tuple(nine(os.fstat(fd)))==expected and tuple(nine(nfs_lstat(root)))==expected,'archive-common-original-root-FD9')
    names=set(value['namespace']) if value['version']==3 else {Path(value[k]['path']).name for k in ('library','retention')}
    fresh=nfs_directory(root)
    try:
        need(tuple(nine(os.fstat(fresh)))==expected and set(nfs_names(fresh))==names,'archive-common-original-namespace')
        if value['version']==3:
            for name, original in value['namespace'].items():
                need(five(nfs_lstat(root/name))==original,'archive-configured-original-namespace5')
        for role,handle in zip(('library','retention'),held):
            ref=value[role];v=ref['signature9'];need(tuple(five(os.fstat(handle)))==tuple(v[i] for i in (0,1,5,6,7)),'archive-common-retained-child-FD5');actual=nfs_lstat(ref['path'])
            need(tuple(five(actual))==tuple(v[i] for i in (0,1,5,6,7)),'archive-common-original-child5')
        for path,node in ancestors.items():
            if tuple(five(nfs_lstat(path)))!=tuple(node):raise Held('archive-common-original-ancestor5')
        need(tuple(nine(os.fstat(fd)))==expected and tuple(nine(nfs_lstat(root)))==expected and set(nfs_names(fresh))==names,'archive-common-final-root9')
    finally:
        if _OWNER_READS is not None and fresh in _OWNER_READS.handles:_OWNER_READS.close_directory(fresh)
        else:os.close(fresh)

def archive_fixture_inputs(plan,request):
    """Finite ORIGINAL local facts; never a target read or a custody factory."""
    need(plan.get('version')==13 and request.get('version')==3,'archive-fixture-plan13-only')
    action=pinned_module(plan['provider']);action.owner_request(request)
    fixture=request['fixture_transition'];refs={role:fixture[role] for role in ('bootstrap','catalog')}
    docs={role:decode(read(ref,private=False)) for role,ref in refs.items()}
    action.fixture_documents(request,docs['bootstrap'],docs['catalog'])
    need(fixture['nonce']==plan['nonce'] and fixture['native_id']==plan['held_native']['id'] and fixture['reader_id']==plan['reader']['id'] and fixture['worker_id']==plan['held_worker']['id'] and docs['catalog']['native_image']==plan['selected_image'],'archive-fixture-original-role-joins')
    return refs

def archive_fixture_terminal(action,request,original,receipt,preparation,reader,native,stage_child,files,names):
    """Only an original live terminal dialogue may call this pure join."""
    action.original_execution(original,request);action.fixture_provenance(receipt,request)
    need(receipt['reader_stopped']==reader,'archive-fixture-original-stopped-runtime')
    state=native['native']['inspect']['State'];expected={key:state[key] for key in ('Running','Status','Pid','StartedAt','Paused','Restarting','Dead','OOMKilled')}
    need(receipt['native_epoch']==expected and receipt['worker_epoch']==native['worker']['State'],'archive-fixture-original-native-worker-epochs')
    need(receipt['source_after']==preparation['source'] and receipt['equivalence']['inventory']==preparation['exceptional_witness']['virtual_original_inventory'] and receipt['equivalence']['root_metadata_sha256']==preparation['exceptional_witness']['root_metadata_sha256'] and preparation['derivative']['sha256']==request['fixture_transition']['genesis']['sha256'] and receipt['catalog_observed']==preparation['catalog'],'archive-fixture-owning-preparation-join')
    stage=Path(stage_child);need(names.get(str(stage))==tuple(sorted(('genesis.cbz','candidate.cbz','intent.json','successor.json'))),'archive-fixture-exact-retained-census')
    for role in ('genesis','candidate'):
        ref=receipt[role];need(ref['path']==str(stage/(role+'.cbz')) and files.get(ref['path'])==tuple(ref['signature9']),'archive-fixture-retained-original-vectors')
    need(original['fixture_transition']['path']==str(stage/'successor.json') and files.get(original['fixture_transition']['path'])==tuple(original['fixture_transition']['signature9']),'archive-fixture-causal-receipt-vector')

class LifecycleParent:
    """Finite producer protocol; all concrete producer sources must be reviewed.

    Engine and producer are host-owned. No child report authorizes restart.
    Missing required real producers fails before execute and leaves reader held.
    """
    def __init__(self, plan_ref, source_ref, engine, *, configured=None, nfs_sources=None, nfs_intents=None):
        self.thread = threading.get_ident()
        self.plan_ref = copy.deepcopy(plan_ref); self.source_ref = copy.deepcopy(source_ref)
        plan = decode(read(plan_ref)); read(source_ref)
        archive=type(plan) is dict and plan.get('kind')=='reviewed-archive-one-lifecycle-protocol'
        base_keys={'version', 'kind', 'nonce', 'seconds',
             'operation', 'reader', 'held_native', 'held_worker', 'selected_image',
             'provider', 'producer', 'observer', 'sdk_map', 'mounts', 'native',
             'action_inputs', 'producer_inputs', 'birth_source_sha256', 'scope_projection', 'bounds', 'admission_source_sha256', 'nfs'}
        same_child=archive and type(plan.get('version')) is int and plan['version'] in (11,12,13)
        if archive:base_keys=(base_keys-{'action_inputs','admission_source_sha256'})|{'action','backup_provider'}
        if same_child:base_keys.add('terminal_mode')
        if archive and plan.get('version') in (12,13):base_keys.add('worker_observation')
        if archive and plan.get('version')==13:
            base_keys.add('publication_geometry')
            need(type(plan.get('publication_geometry')) is dict,'archive-publication-geometry')
            if plan.get('publication_geometry',{}).get('version')==3:base_keys.add('configured_original')
            if 'appdata_backup' in plan:base_keys|={'appdata_backup','appdata_sources'}
        need(type(plan) is dict and set(plan)==base_keys,'plan-schema')
        need(plan['version'] in ((10,11,12,13) if archive else (9,)) and type(plan['version']) is int
             and plan['kind'] == ('reviewed-archive-one-lifecycle-protocol' if archive else 'reviewed-negative-five-lifecycle-protocol')
             and digest(plan['nonce']) and type(plan['seconds']) is int
             and 1 <= plan['seconds'] <= 3600, 'plan-kind')
        if same_child:need(plan['terminal_mode']=='same-child-v1','archive-exact-terminal-mode')
        if plan.get('version') in (12,13):
            need(WORKER_OBSERVATION_ENABLED is True,'worker-observation-default-disabled')
            need(WORKER_OBSERVATION_ORIGINALS is not None and plan['worker_observation']==WORKER_OBSERVATION_ORIGINALS,'worker-observation-reviewed-original-profile')
            worker=plan['worker_observation'];need(type(worker) is dict and set(worker)=={'mode','source','image_sources'} and worker['mode']=='original-pipes-v1','worker-observation-finite-plan')
        need(re.fullmatch('sha256:[0-9a-f]{64}', plan['selected_image']) is not None,
             'selected-image-digest')
        self.owner_reads = bind_owner_reads(plan['publication_geometry']) if plan.get('version') == 13 else None
        self.plan = copy.deepcopy(plan); self.engine = engine
        self.deadline = time.monotonic() + plan['seconds']; self.phase = 'admitted'; self.event_start = str(int(time.time()))
        self.mapping = Paths(plan['mounts']); self.op = absolute(plan['operation'])
        need(nfs_absent(self.op), 'exclusive-operation')
        need(any(r['host'] == str(self.op) and r['write'] is True for r in plan['mounts']),
             'private-operation-exact-writable-mount')
        parent = nfs_lstat(self.op.parent)
        need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.geteuid()
             and stat.S_IMODE(parent.st_mode) == 0o700, 'operation-parent-private')
        self.files = {}; self.nodes = parents(self.op); self.generated = {}
        # Admit every archive role ancestor before any source/evidence read callback.
        if archive:
            for ref in (plan['backup_provider'], plan['observer'], *plan['producer_inputs'].values()):
                for node, value in parents(Path(ref['path'])).items():
                    need(node not in self.nodes or self.nodes[node] == value, 'archive-input-original-node')
                    self.nodes[node] = value
        worker_refs=(*tuple(plan['worker_observation'][k] for k in ('source','image_sources')),WORKER_OBSERVATION_IMAGE_ORIGINAL) if plan.get('version') in (12,13) else ()
        for value in worker_refs:
            for node,fact in parents(Path(value['path'])).items():need(node not in self.nodes or self.nodes[node]==fact,'worker-source-node-original');self.nodes[node]=fact
            need(value['path'] not in self.files or self.files[value['path']]==tuple(value['signature9']),'worker-source-original9');self.files[value['path']]=tuple(value['signature9'])
        for value in (plan_ref, source_ref, plan['provider'], plan['sdk_map'], plan['observer'],*worker_refs):
            read(value); self.files[value['path']] = tuple(value['signature9'])
            for node,value in parents(Path(value['path'])).items():
                need(node not in self.nodes or self.nodes[node]==value,'parent-original-ancestor-conflict');self.nodes[node]=value
        if 'appdata_backup' in plan:self.admit_appdata_sources(plan)
        need(plan['producer'] is not None, 'fresh-proof-producer-required')
        read(plan['producer']); self.files[plan['producer']['path']] = tuple(plan['producer']['signature9'])
        for node,value in parents(Path(plan['producer']['path'])).items():
            need(node not in self.nodes or self.nodes[node]==value,'parent-original-ancestor-conflict');self.nodes[node]=value
        if archive:
            need(plan['action']=='archive-one' and set(plan['producer_inputs'])=={'archive_request','archive_scopes'},'archive-only-plan')
            request=decode(read(plan['producer_inputs']['archive_request']))
            need(type(request) is dict and type(request.get('version')) is int and (request['version']==1 and set(request)=={'version','owner','operation_id'} or request['version']==2 and set(request)=={'version','owner','operation_id','terminal'} and request['terminal'] in ('forward','rollback') or request['version']==3 and set(request)=={'version','owner','operation_id','terminal','fixture_transition'} and request['terminal'] in ('forward','rollback')) and digest(request['operation_id']),'archive-owner-request')
            need(request['version']==1 or plan['version']==13,'archive-explicit-terminal-plan13-only')
            if request['version']==3:
                fixture_action=pinned_module(plan['provider']);fixture_action.owner_request(request)
                for fixture_ref in (request['fixture_transition'][role] for role in ('bootstrap','catalog')):
                    for node,value in parents(Path(fixture_ref['path'])).items():
                        need(node not in self.nodes or self.nodes[node]==value,'archive-fixture-original-node');self.nodes[node]=value
                    read(fixture_ref,private=False);need(fixture_ref['path'] not in self.files or self.files[fixture_ref['path']]==tuple(fixture_ref['signature9']),'archive-fixture-original-file');self.files[fixture_ref['path']]=tuple(fixture_ref['signature9'])
                archive_fixture_inputs(plan,request)
            for ref in (plan['backup_provider'],plan['observer'],*plan['producer_inputs'].values()):
                for node,value in parents(Path(ref['path'])).items():
                    need(node not in self.nodes or self.nodes[node]==value,'archive-input-original-node');self.nodes[node]=value
                read(ref);need(ref['path'] not in self.files or self.files[ref['path']]==tuple(ref['signature9']),'archive-input-original-file');self.files[ref['path']]=tuple(ref['signature9'])
            scopes=decode(read(plan['producer_inputs']['archive_scopes']))
            need(type(scopes) is dict and set(scopes)=={'version','scratch','retention_root'} and type(scopes['version']) is int and scopes['version']==1,'archive-private-scope-input')
            writable={str(self.op),self.mapping.host(plan['native']['data']),*[self.mapping.host(x) for x in plan['native']['roots']],scopes['scratch'],scopes['retention_root']}
            if plan['version']==13:
                geometry=admit_common_root(plan['publication_geometry'],plan['mounts'],self.mapping.host(plan['native']['roots'][0]),scopes['retention_root'],[str(self.op),self.mapping.host(plan['native']['data']),scopes['scratch']],native_profile=plan['held_native']['profile'])
                _ARCHIVE_COMMON_ROOTS[self]=geometry
                weakref.finalize(self,close_common_root,geometry)
                writable.add(geometry[1]['common_root']['path'])
                if geometry[1]['version']==3:
                    original=plan['configured_original']
                    need(type(original) is dict and set(original)=={'path','signature9','sha256'}
                         and digest(original['sha256']) and type(original['signature9']) is list
                         and len(original['signature9'])==9 and all(type(v) is int for v in original['signature9'])
                         and stat.S_ISREG(original['signature9'][5]) and original['signature9'][8]==1
                         and 0<original['signature9'][2]<=512*1024**2
                         and absolute(original['path']).is_relative_to(Path(geometry[1]['library']['path'])),
                         'archive-configured-selected-original')
            need(all(not row['write'] or row['host'] in writable for row in plan['mounts']),'archive-finite-writable-host-scope')
            # Immutable image code cannot be overlaid by any declared child mount.
            for row in plan['mounts']:
                child=absolute(row['child'])
                need(not any(child == protected or child in protected.parents or protected in child.parents for protected in map(Path, ('/app', '/lsiopy', '/usr', '/lib', '/lib64', '/bin', '/sbin', '/opt/archiving-utils', '/etc'))),'archive-image-overlay')
        else:
            need(type(plan['action_inputs']) is dict and set(plan['action_inputs']) == {'prepare', 'execute'}, 'phase-action-refs')
            actions = {}
            for phase, action_ref in plan['action_inputs'].items():
                actions[phase] = decode(read(action_ref))
                self.files[action_ref['path']] = tuple(action_ref['signature9'])
                for node,value in parents(Path(action_ref['path'])).items():
                    need(node not in self.nodes or self.nodes[node]==value,'parent-original-ancestor-conflict');self.nodes[node]=value
                need(actions[phase]['operation'] == self.mapping.child(self.op / phase), 'phase-action-operation')
            need(actions['prepare']['members'] == actions['execute']['members']
                 and actions['prepare']['targets'] == actions['execute']['targets'], 'same-five-phase-actions')
            for producer_ref in producer_inputs(plan['producer_inputs']).values():
                self.files[producer_ref['path']] = tuple(producer_ref['signature9'])
                for node,value in parents(Path(producer_ref['path'])).items():
                    need(node not in self.nodes or self.nodes[node]==value,'parent-original-ancestor-conflict');self.nodes[node]=value
        need(digest(plan['birth_source_sha256']), 'installed-birth-pin-required')
        mapping = decode(read(plan['sdk_map']))
        need(mapping.get('publication_native_scope_birth.py') == plan['birth_source_sha256'], 'birth-pin-SDK-map')
        projection_ref = plan['scope_projection']; read(projection_ref)
        need(mapping.get('publication_native_configured_scope.py') == projection_ref['sha256'], 'scope-projection-SDK-pin')
        self.files[projection_ref['path']] = tuple(projection_ref['signature9'])
        for node,value in parents(Path(projection_ref['path'])).items():
            need(node not in self.nodes or self.nodes[node]==value,'parent-original-ancestor-conflict');self.nodes[node]=value
        projection = pinned_module(projection_ref)
        need(callable(getattr(projection, 'observed_native', None)), 'scope-projection-interface')
        _PROJECTORS[self] = projection.observed_native
        self.producer = pinned_module(plan['producer'])
        need(callable(getattr(self.producer, 'produce', None)), 'producer-interface')
        need(type(plan['nfs']) is dict and set(plan['nfs'])=={'adapter','active_parent','active_input'},'nfs-finite-plan-required')
        # Capture every NFS source ancestor before the first source read callback.
        nfs_nodes={}
        for ref in plan['nfs'].values():
            for node,value in parents(Path(ref['path'])).items():
                need(node not in nfs_nodes or nfs_nodes[node]==value,'nfs-parent-original-conflict');nfs_nodes[node]=value
        for node,value in nfs_nodes.items():
            need(node not in self.nodes or self.nodes[node]==value,'nfs-parent-original-conflict');self.nodes[node]=value
        for ref in plan['nfs'].values():
            need(ref['path'] not in self.files or self.files[ref['path']]==tuple(ref['signature9']),'nfs-source-original-conflict')
            read(ref);self.files[ref['path']]=tuple(ref['signature9'])
        final(dict(self.files),dict(self.nodes),())
        nfs_module=pinned_module(plan['nfs']['adapter'])
        need(all(callable(getattr(nfs_module,name,None)) for name in (('preflight','run_active','stop_owned','nfs_ready_archive_v13' if plan['version']==13 else 'nfs_ready_archive') if archive else ('preflight','run_active','stop_owned','nfs_ready'))),'nfs-implementation-required')
        _NFS_ADAPTERS[self]=nfs_module
        self.observer = pinned_module(plan['observer'])
        need(callable(getattr(self.observer, 'partition', None) if archive else getattr(self.observer, 'observe_mapped_with_originals', None)), 'observer-interface')
        if archive and CHILD_CONTROL_PROJECTION_ENABLED:
            names={'comic_archive_repair_action.py':plan['provider']['sha256'],
                   'comic_archive_backup_action.py':plan['backup_provider']['sha256'],
                   'comic_archive_evidence_adapter.py':plan['producer']['sha256'],
                   'comic_archive_proof_producer.py':getattr(self.producer,'PRODUCER_SHA',None),
                   'comic_native_process_probe.py':getattr(self.producer,'PROBE_SHA',None),
                   'publication_native_configured_scope.py':getattr(self.producer,'SCOPE_SHA',None),
                   'comic_reader_backup.py':'137bf796546ffe5ebb899dd542705e0666cf1326aab71b62564b671fd237b606',
                   'comic_reader_backup_primitives.py':'5b3c1df6345af3fa551ee48a82711912e591a257ce0373082a53aff112e5b396',
                   'comic_reader_schema.py':'e711b3f4d3ec4b909ca4038f803ce0829950c28eb50623b8282901be3e21f7e7'}
            root=Path(self.source_ref['path']).parent
            need(all(digest(value) for value in names.values())
                 and getattr(self.producer,'ACTION_SHA',None)==plan['provider']['sha256']
                 and all(Path(plan[role]['path'])==root/name for role,name in
                         (('provider','comic_archive_repair_action.py'),('backup_provider','comic_archive_backup_action.py'),
                          ('producer','comic_archive_evidence_adapter.py'))),'archive-reviewed-source-graph')
            refs={}
            for name,pin in names.items():
                path=root/name
                for node,fact in parents(path).items():
                    need(node not in self.nodes or self.nodes[node]==fact,'archive-source-original-node');self.nodes[node]=fact
                stamp=tuple(nine(nfs_lstat(path)))
                need(str(path) not in self.files or self.files[str(path)]==stamp,'archive-source-original-file');self.files[str(path)]=stamp
                refs[name]=dict(path=str(path),sha256=pin,signature9=list(stamp))
            for value in refs.values():read(value)
            _ARCHIVE_SOURCE_GROUPS[self]=(refs,encode(refs))
        if plan.get('version') in (12,13):
            metadata=decode(read(WORKER_OBSERVATION_IMAGE_ORIGINAL))
            need(type(metadata) is list and len(metadata)==1 and metadata[0].get('Id')==WORKER_OBSERVATION_IMAGE
                 and metadata[0].get('Os')=='linux' and metadata[0].get('Architecture')=='amd64',
                 'worker-original-image-metadata')
            worker=plan['worker_observation'];sources=decode(read(worker['image_sources']))
            need(sources=={'/app/archive_terminal_observation.py':worker['source']['sha256']},'worker-exact-installed-source-map')
            helper=Path(__file__).with_name('comic_archive_worker_vectors.py');value={'path':str(helper),'signature9':list(nine(nfs_lstat(helper))),'sha256':WORKER_VECTORS_SHA}
            for node,fact in parents(helper).items():need(node not in self.nodes or self.nodes[node]==fact,'worker-helper-node-original');self.nodes[node]=fact
            need(str(helper) not in self.files or self.files[str(helper)]==tuple(value['signature9']),'worker-helper-original9');self.files[str(helper)]=tuple(value['signature9']);module=pinned_module(value);_WORKER_MODULES[self]=module
            _WORKER_FUNCTIONS[self]=(tuple((name,module.__dict__[name],module.__dict__[name].__code__) for name in ('need','encode','decode','digest','path','put','frame','pack','mapping','freeze','response')),module.Round,tuple(module.Round.__dict__.items()),module.Round.__init__.__code__,module.Round.accept.__code__)
        if configured is not None:
            need(CHILD_CONTROL_PROJECTION_ENABLED and type(configured) is dict and set(configured)=={'base_admission','admission','cohort','image_metadata'},'configured-overlay-finite-input')
            original=[]
            for key in ('base_admission','admission','cohort','image_metadata'):
                ref=configured[key]
                for node,value in parents(Path(ref['path'])).items():need(node not in self.nodes or self.nodes[node]==value,'configured-overlay-ancestor-conflict');self.nodes[node]=value
                need(ref['path'] not in self.files or self.files[ref['path']]==tuple(ref['signature9']),'configured-overlay-file-conflict');self.files[ref['path']]=tuple(ref['signature9'])
                read(ref);original.append((ref['path'],ref['sha256'],tuple(ref['signature9'])))
            base=read(configured['base_admission']);need(configured['base_admission']['sha256']==BASE_ADMISSION_SHA,'configured-overlay-reviewed-base')
            child_root=Path(self.mapping.child(self.op));parent_child=child_root/('control-'+hashlib.sha256(self.source_ref['path'].encode()).hexdigest()[:24])/Path(self.source_ref['path']).name
            expected=base.replace(b"PARENT_SOURCE = Path('/tmp/comic-komga-reader-preservation-parent-v1.py')",('PARENT_SOURCE = Path('+repr(str(parent_child))+')').encode(),1).replace(b'PARENT_SHA = None',('PARENT_SHA = '+repr(self.source_ref['sha256'])).encode(),1)
            need(expected!=base and read(configured['admission'])==expected and mapping.get('publication_reader_admission.py')==configured['admission']['sha256'],'configured-overlay-exact-approved-edits')
            cohort=decode(read(configured['cohort']));need(cohort['parent_sha256']==self.source_ref['sha256'] and cohort['modules']['publication_reader_admission']['sha256']==configured['admission']['sha256'] and cohort['runtime_acceptance'] is False and cohort['publication_acceptance'] is False,'configured-overlay-effective-cohort')
            image=decode(read(configured['image_metadata']))
            need(type(image) is list and len(image)==1 and type(image[0]) is dict and image[0].get('Id')==plan['selected_image'] and image[0].get('Os')=='linux' and image[0].get('Architecture')=='amd64' and type(image[0].get('Config')) is dict,'configured-selected-image-original')
            labels=image[0]['Config'].get('Labels')
            need(labels is None or type(labels) is dict and all(type(k) is str and type(v) is str for k,v in labels.items()),'configured-selected-image-label-shape')
            _CONFIGURED_IMAGE_LABELS[self]=tuple(sorted((labels or {}).items()));_CONFIGURED_IMAGE_SEALS[self]=_CONFIGURED_IMAGE_LABELS[self]
            _CONFIGURED_OVERLAYS[self]=tuple(original);_CONFIGURED_OVERLAY_SEALS[self]=tuple(original)
        if nfs_sources is not None:
            need(CHILD_CONTROL_PROJECTION_ENABLED and type(nfs_sources) is dict and set(nfs_sources)==set(NFS_HOST_SOURCE_PINS),'nfs-owning-finite-sources')
            refs={};raws={}
            for name,expected in NFS_HOST_SOURCE_PINS.items():
                ref=copy.deepcopy(nfs_sources[name]);need(ref['sha256']==expected and Path(ref['path']).name==name,'nfs-owning-reviewed-source')
                for node,value in parents(Path(ref['path'])).items():
                    need(node not in self.nodes or self.nodes[node]==value,'nfs-owning-original-node');self.nodes[node]=value
                need(ref['path'] not in self.files or self.files[ref['path']]==tuple(ref['signature9']),'nfs-owning-original-file');self.files[ref['path']]=tuple(ref['signature9'])
                raws[name]=read(ref);refs[name]=ref
            need(plan['nfs']['active_parent']['sha256']==NFS_ACTIVE_SOURCE_SHA,'nfs-owning-active-source')
            active=decode(read(plan['nfs']['active_input']))
            need(type(active) is dict and set(active)=={'version','kind','active_scope','parent_admission','probe_plan','operation_output','native_controls','effective_observer_review','source_cohort'} and type(active['version']) is int and active['version']==1 and active['kind']=='approved-active-nfs-owned-lifecycle','nfs-owning-active-input-schema')
            output=absolute(active['operation_output']);need(output!=self.op and self.op not in output.parents,'nfs-owning-distinct-original-output')
            # Owning active_scope/review/cohort/native_controls are path+SHA
            # references; probe_plan and parent_admission are inline plans.
            # Admit current original9 before the first read, never replace a
            # previously captured original path incarnation.
            for name in ('active_scope','effective_observer_review','source_cohort','native_controls'):
                value=active[name];need(type(value) is dict and set(value)=={'path','sha256'},'nfs-owning-nested-ref-shape')
                path=absolute(value['path'])
                for node,fact in parents(path).items():
                    need(node not in self.nodes or self.nodes[node]==fact,'nfs-owning-input-node');self.nodes[node]=fact
                stamp=tuple(nine(nfs_lstat(path)))
                need(str(path) not in self.files or self.files[str(path)]==stamp,'nfs-owning-input-file');self.files[str(path)]=stamp
            for name in ('active_scope','effective_observer_review','source_cohort','native_controls'):
                value=active[name];read(dict(value,signature9=list(self.files[value['path']])))
            # Complete finite SourceCohort file graph is sealed before any child.
            cref=active['source_cohort'];cohort=decode(read(dict(cref,signature9=list(self.files[cref['path']]))))
            need(type(cohort) is dict and type(cohort.get('sources')) is dict and type(cohort.get('logs')) is dict,'nfs-owning-cohort-original')
            original_scope=decode(read(dict(active['active_scope'],signature9=list(self.files[active['active_scope']['path']]))))
            need(type(original_scope.get('sources')) is dict,'nfs-owning-scope-source-refs')
            public_sources=[*cohort['sources'].values(),cohort['parent']]
            private_facts=[*cohort['logs'].values(),cohort['receipt'],*original_scope['sources'].values()]
            nested=[*public_sources,*private_facts]
            for value in nested:
                need(type(value) is dict and set(value)=={'path','sha256'},'nfs-owning-cohort-ref-shape');path=absolute(value['path'])
                for node,fact in parents(path).items():
                    need(node not in self.nodes or self.nodes[node]==fact,'nfs-owning-cohort-node');self.nodes[node]=fact
                stamp=tuple(nine(nfs_lstat(path)));need(str(path) not in self.files or self.files[str(path)]==stamp,'nfs-owning-cohort-file');self.files[str(path)]=stamp
            for value in public_sources:read(dict(value,signature9=list(self.files[value['path']])),private=False)
            for value in private_facts:
                full=dict(value,signature9=list(self.files[value['path']]))
                if value==cohort['logs'].get('stderr') and full['signature9'][2]==0:
                    read_cohort_stderr(dict(cref,signature9=list(self.files[cref['path']])),full)
                else:read(full)
            # The child sends no endpoint/route/config selector. Seal the one
            # original approved query plan and its private configuration now.
            query_ref=original_scope['sources']['current_komga_libraries']
            query=decode(read(dict(query_ref,signature9=list(self.files[query_ref['path']]))))
            need(type(query) is dict and set(query)=={'version','kind','configuration','expected_base_url'}
                 and type(query['version']) is int and query['version']==1
                 and query['kind']=='approved-active-komga-library-query','nfs-library-original-query-plan')
            configuration=query['configuration']
            need(type(configuration) is dict and set(configuration)=={'path','sha256'} and digest(configuration['sha256']),
                 'nfs-library-original-configuration-ref')
            configuration_path=absolute(configuration['path'])
            for node,value in parents(configuration_path).items():
                need(node not in self.nodes or self.nodes[node]==value,'nfs-library-original-config-node');self.nodes[node]=value
            configuration9=tuple(nine(nfs_lstat(configuration_path)))
            need(str(configuration_path) not in self.files or self.files[str(configuration_path)]==configuration9,
                 'nfs-library-original-config9');self.files[str(configuration_path)]=configuration9
            configuration_ref=dict(configuration,signature9=list(configuration9))
            cfg=decode(read(configuration_ref));base,key=cfg['komga']['url'],cfg['komga']['api_key']
            import urllib.parse
            parsed=urllib.parse.urlsplit(base)
            need(base==query['expected_base_url'] and parsed.scheme in ('http','https') and parsed.netloc
                 and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment
                 and type(key) is str and key and key!='REPLACE_ME','nfs-library-sealed-private-endpoint')
            query_module=pinned_module(plan['nfs']['active_parent'])
            query_functions=tuple((name,getattr(query_module,name),getattr(query_module,name).__code__)
                                  for name in ('library_documents','checked_library_user','checked_library_documents','map_library_documents','encode','digest'))
            lock=Path(self.mapping.host(plan['native']['data']))/'media-writer/writer-v1.lock'
            for node,value in parents(lock).items():
                need(node not in self.nodes or self.nodes[node]==value,'nfs-library-original-lock-node');self.nodes[node]=value
            lock9=tuple(nine(nfs_lstat(lock)))
            need(stat.S_ISREG(lock9[5]) and stat.S_IMODE(lock9[5])==0o600 and lock9[6]==1000 and lock9[8]==1,
                 'nfs-library-original-lock-type')
            need(str(lock) not in self.files or self.files[str(lock)]==lock9,'nfs-library-original-lock9');self.files[str(lock)]=lock9
            lock_ref=dict(path=str(lock),signature9=list(lock9))
            _NFS_LIBRARY_QUERIES[self]=(encode(query),encode(configuration_ref),query_module,query_functions,encode(lock_ref),query_module.RefuseRedirect,query_module.RefuseRedirect.redirect_request.__code__)

            need(type(active['probe_plan']) is dict and type(active['parent_admission']) is dict,'nfs-owning-inline-plans')
            probe=copy.deepcopy(active['probe_plan'])
            roots=tuple(original_scope['forbidden_roots']);need(1<=len(roots)<=32 and len(roots)==len(set(roots)),'nfs-owning-data-roots')
            grandparent=str(Path(active['parent_admission']['path']).parent)
            for path in (*roots,grandparent):absolute(path)
            _NFS_DATA_ROOTS[self]=(*roots,grandparent)
            self.nfs_effective_originals(active,roots)
            need(type(nfs_intents) is dict and set(nfs_intents)=={'path','sha256','signature9'},'nfs-owning-original-intents-required')
            intent=copy.deepcopy(nfs_intents)
            for node,fact in parents(Path(intent['path'])).items():
                need(node not in self.nodes or self.nodes[node]==fact,'nfs-owning-intents-node');self.nodes[node]=fact
            need(intent['path'] not in self.files or self.files[intent['path']]==tuple(intent['signature9']),'nfs-owning-intents-file');self.files[intent['path']]=tuple(intent['signature9']);read(intent)
            refs['engine_intents']=intent
            _NFS_SOURCE_CONTEXTS[self]=(refs,raws,encode(active),encode(probe),str(output))
            _NFS_SOURCE_SEALS[self]=encode(dict(refs=refs,raw_sha={name:hashlib.sha256(raw).hexdigest() for name,raw in raws.items()},active=active,probe=probe,output=str(output),effective_absences=decode(_NFS_EFFECTIVE_ABSENCES[self])))
        self.baselines = {}
        for key in ('reader', 'held_native', 'held_worker'):
            expected = plan[key]
            need(set(expected) == {'id', 'profile'}, 'container-plan-shape')
            row = self.inspect(expected['id'])
            need(static(row) == expected['profile'], 'fresh-container-profile')
            self.baselines[key] = row
        if self in _ARCHIVE_COMMON_ROOTS:
            geometry=_ARCHIVE_COMMON_ROOTS[self][1];common=Path(geometry['common_root']['path']);library=Path(geometry['library']['path'])
            for observed in self.baselines.values():
                for mount in observed['Mounts']:
                    if mount['Type']!='bind':continue
                    source=Path(mount['Source'])
                    need((geometry['version']==3 and (source==common or common in source.parents)) or source==library or not(source==common or common in source.parents or source in common.parents),'archive-common-original-role-overlap')
            check_common_root(_ARCHIVE_COMMON_ROOTS[self])
        reader = self.baselines['reader']
        need(reader['State']['Running'] is True and reader['State']['Paused'] is False,
             'reader-compatible-initial-runtime')
        if plan.get('version') in (12,13):need(self.baselines['held_worker']['Image']==WORKER_OBSERVATION_IMAGE,'worker-reviewed-image-mismatch')
        worker = self.baselines['held_worker']['State']
        need(worker['Status'] == 'created' and worker['Running'] is False and worker['Pid'] == 0,
             'worker-must-stay-created')
        # A running native daemon's explicit held publication state/process is
        # proven only by the required fresh producer, never by container health.
        if CHILD_CONTROL_PROJECTION_ENABLED:
            control_path=Path(__file__).with_name('comic_child_control_projection.py')
            for node,value in parents(control_path).items():
                need(node not in self.nodes or self.nodes[node]==value,'configured-projection-original-node');self.nodes[node]=value
            control_ref=dict(path=str(control_path),sha256=CHILD_CONTROL_SOURCE_SHA,signature9=nine(nfs_lstat(control_path)))
            need(str(control_path) not in self.files or self.files[str(control_path)]==tuple(control_ref['signature9']),'configured-projection-original9')
            read(control_ref);self.files[str(control_path)]=tuple(control_ref['signature9'])
        self.core = encode(dict(plan=self.plan, files=self.files, nodes=self.nodes,
                                source=self.source_ref, input=self.plan_ref, engine=id(self.engine),
                                thread=self.thread, deadline=self.deadline))
        final(dict(self.files), dict(self.nodes), ())
        _CORES[self] = self.core; _GENERATED[self] = encode(self.generated); _PHASES[self] = {}
        self.op.mkdir(mode=0o700); self.op_fact = tuple(five(nfs_lstat(self.op))); self.sync(self.op.parent)
        self.emit('intent.json', dict(version=2, nonce=plan['nonce'], automatic_replay=False,
                                      publication_acceptance=False))
        if CHILD_CONTROL_PROJECTION_ENABLED:
            need(os.geteuid()==0 and digest(CHILD_CONTROL_SOURCE_SHA) and self in _CONFIGURED_OVERLAYS,'configured-child-projection')
            control_path=Path(__file__).with_name('comic_child_control_projection.py')
            control_ref=dict(path=str(control_path),sha256=CHILD_CONTROL_SOURCE_SHA,signature9=nine(nfs_lstat(control_path)))
            module=pinned_module(control_ref)
            child_root=Path(self.mapping.child(self.op))
            tree=module.Tree(self.op.with_name(self.op.name+'-child'),child_root,self.op,self.read_child_original,owner_reads=self.owner_reads)
            _CHILD_TREES[self]=tree;self.mapping.owner=self
            _OUTPUT_NODES.setdefault(self,{})[str(tree.root)]=tuple(five(nfs_lstat(tree.root)))
        else:
            need(os.geteuid()!=0,'root-child-projection-default-disabled')


    def read_child_original(self,ref,*,private=True):
        need(type(private) is bool,'child-original-private-policy')
        if not private:
            # Tree's explicit source-policy flag is not an arbitrary public read.
            # Rejoin only the original source roles authenticated by this Parent.
            need(self in _NFS_SOURCE_CONTEXTS,'child-original-public-unconfigured')
            _,_,active,_,_=_NFS_SOURCE_CONTEXTS[self];data=decode(active)
            cohort_ref=data['source_cohort'];effective_ref=data['effective_observer_review']
            cohort=decode(read(dict(cohort_ref,signature9=list(self.files[cohort_ref['path']]))))
            review=decode(read(dict(effective_ref,signature9=list(self.files[effective_ref['path']]))))
            need(type(review) is dict and set(review)=={'producer','parent_source','report','ack','runtime','acceptance','parent_ack'},'nfs-effective-seven-roles')
            sources=[*cohort['sources'].values(),cohort['parent'],review['producer'],review['parent_source']]
            need(type(ref) is dict and set(ref)=={'path','sha256','signature9'}
                 and tuple(ref['signature9'])==self.files.get(ref['path'])
                 and any(ref['path']==value['path'] and ref['sha256']==value['sha256'] for value in sources),
                 'child-original-public-source-role')
            return read(ref,private=False)
        if (type(ref) is dict and type(ref.get('signature9')) in (list,tuple)
                and len(ref['signature9'])==9 and ref['signature9'][2]==0
                and self in _NFS_SOURCE_CONTEXTS):
            _,_,active,_,_=_NFS_SOURCE_CONTEXTS[self];data=decode(active);cohort_ref=data['source_cohort']
            return read_cohort_stderr(dict(cohort_ref,signature9=list(self.files[cohort_ref['path']])),ref)
        # Only these exact already-authenticated retained-owner roles differ
        # from ordinary Root controls. The generic Tree contract stays strict.
        if self.plan.get('version')==13 and self.plan.get('action')=='archive-one':
            request=decode(read(self.plan['producer_inputs']['archive_request']))
            if request.get('version')==3:
                action=pinned_module(self.plan['provider']);action.owner_request(request)
                if any(ref==request['fixture_transition'][role] for role in ('bootstrap','catalog')):
                    return read(ref,private=False)
        return read(ref)

    def left(self, _profile_guard=none_network_profile_contract, _profile_code=none_network_profile_contract.__code__):
        binding=LifecycleParent.left.__defaults__
        need(_profile_guard is binding[0] and _profile_code is binding[1], 'none-network-original-profile-binding')
        need(_profile_guard.__code__ is _profile_code, 'none-network-original-profile-contract')
        _profile_guard()
        owner_root_guard()
        need(threading.get_ident() == self.thread and time.monotonic() < self.deadline, 'parent-lifetime')
        need(encode(dict(plan=self.plan, files=self.files, nodes=self.nodes,
                         source=self.source_ref, input=self.plan_ref, engine=id(self.engine),
                                thread=self.thread, deadline=self.deadline)) == _CORES.get(self), 'original-parent-core')
        need(str(self.op) == self.plan['operation'] and encode(self.generated) == _GENERATED.get(self), 'parent-output-core')
        if self in _CHILD_TREES:
            need(self.mapping.owner is self,'original-child-mapping-owner');_CHILD_TREES[self].check()
            need(_CONFIGURED_OVERLAYS.get(self)==_CONFIGURED_OVERLAY_SEALS.get(self),'configured-overlay-original-seal')
            need(_CONFIGURED_IMAGE_LABELS.get(self)==_CONFIGURED_IMAGE_SEALS.get(self),'configured-image-original-seal')
            for path,sha,stamp in _CONFIGURED_OVERLAY_SEALS[self]:read(dict(path=path,sha256=sha,signature9=list(stamp)))
        if self in _NFS_OUTPUT_PAIRS:
            original,physical,virtual,stamp=_NFS_OUTPUT_PAIRS[self];tree=_CHILD_TREES[self]
            need(original==_NFS_SOURCE_CONTEXTS[self][4] and physical==str(tree.root/'nfs'/'active-output') and virtual==str(tree.child_root/'nfs'/'active-output'),'nfs-active-output-original-pair')
            z=nfs_lstat(Path(physical).parent)
            if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=stamp:raise Held('nfs-active-output-original-parent5')
        if self in _NFS_SOURCE_CONTEXTS:
            refs,raws,active,probe,output=_NFS_SOURCE_CONTEXTS[self]
            need(encode(dict(refs=refs,raw_sha={name:hashlib.sha256(raw).hexdigest() for name,raw in raws.items()},active=decode(active),probe=decode(probe),output=output,effective_absences=decode(_NFS_EFFECTIVE_ABSENCES[self])))==_NFS_SOURCE_SEALS.get(self),'nfs-owning-source-context-seal')
            for ref in refs.values():read(ref)
        if self in _NFS_EFFECTIVE_ABSENCES:
            need(all(nfs_absent(path) for path in decode(_NFS_EFFECTIVE_ABSENCES[self])),'nfs-effective-original-absence')
        if self in _ARCHIVE_SOURCE_GROUPS:
            refs,tape=_ARCHIVE_SOURCE_GROUPS[self]
            need(encode(refs)==tape,'archive-source-original-graph')
            for ref in refs.values():read(ref)
        self.check_archive_retention()
        if self in _ARCHIVE_COMMON_ROOTS:
            need(_ARCHIVE_COMMON_ROOTS[self][1]==self.plan['publication_geometry'],'archive-common-original-plan-binding');check_common_root(_ARCHIVE_COMMON_ROOTS[self])
        return max(0.001, self.deadline - time.monotonic())

    def admit_archive_retention(self,handoff):
        self.left();need(os.geteuid()==0 and self.plan.get('action')=='archive-one'
             and self in _CHILD_TREES and self not in _ARCHIVE_RETENTION,'archive-retention-configured-original-parent')
        module=_NFS_ADAPTERS.get(self)
        need(module is not None and type(handoff) is module.StoppedNFSHandoff
             and handoff.owner is self and module._STOPPED_HANDOFFS.get(handoff) is not None
             and module._REG.get(self,{}).get('canary') is handoff,'archive-retention-owning-stopped-handoff')
        handoff.close()
        ref=self.plan['producer_inputs']['archive_scopes'];scopes=decode(read(ref))
        path=absolute(scopes['retention_root'])
        # Root-owned default scopes retain their existing path and owner checks.
        if nfs_lstat(path).st_uid==os.geteuid():return
        library=self.mapping.host(self.plan['native']['roots'][0])
        row=retention_original(str(path),library,handoff.device)
        protected=[self.mapping.host(self.plan['native']['data']),*[self.mapping.host(r) for r in self.plan['native']['roots']],scopes['scratch']]
        protected.extend(m['Source'] for r in self.baselines.values() for m in r['Mounts'] if m['Type']=='bind')
        need(all(not (path==Path(root) or path in Path(root).parents or Path(root) in path.parents) for root in protected),'archive-retention-outside-original-role-binds')
        request=decode(read(self.plan['producer_inputs']['archive_request']));allowed='adopt-'+request['operation_id']
        _ARCHIVE_RETENTION[self]=(row,handoff,tuple(sorted(protected)),allowed,(ref['path'],ref['sha256'],tuple(ref['signature9'])))
        self.check_archive_retention();self.left()

    def check_archive_retention(self):
        value=_ARCHIVE_RETENTION.get(self)
        if value is None:return
        row,handoff,protected,allowed,ref=value
        module=_NFS_ADAPTERS.get(self)
        need(module is not None and type(handoff) is module.StoppedNFSHandoff and handoff.owner is self
             and module._STOPPED_HANDOFFS.get(handoff) is not None,'archive-retention-original-handoff-registry')
        path,original,library,source,nodes=row
        current=tuple(nine(nfs_lstat(path)));active=_ARCHIVE_RETENTION_ACTIVE.get(self)
        need(current[:2]+current[5:8]==original[:2]+original[5:8]
             and tuple(five(nfs_lstat(library)))==source,'archive-retention-original-directory5')
        for node,fact in nodes:
            need(tuple(five(nfs_lstat(node)))==tuple(fact),'archive-retention-original-ancestor5')
        names=tuple(sorted(nfs_names(path)))
        if active is None:
            need(current==original and not names,'archive-retention-before-execute-original9')
        else:
            need(active is value and names in ((),(allowed,)),'archive-retention-finite-owned-transition')
            if names:
                z=nfs_lstat(Path(path)/allowed)
                need(stat.S_ISDIR(z.st_mode) and stat.S_IMODE(z.st_mode)==0o700 and z.st_uid==1000 and z.st_dev==original[0],'archive-retention-owned-adoption-directory')
        read(dict(path=ref[0],sha256=ref[1],signature9=list(ref[2])))
        need(_ARCHIVE_RETENTION.get(self) is value and _ARCHIVE_RETENTION_ACTIVE.get(self) is active,'archive-retention-original-row')
        need(tuple(sorted(nfs_names(path)))==names,'archive-retention-final-original-namespace')
        need(tuple(five(nfs_lstat(library)))==source,'archive-retention-final-library5')
        for node,fact in nodes:
            need(tuple(five(nfs_lstat(node)))==tuple(fact),'archive-retention-final-ancestor5')
        expected=current if active is None else current[:2]+current[5:8]
        now=tuple(nine(nfs_lstat(path)))
        need((now if active is None else now[:2]+now[5:8])==expected,'archive-retention-final-original-directory')

    def archive_retention_original(self,path):
        value=_ARCHIVE_RETENTION.get(self);active=_ARCHIVE_RETENTION_ACTIVE.get(self)
        need(value is not None and str(path)==value[0][0],'archive-retention-original-scope-unbound')
        row=value[0];current=tuple(nine(nfs_lstat(row[0])))
        # Current metadata is a distinct observation, captured before callbacks;
        # the original full9 remains immutable across the owned execute window.
        self.left();self.check_archive_retention()
        need(_ARCHIVE_RETENTION.get(self) is value and _ARCHIVE_RETENTION_ACTIVE.get(self) is active
             and (active is None or active is value),'archive-retention-original-descriptor-phase')
        need(tuple(nine(nfs_lstat(row[0])))==current,'archive-retention-descriptor-original-current9')
        return dict(path=row[0],signature9=list(current),original_signature9=list(row[1]),device=row[1][0],owner=1000,
                    phase='initial' if active is None else 'execute-owned')

    def nfs_host_modules(self, _profile_guard=none_network_profile_contract, _profile_code=none_network_profile_contract.__code__):
        binding=LifecycleParent.nfs_host_modules.__defaults__
        need(_profile_guard is binding[0] and _profile_code is binding[1], 'none-network-original-profile-binding')
        need(_profile_guard.__code__ is _profile_code, 'none-network-original-profile-contract')
        _profile_guard()
        self.left();need(self in _NFS_SOURCE_CONTEXTS,'nfs-owning-default-unconfigured')
        refs,raws,_,_,_=_NFS_SOURCE_CONTEXTS[self]
        if self in _NFS_HOST_MODULES:
            modules=_NFS_HOST_MODULES[self];original=_NFS_HOST_MODULE_SEALS[self]
            need(tuple((name,module) for name,module in modules.items())==original[0],'nfs-host-original-module-table')
            for name,module,key,functions in original[1]:
                need(sys.modules.get(key) is module and module.__file__==refs[name]['path'],'nfs-host-original-module-origin')
                for parent,attribute,value,code,defaults,kwdefaults in functions:
                    need(getattr(parent,attribute,None) is value and getattr(value,'__code__',None) is code and getattr(value,'__defaults__',None) is defaults and getattr(value,'__kwdefaults__',None) is kwdefaults,'nfs-host-original-callable')
            return modules
        refs,raws,_,_,_=_NFS_SOURCE_CONTEXTS[self];modules={}
        # Production host-only imports consume the checked detached buffers.
        # No SDK names, preexisting module replacement or origin patching.
        for name in ('comic_negative_nfs_active_lifecycle.py','comic_nfs_host_engine.py','comic_nfs_host_lease.py','comic_nfs_lease_session.py','comic_nfs_host_probe.py','comic_nfs_parent_session.py','comic_nfs_child_input_projection.py'):
            key=name[:-3];need(key not in sys.modules,'nfs-host-module-existing-refused')
            spec=importlib.util.spec_from_loader(key,loader=None);module=importlib.util.module_from_spec(spec);module.__file__=refs[name]['path']
            exec(compile(raws[name],module.__file__,'exec'),module.__dict__)
            sys.modules[key]=module;modules[name]=module
        seals=[]
        for name,module in modules.items():
            functions=[]
            for attribute,value in tuple(module.__dict__.items()):
                if callable(value) and getattr(value,'__module__',None)==module.__name__:
                    functions.append((module,attribute,value,getattr(value,'__code__',None),getattr(value,'__defaults__',None),getattr(value,'__kwdefaults__',None)))
                    if isinstance(value,type):
                        for member,method in tuple(value.__dict__.items()):
                            if hasattr(method,'__code__'):functions.append((value,member,method,method.__code__,method.__defaults__,method.__kwdefaults__))
            seals.append((name,module,name[:-3],tuple(functions)))
        self.left();_NFS_HOST_MODULES[self]=modules;_NFS_HOST_MODULE_SEALS[self]=(tuple(modules.items()),tuple(seals));return modules

    def nfs_effective_originals(self,active,roots):
        # Seal the exact seven-role document and every original before child
        # projection. Embedded factual documents are never rewritten/re-signed.
        roles=('producer','parent_source','report','ack','runtime','acceptance','parent_ack')
        ref=active['effective_observer_review']
        review=decode(read(dict(ref,signature9=list(self.files[ref['path']]))))
        need(type(review) is dict and set(review)==set(roles),'nfs-effective-seven-roles')
        def retain(value,private=True):
            need(type(value) is dict and set(value)=={'path','sha256'},'nfs-effective-original-ref')
            path=absolute(value['path'])
            for node,fact in parents(path).items():
                need(node not in self.nodes or self.nodes[node]==fact,'nfs-effective-original-node');self.nodes[node]=fact
            stamp=tuple(nine(nfs_lstat(path)))
            need(str(path) not in self.files or self.files[str(path)]==stamp,'nfs-effective-original-file');self.files[str(path)]=stamp
            return read(dict(value,signature9=list(stamp)),private=private)
        raws={role:retain(review[role],private=role not in ('producer','parent_source')) for role in roles}
        report=decode(raws['report'])
        need(type(report) is dict and type(report.get('config_files')) is dict and type(report.get('absent_config_files')) is list,'nfs-effective-original-report')
        need(type(report.get('scopes')) is dict and type(report.get('optional_absent_scopes')) is dict,'nfs-effective-original-scope')
        declared=_NFS_DATA_ROOTS.get(self)
        need(type(declared) is tuple and list(declared[:-1])==list(roots),'nfs-effective-same-path-protected-mount')
        def protected(value):
            path=absolute(value)
            need(any(path==Path(root) or Path(root) in path.parents for root in roots),'nfs-effective-protected-original-path')
            return path
        for value in report['scopes'].values():protected(value['host_path'])
        for rawpath,value in report['config_files'].items():
            path=protected(rawpath);need(type(value) is dict and set(value)=={'sha256','signature9'},'nfs-effective-config-ref')
            need(tuple(value['signature9'])==tuple(nine(nfs_lstat(path))),'nfs-effective-config-original9')
            retain(dict(path=str(path),sha256=value['sha256']),private=False)
        absent=tuple(sorted(set(report['absent_config_files'])|set(report['optional_absent_scopes'])))
        for value in absent:
            path=protected(value);need(nfs_absent(path),'nfs-effective-original-absence')
            for node,fact in parents(path).items():
                need(node not in self.nodes or self.nodes[node]==fact,'nfs-effective-absence-node');self.nodes[node]=fact
        need(self not in _NFS_EFFECTIVE_ABSENCES,'nfs-effective-once-only')
        _NFS_EFFECTIVE_ABSENCES[self]=encode(absent)
        # Close original hash/identity vectors after all document callbacks.
        for role in roles:read(dict(review[role],signature9=list(self.files[review[role]['path']])),private=role not in ('producer','parent_source'))
        final(self.files,self.nodes,absent)

    def nfs_child_ref(self,ref):
        self.left();need(self in _NFS_SOURCE_CONTEXTS,'nfs-owning-default-unconfigured')
        refs,_,active,_,_=_NFS_SOURCE_CONTEXTS[self];data=decode(active)
        cohort_ref=data['source_cohort'];cohort=decode(read(dict(cohort_ref,signature9=list(self.files[cohort_ref['path']]))))
        scope_ref=data['active_scope'];scope=decode(read(dict(scope_ref,signature9=list(self.files[scope_ref['path']]))))
        named=[*refs.values(),self.plan_ref,self.source_ref,self.plan['nfs']['active_parent'],self.plan['nfs']['active_input'],*cohort['sources'].values(),*cohort['logs'].values(),cohort['parent'],cohort['receipt'],*scope['sources'].values(),*[data[k] for k in ('active_scope','effective_observer_review','source_cohort','native_controls')]]
        effective=data['effective_observer_review'];review=decode(read(dict(effective,signature9=list(self.files[effective['path']]))))
        need(type(review) is dict and set(review)=={'producer','parent_source','report','ack','runtime','acceptance','parent_ack'},'nfs-effective-seven-roles')
        named.extend(review.values())
        original_paths={v['path'] for v in named}
        generated_names={'nfs-uid-child.py','nfs-cohort-receipt-input.json','nfs-effective-review-input.json','nfs-cohort-input.json','nfs-scope-input.json','nfs-active-input.json','nfs-roles-bootstrap-input.json','nfs-packet-input.json'}
        need(ref['path'] in original_paths and tuple(ref['signature9'])==self.files.get(ref['path']) or Path(ref['path']).parent==self.op and Path(ref['path']).name in generated_names and self.generated.get(ref['path'])==ref,'nfs-only-declared-control-origin')
        public_sources=[*cohort['sources'].values(),cohort['parent'],review['producer'],review['parent_source']]
        public=any(ref['path']==value['path'] and ref['sha256']==value['sha256'] for value in public_sources)
        tree=_CHILD_TREES[self];tree.reserve_nfs_control(ref,public=public);result=tree.projected(ref);self.left();return result

    def nfs_child_refs(self,values,_left=left,_left_code=left.__code__,_left_defaults=left.__defaults__):
        # A finite projection transaction, never a cache across calls.
        need(type(values) in (list,tuple) and 1<=len(values)<=48,'nfs-input-vector-bound')
        frozen=[];seen={}
        for value in values:
            need(type(value) is dict and set(value)=={'path','sha256','signature9'}
                 and type(value['path']) is str and type(value['sha256']) is str
                 and re.fullmatch('[a-f0-9]{64}',value['sha256']) is not None
                 and type(value['signature9']) is list and len(value['signature9'])==9
                 and all(type(v) is int for v in value['signature9']),'nfs-input-vector-ref')
            row=(value['path'],value['sha256'],tuple(value['signature9']))
            need(row[0] not in seen or seen[row[0]]==row,'nfs-input-vector-conflict')
            seen[row[0]]=row;frozen.append(copy.deepcopy(value))
        tape=encode(values);kind=LifecycleParent;owner=self
        registries={name:globals()[name] for name in ('_CORES','_GENERATED','_CHILD_TREES','_NFS_SOURCE_CONTEXTS','_NFS_SOURCE_SEALS','_NFS_EFFECTIVE_ABSENCES')}
        entries={name:table.get(self) for name,table in registries.items()}
        context=entries['_NFS_SOURCE_CONTEXTS'];tree=entries['_CHILD_TREES']
        need(type(context) is tuple and len(context)==5 and tree is not None,'nfs-input-vector-configured')
        tree_kind=type(tree);methods=tuple((name,method,method.__code__,method.__defaults__,method.__kwdefaults__)
            for name,method in tree_kind.__dict__.items() if hasattr(method,'__code__'))
        tree_globals=tree_kind.check.__globals__;seals=tree_globals['_SEALS']
        old_state=(tree.identity,tree.nodes,tree.directories,tree.pairs,tree.outputs,tree.scopes,tree.nfs_controls)
        identity=(tree.root,tree.child_root,tree.original_operation,tree.identity)
        refs_tape=encode(context[0]);raw_rows=tuple(context[1].items())
        def binding():
            need(type(owner) is kind and LifecycleParent is kind and kind.left is _left
                 and getattr(owner.left,'__self__',None) is owner and getattr(owner.left,'__func__',None) is _left
                 and _left.__code__ is _left_code and _left.__defaults__ is _left_defaults
                 and all(globals().get(name) is table and table.get(owner) is entries[name] for name,table in registries.items())
                 and tree_globals.get('_SEALS') is seals and type(tree) is tree_kind
                 and (tree.root,tree.child_root,tree.original_operation,tree.identity)==identity,
                 'nfs-input-vector-original-binding')
            for name,method,code,defaults,kwdefaults in methods:
                need(getattr(tree_kind,name,None) is method and getattr(getattr(tree,name,None),'__func__',None) is method
                     and method.__code__ is code and method.__defaults__ is defaults and method.__kwdefaults__ is kwdefaults,
                     'nfs-input-vector-original-tree-code')
            need(encode(values)==tape,'nfs-input-vector-request-changed')
            need(encode(dict(plan=owner.plan,files=owner.files,nodes=owner.nodes,
                             source=owner.source_ref,input=owner.plan_ref,engine=id(owner.engine),
                             thread=owner.thread,deadline=owner.deadline))==entries['_CORES']
                 and encode(owner.generated)==entries['_GENERATED']
                 and encode(context[0])==refs_tape and tuple(context[1].items())==raw_rows,
                 'nfs-input-vector-original-logical-state')
        binding();_left(self);binding()
        refs,_,active,_,_=context;data=decode(active)
        policy_refs=[dict(data[name],signature9=list(self.files[data[name]['path']]))
                     for name in ('source_cohort','active_scope','effective_observer_review')]
        policy_raws=[read(ref) for ref in policy_refs]
        cohort,scope,review=map(decode,policy_raws)
        need(type(review) is dict and set(review)=={'producer','parent_source','report','ack','runtime','acceptance','parent_ack'},'nfs-effective-seven-roles')
        named=[*refs.values(),self.plan_ref,self.source_ref,self.plan['nfs']['active_parent'],self.plan['nfs']['active_input'],
               *cohort['sources'].values(),*cohort['logs'].values(),cohort['parent'],cohort['receipt'],*scope['sources'].values(),
               *[data[k] for k in ('active_scope','effective_observer_review','source_cohort','native_controls')],*review.values()]
        paths={ref['path'] for ref in named}
        public_sources=[*cohort['sources'].values(),cohort['parent'],review['producer'],review['parent_source']]
        policies=[]
        for ref in frozen:
            need(ref['path'] in paths and tuple(ref['signature9'])==self.files.get(ref['path']),'nfs-only-declared-control-origin')
            policies.append(any(ref['path']==v['path'] and ref['sha256']==v['sha256'] for v in public_sources))
        result=[]
        for ref,public in zip(frozen,policies):
            binding();tree.reserve_nfs_control(ref,public=public);binding()
            result.append(tree.projected(ref));binding()
        for ref,raw in zip(policy_refs,policy_raws):need(read(ref)==raw,'nfs-input-vector-original-policy')
        for ref,child in zip(frozen,result):
            need(child==tree.projected(ref),'nfs-input-vector-exact-result')
        tree.check();binding();_left(self);binding()
        current=(tree.identity,tree.nodes,tree.directories,tree.pairs,tree.outputs,tree.scopes,tree.nfs_controls)
        need(current[:2]==old_state[:2] and current[4:6]==old_state[4:6]
             and all(current[i][:len(old_state[i])]==old_state[i] for i in (2,3,6)),
             'nfs-input-vector-retained-ledgers')
        requested={(ref['path'],ref['sha256'],tuple(ref['signature9'])):public for ref,public in zip(frozen,policies)}
        expected_pairs={(ref['path'],ref['sha256'],tuple(ref['signature9'])):
                        (str(tree.root/Path(child['path']).relative_to(tree.child_root)),child['sha256'],tuple(child['signature9']))
                        for ref,child in zip(frozen,result)}
        added_pairs=current[3][len(old_state[3]):]
        pair_parents={str(Path(row[1][0]).parent) for row in added_pairs}
        need(all(row[0] in expected_pairs and row[1]==expected_pairs[row[0]] for row in added_pairs)
             and all(original in requested and requested[original] is public for original,public in current[6][len(old_state[6]):])
             and all(path in pair_parents for path,_ in current[2][len(old_state[2]):])
             and len({row[0] for row in current[3]})==len(current[3])
             and len({row[0] for row in current[6]})==len(current[6]),'nfs-input-vector-requested-ledgers')
        return result

    def prepare_nfs_inputs(self,_project=nfs_child_refs,_project_code=nfs_child_refs.__code__,_project_defaults=nfs_child_refs.__defaults__,
                           _modules=nfs_host_modules,_modules_code=nfs_host_modules.__code__,_modules_defaults=nfs_host_modules.__defaults__):
        kind=LifecycleParent;owner=self
        def binding():
            need(type(owner) is kind and LifecycleParent is kind
                 and kind.nfs_child_refs is _project and getattr(owner.nfs_child_refs,'__func__',None) is _project
                 and _project.__code__ is _project_code and _project.__defaults__ is _project_defaults
                 and kind.nfs_host_modules is _modules and getattr(owner.nfs_host_modules,'__func__',None) is _modules
                 and _modules.__code__ is _modules_code and _modules.__defaults__ is _modules_defaults,
                 'nfs-input-original-projector')
        def project(values):
            binding();result=_project(owner,values);_modules(owner);binding();return result
        binding()
        self.left();need(self in _NFS_SOURCE_CONTEXTS and self in _CHILD_TREES,'nfs-owning-default-unconfigured')
        modules=_modules(self);binding();producer=modules['comic_nfs_child_input_projection.py'].Inputs(self)
        if self not in _NFS_OUTPUT_PAIRS:
            _,_,active,_,_=_NFS_SOURCE_CONTEXTS[self];original_output=decode(active)['operation_output'];tree=_CHILD_TREES[self];phase=tree.phase('nfs');physical=phase/'active-output';virtual=str(tree.child_root/'nfs'/'active-output')
            need(nfs_absent(physical),'nfs-active-output-exclusive');_NFS_OUTPUT_PAIRS[self]=(original_output,str(physical),virtual,tuple(five(nfs_lstat(phase))))
        original=self.plan['nfs']['active_input'];two=dict(path=original['path'],sha256=original['sha256'])
        projected=producer.outer(two,_project=project);original=producer.emitted[(projected['path'],projected['sha256'])]
        result=self.nfs_child_ref(original);_modules(self);binding();return result

    def prepare_nfs_child_source(self):
        self.left();need(self in _NFS_SOURCE_CONTEXTS,'nfs-owning-default-unconfigured')
        refs,raws,_,_,_=_NFS_SOURCE_CONTEXTS[self];result=raws['comic_nfs_uid_child.py']
        # The reviewed child pins the active Parent and lease session itself
        # (SOURCE-TRUST.md); the operation copy is byte-identical.
        need(hashlib.sha256(result).hexdigest()==NFS_HOST_SOURCE_PINS['comic_nfs_uid_child.py'],'nfs-child-reviewed-source')
        path=self.op/'nfs-uid-child.py';directory=os.open(self.op,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            need(tuple(five(os.fstat(directory)))==self.op_fact,'nfs-child-source-parent-original5')
            fd=os.open(path.name,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=directory)
            try:
                born=tuple(nine(os.fstat(fd)));need(stat.S_ISREG(born[5]) and stat.S_IMODE(born[5])==0o600 and born[6:]==(0,0,1),'nfs-child-source-creator')
                offset=0
                while offset<len(result):
                    count=os.write(fd,result[offset:]);need(count>0,'nfs-child-source-short');offset+=count
                os.fsync(fd);original=tuple(nine(os.fstat(fd)));need(original[:2]==born[:2] and original[5:]==born[5:] and original[2]==len(result),'nfs-child-source-own-write')
                os.lseek(fd,0,0);need(os.read(fd,len(result)+1)==result and tuple(nine(os.fstat(fd)))==original,'nfs-child-source-readback')
            finally:os.close(fd)
            os.fsync(directory)
        finally:os.close(directory)
        value=dict(path=str(path),sha256=hashlib.sha256(result).hexdigest(),signature9=list(original))
        self.generated[str(path)]=copy.deepcopy(value);_GENERATED[self]=encode(self.generated);self.left()
        child=self.nfs_child_ref(value);self.left()
        z=nfs_lstat(path)
        if (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)!=original:raise Held('nfs-child-source-final9')
        _NFS_CHILD_SOURCE_ROWS[self]=(copy.deepcopy(value),copy.deepcopy(child))
        return value,child

    def prepare_nfs_packet(self,seconds):
        self.left();need(type(seconds) is int and 1<=seconds<=900,'nfs-packet-finite-seconds')
        need(self not in _NFS_PACKET_ROWS,'nfs-packet-no-replay')
        active_input=self.prepare_nfs_inputs();source,child_source=self.prepare_nfs_child_source()
        active_ref=self.nfs_child_ref(self.plan['nfs']['active_parent'])
        refs,_,_,_,_=_NFS_SOURCE_CONTEXTS[self];interface=self.nfs_child_ref(refs['comic_nfs_lease_session.py'])
        original_roles={}
        for role,key in (('native','held_native'),('worker','held_worker'),('reader','reader')):
            baseline=self.baselines[key];original_roles[role]=dict(id=baseline['Id'],image=baseline['Image'],profile=static(baseline),epoch={k:v for k,v in baseline['State'].items() if k!='Health'})
        plan=self.nfs_child_ref(self.plan_ref);parent=self.nfs_child_ref(self.source_ref)
        roles=self.emit('nfs-roles-bootstrap-input.json',dict(version=1,kind='parent-original-current-three-role-bootstrap',plan=plan,source=parent,roles=original_roles,ancestors={}))
        roles_child=self.nfs_child_ref(roles)
        remaining=int(self.left());need(remaining>=1,'nfs-packet-remaining-lifetime');seconds=min(seconds,remaining)
        packet=self.emit('nfs-packet-input.json',dict(version=1,kind='owning-nfs-retained-host-lease-child-v2',nonce=self.plan['nonce'],seconds=seconds,active_source=active_ref,active_input=active_input,roles=roles_child,lease_interface=interface))
        _NFS_PACKET_ROWS[self]=(copy.deepcopy(packet),copy.deepcopy(source),copy.deepcopy(roles_child))
        _NFS_PACKET_SEALS[self]=encode(_NFS_PACKET_ROWS[self])
        self.left();return packet,source

    def open_nfs_child(self,packet_ref,child_ref):
        self.left();need(self in _NFS_SOURCE_CONTEXTS and self in _CHILD_TREES,'nfs-child-default-unconfigured')
        need(packet_ref['path'] in self.generated and self.generated[packet_ref['path']]==packet_ref and child_ref['path'] in self.generated and self.generated[child_ref['path']]==child_ref,'nfs-child-own-generated-inputs')
        need(self in _NFS_PACKET_ROWS and encode(_NFS_PACKET_ROWS[self])==_NFS_PACKET_SEALS.get(self) and (packet_ref,child_ref)==_NFS_PACKET_ROWS[self][:2],'nfs-child-original-prepared-packet-and-source')
        need(self in _NFS_CHILD_SOURCE_ROWS and child_ref==_NFS_CHILD_SOURCE_ROWS[self][0],'nfs-child-original-configured-source')
        packet=decode(read(packet_ref));read(child_ref)
        need(type(packet) is dict and set(packet)=={'version','kind','nonce','seconds','active_source','active_input','roles','lease_interface'} and type(packet['version']) is int and packet['version']==1 and packet['kind']=='owning-nfs-retained-host-lease-child-v2' and packet['nonce']==self.plan['nonce'] and type(packet['seconds']) is int and 1<=packet['seconds']<=900,'nfs-child-finite-owned-packet')
        child=self.nfs_child_ref(child_ref);payload=self.nfs_child_ref(packet_ref)
        command=['-I','-B',child['path'],'--packet',payload['path'],'--packet-sha256',payload['sha256'],'--packet9',encode(list(payload['signature9'])).decode()]
        tree=_CHILD_TREES[self];mounts=[dict(r) for r in self.plan['mounts'] if Path(r['host'])!=self.op]
        mounts.append(dict(host=str(tree.root),child=str(tree.child_root),write=True))
        for host,target in tree.readonly_files():mounts.append(dict(host=host,child=target,write=False))
        # Only exact original NFS sibling grandparent is writable additionally;
        # original protected roots stay read-only for this observer child.
        _,_,active,_,_=_NFS_SOURCE_CONTEXTS[self];admission=decode(active)['parent_admission']
        virtual=str(Path(admission['path']).parent);physical=virtual
        expected=tuple(admission['grandparent_signature'])
        need(tuple(nine(nfs_lstat(physical)))==expected and stat.S_ISDIR(expected[5]) and admission['mount_identity']['fstype']=='nfs4' and expected[0]==admission['expected_device'],'nfs-child-original-nfs-grandparent')
        protected=[self.mapping.host(self.plan['native']['data']),*[self.mapping.host(p) for p in self.plan['native']['roots']]]
        need(all(not (Path(physical)==Path(p) or Path(physical) in Path(p).parents or Path(p) in Path(physical).parents) for p in protected),'nfs-child-grandparent-protected-overlap')
        mounts=[dict(r,write=False) for r in mounts if r['child']!=str(tree.child_root)]+[dict(host=str(tree.root),child=str(tree.child_root),write=True)]
        mounts=[r for r in mounts if r['child'] not in _NFS_DATA_ROOTS[self]]
        mounts.extend(dict(host=root,child=root,write=False) for root in _NFS_DATA_ROOTS[self][:-1])
        mounts.append(dict(host=physical,child=virtual,write=True))
        need(len({r['child'] for r in mounts})==len(mounts),'nfs-child-mount-shadow')
        name='reader-nfs-'+self.plan['nonce'][:16]
        args=['create','--pull','never','--name',name,'--label','com.homelab.reader.lifecycle='+name,'--interactive','--read-only','--network','none','--ipc','private','--user','1000:1000','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','32','--memory','2g','--memory-swap','2g','--env','PYTHONDONTWRITEBYTECODE=1','--entrypoint','/lsiopy/bin/python3']
        for row in mounts:
            need(not any(c in row['host']+row['child'] for c in ',\n\r'),'nfs-child-mount-spelling');args.extend(['--mount','type=bind,src='+row['host']+',dst='+row['child']+('' if row['write'] else ',readonly')])
        args.extend([self.plan['selected_image'],*command]);self.emit('nfs-create-intent.json',dict(command=args,automatic_replay=False));self.left()
        cid=self.engine.run(args,self.left()).decode().strip();need(digest(cid),'nfs-child-created-ACK');created=self.inspect(cid)
        self.emit('nfs-created-profile.json',dict(kind='owning-child-created-profile-diagnostic',cid=cid,profile=created,automatic_replay=False))
        labels=dict(_CONFIGURED_IMAGE_LABELS.get(self,()));need('com.homelab.reader.lifecycle' not in labels,'nfs-child-image-reserved-label');labels['com.homelab.reader.lifecycle']=name
        need(created['Config']['Labels']==labels,'nfs-child-original-created-labels')
        self.profile(created,cid,command,sorted((r['host'],r['child'],r['write']) for r in mounts),False)
        process=subprocess.Popen([*DOCKER,'start','--attach','--interactive',cid],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
        streams=(process.stdin,process.stdout,process.stderr);fds=tuple((v.fileno(),tuple(five(os.fstat(v.fileno())))) for v in streams)
        dialogue_register(self.engine,cid,process,streams,fds,min(self.deadline,time.monotonic()+packet['seconds']),process.pid)
        session=self.retain_nfs_process(cid,process,packet_ref,encode(static(created)))
        return session

    def retain_nfs_process(self,cid,process,packet_ref,created_static):
        # Creation/spec validation is source-owned at the caller; this method
        # admits only the actual existing original registered dialogue.
        self.left();need(self in _NFS_SOURCE_CONTEXTS and self not in _NFS_LIVE_SESSIONS,'nfs-original-session-exclusive')
        need(type(process) is subprocess.Popen and process.pid==dialogue_close(self.engine,cid)['pid'],'nfs-original-process-registered')
        modules=self.nfs_host_modules();refs,_,active,probe,output=_NFS_SOURCE_CONTEXTS[self]
        original_probe=decode(probe);parent=decode(active)['parent_admission']
        fixture=str(Path(parent['path'])/original_probe['fixture_name'])
        host_map=self.mapping.nfs_host if self.mapping.plan13() else self.mapping.host
        absent=(host_map(fixture),host_map(parent['path']))
        engine=modules['comic_nfs_host_engine.py'].EngineReplies(self,cid,self.plan['nonce'],intents_ref=refs['engine_intents'])
        lease=modules['comic_nfs_lease_session.py'].HostLeaseReplies(engine,None,absent,helper_ref=refs['comic_negative_nfs_active_lifecycle.py'])
        probe_handler=modules['comic_nfs_host_probe.py'].HostProbeReplies(engine)
        virtual_output=_NFS_OUTPUT_PAIRS[self][2]
        session=modules['comic_nfs_parent_session.py'].RetainedChild(self,cid,process,engine,lease,probe_handler,packet_ref,virtual_output,created_static)
        _NFS_LIVE_SESSIONS[self]=session;self.left();return session

    def nfs_readonly_roots_reply(self,frame):
        session=_NFS_LIVE_SESSIONS.get(self);declared=_NFS_DATA_ROOTS.get(self)
        need(session is not None and session.owner is self and session.g is globals()
             and session.lease_replies.lease is None and type(declared) is tuple and len(declared)>=2,
             'nfs-readonly-before-lease-only')
        session.close();dialogue=session.engine_replies
        need(type(frame) is dict and set(frame)=={'type','nonce','sequence','payload'}
             and frame['type']=='nfs-readonly-roots' and frame['nonce']==self.plan['nonce']
             and type(frame['sequence']) is int and frame['sequence']==dialogue.sequence+1
             and frame['payload']=={} and self not in _NFS_READONLY_ROOTS,'nfs-readonly-finite-once-frame')
        original=_NFS_CHILD_EPOCHS.get(self)
        need(original is not None and original[0] is session and original[1]==session.cid,
             'nfs-readonly-original-helper')
        roots=declared[:-1];tree=_CHILD_TREES[self];writable=[str(tree.child_root),declared[-1]]
        # Capture the original physical nodes before profile/kernel callbacks.
        observed={root:list(nine(nfs_lstat(root)))for root in roots}
        observed_original=encode(observed)
        before=session.profile_after_release()
        expected_writable={(str(tree.root),str(tree.child_root)),(declared[-1],declared[-1])}
        need({(m['Source'],m['Destination'])for m in before['Mounts']if m['RW']is True}==expected_writable
             and all(m['Type']=='bind' for m in before['Mounts']), 'nfs-readonly-exact-writable-binds')
        for root in roots:
            selected=[m for m in before['Mounts']if m['Destination']==root]
            need(len(selected)==1 and selected[0]['Source']==root and selected[0]['RW']is False,
                 'nfs-readonly-exact-protected-bind')
        modules=self.nfs_host_modules();module=modules['comic_nfs_parent_session.py']
        sealer=module.seal_readonly_namespace;sealer_code=sealer.__code__
        observer=module.observe_readonly_namespace;observer_code=observer.__code__
        deadline=min(self.deadline,_DIALOGUE_SEALS[self.engine][session.cid][6])
        sealed=sealer(session,observed,writable,deadline)
        self.nfs_host_modules()
        need(module.seal_readonly_namespace is sealer and sealer.__code__ is sealer_code
             and module.observe_readonly_namespace is observer and observer.__code__ is observer_code
             and _NFS_CHILD_EPOCHS.get(self) is original and encode(observed)==observed_original,
             'nfs-readonly-original-namespace-sealer')
        result=observer(original[2],original[4],observed,writable,deadline)
        self.nfs_host_modules()
        need(module.observe_readonly_namespace is observer and observer.__code__ is observer_code,
             'nfs-readonly-original-observer')
        need(encode(observed)==observed_original,'nfs-readonly-original-observed-roots')
        after=session.profile_after_release()
        need(encode(static(before))==encode(static(after))
             and lifecycle_state(before)==lifecycle_state(after)
             and _NFS_CHILD_EPOCHS.get(self) is original and _NFS_DATA_ROOTS.get(self) is declared,
             'nfs-readonly-original-profile-epoch')
        interface=modules['comic_nfs_lease_session.py']
        mapper=interface.live_root_bindings;mapper_code=mapper.__code__
        volatile=mapper(tuple(observed), {
            role:dict(id=self.baselines[key]['Id'],mounts=self.baselines[key]['Mounts'])
            for role,key in (('native','held_native'),('reader','reader'))})
        self.nfs_host_modules()
        need(interface.live_root_bindings is mapper and mapper.__code__ is mapper_code,
             'nfs-readonly-original-live-root-mapper')
        proof=dict(version=1,kind='parent-original-readonly-protected-roots',nonce=self.plan['nonce'],
                   helper=dict(id=session.cid,pid=original[2],start_ticks=original[4],epoch=decode(original[3])),
                   parent_deadline=self.deadline,observation=result,volatile_roots=volatile,
                   mutation_authority=False,publication_authority=False)
        raw=encode(proof)
        response=dict(type='nfs-host',nonce=self.plan['nonce'],sequence=frame['sequence'],payload=decode(raw))
        self.emit('nfs-readonly-namespace-seal.json',sealed)
        self.emit('nfs-readonly-protected-roots.json',proof)
        session.close();self.nfs_host_modules()
        for root,value in observed.items():
            need(tuple(five(nfs_lstat(root)))==tuple(value[i]for i in(0,1,5,6,7)),
                 'nfs-readonly-original-host-node')
        need(_NFS_LIVE_SESSIONS.get(self)is session and _NFS_CHILD_EPOCHS.get(self)is original
             and _NFS_DATA_ROOTS.get(self)is declared and self not in _NFS_READONLY_ROOTS,
             'nfs-readonly-original-owner')
        _NFS_READONLY_ROOTS[self]=(session,original,declared,raw)
        dialogue.sequence=frame['sequence']
        return response

    def nfs_role_namespace_reply(self,frame):
        session=_NFS_LIVE_SESSIONS.get(self);need(session is not None and session.lease_replies.lease is None,'nfs-namespace-before-lease-only')
        session.close();dialogue=session.engine_replies
        need(type(frame) is dict and set(frame)=={'type','nonce','sequence','payload'} and frame['type']=='nfs-role-namespace' and frame['nonce']==self.plan['nonce'] and type(frame['sequence']) is int and frame['sequence']==dialogue.sequence+1 and frame['payload']=={},'nfs-namespace-finite-frame')
        original_ref=_NFS_PACKET_ROWS[self][2];root_ref=self.mapping.original_ref(original_ref);bootstrap=decode(read(root_ref))
        need(bootstrap['kind']=='parent-original-current-three-role-bootstrap' and bootstrap['ancestors']=={},'nfs-namespace-original-bootstrap')
        current=self.inspect(session.cid);state=current['State']
        self.emit('nfs-first-started-profile.json',dict(kind='owning-child-first-started-profile-diagnostic',cid=session.cid,profile=current,automatic_replay=False))
        started_static=encode(static(current))
        need((started_static==session.created_static or checked_none_network_started_static(decode(session.created_static),static(current),session.cid)) and state['Running'] is True and state['Paused'] is False and type(state['Pid']) is int and state['Pid']>0,'nfs-namespace-own-running-child')
        need(self not in _NFS_CHILD_EPOCHS,'nfs-namespace-bootstrap-no-replay')
        pid=state['Pid'];epoch=lifecycle_state(current);ticks=int(Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()[19]);ancestors={}
        for key in ('plan','source'):
            ref=bootstrap[key];expected=tuple(ref['signature9']);self.mapping.original_ref(ref)
            rootfd=os.open('/proc/'+str(pid)+'/root',os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
            try:
                virtual=Path('/');ancestors['/']=list(five(os.fstat(rootfd)))
                for part in Path(ref['path']).parts[1:-1]:
                    virtual/=part;fd=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=rootfd)
                    stamp=list(five(os.fstat(fd)));need(str(virtual) not in ancestors or ancestors[str(virtual)]==stamp,'nfs-namespace-original-ancestor-conflict');ancestors[str(virtual)]=stamp
                    os.close(rootfd);rootfd=fd
                fd=os.open(Path(ref['path']).name,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=rootfd)
                try:
                    need(tuple(nine(os.fstat(fd)))==expected,'nfs-namespace-original-child-leaf9');raw=b''
                    while len(raw)<expected[2]:
                        block=os.read(fd,min(65536,expected[2]-len(raw)));need(bool(block),'nfs-namespace-original-child-short');raw+=block
                    need(hashlib.sha256(raw).hexdigest()==ref['sha256'] and tuple(nine(os.fstat(fd)))==expected,'nfs-namespace-original-child-bytes')
                finally:os.close(fd)
            finally:os.close(rootfd)
        after=self.inspect(session.cid);ticks2=int(Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()[19])
        need(encode(static(after))==started_static and lifecycle_state(after)==epoch and ticks2==ticks,'nfs-namespace-original-child-epoch')
        _NFS_CHILD_EPOCHS[self]=(session,session.cid,pid,encode(epoch),ticks,started_static)
        response=copy.deepcopy(bootstrap);response['kind']='parent-original-current-three-role-selectors';response['ancestors']=ancestors
        session.close();dialogue.sequence=frame['sequence']
        return dict(type='nfs-host',nonce=self.plan['nonce'],sequence=frame['sequence'],payload=response)

    def register_nfs_probe_birth(self,probe,created_profile):
        modules=self.nfs_host_modules();session=_NFS_LIVE_SESSIONS.get(self)
        cls=modules['comic_nfs_host_probe.py'].HostProbe
        process_cls=modules['comic_nfs_host_probe.py'].ProbeProcess
        need(session is not None and session.owner is self and session.probe_replies.probe is probe
             and type(probe) is cls and probe.owner is self and probe.dialogue is session.engine_replies
             and type(probe.process) is process_cls,'nfs-probe-original-source-object')
        session.close();descriptor=cls.birth_descriptor(probe,created_profile)
        need(set(descriptor)=={'cid','name','spec','static','profile'} and digest(descriptor['cid'])
             and descriptor['cid']==created_profile['Id'] and descriptor['spec']['image']==self.plan['selected_image'],
             'nfs-probe-original-birth-descriptor')
        births=_NFS_PROBE_BIRTHS.setdefault(self.engine,{})
        need(descriptor['cid'] not in births,'nfs-probe-birth-no-replay')
        record=(self,session,probe,cls,probe.process,process_cls,self.core,self.thread,self.plan['nonce'],
                encode(descriptor),cls.birth_descriptor,cls.birth_descriptor.__code__,
                cls.prepared_descriptor,cls.prepared_descriptor.__code__)
        births[descriptor['cid']]=record
        self.check_nfs_probe_birth(descriptor['cid'])

    def check_nfs_probe_birth(self,cid):
        nfs_remote_guard(self.engine);self.left();modules=self.nfs_host_modules()
        record=_NFS_PROBE_BIRTHS.get(self.engine,{}).get(cid)
        need(record is not None and record[0] is self and record[6]==self.core
             and record[7]==threading.get_ident()==self.thread and record[8]==self.plan['nonce'],
             'nfs-probe-original-birth-owner')
        session,probe,cls,process,process_cls=record[1:6]
        need(_NFS_LIVE_SESSIONS.get(self) is session and session.probe_replies.probe is probe
             and type(probe) is cls is modules['comic_nfs_host_probe.py'].HostProbe
             and probe.owner is self and probe.dialogue is session.engine_replies
             and probe.process is process and type(process) is process_cls is modules['comic_nfs_host_probe.py'].ProbeProcess,
             'nfs-probe-original-birth-object')
        need(cls.birth_descriptor is record[10] and record[10].__code__ is record[11]
             and cls.prepared_descriptor is record[12] and record[12].__code__ is record[13],
             'nfs-probe-original-birth-code')
        descriptor=decode(record[9]);process.original_close();process.profile(descriptor['profile'])
        need(process.cid==process.cid_original==cid and process.name==descriptor['name']
             and encode(process.spec)==encode(descriptor['spec']) and process.static.hex()==descriptor['static'],
             'nfs-probe-original-birth-facts')
        session.close()
        need(_NFS_PROBE_BIRTHS.get(self.engine,{}).get(cid) is record,'nfs-probe-original-birth-registry')
        return record

    def begin_nfs_writer_window(self,lease):
        # Only the existing exact retained dialogue can block this engine.
        modules=self.nfs_host_modules();session=_NFS_LIVE_SESSIONS.get(self)
        lease_class=modules['comic_nfs_host_lease.py'].HostWriterLease
        session_class=modules['comic_nfs_parent_session.py'].RetainedChild
        need(type(session) is session_class and session.owner is self
             and session.lease_replies.lease is lease and type(lease) is lease_class,
             'nfs-writer-window-original-session')
        session_class.close(session);self.left()
        need(lease_class.window_state(lease)=='PREPARED'
             and self.engine not in _NFS_REMOTE_WINDOWS,'nfs-writer-window-before-acquire')
        probe=session.probe_replies.probe
        need(probe is not None,'nfs-writer-window-prepared-probe-required')
        birth=self.check_nfs_probe_birth(probe.process.cid_original)
        prepared=birth[12](probe)
        need(set(prepared)=={'cid','name','spec','static','process_pid','process_start_ticks','inner_epoch','pipes','native_grant','publication_authority'}
             and prepared['native_grant'] is False and prepared['publication_authority'] is False,
             'nfs-writer-window-original-prepared-probe')
        # Actual class consumed its original prepared ACK; retain object/code
        # separately from these false-rights facts before acquire can be sent.
        prepared_tape=encode(prepared)
        launch=_NFS_PROBE_LAUNCHES.get(self.engine,{}).get(prepared['cid'])
        need(launch is not None and len(launch)==3 and launch[0] is birth
             and launch[1] is probe.process.process
             and _DIALOGUE_SEALS.get(self.engine,{}).get(prepared['cid']) is launch[2],
             'nfs-writer-window-original-probe-launch')
        dialogue_close(self.engine,prepared['cid'])
        dialogue=dialogue_close(self.engine,session.cid)
        seal=_DIALOGUE_SEALS[self.engine][session.cid]
        record=(self,self.core,threading.get_ident(),self.plan['nonce'],session,
                session.cid,lease,lease_class,seal,dialogue['process'],
                lease_class.window_state,lease_class.window_state.__code__,
                lease_class.physical_exit,lease_class.physical_exit.__code__,birth,prepared_tape,launch)
        _NFS_REMOTE_WINDOWS[self.engine]=record
        # The block is installed before the caller writes the acquire token.
        # Any later refusal retains it; no ACK or terminal acceptance follows.
        self.left();session_class.close(session)
        need(_NFS_REMOTE_WINDOWS.get(self.engine)==record,'nfs-writer-window-original-block')
        need(_NFS_PROBE_BIRTHS.get(self.engine,{}).get(prepared['cid']) is birth
             and birth[12](probe)==decode(prepared_tape),
             'nfs-writer-window-prepared-probe-final')

    def nfs_probe_cleanup_transition(self,lease,record):
        # Only the exact source-owned successful release path may record this
        # finite owned-directory transition. Aborted physical exit grants none.
        need(_NFS_REMOTE_WINDOWS.get(self.engine) is record and record[0] is self
             and record[6] is lease,'nfs-probe-cleanup-original-window')
        if getattr(getattr(lease,'channel',None),'released',False) is not True:return None
        row=_NFS_PROBE_ROWS.get(self);need(row is not None,'nfs-probe-cleanup-original-row')
        child,host,nodes,directories,session,cid,pid,nonce,spec=row
        need(_NFS_PROBE_SEALS.get(self)==encode(dict(child=child,host=host,nodes=nodes,directories=directories,cid=cid,pid=pid,nonce=nonce,spec=spec))
             and _NFS_LIVE_SESSIONS.get(self) is session and session is record[4],
             'nfs-probe-cleanup-original-seal')
        probe=record[14][2];process=probe.process;launch=record[16]
        need(session.probe_replies.probe is probe and session.lease_replies.lease is lease
             and process.process is launch[1] and process.execution_sent is True
             and process.process.poll()==0 and type(process.kernel_output) is bytes,
             'nfs-probe-cleanup-original-kernel-complete')
        kernel=decode(process.kernel_output)
        need(set(kernel)=={'version','kind','source_sha256','kernel_sha256','input_sha256','report','transitions','facts','directories','root9','actual_library_platform_verified','native_grant','publication_authority'}
             and type(kernel['version']) is int and kernel['version']==1 and kernel['kind']=='checked-hardlink-canary-child'
             and kernel['source_sha256']==spec['probe_sha256'] and kernel['input_sha256']==spec['input_sha256']
             and all(kernel[k] is False for k in ('actual_library_platform_verified','native_grant','publication_authority')),
             'nfs-probe-cleanup-original-kernel-ACK')
        _,_,active,_,_=_NFS_SOURCE_CONTEXTS[self];outer=decode(active);cohort_ref=outer['source_cohort']
        cohort=decode(read(dict(cohort_ref,signature9=list(self.files[cohort_ref['path']]))))
        need(kernel['kernel_sha256']==cohort['sources']['hardlink_kernel']['sha256'],
             'nfs-probe-cleanup-original-kernel-source')
        fixture=directories[0][0];parent=str(Path(fixture).parent)
        retained=None
        if 'binding' in spec:
            retained=_ARCHIVE_COMMON_ROOTS.get(self)
            need(retained is not None and self.plan.get('version')==13
                 and retained[1]==self.plan.get('publication_geometry'),
                 'nfs-probe-cleanup-original-retention-row')
            geometry=retained[1];geometry_tape=encode(geometry)
            searchable_retention_geometry(geometry)
            retention=absolute(geometry['retention']['path']);root=absolute(fixture)
            stamp=geometry['retention']['signature9']
            binding=dict(host_root=str(retention),child_root=str(retention),root5=[stamp[i] for i in (0,1,5,6,7)])
            need(encode(spec['binding'])==encode(binding)
                 and encode(spec['mounts'][:2])==encode([[str(retention),str(retention),True],[str(retention),'/config',False]])
                 and root.parent.parent==retention
                 and re.fullmatch(r'\.comic-nfs-private-[a-f0-9]{32}',root.parent.name) is not None
                 and re.fullmatch(r'\.comic-nfs-probe-[a-f0-9]{32}',root.name) is not None,
                 'nfs-probe-cleanup-exact-retention-binding')
            check_common_root(retained)
        else:need(spec['mounts'][0][0]==fixture,'nfs-probe-cleanup-exact-owned-absence')
        need(len(directories)==3 and tuple(path for path,_ in directories)==(fixture,str(Path(fixture)/'source'),str(Path(fixture)/'target'))
             and tuple(session.lease_replies.absent)==tuple(session.lease_replies.absence_tape)==(fixture,parent),
             'nfs-probe-cleanup-exact-owned-absence')
        # The kernel reports final full9; compare immutable initial identity5,
        # never refresh initial directory metadata after owned mutations.
        final9=[kernel['root9'],kernel['directories'].get('source'),kernel['directories'].get('target')]
        for (_,original),current in zip(directories,final9):
            need(type(current) is list and len(current)==9 and all(type(v) is int for v in current)
                 and tuple(current[i] for i in (0,1,5,6,7))==tuple(original[i] for i in (0,1,5,6,7)),
                 'nfs-probe-cleanup-original-directory-identity')
        for path in (fixture,parent):
            if not nfs_absent(path):raise Held('nfs-probe-cleanup-owned-absence-required')
        if retained is not None:
            check_common_root(retained)
            need(_ARCHIVE_COMMON_ROOTS.get(self) is retained
                 and encode(retained[1])==geometry_tape==encode(self.plan.get('publication_geometry'))
                 and encode(spec['binding'])==encode(binding)
                 and encode(spec['mounts'][:2])==encode([[str(retention),str(retention),True],[str(retention),'/config',False]]),
                 'nfs-probe-cleanup-final-retention-custody')
        return (row,session,probe,launch,lease,hashlib.sha256(process.kernel_output).hexdigest(),(fixture,parent))

    def end_nfs_writer_window(self,lease):
        # Physical EOF/exit may occur after the operational deadline. This
        # failure-safe closure proves originals; it grants no further work.
        record=_NFS_REMOTE_WINDOWS.get(self.engine)
        need(record is not None and len(record)==17 and record[0] is self
             and type(self) is LifecycleParent and threading.get_ident()==self.thread
             and record[1]==self.core and record[2]==self.thread
             and record[3]==self.plan['nonce'],'nfs-writer-window-original-release')
        session,lease_class=record[4],record[7]
        need(_NFS_LIVE_SESSIONS.get(self) is session and session.owner is self
             and session.cid==record[5] and session.lease_replies.lease is lease
             and lease is record[6] and type(lease) is lease_class,
             'nfs-writer-window-original-session')
        need(_DIALOGUE_SEALS.get(self.engine,{}).get(session.cid)==record[8]
             and _DIALOGUES.get(self.engine,{}).get(session.cid,{}).get('process') is record[9],
             'nfs-writer-window-original-pipes')
        birth=record[14];probe=birth[2];probe_cls=birth[3]
        need(_NFS_PROBE_BIRTHS.get(self.engine,{}).get(decode(record[15])['cid']) is birth
             and birth[0] is self and birth[1] is session and session.probe_replies.probe is probe
             and type(probe) is probe_cls and probe.process is birth[4]
             and probe_cls.prepared_descriptor is birth[12] and birth[12].__code__ is birth[13],
             'nfs-writer-window-original-prepared-probe-custody')
        original_core=encode(dict(plan=self.plan,files=self.files,nodes=self.nodes,
             source=self.source_ref,input=self.plan_ref,engine=id(self.engine),
             thread=self.thread,deadline=self.deadline))
        need(original_core==self.core==_CORES.get(self),'nfs-writer-window-original-parent-core')
        modules=_NFS_HOST_MODULES.get(self);original=_NFS_HOST_MODULE_SEALS.get(self)
        need(modules is not None and original is not None and modules['comic_nfs_host_lease.py'].HostWriterLease is lease_class,
             'nfs-writer-window-original-source-class')
        need(tuple((name,module) for name,module in modules.items())==original[0],'nfs-writer-window-original-module-table')
        for name,module,key,functions in original[1]:
            need(sys.modules.get(key) is module and module.__file__==_NFS_SOURCE_CONTEXTS[self][0][name]['path'],'nfs-writer-window-original-module-origin')
            for parent,attribute,value,code,defaults,kwdefaults in functions:
                need(getattr(parent,attribute,None) is value and getattr(value,'__code__',None) is code and getattr(value,'__defaults__',None) is defaults and getattr(value,'__kwdefaults__',None) is kwdefaults,'nfs-writer-window-original-callable')
        need(lease_class.window_state is record[10] and record[10].__code__ is record[11]
             and lease_class.physical_exit is record[12] and record[12].__code__ is record[13],
             'nfs-writer-window-original-physical-code')
        need(record[10](lease)=='RELEASED_PHYSICAL' and record[12](lease) is True,
             'nfs-writer-window-physical-release-required')
        retained=_ARCHIVE_COMMON_ROOTS.get(self)
        retained_tape=encode(retained[1]) if retained is not None else None
        probe_row=_NFS_PROBE_ROWS.get(self)
        probe_spec_tape=encode(probe_row[8]) if probe_row is not None else None
        cleanup=self.nfs_probe_cleanup_transition(lease,record)
        # Source/control/ancestor closure after the last local physical callback.
        files=dict(self.files);nodes=dict(self.nodes)
        for ref in self.generated.values():
            path=ref['path'];value=tuple(ref['signature9'])
            need(path not in files or files[path]==value,'nfs-writer-window-generated-conflict');files[path]=value
        for path,value in _OUTPUT_NODES.get(self,{}).items():
            need(path not in nodes or nodes[path]==value,'nfs-writer-window-output-node-original');nodes[path]=value
        final(files,nodes,())
        need(_NFS_REMOTE_WINDOWS.get(self.engine)==record
             and encode(dict(plan=self.plan,files=self.files,nodes=self.nodes,
                  source=self.source_ref,input=self.plan_ref,engine=id(self.engine),
                  thread=self.thread,deadline=self.deadline))==original_core,
             'nfs-writer-window-release-final-original')
        need(lease_class.window_state is record[10] and record[10].__code__ is record[11]
             and lease_class.physical_exit is record[12] and record[12].__code__ is record[13],
             'nfs-writer-window-physical-code-final')
        # Deadline-free original outer dialogue closure after every physical
        # callback. Stored registry equality cannot prove actual pipe custody.
        if cleanup is not None:
            for path in cleanup[6]:
                if not nfs_absent(path):raise Held('nfs-probe-cleanup-final-owned-absence')
        outer=_DIALOGUES.get(self.engine,{}).get(session.cid);seal=record[8]
        need(outer is not None and _DIALOGUE_SEALS.get(self.engine,{}).get(session.cid) is seal
             and (outer['process'],outer['streams'],outer['descriptors'],outer['pid'],
                  outer['owner_pid'],outer['thread'],outer['deadline'])==seal
             and outer['process'] is record[9] and record[9].pid==seal[3]
             and (record[9].stdin,record[9].stdout,record[9].stderr)==seal[1]
             and os.getpid()==seal[4] and threading.get_ident()==seal[5],
             'nfs-writer-window-original-outer-process')
        for descriptor,expected in seal[2]:
            z=os.fstat(descriptor)
            if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=expected:
                raise Held('nfs-writer-window-original-outer-FD')
        launch=record[16];prepared=decode(record[15]);probe_process=launch[1];probe_seal=launch[2]
        if (_NFS_PROBE_LAUNCHES.get(self.engine,{}).get(prepared['cid']) is not launch
            or _DIALOGUE_SEALS.get(self.engine,{}).get(prepared['cid']) is not probe_seal
            or probe.process.process is not probe_process or probe_process.pid!=probe_seal[3]
            or (probe_process.stdin,probe_process.stdout,probe_process.stderr)!=probe_seal[1]):
            raise Held('nfs-writer-window-original-probe-process')
        for descriptor,expected in probe_seal[2]:
            z=os.fstat(descriptor)
            if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=expected:
                raise Held('nfs-writer-window-original-probe-FD')
        if _NFS_REMOTE_WINDOWS.get(self.engine) is not record:
            raise Held('nfs-writer-window-original-block-final')
        if cleanup is not None:
            if 'binding' in cleanup[0][8]:
                need(retained is not None,'nfs-probe-cleanup-final-original-retention')
                check_common_root(retained)
                need(_ARCHIVE_COMMON_ROOTS.get(self) is retained
                     and encode(retained[1])==retained_tape==encode(self.plan.get('publication_geometry'))
                     and _NFS_PROBE_ROWS.get(self) is probe_row is cleanup[0]
                     and encode(probe_row[8])==probe_spec_tape
                     and _NFS_REMOTE_WINDOWS.get(self.engine) is record,
                     'nfs-probe-cleanup-final-original-retention')
            _NFS_PROBE_REMOVED[self]=cleanup
        del _NFS_REMOTE_WINDOWS[self.engine]

    def nfs_library_query_reply(self,frame):
        """One no-selector factual GET exchange; forbidden throughout Writer."""
        nfs_remote_guard(self.engine)
        session=_NFS_LIVE_SESSIONS.get(self)
        need(session is not None and session.state not in ('failed','finished')
             and not session.pump.failed and not session.pump.finished
             and self in _NFS_LIBRARY_QUERIES,'nfs-library-original-session')
        session.close();dialogue=session.engine_replies
        need(type(frame) is dict and set(frame)=={'type','nonce','sequence','payload'}
             and frame['type']=='nfs-library-query' and frame['nonce']==self.plan['nonce']
             and type(frame['sequence']) is int and frame['sequence']==dialogue.sequence+1
             and type(frame['payload']) is dict and frame['payload']=={},'nfs-library-no-selector-frame')
        original=_NFS_LIBRARY_QUERIES[self]
        query_raw,configuration_raw,module,functions,lock_raw,redirect,redirect_code=original
        configuration_ref=decode(configuration_raw);lock_ref=decode(lock_raw)
        reader_raw=encode(self.baselines['reader']);reader=decode(reader_raw)
        lock_fd=None;native_raw=None;native=None;worker_raw=None;worker=None;transport=None;program=NATIVE_LIBRARY_GET
        files=dict(self.files);nodes=dict(self.nodes)
        def guard():
            nfs_remote_guard(self.engine);session.close();self.left()
            need(session.state not in ('failed','finished') and not session.pump.failed
                 and not session.pump.finished,'nfs-library-original-session')
            need(_NFS_LIBRARY_QUERIES.get(self) is original and _NFS_LIVE_SESSIONS.get(self) is session
                 and encode(configuration_ref)==configuration_raw and encode(lock_ref)==lock_raw
                 and encode(self.baselines['reader'])==reader_raw,'nfs-library-original-query-seal')
            current=self.inspect(reader['Id'])
            need(static(current)==static(reader)and lifecycle_state(current)==lifecycle_state(reader),'nfs-library-original-reader-epoch')
            need(module.RefuseRedirect is redirect and redirect.redirect_request.__code__ is redirect_code,
                 'nfs-library-original-redirect-guard')
            if lock_fd is not None:
                need(nine(os.fstat(lock_fd))==lock_ref['signature9']
                     and nine(nfs_lstat(lock_ref['path']))==lock_ref['signature9'],'nfs-library-original-lock-each-GET')
            for name,value,code in functions:
                need(getattr(module,name,None) is value and value.__code__ is code,'nfs-library-original-helper')
            read(configuration_ref)
            need(NATIVE_LIBRARY_GET==program,'nfs-library-original-client-source')
            if native_raw is not None:
                need(encode(self.baselines.get('held_native'))==native_raw,'nfs-library-original-native-seal')
                current=self.inspect(native['Id'])
                need(static(current)==static(native) and lifecycle_state(current)==lifecycle_state(native),'nfs-library-original-native-epoch')
            if worker_raw is not None:
                need(encode(self.baselines.get('held_worker'))==worker_raw,'nfs-library-original-worker-seal')
                current=self.inspect(worker['Id'])
                need(static(current)==static(worker)and lifecycle_state(current)==lifecycle_state(worker),'nfs-library-original-worker-epoch')
        def remaining():
            session.pump.check()
            value=min(self.left(),session.pump.deadline-time.monotonic())
            need(value>0,'nfs-library-original-deadline')
            return value
        retained=_NFS_LIBRARY_REPLIES.get(self)
        if retained is None:
            need(session.lease_replies.lease is None and not session.lease_replies.done,
                 'nfs-library-initial-before-lease-only')
        else:
            lease=session.lease_replies.lease
            need(lease is not None and session.lease_replies.done is True,'nfs-library-original-physical-release-required')
            modules=self.nfs_host_modules();cls=modules['comic_nfs_host_lease.py'].HostWriterLease
            need(type(lease) is cls and session.lease_replies.done is True
                 and cls.window_state(lease)=='RELEASED_PHYSICAL' and self in _NFS_PROBE_REMOVED,
                 'nfs-library-original-physical-release-required')
        guard();query=decode(query_raw);cfg=decode(read(configuration_ref))
        base,key=cfg['komga']['url'],cfg['komga']['api_key']
        transport=library_transport(base,reader,self.baselines.get('held_native'))
        if transport[0]in('native-exec-v1','reader-net-helper-v1'):
            native_raw=encode(self.baselines['held_native']);native=decode(native_raw)
            need(native['Id']==self.plan['held_native']['id'] and static(native)==self.plan['held_native']['profile'],'nfs-library-original-native-role')
        if transport[0]=='reader-net-helper-v1':
            worker_raw=encode(self.baselines['held_worker']);worker=decode(worker_raw)
            need(worker['Id']==self.plan['held_worker']['id']and static(worker)==self.plan['held_worker']['profile'],'nfs-library-original-worker-role')
        def helper_get(route,seconds):
            need(type(self.engine)is ScopedDocker,'nfs-library-fixed-helper-transport');guard()
            body=encode(dict(base=base,key=key,route=route,seconds=seconds))
            result=self.engine.library_get(worker['Image'],reader,route,body,seconds,guard,self.emit,remaining)
            guard();return result
        def native_get(route,seconds):
            need(type(self.engine) is ScopedDocker and transport[0]=='native-exec-v1'
                 and route in ('/api/v2/users/me','/api/v1/libraries'),'nfs-library-fixed-native-transport')
            guard();body=encode(dict(base=base,key=key,route=route,seconds=seconds))
            need(len(body)<=65536,'nfs-library-native-input-bound')
            result=self.engine.canary([*DOCKER,'exec','-i','--user','1000:1000',native['Id'],
                                      '/lsiopy/bin/python3','-I','-B','-c',program],
                                      input=body,capture_output=True,timeout=min(remaining(),seconds+5),check=False)
            guard();need(result.returncode==0 and len(result.stdout)<=8*1024**2
                         and len(result.stderr)<=65536,'nfs-library-native-query-held')
            return result.stdout
        # Shared kernel interlock prevents a forged pre-entry request from
        # racing an exclusive Writer acquisition. It is never owning Writer.
        lock_fd=os.open(lock_ref['path'],os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            need(nine(os.fstat(lock_fd))==lock_ref['signature9']
                 and nine(nfs_lstat(lock_ref['path']))==lock_ref['signature9'],'nfs-library-original-lock-FD')
            try:fcntl.flock(lock_fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:
                # Wait on the same open description, not a readiness snapshot.
                # The child exits without unlocking; this FD retains the shared
                # lock. subprocess.run kills and reaps a stalled waiter before
                # the enclosing finally closes the original description.
                guard()
                lock_program="import fcntl,sys;fcntl.flock(int(sys.argv[1]),fcntl.LOCK_SH)"
                need(Path(sys.executable).is_absolute(),'nfs-library-original-interpreter')
                try:
                    waited=subprocess.run([sys.executable,'-I','-B','-c',lock_program,str(lock_fd)],
                                          stdin=subprocess.DEVNULL,capture_output=True,
                                          pass_fds=(lock_fd,),timeout=remaining(),check=False,
                                          env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
                except subprocess.TimeoutExpired:
                    raise Held('nfs-library-writer-acquisition-deadline') from None
                need(waited.returncode==0 and waited.stdout==waited.stderr==b'',
                     'nfs-library-shared-lock-wait-held')
            guard();remaining()
            before=self.inspect(reader['Id'])
            need(static(before)==static(reader) and lifecycle_state(before)==lifecycle_state(reader),
                 'nfs-library-original-reader-before')
            options=dict(guard=guard,seconds=remaining)
            if transport[0]=='native-exec-v1':options['fetch']=native_get
            elif transport[0]=='reader-net-helper-v1':options['fetch']=helper_get
            documents=module.library_documents(base,key,**options)
            # Validate the same complete DTO on the host as well as the child.
            module.checked_library_documents(documents)
            after=self.inspect(reader['Id']);guard()
            need(static(after)==static(reader) and lifecycle_state(after)==lifecycle_state(reader),
                 'nfs-library-original-reader-after')
            need(nine(os.fstat(lock_fd))==lock_ref['signature9']
                 and nine(nfs_lstat(lock_ref['path']))==lock_ref['signature9'],'nfs-library-original-lock-FD-final')
        finally:os.close(lock_fd);lock_fd=None
        payload=dict(version=1,kind='parent-original-library-query',
                     query_plan_sha256=module.digest(module.encode(query)),documents=documents,
                     native_grant=False,publication_authority=False)
        raw=encode(payload);need(len(raw)<=8*1024**2,'nfs-library-reply-bound')
        retained=_NFS_LIBRARY_REPLIES.get(self)
        if retained is None:_NFS_LIBRARY_REPLIES[self]=raw
        else:need(raw==retained,'nfs-library-original-reply-changed')
        response=dict(type='nfs-host',nonce=self.plan['nonce'],sequence=frame['sequence'],payload=decode(raw))
        guard();need(_NFS_LIBRARY_REPLIES.get(self)==raw,'nfs-library-original-reply-final')
        final(files,nodes,())
        dialogue.sequence=frame['sequence']
        return response

    def nfs_reader_epoch_reply(self,frame):
        session=_NFS_LIVE_SESSIONS.get(self);need(session is not None,'nfs-reader-epoch-original-session')
        session.close();dialogue=session.engine_replies
        need(type(frame) is dict and set(frame)=={'type','nonce','sequence','payload'} and frame['type']=='nfs-reader-epoch' and frame['nonce']==self.plan['nonce'] and type(frame['sequence']) is int and frame['sequence']==dialogue.sequence+1 and frame['payload']=={},'nfs-reader-epoch-finite-frame')
        original=self.baselines['reader'];cid=original['Id'];pid=original['State']['Pid']
        need(type(pid) is int and pid>0,'nfs-reader-epoch-original-pid')
        retained=_NFS_READER_EPOCHS.get(self)
        scope_tape=None;scope_originals=[];scope_context=_NFS_SOURCE_CONTEXTS.get(self);scope_tree=None
        if retained is not None:
            need((len(retained)==6)==(scope_context is not None),'nfs-reader-epoch-original-scope-context')
        if self.engine in _NFS_REMOTE_WINDOWS:
            need(retained is not None and retained[:4]==(session,cid,pid,original['State']['StartedAt']),
                 'nfs-reader-epoch-prelease-original-required')
            # Local host process identity only. No Docker/API under the Writer.
            ticks=int(Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()[19])
            need(ticks==retained[4],'nfs-reader-epoch-held-local-starttick')
            if len(retained)==6:scope_tape=retained[5]
        else:
            if scope_context is not None:
                # Derive these bindings from the original Root inputs and the
                # retained projection ledger, never from a child selector.
                need(session.owner is self and session.g is globals(),'nfs-reader-epoch-owning-scope-session')
                self.left();scope_tree=_CHILD_TREES[self];scope_tree.check()
                need(scope_tree.original_operation==self.op,'nfs-reader-epoch-owning-scope-projection')
                outer=decode(scope_context[2])
                def original_document(pair):
                    ref=dict(pair,signature9=list(self.files[pair['path']]))
                    raw=read(ref);scope_originals.append((ref,raw));return decode(raw)
                original_scope=original_document(outer['active_scope'])
                projected_ref=copy.deepcopy(self.generated[str(self.op/'nfs-scope-input.json')])
                projected_raw=read(projected_ref);scope_originals.append((projected_ref,projected_raw))
                projected=decode(projected_raw);expected=copy.deepcopy(original_scope)
                expected['sources']={}
                for name,pair in original_scope['sources'].items():
                    full=dict(pair,signature9=list(self.files[pair['path']]))
                    original_pair=(full['path'],full['sha256'],tuple(full['signature9']))
                    copies=[row[1] for row in scope_tree.pairs if row[0]==original_pair]
                    need(len(copies)==1,'nfs-reader-epoch-existing-scope-projection')
                    child_path=str(scope_tree.child_root/Path(copies[0][0]).relative_to(scope_tree.root))
                    expected['sources'][name]=dict(path=child_path,sha256=copies[0][1])
                need(projected==expected and projected.get('kind')=='root-reviewed-nfs-active-disposable-scope'
                     and type(projected.get('observed')) is int,'nfs-reader-epoch-original-projected-scope')
                review=original_document(outer['effective_observer_review'])
                runtime=original_document(review['runtime'])
                need(runtime.get('kind')=='reviewed-komga-effective-scope-runtime'
                     and type(runtime.get('observed')) is int
                     and static(runtime['container'])==static(original)
                     and {k:v for k,v in runtime['container']['State'].items()if k!='Health'}
                         =={k:v for k,v in original['State'].items()if k!='Health'},
                     'nfs-reader-epoch-original-effective-runtime')
                # Config files and absences were admitted by
                # nfs_effective_originals and remain in Parent.left custody.
                need(self in _NFS_EFFECTIVE_ABSENCES,'nfs-reader-epoch-original-effective-config')
                # Match the child scope wire canonicalization explicitly;
                # Parent.encode intentionally preserves Unicode elsewhere.
                scope_tape=encode({value['kind']:hashlib.sha256(json.dumps(value,sort_keys=True,
                    separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()).hexdigest()
                    for value in (projected,runtime)})
                self.left()
            before=self.inspect(cid)
            need(static(before)==static(original) and lifecycle_state(before)==lifecycle_state(original),'nfs-reader-epoch-original-before')
            ticks=int(Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()[19])
            after=self.inspect(cid);ticks2=int(Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()[19])
            need(static(after)==static(original) and lifecycle_state(after)==lifecycle_state(original) and ticks2==ticks,'nfs-reader-epoch-original-after')
            current=(session,cid,pid,original['State']['StartedAt'],ticks)
            if scope_tape is not None:current=(*current,scope_tape)
            if retained is None:_NFS_READER_EPOCHS[self]=current
            else:need(retained==current,'nfs-reader-epoch-postrelease-original')
        payload=dict(version=1,kind='parent-original-reader-host-epoch',cid=cid,pid=pid,start_ticks=ticks,started_at=original['State']['StartedAt'],native_grant=False,publication_authority=False)
        final_epoch=(session,cid,pid,original['State']['StartedAt'],ticks)
        if scope_tape is not None:
            payload.update(version=2,original_scopes=decode(scope_tape));final_epoch=(*final_epoch,scope_tape)
        response=dict(type='nfs-host',nonce=self.plan['nonce'],sequence=frame['sequence'],payload=payload)
        for ref,raw in scope_originals:need(read(ref)==raw,'nfs-reader-epoch-original-scope-close')
        if scope_tree is not None:scope_tree.check()
        session.close();need(_NFS_READER_EPOCHS.get(self)==final_epoch
                             and _NFS_SOURCE_CONTEXTS.get(self) is scope_context,'nfs-reader-epoch-final-original')
        dialogue.sequence=frame['sequence'];return response

    def inspect(self, cid):
        owner_root_guard()
        need(digest(cid), 'exact-container-id')
        rows = decode(self.engine.run(['inspect', cid], max(0.001, self.deadline - time.monotonic())))
        need(type(rows) is list and len(rows) == 1 and rows[0]['Id'] == cid, 'fresh-inspect')
        return rows[0]

    def sync(self, path):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def emit(self, name, document):
        need(re.fullmatch(r'[a-z0-9_-]+(?:\.(?:lifecycle|birth))?\.json', name) is not None, 'finite-output')
        self.left()
        raw = encode(document); need(0 < len(raw) <= MAX, 'output-bound')
        directory = os.open(self.op, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            need(tuple(five(os.fstat(directory))) == self.op_fact
                 and tuple(five(nfs_lstat(self.op))) == self.op_fact, 'operation-directory-FD')
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            try:
                offset = 0
                while offset < len(raw):
                    count = os.write(fd, raw[offset:]); need(count > 0, 'write-short'); offset += count
                os.fsync(fd); fact = nine(os.fstat(fd))
            finally:
                os.close(fd)
            os.fsync(directory)
            value = dict(path=str(self.op / name), sha256=hashlib.sha256(raw).hexdigest(), signature9=fact)
            need(read(value) == raw, 'durable-readback')
            self.generated[value['path']] = copy.deepcopy(value)
            _GENERATED[self] = encode(self.generated)
            self.left()
            # NFS consumers explicitly admit/project these originals. Keep
            # ordinary auto-projection without admitting the same NFS input twice.
            nfs_inputs={'nfs-cohort-receipt-input.json','nfs-effective-review-input.json','nfs-cohort-input.json','nfs-scope-input.json','nfs-active-input.json','nfs-roles-bootstrap-input.json','nfs-packet-input.json'}
            if self in _CHILD_TREES and name not in nfs_inputs and name.endswith(('-input.json','-input.birth.json','-input.lifecycle.json')):
                _CHILD_TREES[self].project(value)
            return value
        finally:
            os.close(directory)

    def continuous(self, _definitions=completion_definitions_guard, _definition_code=completion_definitions_guard.__code__, _definition_defaults=completion_definitions_guard.__defaults__):
        event_start = getattr(self, 'event_start', None)
        need(type(event_start) in (str, type(None)), 'continuous-original-event-history')
        need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
        archive_completion_guard(self)
        files = dict(self.files); nodes = dict(self.nodes)
        for ref in self.generated.values():
            path=ref['path'];value=tuple(ref['signature9'])
            need(path not in files or tuple(files[path])==value,'continuous-original-generated-conflict');files[path]=value
        nodes[str(self.op)] = self.op_fact
        for path,fact in _OUTPUT_NODES.get(self,{}).items():
            need(path not in nodes or nodes[path]==fact,'output-node-original-conflict');nodes[path]=fact
        self.left()
        for value in (self.plan_ref, self.source_ref, self.plan['provider'],
                      self.plan['producer'], self.plan['observer'], self.plan['sdk_map']):
            read(value)
        values = {key: self.inspect(self.plan[key]['id'])
                  for key in ('reader', 'held_native', 'held_worker')}
        stopped(values['reader'])
        need(values['reader']['State']['StartedAt']==self.baselines['reader']['State']['StartedAt'],'reader-original-started-at')
        for key, value in values.items():
            accepted=(checked_reader_stopped_static(static(self.baselines[key]),static(value),value['Id'])
                      if key=='reader' else static(value)==static(self.baselines[key]))
            need(accepted, 'continuous-profile')
        pauses = _NATIVE_PAUSES.get(self, ())
        native = (paused_lifecycle(self.baselines['held_native']) if pauses and pauses[-1][0] == 'pause'
                  else lifecycle_state(self.baselines['held_native']))
        need(lifecycle_state(values['held_native']) == native
             and lifecycle_state(values['held_worker']) == lifecycle_state(self.baselines['held_worker']),
             'other-writer-incarnation')
        if hasattr(self, 'stop_state'):
            need(lifecycle_state(values['reader']) == lifecycle_state({'State': self.stop_state}), 'reader-stop-incarnation')
        self.events()
        self.left(); final(files, nodes, ())
        need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
        archive_completion_guard(self)
        history = getattr(self, 'event_start', None)
        need(type(history) is type(event_start) and history == event_start, 'continuous-original-event-history')
        return values

    def events(self):
        roles = tuple((self.plan[key]['id'], key) for key in ('reader', 'held_native', 'held_worker'))
        need(all(digest(cid) for cid, _ in roles) and len({cid for cid, _ in roles}) == 3,
             'event-original-distinct-roles')
        phase = self.phase; since = self.event_start
        need(type(phase) is str and type(since) is str, 'event-original-primitives')
        # Repeated container filters are ORed by Docker. One query retains the
        # original history for all roles at the same fresh nanosecond cutoff,
        # with one complete pre-command closure and continuous()'s final closure.
        now = time.time_ns()
        need(now >= int(since) * 10**9, 'event-clock-before-original-history')
        until = str(now // 10**9) + '.' + str(now % 10**9).zfill(9)
        args = ['events', '--since', since, '--until', until]
        for cid, _ in roles:args.extend(['--filter', 'container=' + cid])
        args.extend(['--format', '{{json .}}'])
        seconds = self.left()
        need(type(self.event_start) is str and self.event_start == since, 'event-original-history')
        raw = self.engine.run(args, seconds)
        need(type(self.event_start) is str and self.event_start == since, 'event-original-history')
        need(type(self.phase) is str and self.phase == phase, 'event-original-phase')
        by_id = dict(roles)
        windows = [tuple(row) for row in _NATIVE_PAUSES.get(self, ())]; owned = []
        for line in raw.splitlines():
            event = decode(line);actor = event.get('Actor', {})
            need(type(actor) is dict and type(actor.get('ID')) is str and actor['ID'] in by_id, 'event-scope')
            key = by_id[actor['ID']]
            if key == 'held_native' and event.get('Action') in ('pause', 'unpause'):
                # Only this Parent's own pause/release commands, in order, each
                # inside the window recorded around its engine command.
                need(len(owned) < len(windows), 'native-unowned-pause-event')
                action, start, end = windows[len(owned)]; stamp = event.get('timeNano')
                need(event['Action'] == action and type(stamp) is int and start <= stamp
                     and (end is None or stamp <= end), 'native-pause-event-window')
                owned.append(action); continue
            need(event.get('Action') not in ('start', 'restart', 'unpause', 'destroy', 'kill', 'die')
                 or key == 'reader' and event.get('Action') in ('kill', 'die')
                 and phase == 'stopping', 'continuous-quiescence-event')
        need(len(owned) == len(windows) or len(owned) == len(windows) - 1 and windows[-1][2] is None,
             'native-owned-pause-event-missing')

    def admit_appdata_sources(self, plan):
        """Load the reviewed Restic sources named by the plan; the profile admits its own schema."""
        sources = plan['appdata_sources']
        need(os.geteuid() == 0 and type(sources) is dict and set(sources) == set(APPDATA_HOST_SOURCE_PINS),
             'appdata-finite-sources')
        refs = {}; modules = {}
        for name, expected in APPDATA_HOST_SOURCE_PINS.items():
            ref = copy.deepcopy(sources[name])
            need(type(ref) is dict and set(ref) == {'path', 'sha256', 'signature9'} and ref['sha256'] == expected
                 and Path(ref['path']).name == name, 'appdata-reviewed-source')
            for node, value in parents(Path(ref['path'])).items():
                need(node not in self.nodes or self.nodes[node] == value, 'appdata-original-source-node'); self.nodes[node] = value
            need(ref['path'] not in self.files or self.files[ref['path']] == tuple(ref['signature9']), 'appdata-original-source-file')
            self.files[ref['path']] = tuple(ref['signature9'])
            refs[name] = ref; modules[name] = pinned_module(ref)
        modules['comic_archive_appdata_profile.py'].admit(plan['appdata_backup'])
        # The transport's custody lasts at most BACKUP_SECONDS from the backup;
        # mapping and final closure recheck it until the operation ends.
        need(plan['seconds'] <= modules['comic_retained_pack_backup.py'].BACKUP_SECONDS, 'appdata-plan-within-backup-custody')
        _APPDATA[self] = dict(refs=refs, modules=modules)

    def appdata_configurations(self):
        refs = self.plan['appdata_backup']
        return read(refs['native_config_ref'], False), read(refs['worker_config_ref'], False)

    def appdata_preflight(self):
        """Before the Reader stops: derive the app scopes, check selection, bind the Restic owner."""
        state = _APPDATA[self]; modules = state['modules']; need('binding' not in state, 'appdata-preflight-once')
        profile = modules['comic_archive_appdata_profile.py']; primitive = modules['comic_appdata_restic_primitives.py']
        native, worker = self.appdata_configurations(); refs = self.plan['appdata_backup']
        derived = profile.derive(self.plan, self.baselines, native, worker)
        frame = (tuple((ref['path'], tuple(nine(os.lstat(ref['path']))))
                       for ref in (refs['native_config_ref'], refs['worker_config_ref'])), (), ())
        profile.require_selected_configurations(self.plan, derived, frame, primitive, native, worker, deadline=self.deadline)
        state['derived'] = copy.deepcopy(derived)
        state['binding'] = primitive.appdata_restic_profile(deadline=self.deadline)

    def appdata_backup(self):
        """Root-owned app-only Restic backup while Native is paused; the Reader stays stopped.

        Returns the backup context the producer joins: the exported Reader facts
        and the genuine restore directory the projection exposes to children.
        """
        state = _APPDATA[self]; modules = state['modules']
        need('binding' in state and 'backup' not in state, 'appdata-backup-once-after-preflight')
        pack = modules['comic_retained_pack_backup.py']; profile = modules['comic_archive_appdata_profile.py']
        projection = modules['comic_reader_restore_projection.py']; observation = modules['comic_archive_appdata_observation.py']
        primitive = state['refs']['comic_appdata_restic_primitives.py']
        out = self.op.parent / (self.op.name + '-appdata'); skeleton = self.op.parent / (self.op.name + '-reader-restore')
        primary = None
        try:
            self.native_pause()
            backup = pack.copy_and_verify(copy.deepcopy(state['derived']['scopes']), out, primitive['path'], primitive['sha256'],
                                          deadline=self.deadline, restic_appdata=True,
                                          external_configuration=copy.deepcopy(state['derived']['external_configuration']))
            original = pack._OBS[backup]
            need(original['restic']['binding'] == state['binding'], 'appdata-original-Restic-binding')
            # The configuration references must be the ones in the backup's own source frame.
            native, worker = self.appdata_configurations()
            profile.require_selected_configurations(self.plan, state['derived'], original['source'],
                                                    modules['comic_appdata_restic_primitives.py'], native, worker,
                                                    deadline=self.deadline)
            self.continuous()
        except BaseException as error:
            primary = error; raise
        finally:
            try:self.native_release()
            except BaseException:
                if primary is None:raise
        view = projection.bind_reader_restore(pack, backup, skeleton, mounts=self.appdata_writable_mounts(),
                                              uid=1000, gid=1000)
        reader = observation.bind_reader_backup(pack, backup, projection, view)
        facts = reader.reader_facts()
        state.update(backup=backup, view=view, reader=reader, out=out, skeleton=skeleton,
                     map=RestoreMap(view, facts['restore_root']))
        return dict(manifest=self.emit('appdata-reader-facts.json', facts), restore_root=facts['restore_root'])

    def appdata_writable_mounts(self):
        rows = [dict(row) for row in self.plan['mounts'] if row['write']]
        tree = _CHILD_TREES.get(self)
        if tree is not None:
            rows.append(dict(host=str(tree.root), child=str(tree.child_root), write=True))
            rows.extend(dict(host=host, child=tree.child(host), write=True) for _, _, host, _, _, _ in tree.scopes)
        return rows

    def appdata_child_mounts(self, mounts):
        """Children also see the projected Reader leaves, rechecked here, read-only."""
        state = _APPDATA.get(self); view = None if state is None else state.get('view')
        return mounts if view is None else [*mounts, *view.mounts()]

    def appdata_guard_writable(self, host):
        """No mount a child can write may alias the backup or the projection."""
        state = _APPDATA.get(self)
        if state is None or 'out' not in state:return
        for protected in (state['out'], state['skeleton']):
            need(not Path(host).is_relative_to(protected) and not protected.is_relative_to(Path(host)),
                 'appdata-no-writable-child-alias')

    def appdata_final(self, files, nodes, names):
        """Recheck the snapshot and restore witnesses; return census rows joined into final closure.

        Files carry nine-field stamps; directories held by descriptor carry five.
        """
        state = _APPDATA[self]; reader = state['reader']
        reader.close(); descriptors, namespaces = reader.immutable_vectors()
        for path, _, value in descriptors:
            value = tuple(value); need(len(value) in (5, 9), 'appdata-final-vector-shape')
            group = files if len(value) == 9 else nodes
            need(path not in group or group[path] == value, 'appdata-final-vector-conflict'); group[path] = value
        return (*names, *((path, tuple(sorted(entries))) for path, entries in namespaces))

    def appdata_cleanup(self):
        """After verified completion: keep a compact receipt, then remove the disposable restores.

        The Restic owner keeps its snapshot under its normal policy. Cleanup
        never forgets or prunes, and a failure here leaves the files for review.
        """
        state = _APPDATA[self]; pack = state['modules']['comic_retained_pack_backup.py']
        try:
            witness = pack._OBS[state['backup']]['restic']
            self.emit('appdata-receipt.json', dict(version=1, kind='archive-restic-appdata-receipt',
                      snapshot_id=witness['snapshot_id'], artifact_sha256=witness['artifact_sha256'],
                      reader_facts_sha256=self.generated[str(self.op / 'appdata-reader-facts.json')]['sha256'],
                      retention='restic-owner-policy'))
            state['view'].release(); state.pop('view'); state.pop('map')
            for path in (state['skeleton'], state['out']):
                need(path.parent == self.op.parent and not path.is_symlink(), 'appdata-cleanup-own-output')
                shutil.rmtree(path)
        except Exception as error:
            try:self.emit('appdata-cleanup-held.json', dict(version=1, reason=type(error).__name__ + ': ' + str(error)[:200]))
            except Exception:pass

    def native_pause(self):
        """Pause the held Native writer once; the window is recorded before the command."""
        cid = self.plan['held_native']['id']
        need(self not in _NATIVE_PAUSES and lifecycle_state(self.inspect(cid)) == lifecycle_state(self.baselines['held_native']),
             'native-pause-once-from-original')
        # Durable before the command: a crash while paused leaves this record.
        self.emit('native-pause-intent.json', dict(container=cid, action='pause', release='native_release', automatic_replay=False))
        window = ['pause', time.time_ns(), None]; _NATIVE_PAUSES[self] = [window]
        ack = self.engine.run(['pause', cid], self.left()); window[2] = time.time_ns()
        need(ack == (cid + '\n').encode(), 'native-exact-pause-ACK')
        need(lifecycle_state(self.inspect(cid)) == paused_lifecycle(self.baselines['held_native']), 'native-owned-paused-state')

    def native_release(self):
        """Release only this Parent's own pause, including one whose ACK was lost.

        The unpause is sent with its own bounded timeout, not the operation's
        remaining time: a backup that fails at the deadline must still release.
        Checks that need the operation's lifetime run afterwards.
        """
        cid = self.plan['held_native']['id']; windows = _NATIVE_PAUSES.get(self)
        need(threading.get_ident() == self.thread and type(windows) is list and len(windows) == 1
             and windows[0][0] == 'pause', 'native-owned-pause-required')
        window = ['unpause', time.time_ns(), None]; windows.append(window)
        ack = self.engine.run(['unpause', cid], NATIVE_RELEASE_SECONDS); window[2] = time.time_ns()
        need(ack == (cid + '\n').encode(), 'native-exact-unpause-ACK')
        need(lifecycle_state(self.inspect(cid)) == lifecycle_state(self.baselines['held_native']), 'native-owned-release-state')

    def produce(self, phase, context):
        need(phase in ('native-observation', 'backup-controls', 'phase-custody',
                       'nfs-ready', 'archive-nfs-ready', 'terminal-observation'), 'producer-phase')
        request = dict(version=1, phase=phase, nonce=self.plan['nonce'],
                       operation=str(self.op), deadline_monotonic=self.deadline,
                       parent_plan=copy.deepcopy(self.plan_ref), parent_source=copy.deepcopy(self.source_ref),
                       context=copy.deepcopy(context))
        expected_files = dict(self.files); expected_nodes = dict(self.nodes)
        for path,fact in _OUTPUT_NODES.get(self,{}).items():
            need(path not in expected_nodes or expected_nodes[path]==fact,'producer-output-node-conflict');expected_nodes[path]=fact
        if phase in ('nfs-ready','archive-nfs-ready'):
            module=_NFS_ADAPTERS.get(self);need(module is not None,'nfs-owning-module-required')
            ready=(module.nfs_ready_archive_v13 if self.plan['version']==13 else module.nfs_ready_archive) if phase=='archive-nfs-ready' else module.nfs_ready
            result=ready(self,request,watch=self.continuous)
        else:result = self.producer.produce(phase, request, watch=self.continuous)
        need(type(result) is dict and set(result) == {'version', 'phase', 'nonce', 'evidence'}
             and type(result['version']) is int and result['version'] == 1
             and result['phase'] == phase and result['nonce'] == self.plan['nonce'], 'producer-result-schema')
        output = copy.deepcopy(result['evidence'])
        self.left(); read(self.plan['producer']); final(expected_files, expected_nodes, ())
        return output

    def phase_input(self, phase, payload, custody_context=None):
        if self.plan.get('action')=='archive-one':return self.archive_phase_input(phase,payload,custody_context)
        need(phase in ('backup', 'prepare', 'execute', 'verify-terminal'), 'finite-parent-phase')
        action_phase = 'execute' if phase == 'verify-terminal' else phase
        if phase == 'verify-terminal':
            need(custody_context is not None and 'terminal_manifest' in custody_context
                 and payload.get('terminal_manifest') == self.mapping.child_ref(custody_context['terminal_manifest']),
                 'terminal-phase-manifest-binding')
            need(payload.get('execute_ack')==self.mapping.child_ref(custody_context['execute_ack']),'terminal-phase-execute-ACK-binding')
        host_path = self.op / (phase + '-input.json')
        phase_directory = self.op / phase
        if self in _CHILD_TREES:phase_directory=_CHILD_TREES[self].phase(phase)
        else:phase_directory.mkdir(mode=0o700)
        info=nfs_lstat(phase_directory);phase_fact=tuple(five(info))
        need(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode)==0o700 and info.st_uid==(1000 if self in _CHILD_TREES else os.geteuid()),'phase-directory-intended-metadata')
        _OUTPUT_NODES.setdefault(self,{})[str(phase_directory)]=phase_fact
        self.sync(self.op)
        provider = self.mapping.child_ref(self.plan['provider'])
        command = command_template(provider, phase, self.mapping.child(host_path))
        value = dict(payload, version=1, nonce=self.plan['nonce'], action='negative-five',
                     parent_sha256=self.source_ref['sha256'], command_template=command,
                     operation=self.mapping.child(phase_directory), selected_image=self.plan['selected_image'],
                     sdk_map=self.mapping.child_ref(self.plan['sdk_map']),
                     admission_source_sha256=self.plan['admission_source_sha256'],
                     **({} if phase == 'backup' else {'action_input': self.mapping.child_ref(self.plan['action_inputs'][action_phase])}),
                     native=copy.deepcopy(self.plan['native']), bounds=copy.deepcopy(self.plan['bounds']),
                     seconds=max(1, int(self.left())))
        input_ref = self.emit(phase + '-input.json', value)
        actual = actual_command(command, input_ref['sha256'])
        if phase != 'backup':
            need(custody_context is not None, 'phase-custody-required')
            invocation = dict(input_path=self.mapping.child(input_ref['path']),
                              input_sha256=input_ref['sha256'], parent_sha256=self.source_ref['sha256'],
                              provider_sha256=self.plan['provider']['sha256'], command=actual, nonce=self.plan['nonce'])
            custody = self.produce('phase-custody', dict(custody_context, phase=phase,
                                                        invocation=invocation, stage='prebirth'))
            need(set(custody) == {'reader', 'proofs', 'birth_seed'}
                 and 'native_scope' not in custody['proofs'], 'prebirth-custody-producer')
            seed = copy.deepcopy(custody['birth_seed'])
            need(set(seed) == {'version', 'kind', 'invocation', 'parent_source', 'birth_source',
                              'config', 'worker_library', 'selected_image'}
                 and type(seed['version']) is int and seed['version'] == 1
                 and seed['kind'] == 'selected-child-native-scope-birth'
                 and seed['invocation'] == invocation
                 and seed['parent_source'] == self.mapping.child_ref(self.source_ref)
                 and seed['birth_source'] == dict(path='/app/mylar3/mylar/publication_native_scope_birth.py',
                                                 sha256=self.plan['birth_source_sha256'])
                 and seed['selected_image'] == self.plan['selected_image'], 'prebirth-seed-binding')
            need(set(seed['config']) == {'path', 'sha256'} and digest(seed['config']['sha256']), 'birth-config-ref')
            absolute(seed['config']['path']); absolute(seed['worker_library'])
            seed['deadline_seconds']=max(1,int(self.left()))
            seed_ref = self.emit(phase + '-input.birth.json', seed)
            pending = dict(phase=phase, input=copy.deepcopy(input_ref), invocation=invocation,
                           reader=copy.deepcopy(custody['reader']),
                           proofs={k: self.mapping.child_ref(v) for k, v in custody['proofs'].items()},
                           seed=seed, seed_ref=seed_ref, accepted=False)
            _PHASES[self][phase] = pending
        need(tuple(five(nfs_lstat(phase_directory))) == phase_fact, 'phase-directory-final')
        return input_ref, actual

    def native_equivalent(self, original, current):
        # Use the exact checked installed scope's complete projection, never
        # a parent-maintained list of fields or generic counter exceptions.
        projection = _PROJECTORS.get(self)
        need(projection is not None, 'original-scope-projector')
        if 'scope_projection' in self.plan:
            read(self.plan['scope_projection'])
        first = projection(copy.deepcopy(original))
        second = projection(copy.deepcopy(current))
        if 'scope_projection' in self.plan:
            read(self.plan['scope_projection'])
        return first == second

    def accept_birth(self, phase, input_ref, actual, message, fresh, child):
        # Capture ALL admitted original vectors before copy/read/projection/IPC
        # callbacks. New birth facts never refresh or overwrite those baselines.
        original_files = {path: tuple(value) for path, value in self.files.items()}
        for value in self.generated.values():
            path=value['path']
            signature = tuple(value['signature9'])
            if path in original_files and original_files[path] != signature:
                raise Held('birth-original-generated-conflict')
            original_files[path] = signature
        original_nodes = {path: tuple(value) for path, value in self.nodes.items()}
        if str(self.op) in original_nodes and original_nodes[str(self.op)] != self.op_fact:
            raise Held('birth-original-operation-conflict')
        original_nodes[str(self.op)] = self.op_fact
        expected_child = copy.deepcopy(child)
        pending = copy.deepcopy(_PHASES.get(self, {}).get(phase))
        need(pending is not None and pending['accepted'] is False
             and pending['input'] == input_ref and pending['invocation']['command'] == actual,
             'birth-original-phase')
        need(type(message['birth']) is dict and set(message['birth']) == {'source_sha256', 'seed_sha256', 'native_scope'},
             'birth-commit-shape')
        birth = copy.deepcopy(message['birth'])
        need(birth['source_sha256'] == self.plan['birth_source_sha256']
             and birth['seed_sha256'] == pending['seed_ref']['sha256'], 'birth-source-seed')
        child_ref = birth['native_scope']
        child_path = str(Path(self.mapping.child(input_ref['path'])).with_suffix('.native-scope.json'))
        need(type(child_ref) is dict and set(child_ref) == {'path', 'sha256', 'signature9'}
             and child_ref['path'] == child_path and digest(child_ref['sha256'])
             and type(child_ref['signature9']) is list and len(child_ref['signature9']) == 9
             and all(type(x) is int for x in child_ref['signature9'])
             and stat.S_ISREG(child_ref['signature9'][5])
             and stat.S_IMODE(child_ref['signature9'][5]) == 0o600
             and child_ref['signature9'][6] == 1000 and child_ref['signature9'][8] == 1
             and 0 < child_ref['signature9'][2] <= MAX, 'birth-fixed-child-proof')
        host_path = absolute(self.mapping.host(child_path))
        # HOST incarnation is captured independently. CHILD dev/inode facts are
        # checked by the child against its original namespace, never host-normalized.
        z = nfs_lstat(host_path)
        host_ref = dict(path=str(host_path), sha256=child_ref['sha256'], signature9=nine(z))
        if self in _CHILD_TREES:
            raw,host_ref=_CHILD_TREES[self].output(child_ref,child_path,'native_scope')
        else:raw=read(host_ref)
        document=decode(raw)
        if self.plan.get('action')=='archive-one':
            logical_path=str(Path(input_ref['path']).with_suffix('.native-scope.json'))
            self.generated[logical_path]=copy.deepcopy(host_ref);_GENERATED[self]=encode(self.generated)
        need(set(document) == {'version', 'kind', 'invocation', 'native', 'worker', 'child_mounts', 'config',
                               'config_module', 'main_module', 'worker_library', 'tool_root', 'ancestors'}
             and document['version'] == 1 and type(document['version']) is int
             and document['kind'] == 'existing-native-configured-scope'
             and document['invocation'] == pending['invocation']
             and self.native_equivalent(document['native'], fresh['native'])
             and document['worker'] == fresh['worker']
             and document['child_mounts'] == fresh['child_mounts']
             and document['config']['path'] == pending['seed']['config']['path']
             and document['config']['sha256'] == pending['seed']['config']['sha256']
             and document['worker_library'] == pending['seed']['worker_library'], 'birth-proof-observation-binding')
        proofs = copy.deepcopy(pending['proofs']); proofs['native_scope'] = child_ref
        sidecar = dict(version=1, kind='owning-reader-pipe-custody', nonce=self.plan['nonce'],
                       input_sha256=input_ref['sha256'], command=actual,
                       parent_source=self.mapping.child_ref(self.source_ref), reader=pending['reader'],
                       proofs=proofs, deadline_seconds=max(1, int(self.left())))
        sidecar_ref = self.emit(phase + '-input.lifecycle.json', sidecar)
        lifecycle = dict(path=self.mapping.child(sidecar_ref['path']), sha256=sidecar_ref['sha256'])
        response = {**message, 'type': 'birth-accepted', 'birth': birth, 'lifecycle': lifecycle,
                    'execution_authority': False, 'publication_acceptance': False, **fresh,
                    'child_source_sha256': self.phase_provider(phase)['sha256'], 'child_image': self.plan['selected_image']}
        response = encode(copy.deepcopy(response)) + b'\n'
        need(len(response) <= MAX, 'birth-response-bound')
        expected_files = {host_ref['path']: tuple(host_ref['signature9']),
                          sidecar_ref['path']: tuple(sidecar_ref['signature9']),
                          pending['seed_ref']['path']: tuple(pending['seed_ref']['signature9'])}
        expected_nodes = parents(host_path); expected_nodes.update(parents(Path(sidecar_ref['path'])))
        for path, value in original_files.items():
            if path in expected_files and expected_files[path] != value:
                raise Held('birth-merged-file-conflict')
            expected_files[path] = value
        for path, value in original_nodes.items():
            if path in expected_nodes and tuple(expected_nodes[path]) != value:
                raise Held('birth-merged-node-conflict')
            expected_nodes[path] = value
        self.continuous(); self.left()
        need(same_runtime(self.inspect(expected_child['Id']), expected_child), 'birth-final-child-profile')
        # No source/hash/copy/producer helper follows this raw closure.
        for path, expected in expected_nodes.items():
            z = nfs_lstat(path)
            if (z.st_dev, z.st_ino, z.st_mode, z.st_uid, z.st_gid) != tuple(expected):
                raise Held('birth-ancestor-final')
        for path, expected in expected_files.items():
            z = nfs_lstat(path)
            if (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns,
                    z.st_mode, z.st_uid, z.st_gid, z.st_nlink) != expected:
                raise Held('birth-file-final')
        _PHASES[self][phase]['accepted'] = True
        return response

    def child_control(self,ref,expected_path,role='factual_record'):
        need(type(ref) is dict and ref.get('path')==str(expected_path),'child-control-fixed-path')
        if self in _CHILD_TREES:
            _,view=_CHILD_TREES[self].output(ref,expected_path,role)
            return view
        return dict(ref,path=self.mapping.host(ref['path']))

    def child_control_from_proof(self,ref,original_files):
        # Copying a child-owned record never admits a new proof row.
        original_ref=(ref['path'],ref['sha256'],tuple(ref['signature9']))
        admitted=tuple((str(path),tuple(value)) for path,value in sorted(original_files.items()))
        mapping=self.mapping;mounts=tuple((r['host'],r['child'],r['write']) for r in mapping.mounts)
        physical=mapping.host(original_ref[0])
        need(dict(admitted).get(physical)==original_ref[2],'archive-terminal-history-baseline-original9')
        if self in _CHILD_TREES:
            _,view=_CHILD_TREES[self].output(ref,original_ref[0],'factual_record',physical=physical)
        else:view=self.child_control(ref,original_ref[0])
        final_physical=mapping.host(original_ref[0])
        need(self.mapping is mapping and tuple((r['host'],r['child'],r['write']) for r in mapping.mounts)==mounts
             and final_physical==physical and (ref['path'],ref['sha256'],tuple(ref['signature9']))==original_ref
             and tuple((str(path),tuple(value)) for path,value in sorted(original_files.items()))==admitted,'archive-terminal-history-proof-unchanged')
        return view

    def phase_provider(self,phase):
        return self.plan['backup_provider'] if self.plan.get('action')=='archive-one' and phase=='backup' else self.plan['provider']

    def child_phase(self, phase, input_ref, actual, completion_slot=None, _definitions=completion_definitions_guard, _definition_code=completion_definitions_guard.__code__, _definition_defaults=completion_definitions_guard.__defaults__, _final=final, _final_code=final.__code__, _final_defaults=final.__defaults__):
        _close_actor = self.owner_reads
        _close_seal = _OWNER_READ_SEALS.get(_close_actor) if _close_actor is not None else None
        _close_dependency = _close_seal[5][0] if _close_seal is not None else None
        self.continuous(); name = 'reader-' + phase + '-' + self.plan['nonce'][:16]
        command = actual[1:]
        mounts = copy.deepcopy(self.plan['mounts'])
        if self in _CHILD_TREES:
            tree=_CHILD_TREES[self]
            mounts=[dict(r,host=str(tree.root),write=False) if Path(r['host'])==self.op else r for r in mounts]
            # Native scope and late lifecycle siblings need the exact RW phase/input directory.
            mounts.append(dict(host=str(tree.root),child=str(tree.child_root),write=True))
            # Avoid duplicate destinations: the child tree RW row replaces only operation mount.
            mounts=[r for i,r in enumerate(mounts) if not any(x['child']==r['child'] for x in mounts[i+1:])]
            for host,child in tree.readonly_files():mounts.append(dict(host=host,child=child,write=False))
            path,sha,stamp=_CONFIGURED_OVERLAY_SEALS[self][1]
            overlay=tree.project(dict(path=path,sha256=sha,signature9=list(stamp)))
            mounts.append(dict(host=overlay['path'],child='/app/mylar3/mylar/publication_reader_admission.py',write=False))
            for original,_,host,_,_,_ in tree.scopes:mounts.append(dict(host=host,child=tree.child(host),write=True))
        mounts=self.appdata_child_mounts(mounts)
        args = ['create', '--pull', 'never', '--name', name, '--label', 'com.homelab.reader.lifecycle=' + name,
                '--interactive', '--read-only', '--network', 'none', '--ipc', 'private', '--user', '1000:1000',
                '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--pids-limit', '32',
                '--memory', '2g', '--memory-swap', '2g', '--env', 'PYTHONDONTWRITEBYTECODE=1',
                '--entrypoint', '/lsiopy/bin/python3']
        if self.plan.get('action')=='archive-one' and phase=='backup':args.extend(['--env','TMPDIR='+self.mapping.child(self.op/'backup')])
        for row in mounts:
            write = row['write'] if self in _CHILD_TREES else self.phase_write(row,phase)
            if self in _ARCHIVE_COMMON_ROOTS and row['host']==_ARCHIVE_COMMON_ROOTS[self][1]['common_root']['path']:write=phase=='execute'
            # Only private operation/scratch may be writable during backup/preparation.
            if self not in _CHILD_TREES and Path(self.op) == Path(row['host']):
                write = True
            if write:self.appdata_guard_writable(row['host'])
            args.extend(['--mount', 'type=bind,src=' + row['host'] + ',dst=' + row['child']
                         + ('' if write else ',readonly')])
        args.extend([self.plan['selected_image'], *command])
        self.emit(phase + '-create-intent.json', dict(command=args, automatic_replay=False))
        self.continuous(); cid = self.engine.run(args, self.left()).decode().strip()
        need(digest(cid), 'child-create-ACK'); created = self.inspect(cid)
        self.emit(phase+'-created-profile.json',dict(kind='owning-child-created-profile-diagnostic',cid=cid,profile=created,automatic_replay=False))
        expected_mounts = sorted((r['host'], r['child'], (phase=='execute' if self in _ARCHIVE_COMMON_ROOTS and r['host']==_ARCHIVE_COMMON_ROOTS[self][1]['common_root']['path'] else r['write'] if self in _CHILD_TREES else self.phase_write(r,phase))) for r in mounts)
        expected_labels=dict(_CONFIGURED_IMAGE_LABELS.get(self,()))
        need('com.homelab.reader.lifecycle' not in expected_labels,'child-image-reserved-label');expected_labels['com.homelab.reader.lifecycle']=name
        need(created['Config']['Labels'] == expected_labels, 'child-exact-label')
        self.profile(created, cid, command, expected_mounts, False)
        child_static = static(created); started_static=None; started_epoch=None; started_at=None; sequence = 0; original_running=None;writer_session=None;writer_confirmed=False;pending_terminal=None;consumed_sequence=None
        self.emit(phase + '-start-intent.json', dict(id=cid, automatic_replay=False))
        def challenge(message,raw=None):
            nonlocal sequence,original_running,writer_session,writer_confirmed,pending_terminal,consumed_sequence,started_static,started_epoch,started_at
            original_files = {path:tuple(value) for path,value in self.files.items()}
            for ref in self.generated.values():
                path=ref['path'];value=tuple(ref['signature9'])
                need(path not in original_files or tuple(original_files[path])==value,'challenge-original-generated-conflict');original_files[path]=value
            original_nodes = {path:tuple(value) for path,value in self.nodes.items()}; original_nodes[str(self.op)] = tuple(self.op_fact)
            leaving=False;completion_frames=None
            need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
            archive_completion_guard(self,None if completion_slot is None else completion_slot[0])
            need(self not in _ARCHIVE_COMPLETION_LOCKS or message is None,'archive-completion-no-further-native-challenge')
            ws=message.get('writer_session') if type(message) is dict else None
            if writer_session is not None:
                binding_raw,origin_raw,original_child_raw,host_pid,host_ticks,writer_frames,session_files,session_nodes=writer_session
                # No Docker/API/engine callback occurs in this held/idle branch.
                if int(Path('/proc/'+str(host_pid)+'/stat').read_text().rsplit(')',1)[1].split()[19])!=host_ticks:
                    raise Held('writer-session-original-child-process')
                for path,value in (*session_nodes,*writer_frames[0]):
                    z=nfs_lstat(path)
                    if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=value:raise Held('writer-session-original-node')
                for path,value in (*session_files,*writer_frames[1]):
                    z=nfs_lstat(path)
                    if (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)!=value:raise Held('writer-session-original-file')
                if message is None:return None
                frame_base={'protocol','type','nonce','input_sha256','parent_sha256','sequence','challenge'}
                need(message.get('protocol')=='reader-lifecycle-pipe-v1' and message.get('nonce')==self.plan['nonce']
                     and message.get('input_sha256')==input_ref['sha256'] and message.get('parent_sha256')==self.source_ref['sha256']
                     and type(message.get('sequence')) is int and message['sequence']==sequence+1 and digest(message.get('challenge')),'writer-session-original-dialogue')
                if message['type']=='terminal-observation':
                    need(writer_confirmed and phase=='execute' and self.plan.get('version') in (11,12,13)
                         and set(message)==frame_base|{'terminal'} and pending_terminal is None
                         and type(raw) is bytes and raw==encode(message),'writer-session-one-pending-terminal')
                    pending_terminal=(bytes(raw),message['sequence']);sequence=message['sequence']
                    return encode({**message,'type':'terminal-release','rights':dict(publication=False,ordinary_import=False,index=False,cleanup=False,replay=False,resume=False)})+b'\n'
                need(type(ws) is dict and set(message)==frame_base|{'writer_session'}
                     and ws.get('stage') in ('held','leave') and encode({k:v for k,v in ws.items() if k!='stage'})==binding_raw,'writer-session-original-binding')
                if ws['stage']=='held':
                    writer_confirmed=True;sequence=message['sequence']
                    origin=decode(origin_raw)
                    response=encode({**message,'type':'observation','reader':origin['reader'],
                                   'child_source_sha256':self.phase_provider(phase)['sha256'],
                                   'child_image':self.plan['selected_image'],
                                   **{k:origin[k] for k in ('native','worker','child_mounts')}})+b'\n'
                    for path,value in (*session_nodes,*writer_frames[0]):
                        z=nfs_lstat(path)
                        if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=value:raise Held('writer-session-response-node')
                    for path,value in (*session_files,*writer_frames[1]):
                        z=nfs_lstat(path)
                        if (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)!=value:raise Held('writer-session-response-file')
                    return response
                # The leave is emitted only after the installed original Writer
                # context actually closes. Fresh remote checks resume here.
                original=decode(origin_raw);original_child=decode(original_child_raw)
                observed=self.continuous();current=self.inspect(cid)
                need(same_runtime(current,original_child),'writer-session-leave-original-child')
                fresh=self.produce('native-observation',dict(observations=observed,child=current,child_mounts=current['Mounts']))
                projector=_PROJECTORS[self]
                need(projector(fresh['native'])==projector(original['native'])
                     and same_runtime(fresh['worker'],original['worker']) and fresh['child_mounts']==original['child_mounts'],'writer-session-restored-original-unlocked')
                if pending_terminal is not None:completion_frames=writer_frames
                writer_session=None;writer_confirmed=False;leaving=True
                # Continue through the original fresh response/file closures.
            else:
                observed = self.continuous()
            if message is None:
                return None
            base = {'protocol', 'type', 'nonce', 'input_sha256', 'parent_sha256', 'sequence', 'challenge'}
            need((set(message) == base and message['type'] == 'challenge'
                  or set(message) == base | {'birth'} and message['type'] == 'birth-commit'
                  or self.plan.get('version')==13 and phase=='execute' and set(message)==base|{'archive_publication'} and message['type']=='challenge' and writer_session is None
                  or (self.plan.get('version') in (10,11,12,13)
                      or self.plan.get('version')==9 and self.plan.get('kind')=='reviewed-negative-five-lifecycle-protocol' and phase in ('prepare','execute'))
                  and set(message)==base|{'writer_session'} and message['type']=='challenge'
                  or self.plan.get('version') in (11,12,13) and phase=='execute' and set(message)==base|{'terminal'} and message['type']=='terminal-observation')
                 and message['protocol'] == 'reader-lifecycle-pipe-v1' and message['nonce'] == self.plan['nonce']
                 and message['input_sha256'] == input_ref['sha256']
                 and message['parent_sha256'] == self.source_ref['sha256']
                 and type(message['sequence']) is int and message['sequence'] == sequence + 1
                 and digest(message['challenge']), 'challenge-binding')
            sequence += 1; current = self.inspect(cid)
            if started_static is None:
                self.emit(phase+'-first-started-profile.json',dict(kind='owning-child-first-started-profile-diagnostic',cid=cid,profile=current,automatic_replay=False))
                need(encode(static(current))==encode(child_static) or checked_none_network_started_static(child_static,static(current),cid),'child-created-to-started-profile')
                started_static=encode(static(current));started_epoch=encode(lifecycle_state(current));started_at=current['State']['StartedAt']
            need(encode(static(current))==started_static and encode(lifecycle_state(current))==started_epoch and current['State']['Running'] is True
                 and current['State']['Pid'] > 0 and current['State']['Paused'] is False, 'child-running-profile')
            if self.plan.get('version') in (11,12,13) and phase=='execute':
                if original_running is None:original_running=copy.deepcopy(current)
                else:need(same_runtime(current,original_running),'archive-same-original-producer-incarnation')
            fresh = self.produce('native-observation', dict(observations=observed, child=current,
                                                           child_mounts=current['Mounts']))
            need(set(fresh) == {'native', 'worker', 'child_mounts'}
                 and same_runtime(fresh['native']['inspect'], observed['held_native'])
                 and same_runtime(fresh['worker'], observed['held_worker'])
                 and fresh['child_mounts'] == current['Mounts'], 'fresh-native-worker-mounts')
            need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
            if completion_frames is not None:
                need(self not in _ARCHIVE_COMPLETION_LOCKS,'archive-completion-one-lock')
                need(type(completion_slot) is list and completion_slot==[None],'archive-completion-owning-slot')
                completion_deadline=None;completion_originals=()
                if type(self.engine) is ScopedDocker:
                    dialogue_close(self.engine,cid)
                    completion_deadline=min(self.deadline,_DIALOGUE_SEALS[self.engine][cid][6])
                    completion_originals=(self.source_ref,self.plan_ref,input_ref)
                lock=ArchiveCompletionExclusion(completion_frames,deadline=completion_deadline,
                                                originals=completion_originals)
                record=(lock,lock.fd,lock.nodes,lock.files,type(lock).check,type(lock).check.__code__,lock.witness,type(lock).close)
                completion_slot[0]=record
                _ARCHIVE_COMPLETION_LOCKS[self]=record
                if completion_deadline is not None:
                    self.left();dialogue_close(self.engine,cid)
                need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
                terminal_raw,terminal_seq=pending_terminal
                pending_message=decode(terminal_raw)
                actual_response=self.accept_archive_terminal(input_ref,actual,pending_message,current,original_running,terminal_raw)
                expected_response=encode({**pending_message,'type':'terminal-release','rights':dict(publication=False,ordinary_import=False,index=False,cleanup=False,replay=False,resume=False)})+b'\n'
                need(actual_response==expected_response,'writer-session-pending-terminal-response')
                consumed_sequence=sequence-1
                archive_completion_guard(self,record)
            if ws is not None and ws.get('stage')=='enter':
                need((self.plan.get('version') in (10,11,12,13) and phase in ('execute','verify-terminal')
                      or self.plan.get('version')==9 and self.plan.get('kind')=='reviewed-negative-five-lifecycle-protocol' and phase in ('prepare','execute')) and writer_session is None
                     and set(ws)=={'version','stage','session','process','writer_identity','census'}
                     and type(ws['version']) is int and ws['version']==1 and digest(ws['session'])
                     and type(ws['process']) is dict and set(ws['process'])=={'pid','start_ticks'}
                     and all(type(v) is int and v>0 for v in ws['process'].values())
                     and type(ws['writer_identity']) is list and len(ws['writer_identity'])==4 and all(type(v) is int for v in ws['writer_identity']),
                     'writer-session-finite-enter')
                projection=_PROJECTORS[self](fresh['native']);need(ws['census']==projection['publication']['census'],'writer-session-original-unlocked-census')
                host_pid=current['State']['Pid'];host_ticks=int(Path('/proc/'+str(host_pid)+'/stat').read_text().rsplit(')',1)[1].split()[19])
                namespace_pid=[line.split()[1:] for line in Path('/proc/'+str(host_pid)+'/status').read_text().splitlines() if line.startswith('NSpid:')]
                need(len(namespace_pid)==1 and int(namespace_pid[0][-1])==ws['process']['pid'] and host_ticks==ws['process']['start_ticks'],'writer-session-original-child-namespace')
                writer_root=Path(self.mapping.host(self.plan['native']['data']))/'media-writer';lock=writer_root/'writer-v1.lock';marker=writer_root/'publication-v1.json'
                z=nfs_lstat(writer_root);root5=(z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)
                z=nfs_lstat(lock);lock9=(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)
                z=nfs_lstat(marker);marker9=(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)
                need(ws['writer_identity']==list(root5[:2]+lock9[:2]) and stat.S_ISDIR(root5[2]) and stat.S_IMODE(root5[2])==0o700
                     and root5[3]==1000 and stat.S_ISREG(lock9[5]) and stat.S_IMODE(lock9[5])==0o600 and lock9[6]==1000 and lock9[8]==1,'writer-session-original-host-identity')
                origin=encode(dict(reader=observed['reader'],**fresh));binding=encode({k:v for k,v in ws.items() if k!='stage'})
                writer_session=(binding,origin,encode(current),host_pid,host_ticks,
                                (((str(writer_root),root5),),((str(lock),lock9),(str(marker),marker9))),
                                tuple((str(p),tuple(v)) for p,v in original_files.items()),tuple((str(p),tuple(v)) for p,v in original_nodes.items()))
                if phase=='execute' and self in _ARCHIVE_RETENTION:
                    self.check_archive_retention();_ARCHIVE_RETENTION_ACTIVE[self]=_ARCHIVE_RETENTION[self]
                writer_confirmed=False
            elif ws is not None:need(leaving and ws.get('stage')=='leave','writer-session-entry-stage')
            # Reinspect after producer callbacks; stale snapshots never close.
            self.continuous(); need(same_runtime(self.inspect(cid), current), 'late-child-profile')
            if message['type']=='terminal-observation':
                return self.accept_archive_terminal(input_ref,actual,message,current,original_running,raw)
            if message['type'] == 'birth-commit':
                need(phase in ('prepare', 'execute', 'verify-terminal'), 'birth-purpose')
                return self.accept_birth(phase, input_ref, actual, message,
                                         {**fresh, 'reader': observed['reader']}, current)
            publication={}
            if 'archive_publication' in message:
                publication={'archive_publication':self.archive_publication_facts(message,input_ref)}
            response = encode({**message, 'type': 'observation', 'reader': observed['reader'],
                               'child_source_sha256': self.phase_provider(phase)['sha256'],
                               'child_image': self.plan['selected_image'], **fresh, **publication}) + b'\n'
            need(len(response) <= MAX, 'challenge-response-bound')
            self.continuous(); need(same_runtime(self.inspect(cid), current), 'challenge-final-child')
            _metadata_files = {}; _metadata_nodes = {}
            for _rows, _target in ((original_files.items(),_metadata_files),(original_nodes.items(),_metadata_nodes)):
                for _path,_value in _rows:
                    if _path in _target and _target[_path]!=tuple(_value):raise Held('original-metadata-vector-conflict')
                    _target[_path]=tuple(_value)
            if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                and (_close_actor is None or (_close_seal is not None
                    and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                    and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                    and globals().get(_close_dependency[0]) is _close_dependency[1]
                    and _close_dependency[1].__code__ is _close_dependency[2]
                    and _close_dependency[1](_close_seal[5])
                    and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
            try:_final(_metadata_files,_metadata_nodes,())
            except Held as _error:
                if str(_error)=='ancestor-final':raise Held('challenge-ancestor-final') from None
                if str(_error)=='file-final':raise Held('challenge-file-final') from None
                raise
            if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                and (_close_actor is None or (_close_seal is not None
                    and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                    and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                    and globals().get(_close_dependency[0]) is _close_dependency[1]
                    and _close_dependency[1].__code__ is _close_dependency[2]
                    and _close_dependency[1](_close_seal[5])
                    and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
            if type(self.engine) is ScopedDocker and cid in _DIALOGUES.get(self.engine,{}):
                pipe_files=tuple((path,tuple(value)) for path,value in self.files.items());pipe_nodes=tuple((path,tuple(value)) for path,value in self.nodes.items());pipe_plan=copy.deepcopy(self.plan);pipe_core=_CORES.get(self);pipe_phase=self.phase;pipe_thread=self.thread;pipe_deadline=self.deadline
                dialogue_close(self.engine,cid)
                _metadata_files = {}; _metadata_nodes = {}
                for _rows, _target in ((pipe_files,_metadata_files),(pipe_nodes,_metadata_nodes)):
                    for _path,_value in _rows:
                        if _path in _target and _target[_path]!=tuple(_value):raise Held('original-metadata-vector-conflict')
                        _target[_path]=tuple(_value)
                if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                    and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                    and (_close_actor is None or (_close_seal is not None
                        and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                        and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                        and globals().get(_close_dependency[0]) is _close_dependency[1]
                        and _close_dependency[1].__code__ is _close_dependency[2]
                        and _close_dependency[1](_close_seal[5])
                        and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
                try:_final(_metadata_files,_metadata_nodes,())
                except Held as _error:
                    if str(_error)=='ancestor-final':raise Held('challenge-original-pipe-node-final') from None
                    if str(_error)=='file-final':raise Held('challenge-original-pipe-file-final') from None
                    raise
                if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                    and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                    and (_close_actor is None or (_close_seal is not None
                        and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                        and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                        and globals().get(_close_dependency[0]) is _close_dependency[1]
                        and _close_dependency[1].__code__ is _close_dependency[2]
                        and _close_dependency[1](_close_seal[5])
                        and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
                for _live_rows,_width in ((self.files,9),(self.nodes,5)):
                    if type(_live_rows) is not dict or any(type(_path) is not str or type(_value) not in (list,tuple)
                            or len(_value)!=_width or any(type(_item) is not int for _item in _value) for _path,_value in _live_rows.items()):
                        raise Held('challenge-original-pipe-logical-final')
                if tuple((path,tuple(value)) for path,value in self.files.items())!=pipe_files or tuple((path,tuple(value)) for path,value in self.nodes.items())!=pipe_nodes or self.plan!=pipe_plan or _CORES.get(self) is not pipe_core or self.core!=pipe_core or self.phase!=pipe_phase or self.thread!=pipe_thread or self.deadline!=pipe_deadline:raise Held('challenge-original-pipe-logical-final')
            need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
            archive_completion_guard(self,None if completion_slot is None else completion_slot[0])
            return response
        ack = self.engine.interactive(cid, challenge, self.left())
        need(writer_session is None,'writer-session-leave-before-natural-exit')
        if phase != 'backup':
            need(_PHASES.get(self, {}).get(phase, {}).get('accepted') is True, 'child-ACK-before-birth')
        if self.plan.get('version') in (11,12,13) and phase=='execute':
            round_record=_ARCHIVE_TERMINAL_ROUNDS.get(self)
            need(round_record is not None and round_record['cid']==cid and round_record['sequence']<=sequence,'archive-original-terminal-round-before-ACK')
            need(type(ack) is dict and set(ack)=={'nonce','phase','source_sha256','report','publication_acceptance','reader_resume_authority','terminal_release'},'archive-same-child-ACK-schema')
            need(type(ack['terminal_release']) is dict and type(ack['terminal_release'].get('conversation_sequence')) is int and ack['terminal_release']==dict(sequence=round_record['sequence'],conversation_sequence=consumed_sequence if consumed_sequence is not None else sequence,challenge=round_record['challenge'],request_sha256=round_record['request_sha256'],response_sha256=round_record['response_sha256']) and ack['report']==round_record['refs']['execution_report'],'archive-original-terminal-release-ACK')
            report_ref=validate_ack({k:v for k,v in ack.items() if k!='terminal_release'},phase,self.plan['nonce'],self.phase_provider(phase)['sha256'])
        else:report_ref = validate_ack(ack, phase, self.plan['nonce'], self.phase_provider(phase)['sha256'])
        exited = self.inspect(cid)
        self.emit(phase+'-first-exited-profile.json',dict(kind='owning-child-first-exited-profile-diagnostic',cid=cid,profile=exited,automatic_replay=False))
        need(started_static is not None and (encode(static(exited))==started_static or checked_none_network_exited_static(decode(started_static),static(exited),cid)), 'child-final-static')
        need(exited['State']['StartedAt']==started_at,'child-original-start-before-exit')
        self.profile(exited, cid, command, expected_mounts, True)
        if self.plan.get('version') in (11,12,13) and phase=='execute':
            need(exited['State']['StartedAt']==original_running['State']['StartedAt'],'archive-original-producer-start-before-exit')
            self.close_archive_terminal_round(round_record)
        self.continuous()
        need(report_ref['path'] == self.mapping.child(self.op / phase / (phase + '-report.json')), 'fixed-report-child-path')
        host_ref = {**report_ref, 'path': self.mapping.host(report_ref['path'])}
        if self in _CHILD_TREES:
            raw,host_ref=_CHILD_TREES[self].output(report_ref,self.mapping.child(self.op/phase/(phase+'-report.json')),'report')
            report=decode(raw)
        else:report=decode(read(host_ref))
        if self.plan.get('action')=='archive-one':
            self.generated[str(self.op/phase/(phase+'-report.json'))]=copy.deepcopy(host_ref);_GENERATED[self]=encode(self.generated)
        need(report['phase'] == phase and report['nonce'] == self.plan['nonce']
             and report['final_ack_required'] is True and report['provider_continuity_verified'] is False,
             'report-factual-only')
        self.emit(phase + '-ack.json', ack)
        return report

    def profile(self, row, cid, command, mounts, exited):
        h, c, s = row['HostConfig'], row['Config'], row['State']
        need(row['Id'] == cid and row['Image'] == self.plan['selected_image']
             and c['User'] == '1000:1000' and c['Entrypoint'] == ['/lsiopy/bin/python3']
             and c['Cmd'] == command and c['OpenStdin'] is True and c['Tty'] is False, 'child-profile-command')
        need(h['ReadonlyRootfs'] is True and h['Privileged'] is False and h['NetworkMode'] == 'none'
             and h['IpcMode'] == 'private' and h['PidMode'] == '' and h['CapDrop'] == ['ALL']
             and not h.get('CapAdd') and h['SecurityOpt'] == ['no-new-privileges']
             and h['PidsLimit'] == 32 and h['Memory'] == 2 * 1024**3
             and h['MemorySwap'] == 2 * 1024**3
             and h.get('RestartPolicy', {}).get('Name') in ('', 'no')
             and all(not h.get(k) for k in ('Devices', 'DeviceRequests', 'Binds', 'Tmpfs', 'PortBindings')), 'child-isolation')
        need(len(row['Mounts']) == len(mounts) and all(r['Type'] == 'bind' for r in row['Mounts'])
             and sorted((r['Source'], r['Destination'], r['RW']) for r in row['Mounts']) == mounts, 'child-mount-profile')
        need(s['Status'] == ('exited' if exited else 'created') and s['Running'] is False and s['Pid'] == 0
             and all(s.get(k) is False for k in ('Paused', 'Restarting', 'Dead', 'OOMKilled'))
             and (not exited or s['ExitCode'] == 0), 'child-final-state')

    def terminal_mapper(self):
        # Freeze source-bound mount spelling before observer/copy callbacks.
        mounts = tuple((row['host'], row['child'], row['write']) for row in self.plan['mounts'])
        host_roots = tuple(Path(host) for host, child, write in mounts)
        source_root = Path(self.source_ref['path']).parent
        paths = Paths([dict(host=host, child=child, write=write) for host, child, write in mounts])
        tree = _CHILD_TREES.get(self)
        paths.owner = self if tree is not None else None
        mapping = self.mapping
        if tree is not None:tree.check()
        fields=('root','child_root','original_operation','identity','nodes','directories','pairs','outputs','scopes','nfs_controls')
        identity = None if tree is None else tuple(getattr(tree,k) for k in fields)
        tree_globals = None if tree is None else tree.check.__func__.__globals__
        seals = None if tree is None else tree_globals['_SEALS']
        seal = None if tree is None else seals.get(tree)
        def guard():
            need(_CHILD_TREES.get(self) is tree and self.mapping is mapping,
                 'terminal-original-child-tree')
            if tree is not None:
                need(mapping.owner is self, 'terminal-original-mapping-owner')
                need(tuple(getattr(tree,k) for k in fields)==identity and tree_globals.get('_SEALS') is seals and seals.get(tree) is seal,
                     'terminal-original-tree-namespace')
        def mapped(value):
            guard()
            path = absolute(str(value))
            if any(path == root or root in path.parents for root in (*host_roots, source_root)):
                guard()
                return str(path)
            host = paths.host(str(path))
            need(paths.child(host) == str(path), 'terminal-host-path-roundtrip')
            guard()
            return host
        return mapped

    def worker_intent(self,current):
        need(self.plan.get('version') in (12,13) and WORKER_OBSERVATION_ENABLED is True and type(self.engine) is ScopedDocker and self in _WORKER_MODULES and self not in _WORKER_INTENTS,'worker-owning-original-intent')
        producer=current['Id'];dialogue_close(self.engine,producer)
        original_deadline=min(time.monotonic()+90.0,self.deadline,_DIALOGUE_SEALS[self.engine][producer][6]);need(original_deadline>time.monotonic(),'worker-ingress-original-deadline')
        module=_WORKER_MODULES[self];held=self.baselines['held_worker'];mounts=copy.deepcopy(held['Mounts'])
        rows,_=module.mapping(mounts)
        roots=sorted(b for a,b in rows if any(Path(b)==Path(r) or Path(r) in Path(b).parents for r in module.READ_ROOTS))
        need(bool(roots),'worker-existing-observation-roots')
        request=decode(read(self.plan['producer_inputs']['archive_request']));name='reader-worker-observer-'+self.plan['nonce'][:16]
        command=['-I','-B','/app/archive_terminal_observation.py','--reviewed-original-parent-v1','--nonce',self.plan['nonce'],'--operation-id',request['operation_id'],'--bind-roots',encode(roots).decode()]
        args=['create','--pull','never','--name',name,'--label','com.homelab.reader.worker-observer='+name,'--interactive','--read-only','--network','none','--ipc','private','--user','1000:1000','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','32','--memory','768m','--memory-swap','768m','--cpus','0.5','--env','PYTHONDONTWRITEBYTECODE=1','--entrypoint','python3']
        for source,destination in rows:args.extend(['--mount','type=bind,src='+source+',dst='+destination+',readonly'])
        args.extend([held['Image'],*command])
        ref=self.emit('worker-create-intent.json',dict(command=args,automatic_replay=False))
        _WORKER_INTENTS[self]=(tuple(args),tuple(command),tuple(rows),name,copy.deepcopy(ref),tuple(roots),held['Image'],original_deadline)

    def worker_profile(self,row,cid,intent,state):
        args,command,mounts,name,ref,roots,image,_deadline=intent;h=row['HostConfig'];c=row['Config'];s=row['State']
        metadata=decode(read(WORKER_OBSERVATION_IMAGE_ORIGINAL))
        need(type(metadata) is list and len(metadata)==1 and metadata[0].get('Id')==image,
             'worker-original-image-metadata')
        config=metadata[0].get('Config');need(type(config) is dict,'worker-original-image-config')
        labels=config.get('Labels');labels={} if labels is None else labels
        label='com.homelab.reader.worker-observer'
        need(type(labels) is dict and all(type(k) is str and type(v) is str for k,v in labels.items())
             and label not in labels,'worker-original-image-labels')
        labels=dict(labels);labels[label]=name
        need(row['Id']==cid and row['Image']==image and c['User']=='1000:1000' and c['Entrypoint']==['python3'] and c['Cmd']==list(command) and c['OpenStdin'] is True and c['Tty'] is False and c['Labels']==labels,'worker-exact-source-command-image')
        need(h['ReadonlyRootfs'] is True and h['Privileged'] is False and h['NetworkMode']=='none' and h['IpcMode']=='private' and h['PidMode']=='' and h['CapDrop']==['ALL'] and not h.get('CapAdd') and h['SecurityOpt']==['no-new-privileges'] and h['PidsLimit']==32 and h['Memory']==768*1024**2 and h['MemorySwap']==768*1024**2 and h['NanoCpus']==500000000 and h.get('RestartPolicy',{}).get('Name') in ('','no') and all(not h.get(k) for k in ('Devices','DeviceRequests','Binds','Tmpfs','PortBindings')),'worker-exact-isolation')
        need(len(row['Mounts'])==len(mounts) and all(m['Type']=='bind' and m['RW'] is False for m in row['Mounts']) and sorted((m['Source'],m['Destination']) for m in row['Mounts'])==sorted(mounts),'worker-original-readonly-bind-profile')
        need(state in ('created','running','exited') and all(s.get(k) is False for k in ('Paused','Restarting','Dead','OOMKilled')) and type(s['Pid']) is int and s['Status']==state and s['Running'] is (state=='running') and (s['Pid']>0 if state=='running' else s['Pid']==0) and (state!='exited' or s['ExitCode']==0),'worker-finite-lifecycle')

    def observe_archive_worker(self,current,original_running,terminal,vectors,original_files,original_nodes,declared):
        need(WORKER_OBSERVATION_ENABLED is True and self.plan.get('version') in (12,13) and type(self.engine) is ScopedDocker,'worker-actual-owning-engine')
        intent=_WORKER_INTENTS.get(self);need(intent is not None,'worker-original-create-intent')
        producer_dialogue=dialogue_close(self.engine,current['Id']);producer_seal=_DIALOGUE_SEALS[self.engine][current['Id']]
        budget=min(intent[7]-time.monotonic(),self.left(),producer_seal[6]-time.monotonic());need(budget>0,'worker-original-producer-deadline')
        module=_WORKER_MODULES[self];functions=_WORKER_FUNCTIONS[self];roles=terminal.get('worker_roles');need(type(roles) is dict and set(roles)=={'archive','catalog','authority','marker','catalog_native_target'},'worker-fixed-live-role-provenance')
        data=Path(self.plan['native']['data']);expected={'catalog':str(data/'mylar.db'),'authority':str(data/'workflow.sqlite'),'marker':str(data/'media-writer/publication-v1.json')}
        host_roles={}
        for role in ('archive','catalog','authority','marker'):
            ref=roles[role];need(type(ref) is dict and set(ref)=={'path','signature9','sha256'} and digest(ref['sha256']) and type(ref['signature9']) is list and len(ref['signature9'])==9 and all(type(v) is int for v in ref['signature9']),'worker-original-live-role-ref')
            if role in expected:need(ref['path']==expected[role],'worker-derived-controller-role')
            else:need(any(Path(ref['path'])==Path(r) or Path(r) in Path(ref['path']).parents for r in self.plan['native']['roots']) and ref['sha256']==terminal['independent_observation']['source_sha256'],'worker-derived-live-source-role')
            host=self.mapping.host(ref['path']);need(dict(original_files).get(host)==tuple(ref['signature9']),'worker-role-original-parent9');host_roles[role]=dict(ref,path=host)
        need(roles['catalog_native_target']==roles['archive']['path'],'worker-original-catalog-target');host_roles['catalog_native_target']=roles['catalog_native_target']
        host={'files9':list(original_files),'nodes5':list(original_nodes),'claims':list(vectors['claims'].items()),'namespaces':list(vectors['censuses'].items()),'absent':list(vectors['absent']),'hashes':[]}
        producer={'files9':list(vectors['child_image_files'].items()),'nodes5':list(vectors['child_image_nodes'].items()),'claims':list(vectors['child_image_claims'].items()),'namespaces':[],'absent':[],'hashes':[]}
        protocol=module.Round(nonce=self.plan['nonce'],operation=terminal['operation_id'],owner=terminal['owner'],outcome=terminal['outcome'],roles=host_roles,host=host,producer=producer,producer_ref=declared['terminal_report'],history_ref=terminal['history'],mounts=copy.deepcopy(self.baselines['held_worker']['Mounts']),source_sha=self.plan['worker_observation']['source']['sha256'])
        need(protocol.bind_roots==intent[5],'worker-source-owned-launch-roots')
        immutable_fields=('nonce','operation','owner','outcome','host','producer','roles','bind_roots','source_sha','sources','producer_ref','history_ref')
        immutable=tuple((k,copy.deepcopy(getattr(protocol,k))) for k in immutable_fields)
        constants=(module.PROTOCOL,module.LIMIT,module.COUNT,tuple(module.READ_ROOTS),module.SOURCE_ENTRY,tuple(sorted(module.RIGHTS.items())))
        files=tuple(original_files);nodes=tuple(original_nodes);claims=tuple(vectors['claims'].items());names=tuple(vectors['censuses'].items());absent=tuple(vectors['absent'])
        cid=None;running=None;started_static=None;terminal_static=None;created_static=None;created_projection=None;owned_record=None
        def child_profile(row,final_pending=False):
            nonlocal running,started_static,terminal_static
            released=protocol.step==4 or (final_pending and protocol.step==3)
            state=row['State']['Status']
            if state=='running' and running is None:
                need(encode(static(row))==encode(created_static) or checked_none_network_started_static(created_static,static(row),cid),'worker-created-to-started-profile')
            elif state=='exited' and terminal_static is None:
                need(running is not None and released and (encode(static(row))==started_static or checked_none_network_exited_static(decode(started_static),static(row),cid)),'worker-started-to-exited-profile')
            elif state=='created':need(encode(static(row))==encode(created_static),'worker-original-static-through-dialogue')
            else:need(encode(static(row))==(terminal_static if state=='exited' else started_static),'worker-original-static-through-dialogue')
            self.worker_profile(row,cid,intent,state)
            if state=='running':
                if running is None:running=copy.deepcopy(row);started_static=encode(static(row))
                else:need(same_runtime(row,running),'worker-original-running-lifetime')
            elif state=='created':need(running is None and protocol.step==0,'worker-created-before-birth-only')
            else:
                need(state=='exited' and running is not None and released and row['State']['StartedAt']==running['State']['StartedAt'],'worker-exit-after-final-release-only')
                if protocol.step==4 and terminal_static is None:terminal_static=encode(static(row))
        def guard(final_pending=False,boundary=None):
            need(boundary is None or type(boundary) is str and boundary in ('incoming','parsed','commit','complete'),'worker-original-boundary')
            protocol_state=module._ROUND_STATES.get(protocol)
            need(time.monotonic()<intent[7],'worker-original-ingress-deadline')
            self.continuous();need(same_runtime(self.inspect(current['Id']),original_running),'worker-live-original-producer')
            dialogue_close(self.engine,current['Id'])
            if cid is not None:
                child_profile(self.inspect(cid),final_pending=final_pending)
            if cid in _DIALOGUES.get(self.engine,{}):dialogue_close(self.engine,cid)
            # No FD/process/time/inspect/encoding helper after this complete closure.
            for path,entries in names:
                if tuple(sorted(nfs_names(path)))!=tuple(entries):raise Held('worker-parent-final-census')
            for path,value in claims:
                try:z=nfs_lstat(path)
                except FileNotFoundError:
                    if value is None:continue
                    raise Held('worker-parent-final-missing-claim')
                if value is None or (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid,None if z.st_mode&0o170000==0o040000 else z.st_nlink)!=tuple(value):raise Held('worker-parent-final-claim')
            for path in absent:
                try:nfs_lstat(path)
                except FileNotFoundError:continue
                raise Held('worker-parent-final-absence')
            actor = _OWNER_READS;checked_files = checked_nodes = frozenset()
            if actor is not None:
                seal = _OWNER_READ_SEALS.get(actor);need(seal is not None,'worker-original-owner-seal')
                dependency = seal[5][0]
                if globals().get(dependency[0]) is not dependency[1] or dependency[1].__code__ is not dependency[2] or not dependency[1](seal[5]):
                    raise Held('worker-original-owner-dependencies')
                helper = next(value for name,value,*_ in seal[5] if name=='remote_control_vector')
                checked_files, checked_nodes = helper(files,nodes)
            for path,value in nodes:
                if path in checked_nodes:continue
                z=nfs_lstat(path)
                if (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid)!=tuple(value):raise Held('worker-parent-final-node')
            for path,value in files:
                if path in checked_files:continue
                z=nfs_lstat(path)
                actual9=(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns,z.st_mode,z.st_uid,z.st_gid,z.st_nlink)
                if actual9!=tuple(value):
                    # Retain the failing observation, not a later live sample.
                    # Never expose paths/contents or replace the primary refusal.
                    try:
                        print(encode(dict(kind='worker-parent-file-change',path_sha256=hashlib.sha256(os.fsencode(path)).hexdigest(),
                            original9=list(value),current9=list(actual9),changed_fields=[i for i in range(9) if value[i]!=actual9[i]])).decode(),file=sys.stderr,flush=True)
                    except BaseException:pass
                    raise Held('worker-parent-final-file')
            if actor is not None:
                need(_OWNER_READS is actor and _OWNER_READ_SEALS.get(actor) is seal
                     and actor.registry is _OWNER_READ_SEALS and actor.seal is seal,'worker-original-owner-seal')
                if checked_files or checked_nodes:
                    need(helper(files,nodes)==(checked_files,checked_nodes),'worker-original-batch-selection')
                need(_OWNER_READS is actor and _OWNER_READ_SEALS.get(actor) is seal
                     and actor.registry is _OWNER_READ_SEALS and actor.seal is seal,'worker-original-owner-seal')
            if (module.PROTOCOL,module.LIMIT,module.COUNT,tuple(module.READ_ROOTS),module.SOURCE_ENTRY,tuple(sorted(module.RIGHTS.items())))!=constants:raise Held('worker-parent-final-protocol-constants')
            if module.__dict__.get('Round') is not functions[1] or type(protocol) is not functions[1] or type(protocol).__getattribute__ is not object.__getattribute__ or len(functions[1].__dict__)!=len(functions[2]) or any(functions[1].__dict__.get(name) is not value for name,value in functions[2]) or functions[1].__init__.__code__ is not functions[3] or functions[1].accept.__code__ is not functions[4]:raise Held('worker-parent-final-protocol-implementation')
            for name,function,code in functions[0]:
                if module.__dict__.get(name) is not function or function.__code__ is not code:raise Held('worker-parent-final-protocol-function')
            pending=[protocol.__dict__];projection=[]
            while pending:
                value=pending.pop();kind=type(value)
                if kind is dict:
                    keys=tuple(sorted(value));projection.append(('dict',keys));pending.extend(value[k] for k in reversed(keys))
                elif kind in (list,tuple):projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
                elif kind in (str,int,bool,float,bytes,type(None)):projection.append((kind.__name__,value))
                else:raise Held('worker-parent-final-state-type')
            if protocol_state is None or module._ROUND_STATES.get(protocol) is not protocol_state or tuple(projection)!=protocol_state:raise Held('worker-parent-final-complete-state')
            if created_static is not None:
                pending=[created_static];projection=[]
                while pending:
                    value=pending.pop();kind=type(value)
                    if kind is dict:
                        keys=tuple(sorted(value));projection.append(('dict',keys));pending.extend(value[k] for k in reversed(keys))
                    elif kind in (list,tuple):projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
                    elif kind in (str,int,bool,float,bytes,type(None)):projection.append((kind.__name__,value))
                    else:raise Held('worker-parent-created-state-type')
                if tuple(projection)!=created_projection or cid is not None and _OBSERVER_OWNED.get(self.engine,{}).get(cid) is not owned_record:raise Held('worker-parent-original-created-profile-registry')
            if _WORKER_FUNCTIONS.get(self) is not functions or _WORKER_INTENTS.get(self) is not intent or _WORKER_MODULES.get(self) is not module or _DIALOGUES.get(self.engine,{}).get(current['Id']) is not producer_dialogue or _DIALOGUE_SEALS.get(self.engine,{}).get(current['Id']) is not producer_seal or tuple((k,getattr(protocol,k)) for k in immutable_fields)!=immutable:raise Held('worker-parent-final-live-registry')
            if time.monotonic()>=intent[7]:raise Held('worker-original-ingress-deadline')
        guard();cid=self.engine.run(list(intent[0]),min(budget,self.left())).decode().strip();need(digest(cid),'worker-create-ACK')
        created=self.inspect(cid);self.worker_profile(created,cid,intent,'created');created_static=static(created);created_projection=module.freeze(created_static)
        owned_record=(intent[3],copy.deepcopy(created_static));_OBSERVER_OWNED.setdefault(self.engine,{})[cid]=owned_record
        result=self.engine.worker_interactive(cid,protocol,min(budget,self.left()),guard,_deadline=intent[7])
        need(protocol.step==4 and result is not None,'worker-complete-original-dialogue')
        exited=self.inspect(cid);child_profile(exited);need(terminal_static is not None and encode(static(exited))==terminal_static and running is not None and exited['State']['StartedAt']==running['State']['StartedAt'],'worker-original-exit-profile')
        _OBSERVER_RELEASED.setdefault(self.engine,{})[cid]=(producer_dialogue,result,terminal_static)
        guard();self.engine.remove_observer(cid,exited)
        # After exact owned removal, only the original producer remains live.
        cid=None;guard();return copy.deepcopy(result)

    def accept_archive_terminal(self,input_ref,actual,message,current,original_running,raw, _final=final, _final_code=final.__code__, _final_defaults=final.__defaults__):
        _close_actor = self.owner_reads
        _close_seal = _OWNER_READ_SEALS.get(_close_actor) if _close_actor is not None else None
        _close_dependency = _close_seal[5][0] if _close_seal is not None else None
        # Only an admitted plan11 ORIGINAL execute child can enter this dialogue.
        need(self.plan.get('version') in (11,12,13) and self.plan.get('terminal_mode')=='same-child-v1' and _PHASES.get(self,{}).get('execute',{}).get('accepted') is True and self not in _ARCHIVE_TERMINAL_ROUNDS,'archive-terminal-original-live-birth')
        if self.plan.get('version') in (12,13):self.worker_intent(current)
        original_files={path:tuple(value) for path,value in self.files.items()};original_nodes={path:tuple(value) for path,value in self.nodes.items()}
        for path,ref in self.generated.items():
            path=ref['path']
            value=tuple(ref['signature9']);need(path not in original_files or original_files[path]==value,'archive-terminal-control-conflict');original_files[path]=value
        for path,value in _OUTPUT_NODES.get(self,{}).items():
            need(path not in original_nodes or original_nodes[path]==value,'archive-terminal-output-node-conflict');original_nodes[path]=value
        need(str(self.op) not in original_nodes or original_nodes[str(self.op)]==self.op_fact,'archive-terminal-operation-node-conflict');original_nodes[str(self.op)]=self.op_fact
        original_core=_CORES.get(self);original_generated=_GENERATED.get(self);original_phase=_PHASES[self]['execute']
        logical=dict(plan=self.plan,files=self.files,nodes=self.nodes,source=self.source_ref,input=self.plan_ref,engine=id(self.engine),thread=self.thread,deadline=self.deadline,core=self.core,generated=self.generated,op=str(self.op),op_fact=self.op_fact,outputs=_OUTPUT_NODES.get(self,{}),phases=_PHASES.get(self,{}))
        pending=[logical];projection=[]
        while pending:
            value=pending.pop();kind=type(value)
            if kind is dict:
                keys=tuple(sorted(value));projection.append(('dict',keys))
                for name in reversed(keys):pending.append(value[name])
            elif kind in (list,tuple):projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
            elif kind in (str,int,bool,float,bytes,type(None)):projection.append((kind.__name__,value))
            else:raise Held('archive-terminal-parent-projection-type')
        original_projection=tuple(projection)
        need(same_runtime(current,original_running) and current['State']['Running'] is True,'archive-terminal-original-running-child')
        need(type(raw) is bytes and raw==encode(message),'archive-terminal-original-encoded-request')
        original_request=raw+b'\n'
        declared=copy.deepcopy(message['terminal']);need(type(declared) is dict and set(declared)=={'originals','execution_report','terminal_report'},'archive-terminal-fixed-ref-roles')
        fixed={'originals':'execution-originals.json','execution_report':'execute-report.json','terminal_report':'terminal-report.json'}
        mapped={}
        # Every source-provided full9 is retained before the first file read.
        for role,name in fixed.items():
            ref=declared[role];need(type(ref) is dict and set(ref)=={'path','sha256','signature9'} and ref['path']==self.mapping.child(self.op/'execute'/name) and digest(ref['sha256']) and type(ref['signature9']) is list and len(ref['signature9'])==9 and all(type(v) is int for v in ref['signature9']),'archive-terminal-fixed-original-ref')
            mapped[role]=self.child_control(ref,self.mapping.child(self.op/'execute'/name),'report' if role=='execution_report' else 'factual_record')
            host=mapped[role]['path'];value=tuple(mapped[role]['signature9']);need(host not in original_files or original_files[host]==value,'archive-terminal-report-ref-conflict');original_files[host]=value
        documents={role:decode(read(ref)) for role,ref in mapped.items()}
        execute=documents['execution_report'];terminal=documents['terminal_report'];original=documents['originals'];request=decode(read(self.plan['producer_inputs']['archive_request']))
        owner=request['owner'];operation=request['operation_id']
        original_keys={'version','kind','owner','operation_id','baseline','preparation','preparation_directory9','reader','publication_acceptance','mutation_authority'}|({'fixture_transition'} if request['version']==3 else set())
        need(type(original) is dict and set(original)==original_keys and type(original['version']) is int and original['version']==(2 if request['version']==3 else 1) and original['kind']=='archive-one-original-custody' and original['owner']==owner and original['operation_id']==operation and original['publication_acceptance'] is False and original['mutation_authority'] is False,'archive-terminal-original-execution-record')
        for doc,kind in ((execute,'archive-one-owning-execute-observation'),(terminal,'archive-one-independent-terminal-observation')):
            need(doc.get('kind')==kind and doc.get('owner')==owner and doc.get('operation_id')==operation and doc.get('outcome') in ('observed-forward','observed-rollback') and doc.get('originals')==declared['originals'] and doc.get('baseline')==original['baseline'] and doc.get('phase')=='execute' and doc.get('nonce')==self.plan['nonce'] and doc.get('final_ack_required') is True and doc.get('provider_continuity_verified') is False and all(doc.get(k) is False for k in ('reader_index_acceptance','ordinary_import_grant','publication_acceptance','mutation_authority','automatic_replay')),'archive-terminal-owning-report-joins')
        need(execute['terminal_report']==declared['terminal_report'] and execute['execute_history']==terminal['execute_history'] and execute['outcome']==terminal['outcome'],'archive-terminal-execute-fresh-verifier-join')
        summary=terminal['independent_observation'];rollback=terminal['outcome']=='observed-rollback'
        need(summary['operation_id']==operation and summary['owner']==owner and summary['baseline_sha256']==original['baseline']['sha256'] and summary['reader_reference_preservation'] is True and summary['publication_acceptance'] is False and summary['ordinary_import_grant'] is False and summary['kind']==('fresh-repair-rollback-observation' if rollback else 'fresh-repair-terminal-observation') and (summary.get('native_preimage_restored') is True and summary.get('rollback_verified') is True if rollback else summary.get('native_only_size_cell_transition') is True),'archive-terminal-independent-owning-verifier')
        sdk=decode(read(self.plan['sdk_map']));scope_ref=self.generated[str(self.op/'execute-input.native-scope.json')];native=decode(read(scope_ref))
        vectors=self.observer.partition(terminal,path_mapper=self.terminal_mapper(),sdk_map=sdk,mounts=copy.deepcopy(self.plan['mounts']),image_sources={native[k]['path']:native[k] for k in ('config_module','main_module')})
        for target,incoming,label in ((original_files,vectors['files'],'file'),(original_nodes,vectors['nodes'],'node')):
            for path,value in incoming.items():
                value=tuple(value);need(path not in target or target[path]==value,'archive-terminal-original-'+label+'-conflict');target[path]=value
        # Proof/histories are factual records tied to this actual selected source,
        # not serialized capabilities. Require every ref to already be in proof9.
        for childref in (original['baseline'],original['preparation'],execute['execute_history'],terminal['history']):
            hostref=self.child_control_from_proof(childref,original_files);value=tuple(hostref['signature9']);need(hostref['path'] not in original_files or original_files[hostref['path']]==value,'archive-terminal-derived-view-conflict');original_files[hostref['path']]=value;document=decode(read(hostref))
            if childref in (execute['execute_history'],terminal['history']):need(document['owner']==owner and document['operation_id']==operation and all(document[k] is False for k in ('mutation_authority','publication_acceptance','ordinary_import_grant','reader_index_acceptance','automatic_replay')),'archive-terminal-history-owning-join')
        if request['version']==3:
            action=pinned_module(self.plan['provider'])
            receipt_ref=self.child_control_from_proof(original['fixture_transition'],original_files)
            receipt=decode(read(receipt_ref));preparation=decode(read(self.child_control_from_proof(original['preparation'],original_files)))
            # This is the live execute reader baseline retained BEFORE the child.
            reader=_PHASES[self]['execute']['reader']['runtime']
            child_files={path:tuple(value) for path,value in terminal['original_vectors']['files']}
            child_names={path:tuple(value) for path,value in terminal['original_vectors']['censuses']}
            stage_child=str(Path(self.plan['native']['data'])/('fixture-transition-'+operation))
            archive_fixture_terminal(action,request,original,receipt,preparation,reader,native,stage_child,child_files,child_names)
            original_files[receipt_ref['path']]=tuple(receipt_ref['signature9'])
        stage=str(Path(self.mapping.host(original['preparation']['path'])).parent)
        need(original_files.get(stage)==tuple(original['preparation_directory9']),'archive-terminal-original-completed-stage9')
        original_files=tuple((str(k),tuple(v)) for k,v in original_files.items());original_nodes=tuple((str(k),tuple(v)) for k,v in original_nodes.items())
        original_claims=tuple((str(k),None if v is None else tuple(v)) for k,v in vectors['claims'].items());original_absent=tuple(vectors['absent']);original_names=tuple((str(k),tuple(v)) for k,v in vectors['censuses'].items())
        worker_result=None
        if self.plan.get('version') in (12,13):
            worker_result=self.observe_archive_worker(current,original_running,terminal,vectors,original_files,original_nodes,declared)
        response=encode({**message,'type':'terminal-release','rights':dict(publication=False,ordinary_import=False,index=False,cleanup=False,replay=False,resume=False)})+b'\n'
        record=dict(worker_result=worker_result,cid=current['Id'],sequence=message['sequence'],challenge=message['challenge'],request_sha256=hashlib.sha256(original_request).hexdigest(),response_sha256=hashlib.sha256(response).hexdigest(),refs=declared,execute=copy.deepcopy(execute),terminal=copy.deepcopy(terminal),vectors=vectors,files=original_files,nodes=original_nodes,claims=original_claims,absent=original_absent,names=original_names)
        _ARCHIVE_TERMINAL_ROUNDS[self]=record
        pending=[record];record_projection=[]
        while pending:
            value=pending.pop();kind=type(value)
            if kind is dict:
                keys=tuple(sorted(value));record_projection.append(('dict',keys))
                for name in reversed(keys):pending.append(value[name])
            elif kind in (list,tuple):record_projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
            elif kind in (str,int,bool,float,bytes,type(None)):record_projection.append((kind.__name__,value))
            else:raise Held('archive-terminal-round-projection-type')
        original_record_projection=tuple(record_projection);_ARCHIVE_TERMINAL_SEALS[self]=original_record_projection
        self.continuous();need(same_runtime(self.inspect(current['Id']),original_running),'archive-terminal-last-original-child')
        self.close_archive_terminal_round(record)
        if type(self.engine) is ScopedDocker and current['Id'] in _DIALOGUES.get(self.engine,{}):dialogue_close(self.engine,current['Id'])
        for path,names in original_names:
            if tuple(sorted(nfs_names(path)))!=names:raise Held('archive-terminal-final-census')
        for path,value in original_claims:
            try:z=nfs_lstat(path)
            except FileNotFoundError:
                if value is not None:raise Held('archive-terminal-final-missing-claim')
                continue
            if value is None or (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid,None if z.st_mode&0o170000==0o040000 else z.st_nlink)!=value:raise Held('archive-terminal-final-claim')
        for path in original_absent:
            try:nfs_lstat(path)
            except FileNotFoundError:continue
            raise Held('archive-terminal-final-absence')
        _metadata_files = {}; _metadata_nodes = {}
        for _rows, _target in ((original_files,_metadata_files),(original_nodes,_metadata_nodes)):
            for _path,_value in _rows:
                if _path in _target and _target[_path]!=tuple(_value):raise Held('original-metadata-vector-conflict')
                _target[_path]=tuple(_value)
        if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
            and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
            and (_close_actor is None or (_close_seal is not None
                and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                and globals().get(_close_dependency[0]) is _close_dependency[1]
                and _close_dependency[1].__code__ is _close_dependency[2]
                and _close_dependency[1](_close_seal[5])
                and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
        try:_final(_metadata_files,_metadata_nodes,())
        except Held as _error:
            if str(_error)=='ancestor-final':raise Held('archive-terminal-final-node') from None
            if str(_error)=='file-final':raise Held('archive-terminal-final-file') from None
            raise
        if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
            and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
            and (_close_actor is None or (_close_seal is not None
                and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                and globals().get(_close_dependency[0]) is _close_dependency[1]
                and _close_dependency[1].__code__ is _close_dependency[2]
                and _close_dependency[1](_close_seal[5])
                and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
        logical=dict(plan=self.plan,files=self.files,nodes=self.nodes,source=self.source_ref,input=self.plan_ref,engine=id(self.engine),thread=self.thread,deadline=self.deadline,core=self.core,generated=self.generated,op=str(self.op),op_fact=self.op_fact,outputs=_OUTPUT_NODES.get(self,{}),phases=_PHASES.get(self,{}))
        pending=[logical];projection=[]
        while pending:
            value=pending.pop();kind=type(value)
            if kind is dict:
                keys=tuple(sorted(value));projection.append(('dict',keys))
                for name in reversed(keys):pending.append(value[name])
            elif kind in (list,tuple):projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
            elif kind in (str,int,bool,float,bytes,type(None)):projection.append((kind.__name__,value))
            else:raise Held('archive-terminal-parent-projection-type')
        pending=[record];record_projection=[]
        while pending:
            value=pending.pop();kind=type(value)
            if kind is dict:
                keys=tuple(sorted(value));record_projection.append(('dict',keys))
                for name in reversed(keys):pending.append(value[name])
            elif kind in (list,tuple):record_projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
            elif kind in (str,int,bool,float,bytes,type(None)):record_projection.append((kind.__name__,value))
            else:raise Held('archive-terminal-round-projection-type')
        if tuple(record_projection)!=original_record_projection or tuple(projection)!=original_projection or _CORES.get(self)!=original_core or _GENERATED.get(self)!=original_generated or _PHASES.get(self,{}).get('execute') is not original_phase or _ARCHIVE_TERMINAL_ROUNDS.get(self) is not record or _ARCHIVE_TERMINAL_SEALS.get(self) is not original_record_projection:raise Held('archive-terminal-final-original-parent-registry')
        return response

    def close_archive_terminal_round(self,record, _final=final, _final_code=final.__code__, _final_defaults=final.__defaults__):
        _close_actor = self.owner_reads
        _close_seal = _OWNER_READ_SEALS.get(_close_actor) if _close_actor is not None else None
        _close_dependency = _close_seal[5][0] if _close_seal is not None else None
        need(_ARCHIVE_TERMINAL_ROUNDS.get(self) is record,'archive-terminal-original-round-registry')
        original_seal=_ARCHIVE_TERMINAL_SEALS.get(self)
        pending=[record];projection=[]
        while pending:
            value=pending.pop();kind=type(value)
            if kind is dict:
                keys=tuple(sorted(value));projection.append(('dict',keys))
                for name in reversed(keys):pending.append(value[name])
            elif kind in (list,tuple):projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
            elif kind in (str,int,bool,float,bytes,type(None)):projection.append((kind.__name__,value))
            else:raise Held('archive-terminal-round-projection-type')
        if original_seal is None or tuple(projection)!=original_seal:raise Held('archive-terminal-original-round-seal')
        original_files=record['files'];original_nodes=record['nodes'];original_claims=record['claims'];original_absent=record['absent'];original_names=record['names']
        for path,names in original_names:
            if tuple(sorted(nfs_names(path)))!=names:raise Held('archive-terminal-final-census')
        for path,value in original_claims:
            try:z=nfs_lstat(path)
            except FileNotFoundError:
                if value is not None:raise Held('archive-terminal-final-missing-claim')
                continue
            if value is None or (z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid,None if z.st_mode&0o170000==0o040000 else z.st_nlink)!=value:raise Held('archive-terminal-final-claim')
        for path in original_absent:
            try:nfs_lstat(path)
            except FileNotFoundError:continue
            raise Held('archive-terminal-final-absence')
        _metadata_files = {}; _metadata_nodes = {}
        for _rows, _target in ((original_files,_metadata_files),(original_nodes,_metadata_nodes)):
            for _path,_value in _rows:
                if _path in _target and _target[_path]!=tuple(_value):raise Held('original-metadata-vector-conflict')
                _target[_path]=tuple(_value)
        if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
            and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
            and (_close_actor is None or (_close_seal is not None
                and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                and globals().get(_close_dependency[0]) is _close_dependency[1]
                and _close_dependency[1].__code__ is _close_dependency[2]
                and _close_dependency[1](_close_seal[5])
                and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
        try:_final(_metadata_files,_metadata_nodes,())
        except Held as _error:
            if str(_error)=='ancestor-final':raise Held('archive-terminal-final-node') from None
            if str(_error)=='file-final':raise Held('archive-terminal-final-file') from None
            raise
        if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
            and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
            and (_close_actor is None or (_close_seal is not None
                and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                and globals().get(_close_dependency[0]) is _close_dependency[1]
                and _close_dependency[1].__code__ is _close_dependency[2]
                and _close_dependency[1](_close_seal[5])
                and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
        pending=[record];projection=[]
        while pending:
            value=pending.pop();kind=type(value)
            if kind is dict:
                keys=tuple(sorted(value));projection.append(('dict',keys))
                for name in reversed(keys):pending.append(value[name])
            elif kind in (list,tuple):projection.append((kind.__name__,len(value)));pending.extend(reversed(value))
            elif kind in (str,int,bool,float,bytes,type(None)):projection.append((kind.__name__,value))
            else:raise Held('archive-terminal-round-projection-type')
        if tuple(projection)!=original_seal or _ARCHIVE_TERMINAL_SEALS.get(self) is not original_seal or _ARCHIVE_TERMINAL_ROUNDS.get(self) is not record:raise Held('archive-terminal-round-final-registry')

    def reader_backup_preflight(self, *, projected=False):
        """Check actual backup access and volume lifetime before stopping reader."""
        runtime=self.continuous()['reader'];mounts=runtime['Mounts']
        configs=[row for row in mounts if row['Destination']=='/config']
        if projected:
            need(len(configs)==1,'reader-backup-config-root')
            source=configs[0]['Source'];rows=[row for row in self.plan['mounts'] if row['host']==source]
            need(len(rows)==1 and rows[0]['write'] is False
                 and self.mapping.child(source)==rows[0]['child'] and self.mapping.host(rows[0]['child'])==source,
                 'reader-backup-readonly-projection')
            for row in self.plan['mounts']:
                if row is rows[0]:continue
                for key in ('host','child'):
                    left=Path(row[key]);right=Path(rows[0][key])
                    need(not left.is_relative_to(right) and not right.is_relative_to(left),'reader-backup-projection-shadow')
        else:
            for row in mounts:
                if row['Type'] in ('bind','volume'):
                    need(self.mapping.child(row['Source'])==row['Source'],'backup-host-path-not-mounted-canonically')
        if not projected:
            for config in configs:
                root=Path(config['Source']);covering=[row for row in self.plan['mounts'] if root.is_relative_to(Path(row['host']))]
                need(bool(covering),'backup-host-path-not-mounted-canonically')
                depth=max(len(Path(row['host']).parts) for row in covering)
                selected=[row for row in covering if len(Path(row['host']).parts)==depth]
                need(len(selected)==1,'reader-backup-projection-shadow')
                for row in self.plan['mounts']:
                    if row is selected[0]:continue
                    for key in ('host','child'):
                        path=Path(row[key])
                        need(not path.is_relative_to(root) and not root.is_relative_to(path),'reader-backup-projection-shadow')
        for row in configs:
            if row['Type']!='volume':continue
            name=row.get('Name')
            need(row.get('Driver')=='local' and type(name) is str
                 and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*',name) is not None,'reader-backup-volume-driver')
            value=decode(self.engine.run(['volume','inspect',name],self.left()))
            need(type(value) is list and len(value)==1,'reader-backup-volume-inspect')
            volume=value[0]
            # A driver mount may detach at last consumer stop. Only default
            # local-volume directories have the required lifetime here.
            need(volume.get('Name')==name and volume.get('Driver')=='local' and volume.get('Scope')=='local'
                 and volume.get('Mountpoint')==row['Source'] and volume.get('Options') in (None,{}),
                 'reader-backup-volume-backing')
            self.emit('reader-config-volume-inspect.json',volume)
        need(same_runtime(self.continuous()['reader'],runtime),'reader-backup-original-runtime')

    def archive_phase_input(self,phase,payload,custody_context):
        need(phase in ('backup','execute','verify-terminal'),'archive-finite-phase')
        host_path=self.op/(phase+'-input.json');directory=self.op/phase
        if self in _CHILD_TREES:directory=_CHILD_TREES[self].phase(phase)
        else:directory.mkdir(mode=0o700)
        fact=tuple(five(nfs_lstat(directory)))
        need((fact[2]&0o777)==0o700 and fact[3]==(1000 if self in _CHILD_TREES else os.geteuid()),'archive-phase-private')
        _OUTPUT_NODES.setdefault(self,{})[str(directory)]=fact;self.sync(self.op)
        if self in _CHILD_TREES:
            self.left();need(self in _ARCHIVE_SOURCE_GROUPS,'archive-source-group-required')
            refs,tape=_ARCHIVE_SOURCE_GROUPS[self];need(encode(refs)==tape,'archive-source-original-graph')
            _CHILD_TREES[self].archive_sources(refs);self.left()
        provider=self.mapping.child_ref(self.phase_provider(phase));command=command_template(provider,phase,self.mapping.child(host_path))
        value=dict(payload,version=1,nonce=self.plan['nonce'],action='archive-one-backup' if phase=='backup' else 'archive-one',parent_sha256=self.source_ref['sha256'],command_template=command,operation=self.mapping.child(directory),selected_image=self.plan['selected_image'],sdk_map=self.mapping.child_ref(self.plan['sdk_map']))
        if phase=='backup':
            value.update(native=copy.deepcopy(self.plan['native']),bounds=copy.deepcopy(self.plan['bounds']),seconds=max(1,int(self.left())))
            if self.plan.get('publication_geometry',{}).get('version')==3:
                configs=[row for row in payload['runtime']['Mounts'] if row['Destination']=='/config']
                need(len(configs)==1 and configs[0].get('RW') is True and (configs[0]['Type']=='bind' or configs[0]['Type']=='volume' and configs[0].get('Driver')=='local' and type(configs[0].get('Name')) is str and bool(configs[0]['Name'])) and all(type(m.get('Destination')) is str and not m['Destination'].startswith('/config/') for m in payload['runtime']['Mounts']), 'archive-backup-original-config-mount')
                host=configs[0]['Source']; child=self.mapping.child(host)
                need(self.mapping.host(child)==host,'archive-backup-original-config-projection')
                value.update(version=2,config_binding=dict(host=host,child=child,signature9=nine(nfs_lstat(host))))
        else:
            request=decode(read(self.plan['producer_inputs']['archive_request']))
            value.update(owner=request['owner'],operation_id=request['operation_id'])
        if self.plan.get('version') in (11,12,13) and phase=='execute':
            value.update(version=2,terminal_mode='same-child-v1')
            if self.plan['version']==13:value.update(version=3,terminal=request.get('terminal','forward'),publication_protocol='rename-link-v1')
            if self.plan.get('publication_geometry',{}).get('version')==3:
                need(request['version']==2,'archive-configured-no-fixture-transition')
                original=copy.deepcopy(self.plan['configured_original']);original['path']=self.mapping.child(original['path'])
                value.update(version=5,selected_original=original)
            if request['version']==3:
                originals=archive_fixture_inputs(self.plan,request)
                value.update(version=4,fixture_originals={role:self.mapping.child_ref(ref) for role,ref in originals.items()})
        ref=self.emit(phase+'-input.json',value);actual=actual_command(command,ref['sha256'])
        if phase!='backup':
            need(custody_context is not None,'archive-phase-custody-required')
            invocation=dict(input_path=self.mapping.child(ref['path']),input_sha256=ref['sha256'],parent_sha256=self.source_ref['sha256'],provider_sha256=self.plan['provider']['sha256'],command=actual,nonce=self.plan['nonce'])
            supplied=self.produce('phase-custody',dict(custody_context,phase=phase,invocation=invocation,stage='prebirth'))
            need(set(supplied)=={'reader','proofs','birth_seed'} and 'native_scope' not in supplied['proofs'] and 'archive_sdk_map' in supplied['proofs'],'archive-owning-prebirth-custody')
            need(supplied['proofs']['archive_sdk_map']==self.plan['sdk_map'],'archive-original-SDK-proof')
            seed=copy.deepcopy(supplied['birth_seed'])
            need(set(seed)=={'version','kind','invocation','parent_source','birth_source','config','worker_library','selected_image'} and type(seed['version']) is int and seed['version']==1 and seed['kind']=='selected-child-native-scope-birth' and seed['invocation']==invocation and seed['parent_source']==self.mapping.child_ref(self.source_ref) and seed['birth_source']==dict(path='/app/mylar3/mylar/publication_native_scope_birth.py',sha256=self.plan['birth_source_sha256']) and seed['selected_image']==self.plan['selected_image'],'archive-prebirth-source-binding')
            seed['deadline_seconds']=max(1,int(self.left()))
            seedref=self.emit(phase+'-input.birth.json',seed)
            _PHASES[self][phase]=dict(phase=phase,input=copy.deepcopy(ref),invocation=invocation,reader=copy.deepcopy(supplied['reader']),proofs={k:self.mapping.child_ref(v) for k,v in supplied['proofs'].items()},seed=seed,seed_ref=seedref,accepted=False)
        need(tuple(five(nfs_lstat(directory)))==fact,'archive-phase-original-directory')
        return ref,actual

    def phase_write(self,row,phase):
        if Path(row['host'])==self.op:return True
        if self.plan.get('action')!='archive-one':return row['write'] and phase=='execute'
        if phase=='execute':return row['write']
        if phase=='verify-terminal':
            scope=decode(read(self.plan['producer_inputs']['archive_scopes']))
            return row['write'] and row['host']==scope['scratch']
        return False

    def archive_publication_facts(self,message,input_ref):
        need(message['archive_publication']=={'version':1,'protocol':'rename-link-v1'} and self not in _ARCHIVE_PUBLICATION_REQUESTS,'archive-publication-one-original-request')
        module=_NFS_ADAPTERS.get(self);need(module is not None,'archive-publication-original-nfs-owner')
        g,record=module.record(self,'consumed')
        need(record['execute']==input_ref,'archive-publication-original-execute-binding')
        ref=self.generated.get(str(self.op/'archive-nfs-ready.json'));need(ref is not None,'archive-publication-original-ready-ref')
        facts=decode(read(ref));request=decode(read(self.plan['producer_inputs']['archive_request']))
        library=self.mapping.host(self.plan['native']['roots'][0])
        need(facts['kind']=='archive-one-owning-active-to-stopped-nfs-facts' and facts['execute_input']==input_ref and facts['nonce']==self.plan['nonce'] and facts['owner']==request['owner'] and facts['operation_id']==request['operation_id'] and facts['mount']==record['canary'].mount and facts['device']==record['canary'].device and facts['mount']['fstype']=='nfs4','archive-publication-original-ready-join')
        need(nfs_lstat(library).st_dev==facts['device'],'archive-publication-original-library-device')
        result=dict(version=1,protocol='rename-link-v1',nonce=self.plan['nonce'],input_sha256=input_ref['sha256'],parent_sha256=self.source_ref['sha256'],owner=copy.deepcopy(request['owner']),operation_id=request['operation_id'],library=library,mount=copy.deepcopy(facts['mount']),device=facts['device'],execution_authority=False,publication_acceptance=False)
        need(self in _ARCHIVE_COMMON_ROOTS,'archive-publication-common-root-required')
        geometry=_ARCHIVE_COMMON_ROOTS[self];check_common_root(geometry);result['geometry']=child_publication_geometry(geometry[1])
        record['canary'].close();self.continuous();self.left();read(ref)
        check_common_root(geometry)
        _ARCHIVE_PUBLICATION_REQUESTS[self]=encode(result);return result

    def execute_archive(self, _resume=checked_reader_resumed_profile, _resume_code=checked_reader_resumed_profile.__code__, _definitions=completion_definitions_guard, _definition_code=completion_definitions_guard.__code__, _definition_defaults=completion_definitions_guard.__defaults__, _kernel=completion_fd_locked, _kernel_code=completion_fd_locked.__code__, _final=final, _final_code=final.__code__, _final_defaults=final.__defaults__):
        _close_actor = self.owner_reads
        _close_seal = _OWNER_READ_SEALS.get(_close_actor) if _close_actor is not None else None
        _close_dependency = _close_seal[5][0] if _close_seal is not None else None
        completion_slot=[None]
        try:
            nfs=_NFS_ADAPTERS.get(self);need(nfs is not None,'archive-NFS-owner-required')
            need(callable(getattr(self.observer,'partition',None)),'archive-terminal-vector-implementation')
            for ref in (self.plan['backup_provider'],self.plan['observer']):read(ref)
            for ref in (self.plan['provider'],self.plan['backup_provider']):
                module=pinned_module(ref);need(getattr(module,'PARENT_SOURCE_SHA',None)==self.source_ref['sha256'],'archive-reviewed-parent-pin-required-before-stop')
            nfs.preflight(self)
            if self in _NFS_SOURCE_CONTEXTS:nfs.run_active_retained(self)
            else:nfs.run_active(self)
            self.reader_backup_preflight(projected=self.plan.get('publication_geometry',{}).get('version')==3)
            restic='appdata_backup' in self.plan
            if restic:self.appdata_preflight()
            observed=nfs.stop_owned(self)
            runtime=copy.deepcopy(observed['reader'])
            for mount in runtime['Mounts']:
                if mount['Type'] in ('bind','volume') and self.plan.get('publication_geometry',{}).get('version')!=3:need(self.mapping.child(mount['Source'])==mount['Source'],'archive-backup-host-canonical-bind')
            if restic:backup=self.appdata_backup()
            else:
                inp,cmd=self.phase_input('backup',dict(runtime=runtime));backup=self.child_phase('backup',inp,cmd)
                backup=dict(backup,manifest=self.child_control(backup['manifest'],self.mapping.child(self.op/'backup'/'reader-backup'/'manifest.json')),restore_root=self.mapping.host(backup['restore_root']))
            # Child backup control refs use canonical HOST mount spelling. No
            # copied HOST inode is asserted as a CHILD inode at birth.
            controls=self.produce('backup-controls',dict(backup=backup,observations=observed))
            need(set(controls)=={'controls','archive_scopes'} and set(controls['controls'])==ARCHIVE_ROLES,'archive-eight-neutral-roles')
            for ref in (*controls['controls'].values(),controls['archive_scopes']):read(ref)
            context=dict(backup=backup,controls=controls['controls'],archive_scopes=controls['archive_scopes'],observations=self.continuous())
            payload=dict(controls={k:self.mapping.child_ref(v) for k,v in controls['controls'].items()},archive_scopes=self.mapping.child_ref(controls['archive_scopes']))
            inp,cmd=self.phase_input('execute',payload,context)
            ready=self.produce('archive-nfs-ready',dict(input=inp,command=cmd,context=context));need(set(ready)=={'evidence'},'archive-NFS-finite-facts');read(ready['evidence'])
            report=self.child_phase('execute',inp,cmd,completion_slot=completion_slot)
            need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
            archive_completion_guard(self,completion_slot[0])
            request=decode(read(self.plan['producer_inputs']['archive_request']))
            need(report['kind']=='archive-one-owning-execute-observation' and report['owner']==request['owner'] and report['operation_id']==request['operation_id'] and report['outcome'] in ('observed-forward','observed-rollback'),'archive-execute-owning-result')
            if self.plan.get('version')==13:need(report['outcome']=='observed-'+request.get('terminal','forward'),'archive-original-request-terminal-outcome')
            need(all(report[k] is False for k in ('reader_index_acceptance','ordinary_import_grant','publication_acceptance','mutation_authority','automatic_replay')),'archive-execute-false-rights')
            originals=report['originals'];expected=self.mapping.child(self.op/'execute'/'execution-originals.json')
            need(type(originals) is dict and originals['path']==expected,'archive-original-fixed-execute-record')
            original_host=self.child_control(originals,expected);read(original_host)
            # ACK/report/record remain original references, never status-derived.
            ack=copy.deepcopy(self.generated[str(self.op/'execute-ack.json')]);ackvalue=decode(read(ack));reportref=ackvalue['report'];hostreport=self.child_control(reportref,self.mapping.child(self.op/'execute'/'execute-report.json'),'report')
            need(decode(read(hostreport))==report,'archive-original-execute-report')
            if self.plan.get('version') in (11,12,13):
                round_record=_ARCHIVE_TERMINAL_ROUNDS.get(self)
                need(round_record is not None and report==round_record['execute'],'archive-original-retained-execute-report')
                verified=copy.deepcopy(round_record['terminal'])
                self.close_archive_terminal_round(round_record)
            else:
                context.update(observations=self.continuous(),execution_originals=original_host)
                payload['execution_originals']=self.mapping.child_ref(original_host)
                inp,cmd=self.phase_input('verify-terminal',payload,context)
                verified=self.child_phase('verify-terminal',inp,cmd)
            need(verified['owner']==request['owner'] and verified['operation_id']==request['operation_id'] and verified['originals']==originals and verified['baseline']==report['baseline'] and verified['outcome']==report['outcome'],'archive-fresh-terminal-original-join')
            sdk=decode(read(self.plan['sdk_map']));phaseproof=self.op/('execute-input.native-scope.json' if self.plan.get('version') in (11,12,13) else 'verify-terminal-input.native-scope.json')
            scope_ref=self.generated.get(str(phaseproof))
            # accept_birth retains the independent HOST proof ref after exact
            # selected-child/source/mount/config-module observation joins.
            need(scope_ref is not None,'archive-original-accepted-native-scope')
            native=decode(read(scope_ref));image_sources={native[k]['path']:native[k] for k in ('config_module','main_module')}
            mapper=self.terminal_mapper()
            vectors=self.observer.partition(verified,path_mapper=mapper,sdk_map=sdk,mounts=copy.deepcopy(self.plan['mounts']),image_sources=image_sources)
            files={str(k):tuple(v) for k,v in vectors['files'].items()};nodes={str(k):tuple(v) for k,v in vectors['nodes'].items()};claims=tuple((str(k),None if v is None else tuple(v)) for k,v in vectors['claims'].items());absent=tuple(vectors['absent']);names=tuple((str(k),tuple(v)) for k,v in vectors['censuses'].items())
            for ref in (original_host,ack,hostreport):
                need(ref['path'] not in files or files[ref['path']]==tuple(ref['signature9']),'archive-terminal-original-ref-conflict');files[ref['path']]=tuple(ref['signature9'])
            for group,original in ((files,self.files),(nodes,self.nodes)):
                for path,value in original.items():
                    value=tuple(value);need(path not in group or group[path]==value,'archive-terminal-original-control-conflict');group[path]=value
            for path,ref in self.generated.items():
                path=ref['path']
                value=tuple(ref['signature9']);need(path not in files or files[path]==value,'archive-terminal-generated-conflict');files[path]=value
            for path,value in _OUTPUT_NODES.get(self,{}).items():
                need(path not in nodes or nodes[path]==value,'archive-terminal-phase-node-conflict');nodes[path]=value
            need(str(self.op) not in nodes or nodes[str(self.op)]==self.op_fact,'archive-operation-original-conflict');nodes[str(self.op)]=self.op_fact
            intent=self.emit('resume-intent.json',dict(reader=self.plan['reader']['id'],outcome=verified['outcome'],child_image_vectors=dict(files=vectors['child_image_files'],nodes=vectors['child_image_nodes'],claims=vectors['child_image_claims']),reader_index_acceptance=False,publication_acceptance=False,automatic_replay=False))
            files[intent['path']]=tuple(intent['signature9'])
            if restic:names=self.appdata_final(files,nodes,names)
            self.continuous();seconds=self.left()
            # Last semantic, source, engine and mapping callbacks have finished.
            for path,expected_names in names:
                if tuple(sorted(nfs_names(path)))!=expected_names:raise Held('archive-resume-census')
            for path,value in claims:
                try:z=nfs_lstat(path)
                except FileNotFoundError:
                    if value is not None:raise Held('archive-resume-missing-claim')
                    continue
                actual=(z.st_dev,z.st_ino,z.st_mode,z.st_uid,z.st_gid,None if z.st_mode&0o170000==0o040000 else z.st_nlink)
                if value is None or actual!=value:raise Held('archive-resume-claim')
            for path in absent:
                try:nfs_lstat(path)
                except FileNotFoundError:continue
                raise Held('archive-resume-absence')
            _metadata_files = {}; _metadata_nodes = {}
            for _rows, _target in ((files.items(),_metadata_files),(nodes.items(),_metadata_nodes)):
                for _path,_value in _rows:
                    if _path in _target and _target[_path]!=tuple(_value):raise Held('original-metadata-vector-conflict')
                    _target[_path]=tuple(_value)
            if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                and (_close_actor is None or (_close_seal is not None
                    and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                    and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                    and globals().get(_close_dependency[0]) is _close_dependency[1]
                    and _close_dependency[1].__code__ is _close_dependency[2]
                    and _close_dependency[1](_close_seal[5])
                    and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
            try:_final(_metadata_files,_metadata_nodes,())
            except Held as _error:
                if str(_error)=='ancestor-final':raise Held('archive-resume-node') from None
                if str(_error)=='file-final':raise Held('archive-resume-file') from None
                raise
            if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                and (_close_actor is None or (_close_seal is not None
                    and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                    and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                    and globals().get(_close_dependency[0]) is _close_dependency[1]
                    and _close_dependency[1].__code__ is _close_dependency[2]
                    and _close_dependency[1](_close_seal[5])
                    and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
            need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
            archive_completion_guard(self,completion_slot[0])
            if time.monotonic()>=self.deadline:raise Held('archive-resume-deadline')
            resumed=self.engine.run(['start',self.plan['reader']['id']],seconds).decode().strip();need(resumed==self.plan['reader']['id'],'archive-resume-ACK-unknown')
            current=self.inspect(resumed);need(_resume.__code__ is _resume_code and _resume(self.baselines['reader'],current,self.plan['reader']['id']) and _resume.__code__ is _resume_code,'archive-compatible-reader-resume')
            need(_definitions.__code__ is _definition_code and _definitions.__defaults__ is _definition_defaults,'archive-completion-original-definition-check');_definitions()
            archive_completion_guard(self,completion_slot[0])
            self.phase='complete'
            complete=self.emit('complete.json',dict(version=1,action='archive-one',outcome='parent-complete',reader_index_acceptance=False,ordinary_import_grant=False,publication_acceptance=False,automatic_replay=False))
            # Best effort and after completion: a cleanup failure is recorded, never raised.
            if restic:self.appdata_cleanup()
            return complete
        except BaseException:
            self.phase='uncertain';raise Held('archive-parent-uncertain-hold-no-replay-or-resume') from None
        finally:
            primary=sys.exc_info()[0] is not None
            _ARCHIVE_COMPLETION_LOCKS.pop(self,None)
            record=completion_slot[0]
            if record is not None:
                error=None
                for fd in (record[1],record[6]):
                    try:
                        need(_kernel.__code__ is _kernel_code,'archive-completion-cleanup-checker-changed')
                        owned=_kernel(fd,record[3][0][1])
                        need(_kernel.__code__ is _kernel_code,'archive-completion-cleanup-checker-changed')
                        if owned:os.close(fd)
                    except BaseException as current:
                        if error is None:error=current
                if error is not None and not primary:raise error

    def execute(self, _resume=checked_reader_resumed_profile, _resume_code=checked_reader_resumed_profile.__code__, _final=final, _final_code=final.__code__, _final_defaults=final.__defaults__):
        _close_actor = self.owner_reads
        _close_seal = _OWNER_READ_SEALS.get(_close_actor) if _close_actor is not None else None
        _close_dependency = _close_seal[5][0] if _close_seal is not None else None
        if self.plan.get('action')=='archive-one':return self.execute_archive()
        operation_path = str(self.op); operation_original = tuple(self.op_fact)
        try:
            # Checked producer implementation availability is required BEFORE
            # any stop/execute; callable presence creates no runtime authority.
            need(all(callable(getattr(self.producer, name, None)) for name in
                     ('terminal_observation', 'terminal_phase_custody')), 'terminal-producer-implementation-required')
            need(callable(getattr(self.observer, 'observe_mapped_with_originals', None)), 'terminal-observer-implementation-required')
            nfs_module=_NFS_ADAPTERS.get(self)
            need(nfs_module is not None,'nfs-owning-module-required')
            nfs_module.preflight(self)  # implementation and source evidence before stop
            if self in _NFS_SOURCE_CONTEXTS:nfs_module.run_active_retained(self)
            else:nfs_module.run_active(self) # legacy exact process-local factory
            self.reader_backup_preflight()
            observed=nfs_module.stop_owned(self)
            runtime = copy.deepcopy(observed['reader'])
            # Provider backup sees canonical host config roots also mounted in child.
            for mount in runtime['Mounts']:
                if mount['Type'] in ('bind','volume'):
                    need(self.mapping.child(mount['Source']) == mount['Source'], 'backup-host-path-not-mounted-canonically')
            inp, command = self.phase_input('backup', dict(runtime=runtime))
            backup = self.child_phase('backup', inp, command)
            controls = self.produce('backup-controls', dict(backup=backup, observations=observed))
            need(set(controls) == {'controls'} and set(controls['controls']) == ROLES, 'nine-role-producer')
            for value in controls['controls'].values():
                read(value)
            reports = {}
            for phase in ('prepare', 'execute'):
                context = dict(backup=backup, controls=controls['controls'], observations=self.continuous())
                payload = dict(controls={k: self.mapping.child_ref(v) for k, v in controls['controls'].items()})
                inp, command = self.phase_input(phase, payload, context)
                if phase == 'execute':
                    nfs = self.produce('nfs-ready', dict(input=inp, command=command, context=context))
                    need(set(nfs) == {'evidence'}, 'nfs-producer-schema'); read(nfs['evidence'])
                reports[phase] = self.child_phase(phase, inp, command)
            execute_ack = copy.deepcopy(self.generated[str(self.op/'execute-ack.json')])
            terminal = self.produce('terminal-observation', dict(
                backup=backup, controls=controls['controls'], observations=self.continuous(),
                execute_action=self.plan['action_inputs']['execute'], execute_ack=execute_ack))
            need(set(terminal) == {'manifest', 'outcome'} and terminal['outcome'] in
                 ('observed-forward', 'observed-rollback'), 'terminal-producer-schema')
            read(terminal['manifest'])
            context = dict(backup=backup, controls=controls['controls'], observations=self.continuous(),
                           terminal_manifest=terminal['manifest'], execute_ack=execute_ack)
            payload = dict(controls={k: self.mapping.child_ref(v) for k, v in controls['controls'].items()},
                           terminal_manifest=self.mapping.child_ref(terminal['manifest']), execute_ack=self.mapping.child_ref(execute_ack))
            inp, command = self.phase_input('verify-terminal', payload, context)
            # Fresh selected child/birth independently verifies factual state;
            # neither its six-field ACK nor its report grants resume.
            self.child_phase('verify-terminal', inp, command)
            mapper = self.terminal_mapper()
            result, originals = self.observer.observe_mapped_with_originals(
                terminal['manifest'], source_sha256=self.plan['observer']['sha256'], path_mapper=mapper)
            need(result['outcome'] == terminal['outcome']
                 and all(result[k] is False for k in ('publication_acceptance', 'mutation_authority',
                         'reader_resume_authority', 'recovery_capability', 'application_quiescence_verified')),
                 'observer-factual-outcome')
            need(set(originals) == {'files', 'nodes', 'absent', 'censuses'}
                 and originals['files'] and originals['nodes'], 'observer-original-vectors')
            # Primitive snapshots precede emit/copy/engine/deadline callbacks.
            files = {str(k): tuple(v) for k, v in originals['files'].items()}
            nodes = {str(k): tuple(v) for k, v in originals['nodes'].items()}
            absent = tuple(str(k) for k in originals['absent'])
            censuses = tuple((str(k), tuple(v)) for k, v in originals['censuses'].items())
            for group, admitted in ((files, self.files), (nodes, self.nodes)):
                for path, vector in admitted.items():
                    vector = tuple(vector)
                    if path in group and group[path] != vector:
                        raise Held('resume-original-conflict')
                    group[path] = vector
            for path, ref in self.generated.items():
                path=ref['path']
                vector = tuple(ref['signature9'])
                if path in files and files[path] != vector:
                    raise Held('resume-generated-conflict')
                files[path] = vector
            for path,fact in _OUTPUT_NODES.get(self,{}).items():
                if path in nodes and nodes[path]!=fact:raise Held('resume-output-node-conflict')
                nodes[path]=fact
            if operation_path in nodes and nodes[operation_path] != operation_original:
                raise Held('resume-operation-original-conflict')
            nodes[operation_path] = operation_original
            intent = self.emit('resume-intent.json', dict(reader=self.plan['reader']['id'], factual_observation=result,
                                                         automatic_replay=False, publication_acceptance=False))
            intent_path = intent['path']; intent_original = tuple(intent['signature9'])
            if intent_path in files and files[intent_path] != intent_original:
                raise Held('resume-intent-original-conflict')
            files[intent_path] = intent_original
            self.continuous(); seconds = self.left()
            # All semantic/engine/producer callbacks have completed.
            for path, expected in censuses:
                if tuple(sorted(nfs_names(path))) != expected:
                    raise Held('resume-namespace-final')
            for path in absent:
                try:
                    nfs_lstat(path)
                except FileNotFoundError:
                    continue
                raise Held('resume-absence-final')
            _metadata_files = {}; _metadata_nodes = {}
            for _rows, _target in ((files.items(),_metadata_files),(nodes.items(),_metadata_nodes)):
                for _path,_value in _rows:
                    if _path in _target and _target[_path]!=tuple(_value):raise Held('original-metadata-vector-conflict')
                    _target[_path]=tuple(_value)
            if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                and (_close_actor is None or (_close_seal is not None
                    and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                    and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                    and globals().get(_close_dependency[0]) is _close_dependency[1]
                    and _close_dependency[1].__code__ is _close_dependency[2]
                    and _close_dependency[1](_close_seal[5])
                    and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
            try:_final(_metadata_files,_metadata_nodes,())
            except Held as _error:
                if str(_error)=='ancestor-final':raise Held('resume-ancestor-final') from None
                if str(_error)=='file-final':raise Held('resume-file-final') from None
                raise
            if not (_final is final and _final.__code__ is _final_code and _final.__defaults__ is _final_defaults
                and self.owner_reads is _close_actor and _OWNER_READS is _close_actor
                and (_close_actor is None or (_close_seal is not None
                    and _OWNER_READ_SEALS.get(_close_actor) is _close_seal
                    and _close_actor.registry is _OWNER_READ_SEALS and _close_actor.seal is _close_seal
                    and globals().get(_close_dependency[0]) is _close_dependency[1]
                    and _close_dependency[1].__code__ is _close_dependency[2]
                    and _close_dependency[1](_close_seal[5])
                    and any(row[0]=='final' and row[1] is _final and row[2] is _final_code for row in _close_seal[5])))):raise Held('original-metadata-closure-binding')
            # Root still supplies real fresh producer/image/NFS acceptance before invocation.
            if time.monotonic()>=self.deadline:raise Held('resume-deadline')
            resumed = self.engine.run(['start', self.plan['reader']['id']], seconds).decode().strip()
            need(resumed == self.plan['reader']['id'], 'resume-ACK-unknown')
            current = self.inspect(resumed)
            need(_resume.__code__ is _resume_code and _resume(self.baselines['reader'],current,self.plan['reader']['id']) and _resume.__code__ is _resume_code, 'compatible-resume')
            self.phase = 'complete'
            return self.emit('complete.json', dict(version=2, nonce=self.plan['nonce'], outcome='parent-complete',
                                                   publication_acceptance=False, automatic_replay=False))
        except BaseException:
            self.phase = 'uncertain'
            raise Held('parent-uncertain-evidence-retained-no-replay-or-resume') from None


def install_configure(config):
    """Apply a verified installation's INSTALL-CONFIG.json once (SOURCE-TRUST.md).

    Installed sources are the reviewed bytes; only the launcher that re-derived
    the installation calls this. Unconfigured modules keep refusing defaults.
    """
    global CHILD_CONTROL_PROJECTION_ENABLED, CHILD_CONTROL_SOURCE_SHA, WORKER_OBSERVATION_ENABLED
    global WORKER_OBSERVATION_ORIGINALS, WORKER_OBSERVATION_IMAGE, WORKER_OBSERVATION_IMAGE_ORIGINAL
    need(CHILD_CONTROL_PROJECTION_ENABLED is False and WORKER_OBSERVATION_ENABLED is False, 'install-config-once')
    need(type(config) is dict and set(config) == {'version', 'child_control_source_sha256', 'worker_observation'}
         and type(config['version']) is int and config['version'] == 1
         and digest(config['child_control_source_sha256']), 'install-config-shape')
    worker = config['worker_observation']
    if worker is not None:
        need(type(worker) is dict and set(worker) == {'originals', 'image', 'image_original'}
             and type(worker['originals']) is dict and set(worker['originals']) == {'mode', 'source', 'image_sources'}
             and type(worker['image']) is str and re.fullmatch('sha256:[0-9a-f]{64}', worker['image'])
             and type(worker['image_original']) is dict and set(worker['image_original']) == {'path', 'sha256', 'signature9'},
             'install-config-worker')
        WORKER_OBSERVATION_ORIGINALS = copy.deepcopy(worker['originals'])
        WORKER_OBSERVATION_IMAGE = worker['image']
        WORKER_OBSERVATION_IMAGE_ORIGINAL = copy.deepcopy(worker['image_original'])
        WORKER_OBSERVATION_ENABLED = True
    CHILD_CONTROL_SOURCE_SHA = config['child_control_source_sha256']
    CHILD_CONTROL_PROJECTION_ENABLED = True


def run_operation(plan_ref, source_ref, *, engine, configured=None, nfs_sources=None, nfs_intents=None):
    """Explicit owning integration; forward original configured inputs unchanged."""
    owner = None
    try:
        if configured is None and nfs_sources is None and nfs_intents is None:
            owner = LifecycleParent(plan_ref, source_ref, engine)
        else:
            owner = LifecycleParent(plan_ref, source_ref, engine,configured=configured,nfs_sources=nfs_sources,nfs_intents=nfs_intents)
        return owner.execute()
    finally:
        primary = sys.exc_info()[1]
        try:
            actor = getattr(owner, 'owner_reads', None) if owner is not None else _OWNER_READS
            release_owner_reads(actor)
        except BaseException:
            if primary is None:raise


if __name__ == '__main__':
    raise SystemExit('Source proposal: accepted owning producer/runtime integration required')
