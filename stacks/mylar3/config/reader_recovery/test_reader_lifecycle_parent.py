"""Explicit fake engine/producer fixtures; no installed or actual runtime proof."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parent
spec = importlib.util.spec_from_file_location('parent_candidate', ROOT / 'comic_reader_lifecycle_parent.py')
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)


def fixture_ref(path, value):
    path.write_bytes(value); path.chmod(0o600)
    return dict(path=str(path), sha256=hashlib.sha256(value).hexdigest(), signature9=p.nine(path.lstat()))


class EventTests(unittest.TestCase):
    """Exercise the owning event query rather than the transport fixtures' stub."""

    def setUp(self):
        self.parent = object.__new__(p.LifecycleParent)
        self.parent.plan = {key: dict(id=str(i) * 64) for i, key in
                            enumerate(('reader', 'held_native', 'held_worker'), 1)}
        self.parent.event_start = '1700000000'
        self.parent.phase = 'stopping'
        self.parent.left = lambda: 30
        self.calls = []
        self.reply = b''
        def run(args, seconds):
            self.calls.append((args, seconds))
            return self.reply
        self.parent.engine = types.SimpleNamespace(run=run)

    def event(self, key='held_native', action='restart'):
        return p.encode(dict(Actor=dict(ID=self.parent.plan[key]['id']), Action=action))

    def test_per_query_nanoseconds_keep_full_history_and_filters(self):
        times = [1700000000123456789 + i for i in range(2)]
        with patch.object(p.time, 'time_ns', side_effect=times), patch.object(
                p.time, 'time', side_effect=AssertionError('no float cutoff')):
            self.parent.events(); self.parent.events()
        self.assertEqual(len(self.calls), 2)
        for i, (args, seconds) in enumerate(self.calls):
            self.assertEqual(args, ['events', '--since', '1700000000', '--until',
                '1700000000.' + str(123456789 + i), '--filter',
                'container=' + self.parent.plan['reader']['id'], '--filter',
                'container=' + self.parent.plan['held_native']['id'], '--filter',
                'container=' + self.parent.plan['held_worker']['id'], '--format', '{{json .}}'])
            self.assertEqual(seconds, 30)
        self.assertEqual(self.parent.event_start, '1700000000')

    def test_clock_rollback_before_original_history_refuses_before_transport(self):
        with patch.object(p.time, 'time_ns', return_value=1699999999999999999):
            with self.assertRaisesRegex(p.Held, 'event-clock-before-original-history'):
                self.parent.events()
        self.assertEqual(self.calls, [])

    def test_wrong_actor_refused(self):
        self.reply = p.encode(dict(Actor=dict(ID='9' * 64), Action='health_status: healthy'))
        with self.assertRaisesRegex(p.Held, 'event-scope'): self.parent.events()

    def test_forbidden_actions_on_every_role(self):
        for key in self.parent.plan:
            for action in ('start', 'restart', 'unpause', 'destroy', 'kill', 'die'):
                with self.subTest(key=key, action=action):
                    self.parent.phase = 'stopped'
                    target = self.parent.plan[key]['id']
                    self.parent.engine.run = lambda args, seconds: (
                        self.event(key, action) if 'container=' + target in args else b'')
                    # Native pause/unpause outside an owned window has its own reason.
                    reason = ('native-unowned-pause-event' if key == 'held_native' and action == 'unpause'
                              else 'continuous-quiescence-event')
                    with self.assertRaisesRegex(p.Held, reason):
                        self.parent.events()

    def test_only_reader_kill_and_die_allowed_while_stopping(self):
        for action in ('kill', 'die'):
            self.reply = self.event('reader', action)
            self.parent.engine.run = lambda args, seconds: self.reply if 'container=' + '1' * 64 in args else b''
            self.parent.events()
            self.parent.phase = 'stopped'
            with self.assertRaisesRegex(p.Held, 'continuous-quiescence-event'): self.parent.events()
            self.parent.phase = 'stopping'

    def test_event_after_prior_cutoff_is_not_lost_on_next_full_history_query(self):
        def run(args, seconds):
            self.calls.append(args)
            # A restart at .500 is later than the first .100 cutoff, but must
            # remain in the next query's original full history at .900.
            return self.event('held_native') if 'container=' + '2' * 64 in args and args[4] >= '1700000000.500000000' else b''
        self.parent.engine.run = run
        with patch.object(p.time, 'time_ns', side_effect=[1700000000100000000, 1700000000900000000]):
            self.parent.events()
            with self.assertRaisesRegex(p.Held, 'continuous-quiescence-event'): self.parent.events()
        self.assertTrue(all(args[2] == '1700000000' for args in self.calls))

    def test_combined_interleaved_roles_keep_reader_stop_exception(self):
        frames = [self.event(key, 'health_status: healthy') for key in reversed(self.parent.plan)]
        frames += [self.event('reader', action) for action in ('kill', 'die')]
        self.reply = b'\n'.join(frames)
        self.parent.events()
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][0].count('--filter'), 3)

    def test_duplicate_role_ids_refuse_before_transport(self):
        self.parent.plan['held_native']['id'] = self.parent.plan['reader']['id']
        with self.assertRaisesRegex(p.Held, 'event-original-distinct-roles'):
            self.parent.events()
        self.assertEqual(self.calls, [])

    def test_readonly_event_callback_cannot_change_stop_phase(self):
        def run(args, seconds):
            self.parent.phase = 'stopping'
            return self.event('reader', 'die')
        self.parent.phase = 'stopped'; self.parent.engine.run = run
        with self.assertRaisesRegex(p.Held, 'event-original-phase'):
            self.parent.events()

    def test_event_callback_cannot_advance_original_history(self):
        def run(args, seconds):
            self.parent.event_start = '1700000001'
            return b''
        self.parent.engine.run = run
        with self.assertRaisesRegex(p.Held, 'event-original-history'):self.parent.events()

    def test_event_foreign_history_equality_never_runs(self):
        calls = []
        class Foreign:
            def __eq__(self, other):calls.append(True); return True
        def run(args, seconds):
            self.parent.event_start = Foreign()
            return b''
        self.parent.engine.run = run
        with self.assertRaisesRegex(p.Held, 'event-original-history'):self.parent.events()
        self.assertEqual(calls, [])

    def test_event_foreign_phase_equality_never_runs(self):
        calls = []
        class Foreign:
            def __eq__(self, other):calls.append(True); return True
        def run(args, seconds):
            self.parent.phase = Foreign()
            return b''
        self.parent.engine.run = run
        with self.assertRaisesRegex(p.Held, 'event-original-phase'):self.parent.events()
        self.assertEqual(calls, [])

    def test_lifetime_callback_cannot_advance_history_before_transport(self):
        def left():
            self.parent.event_start = '1700000001'
            return 30
        self.parent.left = left
        with self.assertRaisesRegex(p.Held, 'event-original-history'):self.parent.events()
        self.assertEqual(self.calls, [])

    def test_malformed_actor_refuses_without_foreign_lookup(self):
        for actor in (None, [], {'ID': []}, {'ID': None}, {}):
            with self.subTest(actor=actor):
                self.reply = p.encode(dict(Actor=actor, Action='health_status: healthy'))
                with self.assertRaisesRegex(p.Held, 'event-scope'):
                    self.parent.events()


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); self.root.chmod(0o700)
        self.operation = self.root / 'operation'; self.operation.mkdir(mode=0o700)
        self.provider = fixture_ref(self.root / 'provider.py', b'x = 1\n')
        self.source = fixture_ref(self.root / 'parent.py', b'x = 2\n')
        self.sdk = fixture_ref(self.root / 'sdk.json', b'{}')
        self.action = fixture_ref(self.root / 'action.json', b'{}')
        self.proof = fixture_ref(self.root / 'native.json', b'{}')
        self.parent = object.__new__(p.LifecycleParent)
        x = self.parent
        x.owner_reads = None
        x.plan = dict(nonce='a' * 64, operation=str(self.operation), selected_image='sha256:' + 'b' * 64,
                      provider=self.provider, sdk_map=self.sdk, action_inputs={'prepare': self.action, 'execute': self.action},
                      native=dict(data='/data', roots=['/library']), bounds=dict(files=100, bytes=100000),
                      admission_source_sha256='c' * 64)
        x.op = self.operation; x.op_fact = tuple(p.five(x.op.lstat()))
        x.plan['mounts'] = [dict(host=str(self.root), child='/fixture', write=False),
                            dict(host=str(self.operation), child='/operation', write=True)]
        x.mapping = p.Paths(x.plan['mounts'])
        x.source_ref = self.source; x.plan_ref = self.action; x.generated = {}; x.files = {}; x.nodes = {}
        x.thread = p.threading.get_ident(); x.deadline = p.time.monotonic() + 100; x.engine = object()
        x.core = p.encode(dict(plan=x.plan, files=x.files, nodes=x.nodes, source=x.source_ref,
                              input=x.plan_ref, engine=id(x.engine), thread=x.thread, deadline=x.deadline))
        p._CORES[x] = x.core; p._GENERATED[x] = p.encode(x.generated); p._PHASES[x] = {}
        # Explicit fixture projector for pre-existing transport controls only.
        # New semantics tests below load the actual source-pinned scope module.
        p._PROJECTORS[x] = lambda value: value
        x.plan['birth_source_sha256'] = 'e'*64
        x.core = p.encode(dict(plan=x.plan, files=x.files, nodes=x.nodes, source=x.source_ref,
                              input=x.plan_ref, engine=id(x.engine), thread=x.thread, deadline=x.deadline)); p._CORES[x] = x.core

    def ack(self):
        return dict(nonce='a' * 64, phase='prepare', source_sha256=self.provider['sha256'],
                    report=self.proof, publication_acceptance=False, reader_resume_authority=False)

    def test_exact_six_field_ack(self):
        self.assertEqual(p.validate_ack(self.ack(), 'prepare', 'a' * 64, self.provider['sha256']), self.proof)

    def test_old_four_field_ack_refused(self):
        a = self.ack(); del a['reader_resume_authority']; del a['publication_acceptance']
        with self.assertRaises(p.Held): p.validate_ack(a, 'prepare', 'a' * 64, self.provider['sha256'])

    def test_ack_false_rights_identity(self):
        for key in p.FALSE_RIGHTS:
            for value in (True, 0, None):
                a = self.ack(); a[key] = value
                with self.assertRaises(p.Held): p.validate_ack(a, 'prepare', 'a' * 64, self.provider['sha256'])

    def test_wrong_phase_nonce_source(self):
        for key in ('nonce', 'phase', 'source_sha256'):
            a = self.ack(); a[key] = 'wrong'
            with self.assertRaises(p.Held): p.validate_ack(a, 'prepare', 'a' * 64, self.provider['sha256'])

    def test_duplicate_json(self):
        with self.assertRaises(p.Held): p.decode(b'{"a":1,"a":2}')

    def test_mount_bijection(self):
        self.assertEqual(self.parent.mapping.child(self.provider['path']), '/fixture/provider.py')
        self.assertEqual(self.parent.mapping.host('/fixture/provider.py'), self.provider['path'])

    def test_unmapped_path(self):
        with self.assertRaises(p.Held): self.parent.mapping.host('/elsewhere/provider.py')

    def test_shadowed_mount(self):
        mapper = p.Paths([dict(host=str(self.root), child='/fixture', write=False),
                          dict(host=str(self.operation), child='/fixture/provider.py', write=False)])
        with self.assertRaises(p.Held): mapper.child(self.provider['path'])

    def test_duplicate_mount(self):
        with self.assertRaises(p.Held): p.Paths([dict(host='/a', child='/x', write=False), dict(host='/b', child='/x', write=False)])

    def test_provider_real_command_contract(self):
        source = ROOT / '_reader_parent_fixtures' / 'fixture_provider.py'
        spec = importlib.util.spec_from_file_location('provider_real', source)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        template = p.command_template(dict(path=str(source), sha256=self.provider['sha256']), 'prepare', '/operation/prepare-input.json')
        actual = p.actual_command(template, 'd' * 64)
        args = types.SimpleNamespace(input_sha256='d' * 64, input='/operation/prepare-input.json',
                                     phase='prepare', source_sha256=self.provider['sha256'])
        self.assertEqual(module.actual_command(dict(command_template=template), args, actual), actual)

    def test_current_canonical_provider_command_contract(self):
        source = ROOT / 'comic_negative_reader_action.py'
        spec = importlib.util.spec_from_file_location('provider_current', source)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        ref = dict(path=str(source),sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        template = p.command_template(ref, 'prepare', '/operation/prepare-input.json')
        actual = p.actual_command(template, 'd'*64)
        args = types.SimpleNamespace(input_sha256='d'*64, input='/operation/prepare-input.json', phase='prepare', source_sha256=ref['sha256'])
        self.assertEqual(module.actual_command(dict(command_template=template),args,actual),actual)

    def test_current_canonical_provider_wrong_placeholder_position(self):
        source = ROOT / 'comic_negative_reader_action.py'
        spec = importlib.util.spec_from_file_location('provider_current',source)
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        template = p.command_template(dict(path=str(source),sha256='c'*64),'prepare','/operation/prepare-input.json')
        template[7]='<INPUT_SHA256>';template[9]='d'*64
        args=types.SimpleNamespace(input_sha256='d'*64,input='/operation/prepare-input.json',phase='prepare',source_sha256='c'*64)
        with self.assertRaises(module.Held):module.actual_command(dict(command_template=template),args,template)

    def test_duplicate_placeholder(self):
        with self.assertRaises(p.Held): p.actual_command(['<INPUT_SHA256>', '<INPUT_SHA256>'], 'd' * 64)

    def test_backup_input_no_circular_digest(self):
        value, command = self.parent.phase_input('backup', dict(runtime={}))
        doc = p.decode(p.read(value))
        self.assertEqual(doc['command_template'][-3], '<INPUT_SHA256>')
        self.assertEqual(command[-3], value['sha256'])
        self.assertFalse((self.operation / 'backup-input.lifecycle.json').exists())

    def prebirth(self, phase='prepare'):
        def produce(phase, context):
            seed = dict(version=1, kind='selected-child-native-scope-birth', invocation=context['invocation'],
                        parent_source=self.parent.mapping.child_ref(self.source),
                        birth_source=dict(path='/app/mylar3/mylar/publication_native_scope_birth.py', sha256='e'*64),
                        config=dict(path='/data/config.ini', sha256='f'*64), worker_library='/library',
                        selected_image=self.parent.plan['selected_image'])
            return dict(reader=dict(config_root='/config'), proofs={}, birth_seed=seed)
        self.parent.produce = produce
        payload=dict(controls={}); context=dict(backup={})
        if phase == 'verify-terminal':
            payload['terminal_manifest']=self.parent.mapping.child_ref(self.proof)
            context['terminal_manifest']=self.proof
            payload['execute_ack']=self.parent.mapping.child_ref(self.proof)
            context['execute_ack']=self.proof
        return self.parent.phase_input(phase, payload, context)

    def test_real_seed_after_actual_input_before_sidecar(self):
        value, command = self.prebirth()
        doc = p.decode((self.operation/'prepare-input.birth.json').read_bytes())
        self.assertEqual(doc['invocation']['command'], command)
        self.assertEqual(doc['invocation']['input_sha256'], value['sha256'])
        self.assertEqual(doc['parent_source']['path'], '/fixture/parent.py')
        self.assertNotIn('ancestors', doc)
        self.assertFalse((self.operation/'prepare-input.lifecycle.json').exists())

    def test_missing_custody_holds(self):
        with self.assertRaises(p.Held): self.parent.phase_input('prepare', {}, None)
        self.assertTrue((self.operation / 'prepare-input.json').exists())
        self.assertFalse((self.operation / 'prepare-input.lifecycle.json').exists())

    def test_exclusive_phase_input(self):
        self.parent.phase_input('backup', {})
        with self.assertRaises(FileExistsError): self.parent.phase_input('backup', {})

    def test_operation_replacement_holds_before_write(self):
        self.operation.rename(self.root / 'old-operation'); self.operation.mkdir(mode=0o700)
        with self.assertRaises(p.Held): self.parent.emit('proof.json', {})
        self.assertFalse((self.operation / 'proof.json').exists())

    def test_same_bytes_replacement_refused(self):
        raw = p.read(self.proof); path = Path(self.proof['path'])
        with path.open('rb'):  # Prevent inode reuse on same-tick replacement.
            path.unlink()
            path.write_bytes(raw)
        path.chmod(0o600)
        with self.assertRaises(p.Held): p.read(self.proof)

    def test_symlink_refused(self):
        path = Path(self.proof['path']); path.unlink(); path.symlink_to(self.action['path'])
        with self.assertRaises((p.Held, OSError)): p.read(self.proof)

    def test_private_mode_refused(self):
        Path(self.proof['path']).chmod(0o640)
        with self.assertRaises(p.Held): p.read(self.proof)

    def test_output_reseal_cannot_refresh_registry(self):
        self.parent.generated['forged'] = self.proof
        with self.assertRaises(p.Held): self.parent.left()

    def test_original_plan_reseal_cannot_refresh_registry(self):
        self.parent.plan['nonce'] = 'f' * 64; self.parent.core = b'forged'
        with self.assertRaises(p.Held): self.parent.left()

    def test_late_helper_claim_raw_final(self):
        original = self.root / 'source'; original.write_bytes(b'original'); fact = p.nine(original.lstat())
        files = {str(original): tuple(fact)}; shadow = self.root / 'shadow'
        with patch.object(p, 'nine', side_effect=AssertionError('no stat helpers in final')):
            shadow.symlink_to(original)
            with self.assertRaises(p.Held): p.final(files, {}, (str(shadow),))

    def test_producer_schema_requires_actual_phase(self):
        self.parent.plan['producer'] = self.proof
        self.parent.core = p.encode(dict(plan=self.parent.plan, files={}, nodes={}, source=self.source,
                                        input=self.action, engine=id(self.parent.engine), thread=self.parent.thread,
                                        deadline=self.parent.deadline))
        p._CORES[self.parent] = self.parent.core
        self.parent.producer = types.SimpleNamespace(produce=lambda phase, request, **kwargs: dict(version=1, phase='wrong', nonce='a' * 64, evidence={}))
        with self.assertRaises(p.Held): self.parent.produce('native-observation', {})

    def child_fixture(self, late=False, forged=False, phase='backup', skip_birth=False, bad_sequence=False, health_change=False, restart_change=False):
        x = self.parent
        self.continuous_fixture()
        rows = copy.deepcopy(x.baselines)
        x.continuous = lambda: copy.deepcopy(rows)
        input_ref, actual = self.prebirth(phase) if phase in ('prepare','verify-terminal') else x.phase_input('backup', dict(runtime={}))
        state = dict(FinishedAt='',StartedAt='start',ExitCode=0,Error='',Status='created', Running=False, Pid=0, Paused=False, Restarting=False, Dead=False, OOMKilled=False)
        cid = '4' * 64
        row = dict(Id=cid, Name='fixture', Image=x.plan['selected_image'], Path='/lsiopy/bin/python3', Args=actual[1:],
                   Config=dict(User='1000:1000', Entrypoint=['/lsiopy/bin/python3'], Cmd=actual[1:], OpenStdin=True, Tty=False,
                               Labels={'com.homelab.reader.lifecycle': 'reader-' + phase + '-' + x.plan['nonce'][:16]}),
                   HostConfig=dict(ReadonlyRootfs=True, Privileged=False, NetworkMode='none', IpcMode='private', PidMode='',
                                   CapDrop=['ALL'], SecurityOpt=['no-new-privileges'], PidsLimit=32, Memory=2*1024**3,
                                   MemorySwap=2*1024**3, RestartPolicy=dict(Name='no')),
                   Mounts=[dict(Type='bind', Source=str(self.root), Destination='/fixture', RW=False),
                           dict(Type='bind', Source=str(self.operation), Destination='/operation', RW=True)],
                   NetworkSettings={}, State=state)
        calls = []
        class Engine:
            def run(_, args, seconds):
                calls.append(args[0])
                if args[0] == 'create': return cid.encode()
                if args[0] == 'inspect': return p.encode([row])
                raise AssertionError(args)
            def interactive(_, identity, callback, seconds):
                state.update(Status='running', Running=True, Pid=123)
                message = dict(protocol='reader-lifecycle-pipe-v1', type='challenge', nonce=x.plan['nonce'],
                               input_sha256=input_ref['sha256'], parent_sha256=x.source_ref['sha256'],
                               sequence=1, challenge='e'*64)
                observed = p.decode(callback(message))
                self.assertEqual(observed['child_mounts'], row['Mounts'])
                self.assertIn('native', observed); self.assertIn('worker', observed)
                if phase in ('prepare','verify-terminal') and not skip_birth:
                    pending = p._PHASES[x][phase]
                    body = dict(version=1, kind='existing-native-configured-scope', invocation=pending['invocation'],
                                native=observed['native'], worker=observed['worker'], child_mounts=observed['child_mounts'],
                                config=dict(path='/data/config.ini', sha256='f'*64), config_module={}, main_module={},
                                worker_library='/library', tool_root='/opt/archiving-utils', ancestors={'/':[1,2,16877,1000,1000]})
                    proof = fixture_ref(self.operation/(phase+'-input.native-scope.json'), p.encode(body))
                    message.update(type='birth-commit', sequence=3 if bad_sequence else 2,
                                   birth=dict(source_sha256='e'*64, seed_sha256=pending['seed_ref']['sha256'],
                                              native_scope=x.mapping.child_ref(proof)))
                    reply = p.decode(callback(message))
                    self.assertEqual(reply['type'], 'birth-accepted')
                    del message['birth']; message.update(type='challenge', sequence=3, challenge='f'*64)
                    self.assertEqual(p.decode(callback(message))['sequence'], 3)
                state.update(Status='exited', Running=False, Pid=0, ExitCode=0)
                report = fixture_ref(self.operation / phase / (phase+'-report.json'),
                                     p.encode(dict(phase=phase, nonce=x.plan['nonce'],
                                              provider_continuity_verified=False, final_ack_required=True)))
                return dict(nonce=x.plan['nonce'], phase=phase, source_sha256=x.plan['provider']['sha256'],
                            report=x.mapping.child_ref(report), publication_acceptance=forged, reader_resume_authority=False)
        x.engine = Engine()
        del x.inspect
        x.core = p.encode(dict(plan=x.plan, files={}, nodes={}, source=x.source_ref, input=x.plan_ref,
                              engine=id(x.engine), thread=x.thread, deadline=x.deadline)); p._CORES[x] = x.core
        def produce(phase, context):
            result = dict(native=dict(inspect=copy.deepcopy(context['observations']['held_native'])), worker=copy.deepcopy(context['observations']['held_worker']), child_mounts=copy.deepcopy(row['Mounts']))
            if health_change:
                result['native']['inspect']['State']['Health']['Log'] = [{'End':'between-producer'}]
                result['worker']['State']['Health']['Log'] = [{'End':'between-producer'}]
            if restart_change: result['native']['inspect']['State']['StartedAt'] = 'restarted'
            if late: row['Config']['User'] = '0:0'
            return result
        x.produce = produce
        return x, input_ref, actual, calls

    def test_real_transport_fake_engine_challenge(self):
        x, inp, command, calls = self.child_fixture()
        result = x.child_phase('backup', inp, command)
        self.assertEqual(result['phase'], 'backup')
        self.assertNotIn('start', calls)
        self.assertTrue((self.operation/'backup-ack.json').exists())

    def test_challenge_freezes_list_node_before_producer_callback(self):
        x, inp, command, _ = self.child_fixture()
        path=str(self.root);x.nodes[path]=p.five(self.root.lstat());original=x.produce
        x.core=p.encode(dict(plan=x.plan,files=x.files,nodes=x.nodes,source=x.source_ref,input=x.plan_ref,engine=id(x.engine),thread=x.thread,deadline=x.deadline));p._CORES[x]=x.core
        def changed(*args):
            value=original(*args);self.root.chmod(0o710)
            x.nodes[path][:]=p.five(self.root.lstat())
            return value
        x.produce=changed
        with self.assertRaisesRegex(p.Held,'challenge-ancestor-final'):
            x.child_phase('backup', inp, command)

    def test_pipe_final_rejects_foreign_row_without_iteration(self):
        x, inp, command, _ = self.child_fixture()
        path=str(self.root);x.nodes[path]=p.five(self.root.lstat())
        engine=x.engine;x.engine=p.ScopedDocker();x.engine.run=engine.run;x.engine.interactive=engine.interactive;x.phase="backup"
        x.core=p.encode(dict(plan=x.plan,files=x.files,nodes=x.nodes,source=x.source_ref,input=x.plan_ref,engine=id(x.engine),thread=x.thread,deadline=x.deadline));p._CORES[x]=x.core
        p._DIALOGUES[x.engine]={'4'*64:object()};self.addCleanup(p._DIALOGUES.pop,x.engine,None)
        closed=[];called=[];real=p.nfs_lstat
        class Foreign:
            def __iter__(self):called.append(True);raise AssertionError('foreign row executed')
        def close(*args):closed.append(True)
        def sample(target):
            value=real(target)
            if closed and str(target)==path:x.nodes[path]=Foreign()
            return value
        with patch.object(p,'dialogue_close',side_effect=close),patch.object(p,'nfs_lstat',side_effect=sample):
            with self.assertRaisesRegex(p.Held,'challenge-original-pipe-logical-final'):
                x.child_phase('backup',inp,command)
        self.assertTrue(closed);self.assertFalse(called)

    def test_last_producer_changed_child_holds(self):
        x, inp, command, _ = self.child_fixture(late=True)
        with self.assertRaises(p.Held): x.child_phase('backup', inp, command)
        self.assertFalse((self.operation/'backup-ack.json').exists())

    def test_child_actual_ack_grant_refused(self):
        x, inp, command, _ = self.child_fixture(forged=True)
        with self.assertRaises(p.Held): x.child_phase('backup', inp, command)

    def test_actual_producer_inputs_roles(self):
        values = dict(schema=self.sdk, reviewed_selection=self.action, timestamp_evidence=self.proof)
        self.assertEqual(p.producer_inputs(values), values)

    def test_missing_producer_input_refused(self):
        with self.assertRaises(p.Held): p.producer_inputs(dict(schema=self.sdk))

    def test_last_input_read_cannot_change_earlier_input(self):
        values = dict(schema=self.sdk, reviewed_selection=self.action, timestamp_evidence=self.proof)
        real = p.read
        def late(value, private=True):
            raw = real(value, private)
            if value['path'] == self.proof['path']:
                Path(self.sdk['path']).chmod(0o640)
            return raw
        with patch.object(p, 'read', side_effect=late):
            with self.assertRaises(p.Held): p.producer_inputs(values)

    def birth_fixture(self):
        value, actual = self.prebirth(); pending = p._PHASES[self.parent]['prepare']
        fresh = dict(native={'inspect': {}}, worker={}, child_mounts=[], reader={})
        body = dict(version=1, kind='existing-native-configured-scope', invocation=pending['invocation'],
                    native=fresh['native'], worker=fresh['worker'], child_mounts=fresh['child_mounts'],
                    config=dict(path='/data/config.ini', sha256='f'*64, signature9=[0]*9),
                    config_module={}, main_module={}, worker_library='/library', tool_root='/opt/archiving-utils',
                    ancestors={'/': [123, 456, 16877, 1000, 1000], '/app': [123, 457, 16877, 1000, 1000]})
        host_proof = fixture_ref(self.operation/'prepare-input.native-scope.json', p.encode(body))
        child_ref = self.parent.mapping.child_ref(host_proof)
        child_ref['signature9'][0] += 987  # CHILD dev differs from HOST; do not compare.
        message = dict(protocol='reader-lifecycle-pipe-v1', type='birth-commit', nonce='a'*64,
                       input_sha256=value['sha256'], parent_sha256=self.source['sha256'], sequence=2, challenge='c'*64,
                       birth=dict(source_sha256='e'*64, seed_sha256=pending['seed_ref']['sha256'], native_scope=child_ref))
        child = dict(Id='4'*64,Image=self.parent.plan['selected_image'],Name='fixture',Path='/init',Args=[],Config={},HostConfig={},Mounts=[],NetworkSettings={},State=dict(Running=True,Status='running',Pid=123,StartedAt='start',FinishedAt='',ExitCode=0,Error='',Paused=False,Restarting=False,OOMKilled=False,Dead=False))
        self.parent.continuous = lambda: {}
        self.parent.inspect = lambda cid: copy.deepcopy(child)
        return value, actual, message, fresh, child

    def test_birth_actual_child_ref_without_host_dev_guess(self):
        value, actual, message, fresh, child = self.birth_fixture()
        response = p.decode(self.parent.accept_birth('prepare', value, actual, message, fresh, child))
        sidecar = p.decode((self.operation/'prepare-input.lifecycle.json').read_bytes())
        self.assertEqual(sidecar['proofs']['native_scope'], message['birth']['native_scope'])
        self.assertFalse(response['execution_authority']); self.assertFalse(response['publication_acceptance'])
        self.assertEqual(response['type'], 'birth-accepted')
        self.assertTrue(p._PHASES[self.parent]['prepare']['accepted'])

    def test_birth_replay_refused(self):
        args = self.birth_fixture(); self.parent.accept_birth('prepare', *args)
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)

    def test_birth_wrong_source(self):
        args = self.birth_fixture(); args[2]['birth']['source_sha256'] = '0'*64
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)

    def test_birth_wrong_seed(self):
        args = self.birth_fixture(); args[2]['birth']['seed_sha256'] = '0'*64
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)

    def test_birth_wrong_fixed_proof_path(self):
        args = self.birth_fixture(); args[2]['birth']['native_scope']['path'] = '/elsewhere/proof.json'
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)

    def test_last_birth_callback_changes_proof_holds(self):
        args = self.birth_fixture()
        def late():
            (self.operation/'prepare-input.native-scope.json').chmod(0o640)
            return {}
        self.parent.continuous = late
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)
        self.assertFalse(p._PHASES[self.parent]['prepare']['accepted'])

    def test_last_birth_callback_changes_child_holds(self):
        args = self.birth_fixture()
        self.parent.inspect = lambda cid: {'Id': cid, 'State': {'Running': False}}
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)
        self.assertFalse(p._PHASES[self.parent]['prepare']['accepted'])

    def test_last_birth_response_encoding_changes_proof_holds(self):
        args = self.birth_fixture(); real = p.encode
        def late(value):
            raw = real(value)
            if type(value) is dict and value.get('type') == 'birth-accepted':
                (self.operation/'prepare-input.native-scope.json').chmod(0o640)
            return raw
        with patch.object(p, 'encode', side_effect=late):
            with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)
        self.assertFalse(p._PHASES[self.parent]['prepare']['accepted'])

    def test_capture_birth_commit_same_sequence_transport(self):
        x, inp, command, _ = self.child_fixture(phase='prepare')
        self.assertEqual(x.child_phase('prepare', inp, command)['phase'], 'prepare')
        self.assertTrue(p._PHASES[x]['prepare']['accepted'])

    def test_ack_without_birth_cannot_complete_prepare(self):
        x, inp, command, _ = self.child_fixture(phase='prepare', skip_birth=True)
        with self.assertRaisesRegex(p.Held, 'before-birth'): x.child_phase('prepare', inp, command)
        self.assertFalse((self.operation/'prepare-input.lifecycle.json').exists())

    def test_birth_out_of_sequence_cannot_create_sidecar(self):
        x, inp, command, _ = self.child_fixture(phase='prepare', bad_sequence=True)
        with self.assertRaises(p.Held): x.child_phase('prepare', inp, command)
        self.assertFalse((self.operation/'prepare-input.lifecycle.json').exists())

    def real_scope_fixture(self):
        source = ROOT / '_reader_parent_fixtures' / 'fixture_scope.py'
        copied = fixture_ref(self.root/'scope.py', source.read_bytes())
        projector = p.pinned_module(copied)
        p._PROJECTORS[self.parent] = projector.observed_native
        self.parent.plan['scope_projection'] = copied
        census = dict(version=1, epoch='a'*64, revision=0, keys=[], digest=hashlib.sha256(b'[]').hexdigest())
        row = dict(Id='1'*64, Image='sha256:'+'2'*64, Name='native', Path='/python', Args=['daemon'],
                   Config={}, HostConfig={}, Mounts=[], NetworkSettings={},
                   State=dict(Running=True, Status='running', Pid=123, StartedAt='exact-start', Paused=False,
                              Restarting=False, Dead=False, OOMKilled=False))
        return dict(inspect=row, process=dict(pid=124, start_ticks=789, argv=['python','daemon']),
                    publication=dict(state='held', reason='startup-restart-required', census=census, request_counter=1))

    def test_actual_scope_counter_only_change_permitted(self):
        original = self.real_scope_fixture(); changed = copy.deepcopy(original)
        changed['publication']['request_counter'] = 222
        self.assertTrue(self.parent.native_equivalent(original, changed))

    def test_actual_scope_process_pid_change_held(self):
        original = self.real_scope_fixture(); changed = copy.deepcopy(original); changed['process']['pid'] += 1
        self.assertFalse(self.parent.native_equivalent(original, changed))

    def test_actual_scope_startticks_change_held(self):
        original = self.real_scope_fixture(); changed = copy.deepcopy(original); changed['process']['start_ticks'] += 1
        self.assertFalse(self.parent.native_equivalent(original, changed))

    def test_actual_scope_image_change_held(self):
        original = self.real_scope_fixture(); changed = copy.deepcopy(original); changed['inspect']['Image'] = 'sha256:'+'3'*64
        self.assertFalse(self.parent.native_equivalent(original, changed))

    def test_actual_scope_complete_census_change_held(self):
        original = self.real_scope_fixture(); changed = copy.deepcopy(original)
        changed['publication']['census'].update(keys=['4'*64], revision=1,
                                              digest=hashlib.sha256(p.encode(['4'*64])).hexdigest())
        self.assertFalse(self.parent.native_equivalent(original, changed))

    def test_scope_source_mode_change_held(self):
        original = self.real_scope_fixture(); Path(self.parent.plan['scope_projection']['path']).chmod(0o640)
        with self.assertRaises(p.Held): self.parent.native_equivalent(original, original)

    def projected_birth_fixture(self, census_change=False):
        args = self.birth_fixture()
        original = self.real_scope_fixture(); current = copy.deepcopy(original)
        current['publication']['request_counter'] += 1
        if census_change:
            current['publication']['census']['epoch'] = '5'*64
        path = self.operation/'prepare-input.native-scope.json'
        body = p.decode(path.read_bytes()); body['native'] = original
        host_ref = fixture_ref(path, p.encode(body))
        args[2]['birth']['native_scope'] = self.parent.mapping.child_ref(host_ref)
        args[3]['native'] = current
        x = self.parent
        x.core = p.encode(dict(plan=x.plan, files=x.files, nodes=x.nodes, source=x.source_ref,
                              input=x.plan_ref, engine=id(x.engine), thread=x.thread, deadline=x.deadline))
        p._CORES[x] = x.core
        return args

    def test_whole_birth_counter_only_commit_accepted(self):
        args = self.projected_birth_fixture()
        reply = p.decode(self.parent.accept_birth('prepare', *args))
        self.assertEqual(reply['type'], 'birth-accepted')
        self.assertFalse(reply['publication_acceptance'])

    def test_whole_birth_census_change_no_sidecar(self):
        args = self.projected_birth_fixture(census_change=True)
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)
        self.assertFalse((self.operation/'prepare-input.lifecycle.json').exists())

    def admit_original_control(self, control):
        x = self.parent
        x.files[control['path']] = tuple(control['signature9'])
        x.nodes.update(p.parents(Path(control['path'])))
        x.core = p.encode(dict(plan=x.plan, files=x.files, nodes=x.nodes, source=x.source_ref,
                              input=x.plan_ref, engine=id(x.engine), thread=x.thread, deadline=x.deadline))
        p._CORES[x] = x.core

    def test_literal_last_inspect_chmods_original_source_held(self):
        args = self.birth_fixture(); self.admit_original_control(self.source)
        def late(cid):
            Path(self.source['path']).chmod(0o640)
            return copy.deepcopy(args[-1])
        self.parent.inspect = late
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)
        self.assertFalse(p._PHASES[self.parent]['prepare']['accepted'])
        self.assertTrue((self.operation/'prepare-input.lifecycle.json').exists())

    def test_last_inspect_replaces_samebytes_original_held(self):
        args = self.birth_fixture(); self.admit_original_control(self.source)
        def late(cid):
            path = Path(self.source['path']); raw = path.read_bytes(); path.unlink(); fixture_ref(path, raw)
            return copy.deepcopy(args[-1])
        self.parent.inspect = late
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)
        self.assertFalse(p._PHASES[self.parent]['prepare']['accepted'])

    def test_literal_last_inspect_chmods_scope_projection_held(self):
        args = self.projected_birth_fixture()
        control = self.parent.plan['scope_projection']; self.admit_original_control(control)
        def late(cid):
            Path(control['path']).chmod(0o640)
            return copy.deepcopy(args[-1])
        self.parent.inspect = late
        with self.assertRaises(p.Held): self.parent.accept_birth('prepare', *args)
        self.assertFalse(p._PHASES[self.parent]['prepare']['accepted'])

    def continuous_fixture(self):
        x = self.parent
        def row(kind):
            state = dict(Status=kind, Running=kind=='running', Paused=False, Restarting=False,
                         OOMKilled=False, Dead=False, Pid=123 if kind=='running' else 0,
                         ExitCode=0, Error='', StartedAt='start', FinishedAt='finish',
                         Health=dict(Status='healthy', FailingStreak=0, Log=[{'End':'old'}]))
            return dict(Id={'running':'2','created':'3','exited':'1'}[kind]*64,
                        Image='sha256:'+'b'*64, Name=kind, Path='/init', Args=[], Config={},
                        HostConfig={}, Mounts=[], NetworkSettings={}, State=state)
        values = dict(reader=row('exited'), held_native=row('running'), held_worker=row('created'))
        x.baselines = copy.deepcopy(values); x.stop_state = copy.deepcopy(values['reader']['State'])
        for key,value in values.items(): x.plan[key] = dict(id=value['Id'])
        x.plan.update(producer=self.provider,observer=self.provider)
        x.inspect = lambda cid: next(copy.deepcopy(v) for v in values.values() if v['Id']==cid)
        x.events = lambda: None
        x.core = p.encode(dict(plan=x.plan, files=x.files, nodes=x.nodes, source=x.source_ref,
                              input=x.plan_ref, engine=id(x.engine), thread=x.thread, deadline=x.deadline))
        p._CORES[x] = x.core
        return values

    def test_original_phase_directory_replacement_refused(self):
        self.prebirth();self.continuous_fixture();directory=self.operation/'prepare'
        directory.rename(self.operation/'prepare.retained');directory.mkdir(mode=0o700)
        with self.assertRaisesRegex(p.Held,'ancestor-final'):p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_health_logs_only_allowed(self):
        values = self.continuous_fixture()
        for value in values.values(): value['State']['Health'] = dict(Status='unhealthy',FailingStreak=9,Log=[{'End':'later'}])
        self.assertEqual(p.LifecycleParent.continuous(self.parent),values)

    def test_continuous_real_events_observe_restart_after_role_inspections(self):
        values = self.continuous_fixture(); x = self.parent; calls = []
        def inspect(cid):
            calls.append(('inspect', cid))
            return copy.deepcopy(next(v for v in values.values() if v['Id'] == cid))
        def run(args, seconds):
            self.assertEqual([kind for kind, _ in calls[:3]], ['inspect'] * 3)
            calls.append(('events', args[6]))
            return p.encode(dict(Actor=dict(ID=values['held_native']['Id']), Action='restart')) if 'container=' + values['held_native']['Id'] in args else b''
        x.inspect = inspect; x.engine = types.SimpleNamespace(run=run)
        x.event_start = '1700000000'; x.phase = 'stopping'; del x.events
        x.core = p.encode(dict(plan=x.plan, files=x.files, nodes=x.nodes, source=x.source_ref,
                              input=x.plan_ref, engine=id(x.engine), thread=x.thread, deadline=x.deadline))
        p._CORES[x] = x.core
        with self.assertRaisesRegex(p.Held, 'continuous-quiescence-event'):
            p.LifecycleParent.continuous(x)

    def continuous_event_mutation(self, change):
        self.continuous_fixture(); x = self.parent; calls = []
        x.files[self.source['path']] = tuple(self.source['signature9'])
        def run(args, seconds):
            calls.append(args); change()
            return b''
        x.engine = types.SimpleNamespace(run=run)
        x.event_start = '1700000000'; x.phase = 'stopping'; del x.events
        x.core = p.encode(dict(plan=x.plan, files=x.files, nodes=x.nodes, source=x.source_ref,
                              input=x.plan_ref, engine=id(x.engine), thread=x.thread, deadline=x.deadline))
        p._CORES[x] = x.core
        with self.assertRaises(p.Held):p.LifecycleParent.continuous(x)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].count('--filter'), 3)

    def test_combined_event_callback_cannot_advance_history(self):
        self.continuous_event_mutation(lambda:setattr(self.parent, 'event_start', '1700000001'))

    def test_continuous_final_callback_cannot_advance_event_history(self):
        self.continuous_fixture(); x = self.parent
        x.event_start = '1700000000'
        x.events = lambda:setattr(x, 'event_start', '1700000001')
        with self.assertRaisesRegex(p.Held, 'continuous-original-event-history'):
            p.LifecycleParent.continuous(x)

    def test_continuous_initial_completion_callback_cannot_advance_history(self):
        self.continuous_fixture(); x = self.parent; x.event_start = '1700000000'
        def changed(owner):owner.event_start = '1700000001'
        def definitions():pass
        with patch.object(p, 'archive_completion_guard', side_effect=changed), self.assertRaisesRegex(p.Held, 'continuous-original-event-history'):
            p.LifecycleParent.continuous(x, _definitions=definitions, _definition_code=definitions.__code__, _definition_defaults=definitions.__defaults__)

    def test_continuous_final_history_equality_never_runs(self):
        self.continuous_fixture(); x = self.parent; x.event_start = '1700000000'; calls = []
        class Foreign:
            def __eq__(self, other):calls.append(True); return True
        x.events = lambda:setattr(x, 'event_start', Foreign())
        with self.assertRaisesRegex(p.Held, 'continuous-original-event-history'):
            p.LifecycleParent.continuous(x)
        self.assertEqual(calls, [])

    def test_combined_event_callback_keeps_final_source_metadata_check(self):
        self.continuous_event_mutation(lambda:Path(self.source['path']).chmod(0o640))

    def test_combined_event_callback_keeps_final_parent_core_check(self):
        self.continuous_event_mutation(lambda:self.parent.plan.update(selected_image='sha256:' + 'f' * 64))

    def projected_report(self):
        spec=importlib.util.spec_from_file_location('physical_report_tree',ROOT/'comic_child_control_projection.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        tree=module.Tree(self.root/'report-child','/_operation',self.operation,p.read)
        tree._mkdir(tree.root/'backup')
        source=fixture_ref(tree.root/'backup/backup-report.json',b'{"phase":"backup"}')
        child=dict(source,path='/_operation/backup/backup-report.json')
        _,view=tree.output(child,child['path'],'report')
        alias=str(self.operation/'backup/backup-report.json')
        self.assertNotEqual(alias,view['path']);self.assertFalse(Path(alias).exists())
        self.parent.generated[alias]=view;p._GENERATED[self.parent]=p.encode(self.parent.generated)
        return alias,view

    def test_continuous_checks_actual_tree_report_copy_not_logical_alias(self):
        values=self.continuous_fixture();alias,view=self.projected_report();original=p.nfs_lstat
        def checked(path):
            self.assertNotEqual(str(path),alias)
            return original(path)
        with patch.object(p,'nfs_lstat',side_effect=checked):self.assertEqual(p.LifecycleParent.continuous(self.parent),values)

    def test_continuous_rejects_late_physical_report_drift(self):
        self.continuous_fixture();alias,view=self.projected_report()
        self.parent.events=lambda:Path(view['path']).chmod(0o640)
        with self.assertRaises(p.Held):p.LifecycleParent.continuous(self.parent)

    def test_continuous_refuses_conflicting_original_physical_fact(self):
        self.continuous_fixture();alias,view=self.projected_report()
        different=list(view['signature9']);different[1]+=1;self.parent.files[view['path']]=different
        with self.assertRaisesRegex(p.Held,'continuous-original-generated-conflict'):p.LifecycleParent.continuous(self.parent)

    def test_birth_preserves_actual_tree_report_copy(self):
        args=self.birth_fixture();alias,view=self.projected_report()
        self.assertEqual(p.decode(self.parent.accept_birth('prepare',*args))['type'],'birth-accepted')

    def test_birth_refuses_late_physical_report_drift(self):
        args=self.birth_fixture();alias,view=self.projected_report();inspect=self.parent.inspect
        def late(cid):
            Path(view['path']).chmod(0o640)
            return inspect(cid)
        self.parent.inspect=late
        with self.assertRaises(p.Held):self.parent.accept_birth('prepare',*args)
        self.assertFalse(p._PHASES[self.parent]['prepare']['accepted'])

    def test_transport_challenge_and_birth_keep_projected_report_original(self):
        owner,inp,command,calls=self.child_fixture(phase='prepare');self.projected_report()
        self.assertEqual(owner.child_phase('prepare',inp,command)['phase'],'prepare')

    def test_continuous_accepts_exact_owned_bridge_teardown(self):
        fixture_spec=importlib.util.spec_from_file_location('bridge_fixture',ROOT/'test_nfs_current_roles.py')
        fixtures=importlib.util.module_from_spec(fixture_spec);fixture_spec.loader.exec_module(fixtures)
        bridge_profile,release_bridge=fixtures.bridge_profile,fixtures.release_bridge
        values=self.continuous_fixture();x=self.parent
        original=bridge_profile(p.static(values['reader']))
        x.baselines['reader']=dict(original,State=copy.deepcopy(values['reader']['State']))
        values['reader']=dict(release_bridge(original),State=copy.deepcopy(values['reader']['State']))
        self.assertEqual(p.LifecycleParent.continuous(x),values)
        values['reader']['NetworkSettings']['Networks']['fixture']['Gateway']='foreign'
        with self.assertRaisesRegex(p.Held,'continuous-profile'):p.LifecycleParent.continuous(x)

    def test_continuous_reader_original_start_epoch_still_required(self):
        values=self.continuous_fixture();values['reader']['State']['StartedAt']='foreign'
        with self.assertRaisesRegex(p.Held,'reader-original-started-at'):p.LifecycleParent.continuous(self.parent)

    def test_reader_stop_profile_guard_refuses_dependency_replacement(self):
        original=p.static(self.continuous_fixture()['reader'])
        for target,name in ((p,'reader_stopped_static'),(p.json,'loads')):
            with patch.object(target,name,lambda *a,**k:True):
                with self.assertRaisesRegex(p.Held,'original-profile-contract'):
                    p.checked_reader_stopped_static(original,original,original['Id'])

    def test_between_continuous_producer_health_only_allowed(self):
        x, inp, command, calls = self.child_fixture(health_change=True)
        self.assertEqual(x.child_phase('backup', inp, command)['phase'],'backup')

    def test_between_continuous_producer_restart_held(self):
        x, inp, command, calls = self.child_fixture(restart_change=True)
        with self.assertRaisesRegex(p.Held,'fresh-native-worker-mounts'): x.child_phase('backup', inp, command)

    def test_genuine_continuous_native_restart_held(self):
        values=self.continuous_fixture(); values['held_native']['State']['StartedAt']='new'
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_native_pause_held(self):
        values=self.continuous_fixture(); values['held_native']['State']['Paused']=True
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_native_exit_held(self):
        values=self.continuous_fixture(); values['held_native']['State'].update(Status='exited',Running=False,Pid=0)
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_native_image_held(self):
        values=self.continuous_fixture(); values['held_native']['Image']='sha256:'+'c'*64
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_native_network_held(self):
        values=self.continuous_fixture(); values['held_native']['NetworkSettings']['Networks']={'unexpected':{}}
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_native_mount_held(self):
        values=self.continuous_fixture(); values['held_native']['Mounts'].append({'Source':'/foreign'})
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_unknown_lifecycle_field_held(self):
        values=self.continuous_fixture(); values['held_native']['State']['Unknown']=True
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_genuine_continuous_reader_pid_held(self):
        values=self.continuous_fixture(); values['reader']['State']['Pid']=4
        with self.assertRaises(p.Held): p.LifecycleParent.continuous(self.parent)

    def test_unknown_execute_ack_does_not_resume(self):
        x = self.parent; calls = []
        x.plan['reader'] = dict(id='1' * 64)
        x.core = p.encode(dict(plan=x.plan, files={}, nodes={}, source=x.source_ref, input=x.plan_ref,
                              engine=id(x.engine), thread=x.thread, deadline=x.deadline)); p._CORES[x] = x.core
        class FakeEngine:
            def run(_, args, seconds):
                calls.append(args)
                if args[0] == 'stop': return ('1' * 64).encode()
                raise AssertionError('unexpected actual engine operation')
        x.engine = FakeEngine()
        x.core = p.encode(dict(plan=x.plan, files={}, nodes={}, source=x.source_ref, input=x.plan_ref,
                              engine=id(x.engine), thread=x.thread, deadline=x.deadline)); p._CORES[x] = x.core
        x.continuous = lambda: dict(reader=dict(State={}, Mounts=[]))
        x.child_phase = lambda *args: (_ for _ in ()).throw(p.Held('unknown-child-ACK'))
        with self.assertRaisesRegex(p.Held, 'no-replay-or-resume'): x.execute()
        self.assertFalse(any(args[0] == 'start' for args in calls))
        self.assertEqual(x.phase, 'uncertain')


class SchedulingTests(unittest.TestCase):
    setUp = Tests.setUp
    prebirth = Tests.prebirth
    continuous_fixture = Tests.continuous_fixture
    # Explicit parent engine/child/observer doubles; actual portable phase-input,
    # source-ref read, fsync/exclusive output and final kernel vectors are used.
    def schedule(self, outcome='observed-forward', fault=None):
        x=self.parent; calls=[]; contexts=[]
        x.plan['reader']=dict(id='1'*64)
        x.plan['observer']=self.proof
        controls={role:fixture_ref(self.root/(role+'.json'), b'{}') for role in p.ROLES}
        manifest=fixture_ref(self.root/'terminal-manifest.json', b'{}')
        claims=self.root/'claims';claims.mkdir(mode=0o700)
        originals=dict(files={self.source['path']:tuple(self.source['signature9'])},
                       nodes={str(claims):tuple(p.five(claims.lstat()))}, absent=[str(claims/'shadow')],
                       censuses={str(claims):()})
        rights=dict(publication_acceptance=False,mutation_authority=False,reader_resume_authority=False,
                    recovery_capability=False,application_quiescence_verified=False)
        class Engine:
            def run(_,args,seconds):
                calls.append(tuple(args))
                if args[0]=='start':self.assertIn('verify-terminal', [c[1] for c in contexts if c[0]=='child'])
                return ('1'*64).encode()
        x.engine=Engine();x.producer=types.SimpleNamespace(terminal_observation=lambda:None,terminal_phase_custody=lambda:None)
        def observe(ref,source_sha256,path_mapper):
            self.assertEqual(ref,manifest)
            if fault=='observer':raise p.Held('observer-held')
            return dict(outcome=outcome,**rights),originals
        x.observer=types.SimpleNamespace(observe_mapped_with_originals=observe)
        fixture_spec=importlib.util.spec_from_file_location('schedule_bridge_fixture',ROOT/'test_nfs_current_roles.py')
        fixtures=importlib.util.module_from_spec(fixture_spec);fixture_spec.loader.exec_module(fixtures)
        bridge_profile,release_bridge,role_row,resumed_row=fixtures.bridge_profile,fixtures.release_bridge,fixtures.row,fixtures.resumed_bridge_profile
        row=bridge_profile(role_row(1,'reader','running'));row['Image']=x.plan['selected_image']
        stopped_row=release_bridge(row);stopped_row['State'].update(Status='exited',Running=False,Pid=0,FinishedAt='owned-stop')
        x.baselines=dict(reader=row)
        def continuous():
            if fault=='late-source' and (self.operation/'resume-intent.json').exists():Path(self.source['path']).chmod(0o640)
            if fault=='late-claim' and (self.operation/'resume-intent.json').exists():(claims/'shadow').write_bytes(b'x')
            if fault=='late-census' and (self.operation/'resume-intent.json').exists():(claims/'other').write_bytes(b'x')
            return dict(reader=stopped_row)
        x.continuous=continuous
        # Explicit NFS boundary double for retained terminal scheduling controls.
        def owned_stop(owner):
            owner.phase='stopping';owner.emit('stop-intent.json',dict(id=owner.plan['reader']['id'],automatic_replay=False))
            owner.engine.run(['stop','--timeout','60',owner.plan['reader']['id']],owner.left());observed=owner.continuous();owner.stop_state=copy.deepcopy(observed['reader']['State']);return observed
        p._NFS_ADAPTERS[x]=types.SimpleNamespace(preflight=lambda owner:None,run_active=lambda owner:None,stop_owned=owned_stop)
        x.inspect=lambda cid:resumed_row(row)
        def produce(phase,context):
            contexts.append((phase,context))
            if phase=='backup-controls':return dict(controls=controls)
            if phase=='nfs-ready':return dict(evidence=self.proof)
            if phase=='terminal-observation':
                self.assertEqual(set(context),{'backup','controls','observations','execute_action','execute_ack'})
                self.assertEqual(context['controls'],controls);self.assertEqual(context['execute_action'],self.action)
                return dict(manifest=manifest,outcome=outcome,**({'reader_resume_authority':True} if fault=='producer-grant' else {}))
            self.assertEqual(phase,'phase-custody')
            if context['phase']=='verify-terminal':
                self.assertEqual(context['terminal_manifest'],manifest)
                self.assertEqual(context['controls'],controls)
            else:self.assertNotIn('terminal_manifest',context)
            seed=dict(version=1,kind='selected-child-native-scope-birth',invocation=context['invocation'],
                      parent_source=x.mapping.child_ref(self.source),
                      birth_source=dict(path='/app/mylar3/mylar/publication_native_scope_birth.py',sha256='e'*64),
                      config=dict(path='/data/config.ini',sha256='f'*64),worker_library='/library',selected_image=x.plan['selected_image'])
            return dict(reader={},proofs={},birth_seed=seed)
        x.produce=produce
        def child(phase,inp,command):
            contexts.append(('child',phase))
            if phase=='verify-terminal':
                doc=p.decode(p.read(inp))
                self.assertEqual(doc['action_input'],x.mapping.child_ref(self.action))
                self.assertEqual(doc['operation'],'/operation/verify-terminal')
                self.assertEqual(doc['terminal_manifest'],x.mapping.child_ref(manifest))
                self.assertEqual(doc['controls'],{k:x.mapping.child_ref(v) for k,v in controls.items()})
                self.assertEqual(command[-3],inp['sha256'])
                if fault=='verify-ACK':raise p.Held('lost-verifier-ACK')
            if phase=='execute':x.emit('execute-ack.json',dict(fixture='explicit scheduling double'))
            return dict(factual_only=True)
        x.child_phase=child
        x.core=p.encode(dict(plan=x.plan,files=x.files,nodes=x.nodes,source=x.source_ref,input=x.plan_ref,
                            engine=id(x.engine),thread=x.thread,deadline=x.deadline));p._CORES[x]=x.core
        return x,calls,contexts,claims

    def test_verify_terminal_real_pipe_birth_and_readonly_profile(self):
        x,inp,command,calls=Tests.child_fixture(self,phase='verify-terminal')
        x.child_phase('verify-terminal',inp,command)
        self.assertIn('create',calls)
        self.assertTrue(p._PHASES[x]['verify-terminal']['accepted'])
        self.assertNotIn('execute',p._PHASES[x])

    def test_schedule_forward_fresh_verify_then_observer_then_start(self):
        x,calls,contexts,_=self.schedule();x.execute()
        self.assertEqual([v for k,v in contexts if k=='child'],['backup','prepare','execute','verify-terminal'])
        self.assertEqual([a[0] for a in calls],['stop','start'])
        self.assertEqual(set(x.plan['action_inputs']),{'prepare','execute'})

    def test_ordinary_resume_consumer_accepts_captured_internal_profile(self):
        x,calls,_,_=self.schedule()
        # Ordinary backup requires canonical host paths in its child mapping.
        x.plan['mounts'][0]['child']=str(self.root)
        x.mapping=p.Paths(x.plan['mounts'])
        x.core=p.encode(dict(plan=x.plan,files=x.files,nodes=x.nodes,source=x.source_ref,input=x.plan_ref,
                             engine=id(x.engine),thread=x.thread,deadline=x.deadline));p._CORES[x]=x.core
        fixture_spec=importlib.util.spec_from_file_location('resume_profile_fixture',ROOT/'test_nfs_current_roles.py')
        fixtures=importlib.util.module_from_spec(fixture_spec);fixture_spec.loader.exec_module(fixtures)
        rows=fixtures.reader_restart_profiles(self.root)
        x.baselines['reader']=rows['before']
        x.continuous=lambda:dict(reader=copy.deepcopy(rows['stopped']))
        x.inspect=lambda cid:copy.deepcopy(rows['resumed'])
        x.execute()
        self.assertEqual([a[0]for a in calls],['stop','start'])
        self.assertEqual(x.phase,'complete')

    def test_schedule_rollback_same_original_execute_input(self):
        x,calls,_,_=self.schedule('observed-rollback');x.execute();self.assertEqual(calls[-1][0],'start')

    def test_missing_terminal_implementation_no_stop_or_execute(self):
        x,calls,_,_=self.schedule();del x.producer.terminal_phase_custody
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual(calls,[])

    def test_lost_verify_ack_no_restart(self):
        x,calls,_,_=self.schedule(fault='verify-ACK')
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])

    def test_host_observer_refusal_no_restart(self):
        x,calls,_,_=self.schedule(fault='observer')
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])

    def test_last_continuous_original_source_change_no_restart(self):
        x,calls,_,_=self.schedule(fault='late-source')
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])
        self.assertEqual(Path(self.source['path']).stat().st_mode & 0o777,0o640)

    def test_resume_absence_read_cannot_mutate_already_checked_source(self):
        x,calls,_,claims=self.schedule();real=p.nfs_lstat;changed=[]
        def late(path):
            try:return real(path)
            finally:
                if (x.op/'resume-intent.json').exists() and Path(path)==claims/'shadow' and not changed:
                    Path(self.source['path']).chmod(0o640);changed.append(True)
        with patch.object(p,'nfs_lstat',side_effect=late),self.assertRaises(p.Held):x.execute()
        self.assertTrue(changed);self.assertEqual([c[0] for c in calls],['stop'])

    def test_metadata_closure_cannot_resume_after_original_deadline(self):
        x,calls,_,_=self.schedule();real=p.nfs_lstat;clock=p.time.monotonic;changed=[]
        def sample(path):
            value=real(path)
            if (x.op/'resume-intent.json').exists() and str(path)==self.source['path']:changed.append(True)
            return value
        with patch.object(p,'nfs_lstat',side_effect=sample),patch.object(p.time,'monotonic',side_effect=lambda:x.deadline+1 if changed else clock()):
            with self.assertRaises(p.Held) as caught:x.execute()
        self.assertEqual(str(caught.exception.__context__),'resume-deadline');self.assertEqual([c[0] for c in calls],['stop'])

    def test_last_continuous_absent_claim_change_no_restart(self):
        x,calls,_,claims=self.schedule(fault='late-claim')
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])

    def test_last_continuous_full_census_change_no_restart(self):
        x,calls,_,claims=self.schedule(fault='late-census')
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])

    def test_literal_last_deadline_changes_intent_no_restart(self):
        x,calls,_,_=self.schedule();realwatch=x.continuous;realleft=x.left;done=[];fired=[]
        def watch():
            result=realwatch()
            if (x.op/'resume-intent.json').exists():done.append(True)
            return result
        def left():
            result=realleft()
            if done and not fired:(x.op/'resume-intent.json').chmod(0o640);fired.append(True)
            return result
        x.continuous=watch;x.left=left
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual(fired,[True]);self.assertEqual([a[0] for a in calls],['stop'])
        self.assertEqual(x.phase,'uncertain')

    def test_last_deadline_changes_operation_no_restart(self):
        x,calls,_,_=self.schedule();real=x.left;fired=[]
        def left():
            result=real()
            if (x.op/'resume-intent.json').exists() and not fired:x.op.chmod(0o750);fired.append(True)
            return result
        x.left=left
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual(fired,[True]);self.assertEqual([a[0] for a in calls],['stop'])

    def test_host_mapper_leaves_admitted_host_paths_unchanged(self):
        mapper=self.parent.terminal_mapper()
        self.assertEqual(mapper(self.source['path']),self.source['path'])
        self.assertEqual(mapper(str(self.operation/'execute'/'proof.json')),str(self.operation/'execute'/'proof.json'))

    def test_host_mapper_projects_child_and_roundtrips(self):
        mapper=self.parent.terminal_mapper()
        self.assertEqual(mapper('/operation/execute/proof.json'),str(self.operation/'execute'/'proof.json'))
        self.assertEqual(mapper('/fixture/provider.py'),self.provider['path'])

    def test_host_mapper_refuses_unmapped_and_noncanonical_paths(self):
        mapper=self.parent.terminal_mapper()
        for path in ('/unmounted/proof.json','/operation/../proof.json'):
            with self.assertRaises(p.Held):mapper(path)

    def test_host_observer_receives_finite_mapper(self):
        x,calls,_,_=self.schedule();real=x.observer.observe_mapped_with_originals;fired=[]
        def observe(*args,**kwargs):
            mapper=kwargs['path_mapper'];self.assertEqual(mapper('/operation/execute/file'),str(x.op/'execute'/'file'))
            fired.append(True);return real(*args,**kwargs)
        x.observer.observe_mapped_with_originals=observe;x.execute()
        self.assertEqual(fired,[True]);self.assertEqual(calls[-1][0],'start')

    def test_last_resume_emit_change_no_restart(self):
        x,calls,_,_=self.schedule();real=x.emit;fired=[]
        def emit(name,value):
            result=real(name,value)
            if name=='resume-intent.json':Path(self.source['path']).chmod(0o640);fired.append(True)
            return result
        x.emit=emit
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual(fired,[True]);self.assertEqual([a[0] for a in calls],['stop'])

    def test_last_observer_original_execute_directory_change_no_restart(self):
        x,calls,_,_=self.schedule();real=x.observer.observe_mapped_with_originals
        def changed(*args,**kwargs):
            value=real(*args,**kwargs);(x.op/'execute').chmod(0o750);return value
        x.observer.observe_mapped_with_originals=changed
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])

    def test_independent_observer_outcome_mismatch_no_restart(self):
        x,calls,_,_=self.schedule();real=x.observer.observe_mapped_with_originals
        def observe(*args,**kwargs):
            result,originals=real(*args,**kwargs);result['outcome']='observed-rollback';return result,originals
        x.observer.observe_mapped_with_originals=observe
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])

    def test_verify_terminal_manifest_input_must_match_custody(self):
        with self.assertRaisesRegex(p.Held,'terminal-phase-manifest-binding'):
            self.parent.phase_input('verify-terminal',dict(terminal_manifest=self.action),dict(terminal_manifest=self.proof))
        self.assertFalse((self.operation/'verify-terminal').exists())

    def test_extra_producer_grant_refused(self):
        x,calls,_,_=self.schedule(fault='producer-grant')
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual([a[0] for a in calls],['stop'])


    def test_final_inspect_cannot_override_ordinary_resume_acceptance(self):
        x,calls,_,_=self.schedule()
        def inspect(cid):
            x.reader_resumed=lambda row:True
            row=copy.deepcopy(x.baselines['reader']);row['Id']='f'*64
            row['State'].update(Status='running',Running=True,Pid=900,StartedAt='fresh-owned-start')
            return row
        x.inspect=inspect
        with self.assertRaises(p.Held):x.execute()
        self.assertEqual(x.phase,'uncertain');self.assertFalse((x.op/'complete.json').exists())

