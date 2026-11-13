"""Host-only Native event observation for archive app-data writer exclusion.

Derived from the existing pack observer. Only the absolute local Docker
transport/environment and high-descriptor poll wait differ. This observer
cannot pause a service or mint lifecycle/publication authority.
"""
import json
import os
import threading
import time

SOURCE_CLASS_SHA256 = '61ee2ce103e38a5f2a97afdae4651047a24e9f43b0d7cc9308ef7dcdf6aa43dc'
_NATIVE_EVENT_QUARANTINE = []


def need(value, reason):
    if not value:
        raise ValueError(reason)


def five(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid)


def implementation():
    """Original observer and transport dependencies, captured before callbacks."""
    import select
    import subprocess
    import sys
    import builtins
    namespace = globals()
    owner = _NativePauseEvents
    members = tuple(vars(owner).items())
    functions = tuple(value.__func__ if isinstance(value, staticmethod) else value
                      for _, value in members if callable(value) or isinstance(value, staticmethod))
    decoder = json._default_decoder
    decoder_class = type(decoder)
    decoder_members = tuple(vars(decoder_class).items())
    decoder_values = tuple(vars(decoder).items())
    decoder_memo = tuple(decoder.memo.items())
    functions += (need, five, json.loads, json.detect_encoding)
    functions += tuple(value for _, value in decoder_members if callable(value) and hasattr(value, '__code__'))
    functions += tuple(value for _, value in decoder_values if callable(value) and hasattr(value, '__code__'))
    codes = tuple((value, value.__code__, value.__defaults__, value.__kwdefaults__,
                   None if value.__kwdefaults__ is None else tuple(value.__kwdefaults__.items())) for value in functions)
    kernels = tuple((module, name, getattr(module, name)) for module, names in (
        (os, ('getpid', 'fstat', 'read', 'set_blocking', 'get_blocking')),
        (threading, ('get_ident',)), (time, ('time_ns', 'monotonic')),
        (select, ('poll', 'POLLIN')), (subprocess, ('Popen', 'PIPE', 'DEVNULL', 'TimeoutExpired')),
        (json, ('loads', 'detect_encoding', 'JSONDecoder', '_default_decoder')),
        (builtins, ('__import__',))) for name in names)
    modules = tuple((name, module) for name, module in
                    (('json', json), ('os', os), ('threading', threading), ('time', time),
                     ('select', select), ('subprocess', subprocess)))
    imports = sys.modules
    originals = (need, five, _NATIVE_EVENT_QUARANTINE, SOURCE_CLASS_SHA256)
    def close():
        current = vars(owner)
        if (namespace.get('_NativePauseEvents') is not owner or
                tuple(current) != tuple(name for name, _ in members) or
                any(current.get(name) is not value for name, value in members) or
                any(value.__code__ is not code or value.__defaults__ is not defaults or
                    value.__kwdefaults__ is not kwdefaults or
                    (kwdefaults is not None and (tuple(kwdefaults) != tuple(key for key, _ in items) or
                     any(kwdefaults[key] is not original for key, original in items)))
                    for value, code, defaults, kwdefaults, items in codes) or
                any(getattr(module, name) is not value for module, name, value in kernels) or
                sys.modules is not imports or any(imports.get(name) is not module for name, module in modules) or
                any(namespace.get(name) is not module for name, module in modules[:4]) or
                type(decoder) is not decoder_class or tuple(vars(decoder_class)) != tuple(name for name, _ in decoder_members) or
                any(vars(decoder_class).get(name) is not value for name, value in decoder_members) or
                tuple(vars(decoder)) != tuple(name for name, _ in decoder_values) or
                any(vars(decoder).get(name) is not value for name, value in decoder_values) or
                tuple(decoder.memo.items()) != decoder_memo or
                namespace.get('need') is not originals[0] or namespace.get('five') is not originals[1] or
                namespace.get('_NATIVE_EVENT_QUARANTINE') is not originals[2] or
                namespace.get('SOURCE_CLASS_SHA256') != originals[3]):
            raise ValueError('archive-native-event-original-implementation')
    return close