class TransportOrdering(unittest.TestCase):
    def run_transport(self,handler,body,seconds=1,write=None):
        import subprocess,sys
        real=subprocess.Popen;self.engine=p.ScopedDocker();self.processes=[]
        def spawn(*args,**kwargs):
            proc=real([sys.executable,'-I','-B','-u','-c',body],**kwargs);self.processes.append(proc);return proc
        try:
            with patch.object(p.subprocess,'Popen',side_effect=spawn):
                if write is None:return self.engine.interactive('4'*64,handler,seconds)
                with patch.object(p.os,'write',side_effect=write):return self.engine.interactive('4'*64,handler,seconds)
        finally:
            for proc in self.processes:
                if proc.poll() is None:proc.kill()
                proc.wait(timeout=3)
    def test_partial_response_writes_keep_exact_frame(self):
        write=p.os.write
        body="import sys;print('{\"type\":\"challenge\"}',flush=True);assert sys.stdin.buffer.readline()==b'response\\n';print('{\"type\":\"ACK\",\"ack\":{}}',flush=True)"
        self.assertEqual(self.run_transport(lambda *args:b'response\n',body,write=lambda fd,raw:write(fd,raw[:2])),{})
    def test_handler_replaced_output_receives_no_response(self):
        r,w=p.os.pipe();saved=[]
        def handler(*args):
            row=p._DIALOGUES[self.engine]['4'*64];fd=row['descriptors'][0][0];saved.append(p.os.dup(fd));p.os.dup2(w,fd);return b'response\n'
        try:
            with self.assertRaises(p.Held):self.run_transport(handler,"import sys;print('{\"type\":\"challenge\"}',flush=True);sys.stdin.readline()")
            p.os.set_blocking(r,False)
            with self.assertRaises(BlockingIOError):p.os.read(r,1)
        finally:
            for fd in saved:p.os.close(fd)
            p.os.close(r);p.os.close(w)
    def test_final_kernel_substitution_never_calls_foreign_function(self):
        called=[];patcher=[]
        def foreign(fd):called.append(True);raise AssertionError('foreign final fstat')
        def handler(*args):
            change=patch.object(p.os,'fstat',side_effect=foreign);change.start();patcher.append(change);return b'response\n'
        try:
            with self.assertRaises(p.Held):self.run_transport(handler,"print('{\"type\":\"challenge\"}',flush=True);input()")
        finally:
            for change in patcher:change.stop()
        self.assertFalse(called)
    def test_callback_cannot_rebase_original_kernel_defaults(self):
        definition=p.ScopedDocker.interactive;original=definition.__defaults__;called=[]
        def foreign(fd):called.append(True);raise AssertionError('foreign default fstat')
        def handler(*args):definition.__defaults__=((foreign,p.time.monotonic),);return b'response\n'
        try:
            with self.assertRaises(p.Held):self.run_transport(handler,"print('{\"type\":\"challenge\"}',flush=True);input()")
        finally:definition.__defaults__=original
        self.assertFalse(called)
    def test_handler_cannot_mutate_original_dialogue_record_before_response(self):
        write=p.os.write
        def handler(*args):p._DIALOGUES[self.engine]['4'*64]['deadline']+=1;return b'response\n'
        with patch.object(p.os,'write',wraps=write) as send,self.assertRaises(p.Held):self.run_transport(handler,"print('{\"type\":\"challenge\"}',flush=True);input()")
        send.assert_not_called()
    def test_handler_expired_deadline_prevents_response_write(self):
        def handler(*args):p.time.sleep(.08);return b'response\n'
        with patch.object(p.os,'write') as write,self.assertRaises(p.Held):self.run_transport(handler,"print('{\"type\":\"challenge\"}',flush=True);input()",seconds=.05)
        write.assert_not_called()
    def test_nonreading_child_cannot_block_large_response_past_deadline(self):
        start=p.time.monotonic()
        with self.assertRaises(p.Held):self.run_transport(lambda *args:b'x'*1024**2+b'\n',"import time;print('{\"type\":\"challenge\"}',flush=True);time.sleep(2)",seconds=.1)
        self.assertLess(p.time.monotonic()-start,1)

if __name__ == '__main__':
    unittest.main()