class _NativePauseEvents:
    """One finite pause interval on a live, lifecycle-filtered Docker stream.

    The pause record acknowledges subscription before Reader stop. This is not
    general Docker event gap detection: any unexpected transition, EOF, partial
    checkpoint record or output overflow holds this one finite interval.
    """
    def __init__(self,runtime):
        import subprocess
        self.owner=(os.getpid(),threading.get_ident());self.cid=runtime.ids['native']
        self.since=time.time_ns();self.events=();self.pending=b'';self.total=0;self.closed=False
        filters=['--filter','container='+self.cid]
        for action in ('pause','unpause','stop','kill','die','start','restart','destroy'):
            filters.extend(('--filter','event='+action))
        process=subprocess.Popen(['/usr/bin/docker','events','--since',str(self.since/10**9),*filters,
            '--format','{{json .}}'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,close_fds=True,
            env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
        stream=process.stdout
        self.process=process;self.stream=stream;self.origin=None
        try:
            fd=stream.fileno();identity=five(os.fstat(fd))
            # Capture actual objects and descriptor before setup callbacks.
            self.fd=fd;self.origin=(process,process.pid,stream,fd,identity,self.owner)
            os.set_blocking(fd,False)
        except BaseException as primary:
            if self.origin is None:
                # No initial FD witness: retain the stream without closing a
                # possibly reused number, but reap only our captured process.
                _NATIVE_EVENT_QUARANTINE.append(stream)
                try:self._stop(process)
                except BaseException as cleanup:raise primary from cleanup
            else:
                try:self.finish(self.origin)
                except BaseException as cleanup:raise primary from cleanup
            raise

    @staticmethod
    def _stop(process):
        if process.poll() is None:process.terminate()
        try:process.wait(timeout=2)
        except __import__('subprocess').TimeoutExpired:process.kill();process.wait(timeout=2)

    def check(self,original=None):
        original=self.origin if original is None else original
        need(type(original) is tuple and len(original)==6 and self.origin is original,
             'native-event-original-custody')
        process,pid,stream,fd,identity,owner=original
        need((os.getpid(),threading.get_ident())==owner and not self.closed
             and self.owner==owner and self.process is process and self.stream is stream
             and process.stdout is stream and self.fd==fd and stream.fileno()==fd
             and process.pid==pid and five(os.fstat(fd))==identity
             and os.get_blocking(fd) is False and process.poll() is None,
             'native-event-original-stream')

    def drain(self,original=None):
        self.check(original)
        while True:
            try:block=os.read(self.fd,65536)
            except BlockingIOError:break
            need(bool(block),'native-event-stream-EOF')
            self.total+=len(block);need(self.total<=65536,'native-event-output-bound')
            self.pending+=block
            while b'\n' in self.pending:
                line,self.pending=self.pending.split(b'\n',1)
                event=json.loads(line);stamp=event.get('timeNano')
                need(event.get('Type')=='container' and event.get('Actor',{}).get('ID')==self.cid
                     and type(stamp) is int and stamp>=self.since,'native-event-original-record')
                action=event.get('Action',event.get('status'))
                expected='pause' if not self.events else 'unpause' if len(self.events)==1 else None
                need(action==expected,'native-event-foreign-transition')
                self.events+=((action,stamp,line),)
        self.check(original)

    def expect(self,action,window,deadline,original=None):
        import select
        count=1 if action=='pause' else 2
        while True:
            self.drain(original)
            if len(self.events)>=count:
                need(len(self.events)==count and not self.pending and self.events[-1][0]==action
                     and window[0]<=self.events[-1][1]<=window[1],'native-event-command-window')
                return self.events[-1]
            left=deadline-time.monotonic();need(left>0,'native-event-original-deadline')
            poller=select.poll()
            poller.register(self.fd,select.POLLIN)
            poller.poll(max(1,int(min(left,1)*1000)))

    def paused(self,original=None):
        self.drain(original)
        need(len(self.events)==1 and self.events[0][0]=='pause' and not self.pending,
             'native-event-original-paused-interval')

    def finish(self,original=None):
        original=self.origin if original is None else original
        need(type(original) is tuple and len(original)==6,'native-event-cleanup-original')
        process,pid,stream,fd,identity,owner=original
        need((os.getpid(),threading.get_ident())==owner and process.pid==pid,
             'native-event-cleanup-owner')
        drift=(self.origin is not original or self.process is not process or self.stream is not stream or self.fd!=fd)
        if self.closed:
            need(not drift,'native-event-cleanup-field-drift');return
        self.closed=True
        primary=None
        try:self._stop(process)
        except BaseException as error:primary=error
        try:
            try:owned=stream.fileno()==fd and five(os.fstat(fd))==identity
            except (OSError,ValueError):owned=False
            if not owned:
                _NATIVE_EVENT_QUARANTINE.append(stream)
                raise ValueError('native-event-cleanup-FD-reused')
            stream.close()
            need(not drift,'native-event-cleanup-field-drift')
        except BaseException as cleanup:
            if primary is not None:raise primary from cleanup
            raise
        if primary is not None:raise primary
