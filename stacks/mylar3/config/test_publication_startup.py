"""Existing-only startup/admission foundation; all state is disposable."""
import ast
import importlib
import os
import queue
from pathlib import Path
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import Mock, patch


class ExistingAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.mylar=types.ModuleType('mylar');self.mylar.__path__=[str(Path(__file__).parent)]
        self.mylar.DATA_DIR=str(self.root)
        self.tagger=types.SimpleNamespace(recover=Mock())
        self.release=types.SimpleNamespace(recover=Mock())
        context=patch.dict(sys.modules,{'mylar':self.mylar,'mylar.tagger_native':self.tagger,
                                      'mylar.release_naming':self.release})
        context.start();self.addCleanup(context.stop)
        self.native=importlib.import_module('mylar.native_writers');self.mylar.native_writers=self.native
        self.native._PUBLICATION=False
        self.native._STARTUP_COMPLETE=False
        self.addCleanup(setattr,self.native,'_PUBLICATION',False)
        self.addCleanup(setattr,self.native,'_STARTUP_COMPLETE',False)
        self.guard=importlib.import_module('mylar.publication_guard')
        self.Writer=importlib.import_module('mylar.media_writer').Writer
        self.Store=importlib.import_module('mylar.workflow_store').Store

    def activate(self):
        status=self.native.initialize_publication()
        if status['state']=='ready':
            with self.native.operation(startup=True):self.native.complete_startup()
        return status

    def authority(self):
        store=self.Store(self.root);writer=self.Writer(self.root/'media-writer',create=True)
        state=self.guard.RegistryState(store.path,writer)
        backup=dict(manifest_sha256='a'*64,restore_sha256='b'*64,description='isolated reviewed fixture')
        token=state.prepare_bootstrap(backup,epoch='c'*64)
        state.initialize(token,accepted_token=token)
        return store,writer

    def test_empty_missing_namespace_stays_held_without_creation_or_recovery(self):
        with patch('sqlite3.connect') as connect:
            self.assertEqual(self.activate()['state'],'held')
            connect.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])
        self.tagger.recover.assert_not_called();self.release.recover.assert_not_called()

    def test_uninitialized_existing_state_is_not_empty_authority(self):
        store=self.Store(self.root);self.Writer(self.root/'media-writer',create=True)
        before=store.path.read_bytes()
        self.assertEqual(self.activate()['state'],'held')
        self.assertEqual(store.path.read_bytes(),before)
        self.assertFalse((self.root/'media-writer/publication-v1.json').exists())

    def test_scheduling_priority_never_admits_uninitialized_publication(self):
        store=self.Store(self.root);self.Writer(self.root/'media-writer',create=True)
        before=store.path.read_bytes()
        self.assertEqual(self.activate()['state'],'held')
        turns=importlib.import_module('mylar.writer_turn')
        entered=[]
        with turns.priority(True),self.assertRaises(self.guard.Unavailable):
            with self.native.operation():entered.append(True)
        self.assertEqual(entered,[])
        self.assertEqual(store.path.read_bytes(),before)

    def test_primary_read_preparation_has_scheduling_priority_only(self):
        turns=importlib.import_module('mylar.writer_turn')
        self.native._PUBLICATION=True
        self.mylar.CONFIG=types.SimpleNamespace(API_ENABLED=True,API_KEY='fixture')
        handler=types.SimpleNamespace(data='OK',cmd='getHealth',apikey='fixture')
        callback=self.native.publication_api_call(lambda handler:turns.is_priority())
        self.assertTrue(callback(handler))
        self.assertFalse(turns.is_priority())
        handler.apikey='wrong'
        self.assertFalse(callback(handler))

    def test_initialized_empty_authority_admits_existing_operation(self):
        store,writer=self.authority();before=store.path.read_bytes()
        self.assertEqual(self.activate()['state'],'ready')
        with self.native.operation(reconcile=True) as admitted:
            self.assertTrue(self.native.active());self.assertEqual(admitted.root,writer.root)
        self.assertFalse(self.native.active());self.assertEqual(store.path.read_bytes(),before)
        self.tagger.recover.assert_not_called();self.release.recover.assert_not_called()

    def test_cleanup_cas_without_intent_holds_startup_and_preserves_state(self):
        store,writer=self.authority()
        for record in ({'phase':'attempted'}, {'phase':'complete'}, None):
            with self.subTest(record=record):
                store.set('combined_cleanup','d'*64,record)
                before=store.path.read_bytes()
                self.assertFalse((writer.root/'tagger-publication-v1.json').exists())
                self.assertEqual(self.native.initialize_publication()['state'],'held')
                with self.assertRaises(self.guard.Unavailable):
                    with self.native.operation(startup=True):self.native.complete_startup()
                self.assertEqual(self.native.startup_status()['state'],'held')
                self.assertEqual(store.path.read_bytes(),before)
                store.delete('combined_cleanup','d'*64)

    def test_complete_cleanup_cas_does_not_recreate_private_pair(self):
        store,writer=self.authority()
        record=dict(version=1,kind='combined_cleanup',token='d'*64,phase='complete',
                    binding='e'*64,attempt_digest='f'*64,terminal_digest='a'*64)
        store.set('combined_cleanup',record['token'],record)
        with store.connection() as db:
            import json
            db.executemany('INSERT INTO records VALUES (?,?,?,?)',
                [('combined_cleanup',format(i,'064x'),json.dumps(dict(record,token=format(i,'064x'))),1) for i in range(200)])
        before=store.path.read_bytes()
        self.assertEqual(self.activate()['state'],'ready')
        self.assertEqual(store.path.read_bytes(),before)
        self.assertFalse((writer.root/'combined-cleanup-v1').exists())

    def test_cleanup_read_cannot_admit_relaxed_database_privacy(self):
        store,_=self.authority();self.activate()
        actual=self.guard.cleanup_admission
        entered=[]
        def changed(database):
            store.path.chmod(0o644)
            return actual(database)
        with patch.object(self.guard,'cleanup_admission',side_effect=changed),self.assertRaises(self.guard.Unavailable):
            with self.native.operation():entered.append(True)
        self.assertEqual(entered,[])

    def test_cleanup_read_cannot_admit_replaced_database(self):
        import shutil
        store,writer=self.authority();self.activate()
        actual=self.guard.cleanup_admission
        target=store.path;entered=[]
        def changed(database):
            replacement=target.with_name(target.name+'.replacement')
            shutil.copyfile(target,replacement);replacement.chmod(0o600)
            replacement.replace(target)
            return actual(database)
        with patch.object(self.guard,'cleanup_admission',side_effect=changed),self.assertRaises(self.guard.Unavailable):
            with self.native.operation():entered.append(True)
        self.assertEqual(entered,[])

    def test_cleanup_read_cannot_admit_replaced_marker(self):
        import shutil
        _,writer=self.authority();self.activate()
        actual=self.guard.cleanup_admission
        target=writer.root/'publication-v1.json';entered=[]
        def changed(database):
            replacement=target.with_name(target.name+'.replacement')
            shutil.copyfile(target,replacement);replacement.chmod(0o600)
            replacement.replace(target)
            return actual(database)
        with patch.object(self.guard,'cleanup_admission',side_effect=changed),self.assertRaises(self.guard.Unavailable):
            with self.native.operation():entered.append(True)
        self.assertEqual(entered,[])

    def test_blob_cleanup_namespace_or_key_is_not_ignored(self):
        import sqlite3,json
        store,_=self.authority()
        for kind,key in ((sqlite3.Binary(b'combined_cleanup'),'d'*64),('combined_cleanup',sqlite3.Binary(b'd'*64))):
            with store.connection() as db:
                db.execute('INSERT INTO records VALUES (?,?,?,?)',(kind,key,json.dumps({'phase':'attempted'}),1))
            before=store.path.read_bytes()
            self.assertEqual(self.native.initialize_publication()['state'],'held')
            self.assertEqual(store.path.read_bytes(),before)
            with store.connection() as db:db.execute('DELETE FROM records WHERE kind=? AND key=?',(kind,key))

    def test_blob_producer_namespace_and_key_hold_before_any_intent(self):
        import sqlite3,json
        store,writer=self.authority()
        for namespace in ('owned_conversion','retained_repeat'):
            for kind,key in ((sqlite3.Binary(namespace.encode()),'d'*64),
                             (namespace,sqlite3.Binary(b'd'*64))):
                with self.subTest(namespace=namespace,kind=kind):
                    with store.connection() as db:
                        db.execute('INSERT INTO records VALUES (?,?,?,?)',
                                   (kind,key,json.dumps({'phase':'prepared'}),1))
                    before=store.path.read_bytes()
                    self.assertEqual(self.native.initialize_publication()['state'],'held')
                    self.assertEqual(store.path.read_bytes(),before)
                    self.assertFalse(writer.release_pending.exists())
                    with store.connection() as db:
                        db.execute('DELETE FROM records WHERE kind=? AND key=?',(kind,key))

    def test_other_multistep_and_derivative_namespaces_do_not_gain_generic_hold(self):
        store,_=self.authority()
        store.set('combined_publication','d'*64,{'phase':'waiting-reader'})
        store.set('nested_derivative','e'*64,{'phase':'committed'})
        before=store.path.read_bytes()
        self.assertEqual(self.activate()['state'],'ready')
        self.assertEqual(store.path.read_bytes(),before)

    def test_each_operation_revalidates_lost_marker_and_does_not_recreate(self):
        self.authority();self.activate()
        (self.root/'media-writer/publication-v1.json').unlink()
        with self.assertRaises(Exception):
            with self.native.operation():pass
        self.assertFalse((self.root/'media-writer/publication-v1.json').exists())
        self.assertEqual(self.native.startup_status()['state'],'held')
        self.tagger.recover.assert_not_called()

    def test_each_operation_revalidates_census_loss(self):
        store,_=self.authority();self.activate()
        store.delete('publication_census','v1')
        with self.assertRaises(Exception):
            with self.native.operation():pass
        self.assertIsNone(store.get('publication_census','v1'))

    def test_pending_tagger_and_release_never_trigger_ordinary_recovery(self):
        _,writer=self.authority();self.activate()
        for pending in (writer.pending,writer.tagger_pending,writer.release_pending):
            writer.create_file(pending);before=pending.read_bytes()
            with self.subTest(pending=pending.name),self.assertRaises(Exception):
                with self.native.operation(reconcile=True):pass
            self.assertEqual(pending.read_bytes(),before);pending.unlink()
        self.tagger.recover.assert_not_called();self.release.recover.assert_not_called()

    def test_invalid_authority_checked_under_raw_writer_before_workflow_lock(self):
        _,writer=self.authority();self.activate()
        lock=importlib.import_module('mylar.workflow_store').LOCK
        observed=[]
        def read(database,marker):
            self.assertTrue(writer.local[1].depth);self.assertFalse(lock._is_owned())
            observed.append(True);raise self.guard.Unavailable('isolated authority hold')
        with patch.object(self.guard,'registry_snapshot',side_effect=read),self.assertRaises(self.guard.Unavailable):
            with self.native.operation():pass
        self.assertEqual(observed,[True]);self.tagger.recover.assert_not_called()

    def test_existing_store_requires_outer_admission_and_never_creates_missing_state(self):
        store,_=self.authority();self.activate()
        with self.assertRaises(Exception):self.native.existing_store(self.root)
        with self.native.operation():
            cached=self.native.existing_store(self.root)
            self.assertTrue(cached.existing_only)
            self.assertEqual(cached.path,store.path)
        store.path.unlink()
        with self.assertRaises(Exception):cached.get('pack','absent')
        self.assertFalse(store.path.exists())

    def test_pending_created_during_operation_is_retained_without_finally_replay(self):
        _,writer=self.authority();self.activate()
        with self.assertRaises(Exception):
            with self.native.operation():writer.create_file(writer.tagger_pending)
        self.assertTrue(writer.tagger_pending.exists());self.tagger.recover.assert_not_called()

    def test_activation_cannot_hot_toggle_an_active_legacy_operation(self):
        self.native.initialize()
        entered=threading.Event();release=threading.Event();failures=[]
        def legacy():
            try:
                with self.native.operation():entered.set();release.wait(3)
            except Exception as error:failures.append(error)
        thread=threading.Thread(target=legacy);thread.start()
        try:
            self.assertTrue(entered.wait(1))
            with self.assertRaises(self.guard.Unavailable):self.activate()
            self.assertFalse(self.native._PUBLICATION)
        finally:release.set();thread.join(3)
        self.assertFalse(thread.is_alive());self.assertEqual(failures,[])
        self.assertEqual(self.activate()['state'],'held')

    def test_legacy_cached_store_is_replaced_and_missing_file_never_recreated(self):
        cached,_=self.authority();self.assertFalse(cached.existing_only)
        self.activate()
        with self.native.operation():
            existing=self.native.existing_store(self.root,cached=cached)
            self.assertIsNot(existing,cached);self.assertTrue(existing.existing_only)
            self.assertIs(self.native.existing_store(self.root,cached=existing),existing)
        existing.path.unlink()
        with self.assertRaises(Exception):existing.get('pack','absent')
        self.assertFalse(existing.path.exists())

    def test_legacy_initializer_cannot_recreate_after_publication_activation(self):
        self.activate()
        with self.assertRaises(Exception):self.native.initialize()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_ddl_factory_preserves_json_retry_state_and_requires_admission(self):
        control=importlib.import_module('mylar.queue_control')
        with patch.object(control,'_STORE',None):
            state=control.store()
            self.assertIsInstance(state,control.Store)
            item=dict(id='retry',mainlink='fixture',issueid='2',link_type='GC-Main')
            self.assertEqual(state.begin(item),'ready')
            self.authority();self.activate()
            with self.assertRaises(self.guard.Unavailable):control.store()
            with self.native.operation():
                self.assertIs(control.store(),state)
                self.assertEqual(state.data['items']['retry']['attempts'],1)
                state.finish(item,True)
            self.assertEqual(control.Store(self.root).data['items']['retry']['attempts'],1)

    def test_missing_existing_native_catalog_cannot_be_recreated(self):
        self.authority();self.native.initialize_publication()
        with self.native.operation(startup=True) as writer:
            with self.assertRaises(Exception):self.native.startup_catalog(writer)
        self.assertFalse((self.root/'mylar.db').exists())
        self.assertFalse(self.native._STARTUP_COMPLETE)

    def test_truncated_existing_native_catalog_cannot_initialize_empty_tables(self):
        self.authority();self.native.initialize_publication()
        for raw in (b'',b'SQLite format 3\0'+b'\0'*5000):
            (self.root/'mylar.db').write_bytes(raw)
            with self.native.operation(startup=True) as writer:
                with self.assertRaises(Exception):self.native.startup_catalog(writer)
            self.assertEqual((self.root/'mylar.db').read_bytes(),raw)

    def test_hardlinked_native_catalog_remains_held_and_unchanged(self):
        import sqlite3
        self.authority();self.native.initialize_publication()
        path=self.root/'mylar.db';db=sqlite3.connect(path)
        try:
            for table in ('comics','issues','annuals'):db.execute('CREATE TABLE '+table+'(value)')
            db.commit()
        finally:db.close()
        os.link(path,self.root/'retained-native.sqlite');before=path.read_bytes()
        with self.native.operation(startup=True) as writer:
            with self.assertRaises(self.guard.Unavailable):self.native.startup_catalog(writer)
        self.assertEqual(path.read_bytes(),before)


class FreshPreparationTests(unittest.TestCase):
    setUp=ExistingAdmissionTests.setUp

    def fresh(self):
        self.native.initialize_publication()
        return importlib.import_module('mylar.publication_fresh')

    def backup(self):
        return dict(manifest_sha256='a'*64,restore_sha256='b'*64,description='independently reviewed fresh installation')

    def test_explicit_creation_stays_held_until_exact_bootstrap_acceptance(self):
        fresh=self.fresh();token=fresh.prepare(self.root,self.backup(),epoch='c'*64)
        self.assertEqual(fresh.prepared_token(self.root),token)
        self.assertEqual(self.native.startup_status()['state'],'held')
        self.assertFalse((self.root/'mylar.db').exists())
        self.assertFalse((self.root/'media-writer/publication-v1.json').exists())
        writer=self.Writer(self.root/'media-writer')
        state=self.guard.RegistryState(self.root/'workflow.sqlite',writer)
        with self.assertRaises(self.guard.Unavailable):state.initialize(token,accepted_token='e'*64)
        state.initialize(token,accepted_token=token)
        with self.native.operation(startup=True) as admitted:self.native.startup_catalog(admitted)
        # The first creation permission is consumed even if native creation
        # subsequently crashes. A restart cannot recreate a missing catalog.
        with self.native.operation(startup=True) as admitted:
            with self.assertRaises(self.guard.Unavailable):self.native.startup_catalog(admitted)
        self.assertEqual(self.native.startup_status()['reason'],'startup-restart-required')
        with self.native.operation(startup=True):self.native.complete_startup()
        self.assertEqual(self.native.startup_status()['state'],'ready')
        self.tagger.recover.assert_not_called();self.release.recover.assert_not_called()

    def test_authenticated_protocol_fresh_prepare_status_and_acceptance(self):
        self.fresh()
        api=importlib.import_module('mylar.publication_api')
        controller=api.Controller(self.root,[])
        value=api.request(__import__('json').dumps(dict(version=1,action='prepare-fresh',epoch='c'*64,backup=self.backup())))
        prepared=controller.dispatch(value)
        self.assertEqual(prepared['outcome'],'prepared')
        status=controller.dispatch(dict(version=1,action='status'))
        self.assertEqual(status['state'],'held');self.assertEqual(status['intent']['token'],prepared['token'])
        self.assertNotIn('description',str(status));self.assertNotIn(str(self.root),str(status))
        accepted=controller.dispatch(dict(version=1,action='initialize-bootstrap',token=prepared['token']))
        self.assertEqual(accepted['outcome'],'committed')
        status=controller.dispatch(dict(version=1,action='status'))
        self.assertEqual(status['state'],'ready');self.assertEqual(status['intent']['outcome'],'committed')

    def test_partial_fresh_status_retains_claim_without_sqlite_access(self):
        fresh=self.fresh()
        with patch.object(fresh,'Store',side_effect=ValueError('isolated interruption')):
            with self.assertRaises(self.guard.Unavailable):fresh.prepare(self.root,self.backup(),epoch='c'*64)
        api=importlib.import_module('mylar.publication_api');controller=api.Controller(self.root,[])
        before=(self.root/fresh.CLAIM).read_bytes()
        with patch('sqlite3.connect') as connect:
            result=controller.dispatch(dict(version=1,action='status'))
            connect.assert_not_called()
        self.assertEqual(result['state'],'held');self.assertEqual(result['fresh']['outcome'],'unavailable')
        self.assertEqual((self.root/fresh.CLAIM).read_bytes(),before)
        self.assertFalse((self.root/'workflow.sqlite').exists())

    def test_fresh_creation_requires_excluded_legacy_startup(self):
        fresh=importlib.import_module('mylar.publication_fresh')
        with self.assertRaises(self.guard.Unavailable):fresh.prepare(self.root,self.backup(),epoch='c'*64)
        self.assertEqual(list(self.root.iterdir()),[])

    def test_invalid_evidence_does_not_claim_or_create_state(self):
        fresh=self.fresh()
        for backup,epoch in ((dict(self.backup(),description='x'*1025),'c'*64),
                             (self.backup(),'invalid'),(dict(self.backup(),extra='bad'),'c'*64)):
            with self.assertRaises(self.guard.Unavailable):fresh.prepare(self.root,backup,epoch=epoch)
            self.assertEqual(list(self.root.iterdir()),[])

    def test_any_existing_or_dangling_namespace_is_retained_unchanged(self):
        fresh=self.fresh()
        for name in ('mylar.db','workflow.sqlite','media-writer',fresh.CLAIM,'mylar.db-wal','workflow.sqlite-journal'):
            path=self.root/name;path.symlink_to(self.root/'missing-target')
            with self.subTest(name=name),self.assertRaises(self.guard.Unavailable):
                fresh.prepare(self.root,self.backup(),epoch='c'*64)
            self.assertTrue(path.is_symlink());self.assertEqual(len(list(self.root.iterdir())),1);path.unlink()

    def test_partial_creation_failure_is_retained_and_never_recreated(self):
        fresh=self.fresh()
        with patch.object(fresh,'Store',side_effect=ValueError('isolated creation interruption')):
            with self.assertRaises(self.guard.Unavailable):fresh.prepare(self.root,self.backup(),epoch='c'*64)
        before=(self.root/fresh.CLAIM).read_bytes();writer_identity=(self.root/'media-writer').stat().st_ino
        with self.assertRaises(self.guard.Unavailable):fresh.prepare(self.root,self.backup(),epoch='c'*64)
        self.assertEqual((self.root/fresh.CLAIM).read_bytes(),before)
        self.assertEqual((self.root/'media-writer').stat().st_ino,writer_identity)
        self.assertFalse((self.root/'workflow.sqlite').exists())
        self.assertEqual(self.native.startup_status()['state'],'held')

    def test_native_journal_appearing_during_preparation_stays_held(self):
        fresh=self.fresh();original=self.guard.RegistryState.prepare_bootstrap
        def injected(state,*args,**kwargs):
            token=original(state,*args,**kwargs)
            (self.root/'mylar.db-journal').write_bytes(b'foreign retained evidence')
            return token
        with patch.object(self.guard.RegistryState,'prepare_bootstrap',injected):
            with self.assertRaises(self.guard.Unavailable):fresh.prepare(self.root,self.backup(),epoch='c'*64)
        self.assertEqual((self.root/'mylar.db-journal').read_bytes(),b'foreign retained evidence')
        with self.assertRaises(self.guard.Unavailable):fresh.prepared_token(self.root)
        self.assertTrue((self.root/'workflow.sqlite').exists())
        self.assertEqual(self.native.startup_status()['state'],'held')

    def test_native_catalog_appearance_during_preparation_holds_result(self):
        fresh=self.fresh();original=self.guard.RegistryState.prepare_bootstrap
        def changed(state,*args,**kwargs):
            token=original(state,*args,**kwargs);(self.root/'mylar.db').write_bytes(b'changed native catalog');return token
        with patch.object(self.guard.RegistryState,'prepare_bootstrap',new=changed):
            with self.assertRaises(self.guard.Unavailable):fresh.prepare(self.root,self.backup(),epoch='c'*64)
        self.assertEqual(self.native.startup_status()['state'],'held')
        self.assertFalse((self.root/'media-writer/publication-v1.json').exists())
        with self.assertRaises(self.guard.Unavailable):fresh.prepared_token(self.root)


class NativeStartupSourceTests(unittest.TestCase):
    setUp=ExistingAdmissionTests.setUp
    authority=ExistingAdmissionTests.authority

    def functions(self):
        from patch_publication_startup import patched_source
        source=(Path(os.environ['MYLAR_WORKFLOW_SOURCE'])/'__init__.py').read_text()
        patched=patched_source(source);self.assertEqual(patched_source(patched),patched)
        tree=ast.parse(patched)
        names={'initialize','start','queue_schedule'}
        nodes=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names]
        self.assertEqual(len(nodes),3)
        config=types.SimpleNamespace(LOCMOVE=True)
        self.mylar.config=types.SimpleNamespace(Config=lambda _:types.SimpleNamespace(read=lambda **kwargs:config))
        namespace=dict(mylar=self.mylar,INIT_LOCK=threading.RLock(),logger=Mock(),_INITIALIZED=False,
                       dbcheck=Mock(),helpers=Mock(),SCHED=Mock(),threading=Mock())
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<actual native startup>','exec'),namespace)
        return namespace

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_held_initialization_stops_before_database_and_location_work(self):
        namespace=self.functions()
        with patch('sqlite3.connect') as connect:
            self.assertTrue(namespace['initialize']('unused'))
            connect.assert_not_called()
        self.assertTrue(namespace['_INITIALIZED'])
        namespace['dbcheck'].assert_not_called();namespace['helpers'].updateComicLocation.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])
        self.tagger.recover.assert_not_called();self.release.recover.assert_not_called()

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_database_failure_keeps_startup_held_and_stops_initialization(self):
        self.authority();namespace=self.functions()
        import sqlite3
        db=sqlite3.connect(self.root/'mylar.db')
        try:
            for table in ('comics','issues','annuals'):db.execute('CREATE TABLE '+table+'(value)')
            db.commit()
        finally:db.close()
        namespace['dbcheck'].side_effect=RuntimeError('isolated unreadable native database')
        self.assertFalse(namespace['initialize']('unused'))
        self.assertFalse(self.native._STARTUP_COMPLETE)
        self.assertEqual(self.native.startup_status()['state'],'held')
        namespace['helpers'].updateComicLocation.assert_not_called()
        namespace['SCHED'].add_job.assert_not_called()

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_start_and_queue_start_stay_held_without_jobs_or_threads(self):
        namespace=self.functions();self.native.initialize_publication()
        self.assertFalse(namespace['start']())
        self.assertFalse(namespace['queue_schedule']('pp_queue','start'))
        namespace['SCHED'].add_job.assert_not_called();namespace['threading'].Thread.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_pending_initialization_preserves_fences_without_location_work(self):
        _,writer=self.authority();writer.create_file(writer.release_pending)
        before=writer.release_pending.read_bytes();namespace=self.functions()
        self.assertTrue(namespace['initialize']('unused'))
        namespace['dbcheck'].assert_not_called();namespace['helpers'].updateComicLocation.assert_not_called()
        self.assertEqual(writer.release_pending.read_bytes(),before)
        self.tagger.recover.assert_not_called();self.release.recover.assert_not_called()

    def test_worker_health_remains_passive_and_reports_held_without_native_database(self):
        self.native.initialize_publication()
        health=importlib.import_module('mylar.worker_health')
        with patch('sqlite3.connect') as connect:
            result=health.snapshot();connect.assert_not_called()
        self.assertEqual(result['publication']['state'],'held')
        from health import assess
        self.assertTrue(assess(result,{},1)['errors'])
        self.assertEqual(list(self.root.iterdir()),[])

    def test_completed_authority_does_not_start_media_before_native_initialization(self):
        self.authority();self.native.initialize_publication()
        self.assertEqual(self.native.authority_probe()['state'],'ready')
        self.assertEqual(self.native.startup_status()['reason'],'startup-restart-required')
        with self.assertRaises(self.guard.Unavailable):
            with self.native.operation():pass
        health=importlib.import_module('mylar.worker_health')
        self.assertEqual(health.snapshot()['publication']['state'],'held')
        self.assertFalse((self.root/'mylar.db').exists())

    def test_http_hold_precedes_redirects_or_database_helpers(self):
        self.native.initialize_publication();called=Mock()
        held=self.native.publication_http(called)
        with patch('sqlite3.connect') as connect:
            result=held();connect.assert_not_called()
        self.assertIn('processing is held',result);called.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_startup_adapter_installs_twice_and_checks_owned_guards(self):
        import shutil
        from patch_publication_startup import main
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in ('__init__.py','api.py','webserve.py'):
                shutil.copyfile(Path(os.environ['MYLAR_WORKFLOW_SOURCE'])/name,root/name)
            main(root);before={path:path.read_bytes() for path in root.iterdir()}
            main(root);self.assertEqual(before,{path:path.read_bytes() for path in root.iterdir()})
            for name,old,new in (('__init__.py','with native_writers.operation(startup=True) as publication_writer:','with native_writers.operation():'),
                                 ('api.py','self.cmd not in native_writers.PASSIVE_API','self.cmd not in ()'),
                                 ('webserve.py',"name != 'api'","name != 'changed'")):
                path=root/name;path.write_bytes(before[path].replace(old.encode(),new.encode(),1))
                with self.assertRaises(ValueError):main(root)
                for saved,raw in before.items():saved.write_bytes(raw)

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_api_router_holds_regular_commands_but_preserves_publication_route(self):
        import shutil
        from patch_publication_startup import main
        self.native.initialize_publication()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in ('__init__.py','api.py','webserve.py'):
                shutil.copyfile(Path(os.environ['MYLAR_WORKFLOW_SOURCE'])/name,root/name)
            main(root);tree=ast.parse((root/'api.py').read_text())
            cls=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='Api')
            method=next(node for node in cls.body if isinstance(node,ast.FunctionDef) and node.name=='checkParams')
            self.mylar.CONFIG=types.SimpleNamespace(API_ENABLED=True,API_KEY='p'*32);self.mylar.SSE_KEY='s'*32
            namespace=dict(mylar=self.mylar,cmd_list=['getIndex','publicationControl'],logger=Mock())
            exec(compile(ast.Module(body=[method],type_ignores=[]),'<actual native API router>','exec'),namespace)
            handler=types.SimpleNamespace(_failureResponse=lambda message:message,apitype=None)
            with patch('sqlite3.connect') as connect:
                namespace['checkParams'](handler,cmd='getIndex',apikey='p'*32)
                self.assertIn('authority held',handler.data)
                namespace['cmd_list'].append('checkGlobalMessages')
                namespace['checkParams'](handler,cmd='checkGlobalMessages',apikey='p'*32)
                self.assertIn('authority held',handler.data)
                namespace['checkParams'](handler,cmd='publicationControl',apikey='p'*32,request='not decoded by router')
                self.assertEqual(handler.data,'OK');self.assertEqual(handler.apitype,'normal')
                connect.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_ready_api_and_http_entries_own_writer_before_workflow_access(self):
        self.authority();self.native.initialize_publication()
        with self.native.operation(startup=True):self.native.complete_startup()
        entered=[]
        def web():
            self.assertTrue(self.native.active());entered.append('web')
            return self.native.existing_store(self.root).get('pack','absent')
        def api(handler):
            self.assertTrue(self.native.active());entered.append('api')
            return self.native.existing_store(self.root).get('pack','absent')
        self.assertIsNone(self.native.publication_http(web)())
        self.assertIsNone(self.native.publication_api_call(api)(types.SimpleNamespace(cmd='getIndex',data='OK')))
        self.assertEqual(entered,['web','api'])

    def test_http_retained_review_is_consumed_only_at_outer_request_boundary(self):
        self.authority();self.native.initialize_publication()
        with self.native.operation(startup=True):self.native.complete_startup()
        review=importlib.import_module('mylar.publication_native').Review
        after=Mock()
        @self.native.guard
        def inner():raise review('private-specific-reason',payload='a'*64)
        def web():
            self.assertTrue(self.native.active())
            try:inner()
            except Exception:pass
            after()
            return 'false success'
        result=self.native.publication_http(web)()
        self.assertIn('requires review',result);self.assertIn('retained',result)
        self.assertNotIn('private-specific-reason',result);self.assertNotIn('a'*64,result)
        after.assert_not_called();self.assertFalse(self.native.active())

    def test_api_retained_review_returns_native_failure_without_success_ack(self):
        self.authority();self.native.initialize_publication()
        with self.native.operation(startup=True):self.native.complete_startup()
        review=importlib.import_module('mylar.publication_native').Review
        failure=Mock(return_value='native failure response')
        handler=types.SimpleNamespace(cmd='getIndex',data='OK',_failureResponse=failure)
        def api(handler):raise review('private-specific-reason',payload='a'*64)
        self.assertEqual(self.native.publication_api_call(api)(handler),'native failure response')
        self.assertEqual(handler.data,'native failure response');failure.assert_called_once()
        self.assertIn('review',failure.call_args.args[0]);self.assertFalse(self.native.active())

    def test_passive_stream_and_control_api_never_require_ordinary_admission(self):
        self.native.initialize_publication();called=Mock(return_value='passive')
        wrapped=self.native.publication_api_call(called)
        for command in self.native.PASSIVE_API:
            self.assertEqual(wrapped(types.SimpleNamespace(cmd=command,data='OK')),'passive')
        self.assertEqual(called.call_count,len(self.native.PASSIVE_API))
        self.assertEqual(list(self.root.iterdir()),[])

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_http_dispatcher_preserves_api_and_blocks_held_exposed_routes(self):
        import shutil
        from patch_publication_startup import main
        self.native.initialize_publication()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in ('__init__.py','api.py','webserve.py'):
                shutil.copyfile(Path(os.environ['MYLAR_WORKFLOW_SOURCE'])/name,root/name)
            main(root);tree=ast.parse((root/'webserve.py').read_text())
            cls=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='WebInterface')
            method=next(node for node in cls.body if isinstance(node,ast.FunctionDef) and node.name=='__getattribute__')
            method.col_offset=4
            class_node=ast.ClassDef(name='Routes',bases=[],keywords=[],decorator_list=[],body=[method])
            ast.fix_missing_locations(class_node);namespace={'native_writers':self.native}
            exec(compile(ast.Module(body=[class_node],type_ignores=[]),'<actual HTTP dispatcher>','exec'),namespace)
            called=[]
            def route(self):called.append(True);return 'original'
            route.exposed=True
            routes=namespace['Routes'];routes.index=route;routes.api=route;routes.private=lambda self:'private'
            obj=routes()
            self.assertIn('processing is held',obj.index());self.assertEqual(called,[])
            self.assertEqual(obj.api(),'original');self.assertEqual(called,[True])
            self.assertEqual(obj.private(),'private')
        self.assertEqual(list(self.root.iterdir()),[])

    def test_invalid_api_response_does_not_attempt_ordinary_admission(self):
        self.native.initialize_publication();called=Mock(return_value='failure response')
        handler=types.SimpleNamespace(cmd=None,data='invalid key')
        with patch.object(self.native,'operation') as operation:
            self.assertEqual(self.native.publication_api_call(called)(handler),'failure response')
            operation.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_native_workflow_tick_held_before_store_sql_or_queue_changes(self):
        self.native.initialize_publication();workflow=importlib.import_module('mylar.workflow')
        workflow._STARTED=False;workflow._LAST_TICK=0;workflow._STORE=None
        pending=queue.Queue()
        with patch.object(workflow,'Store') as store,patch('sqlite3.connect') as connect:
            workflow.tick(pending);store.assert_not_called();connect.assert_not_called()
        self.assertFalse(workflow._STARTED);self.assertEqual(workflow._LAST_TICK,0)
        self.assertTrue(pending.empty());self.assertEqual(list(self.root.iterdir()),[])


@unittest.skipUnless((Path(os.environ.get('ARCHIVING_UTILS_ROOT', '/opt/archiving-utils')) /
                      'lib/archive_backend.py').is_file(), 'offline native archive verifier required')
class PreIntentProducerAdmissionTests(unittest.TestCase):
    """Actual producer CAS precedes NAME; no media or ledger reconstruction."""
    def fixture(self, kind):
        if kind == 'owned_conversion':
            import test_publication_conversion as fixtures
            import publication_conversion as producer
            case = fixtures.ConversionTests()
        else:
            import test_publication_reconcile as fixtures
            import publication_reconcile as producer
            case = fixtures.ReconcileTests()
        case.setUp();self.addCleanup(case.doCleanups)
        import importlib.util
        name = 'mylar.pre_intent_admission'
        spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name('native_writers.py'))
        actual = importlib.util.module_from_spec(spec);spec.loader.exec_module(actual)
        return case, producer, actual

    def held(self, case, actual):
        import publication_guard as guard
        before = case.store.path.read_bytes();entered = []
        self.assertEqual(actual.initialize_publication()['state'], 'held')
        with case.writer.hold(), self.assertRaises(guard.Unavailable):
            actual.admission(case.writer, startup=True);entered.append(True)
        self.assertEqual(entered, []);self.assertEqual(case.store.path.read_bytes(), before)

    def crash(self, kind):
        import publication_guard as guard
        import publication_transaction as transaction
        case, producer, actual = self.fixture(kind)
        source = case.source if kind == 'owned_conversion' else case.repeat
        before = source.read_bytes()
        write = producer._write
        def failed(path, *args, **kwargs):
            if Path(path) == case.writer.root / transaction.NAME and kwargs.get('exclusive') is True:
                raise OSError('isolated crash before intent')
            return write(path, *args, **kwargs)
        with patch.object(producer, '_write', side_effect=failed), self.assertRaises(OSError):
            producer.commit(case.request)
        token = guard.canonical_digest(case.request)
        self.assertEqual(case.store.get(kind, token)['phase'], 'prepared')
        self.assertFalse((case.writer.root / transaction.NAME).exists())
        self.assertFalse(case.writer.release_pending.exists())
        self.assertEqual(source.read_bytes(), before)
        self.held(case, actual)
        with self.assertRaises(ValueError):producer.commit(case.request)
        self.assertEqual(source.read_bytes(), before)

    def test_actual_conversion_crash_before_name_holds_without_mutation(self):
        self.crash('owned_conversion')

    def test_actual_repeat_crash_before_name_holds_without_mutation(self):
        self.crash('retained_repeat')

    def complete(self, kind):
        import publication_guard as guard
        case, producer, actual = self.fixture(kind)
        answer = producer.commit(case.request)
        token = guard.canonical_digest(case.request)
        self.assertEqual(case.store.get(kind, token)['phase'], 'committed')
        before = case.store.path.read_bytes()
        self.assertEqual(actual.initialize_publication()['state'], 'ready')
        with case.writer.hold():actual.admission(case.writer, startup=True)
        self.assertEqual(case.store.path.read_bytes(), before)
        self.assertEqual(producer.status(token), answer)
        return case, producer, actual, token

    def test_actual_completed_conversion_remains_passive_and_does_not_replay(self):
        case, producer, actual, token = self.complete('owned_conversion')
        before = case.target.read_bytes()
        with self.assertRaises(ValueError):producer.commit(case.request)
        self.assertEqual(case.target.read_bytes(), before)
        case.store.set('owned_conversion', token, dict(case.store.get('owned_conversion', token), phase='published'))
        self.held(case, actual)

    def test_actual_completed_repeat_remains_review_without_replay(self):
        case, producer, actual, token = self.complete('retained_repeat')
        self.assertTrue(producer.status(token)['requires_review'])
        before = case.source.read_bytes()
        with self.assertRaises(ValueError):producer.commit(case.request)
        self.assertEqual(case.source.read_bytes(), before)
        case.store.set('retained_repeat', token, dict(case.store.get('retained_repeat', token), phase='retained-review'))
        self.held(case, actual)

    def malformed(self, kind):
        import copy
        case, _, actual, token = self.complete(kind)
        record = case.store.get(kind, token)
        def replaced(path, value):
            result = copy.deepcopy(record);where = result
            for key in path[:-1]:where = where[key]
            where[path[-1]] = value
            return result
        variants = [None, {}, dict(record, extra=True), replaced(('version',), True),
                    replaced(('token',), 'a' * 64), replaced(('binding',), 'wrong'),
                    replaced(('request', 'version'), 1.0), replaced(('result', 'witness'), None),
                    replaced(('request', 'census', 'revision'), True)]
        if kind == 'owned_conversion':
            variants += [replaced(('states', 'original', 'signature',), [0] * 9),
                         replaced(('states', 'target', 'sha256'), 'a' * 64),
                         replaced(('result', 'destination'), '/foreign/output.cbz'),
                         replaced(('states', 'original', 'attributes'), {'user.x': 'not-base64'})]
        else:
            variants += [replaced(('original_state', 'signature'), [0] * 9),
                         replaced(('result', 'requires_review'), 1),
                         replaced(('result', 'owner', 'issueid'), '0'),
                         replaced(('result', 'acquisition_provenance'), 'invented'),
                         replaced(('request', 'backup', 'manifest_sha256'), 'wrong')]
        for value in variants:
            with self.subTest(kind=kind, value=value):
                case.store.set(kind, token, value);self.held(case, actual)
        case.store.set(kind, token, record)
        with case.writer.hold():actual.admission(case.writer, startup=True)

    def test_malformed_completed_conversion_receipts_are_held(self):
        self.malformed('owned_conversion')

    def test_malformed_completed_repeat_receipts_are_held(self):
        self.malformed('retained_repeat')




@unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
class BusyStartupTests(unittest.TestCase):
    """Actual startup AST, real SQLite/Writer; scheduler target callbacks projected."""
    setUp=ExistingAdmissionTests.setUp
    authority=ExistingAdmissionTests.authority
    activate=ExistingAdmissionTests.activate
    functions=NativeStartupSourceTests.functions

    def boot(self):
        self.authority();self.assertEqual(self.activate()['state'],'ready')
        ns=self.functions();ns['_INITIALIZED']=True
        import datetime
        ns.update(updater=Mock(),datetime=datetime,DBUPDATE_INTERVAL=1,IntervalTrigger=Mock())
        return ns

    def busy(self,action):
        entered=threading.Event();release=threading.Event();errors=[]
        writer=self.Writer(self.root/'media-writer',create=False)
        def held():
            try:
                with writer.hold(allow_pending=True,allow_tagger_pending=True,allow_release_pending=True):
                    entered.set();self.assertTrue(release.wait(3));action(writer)
            except BaseException as error:errors.append(error)
        thread=threading.Thread(target=held);thread.start();self.assertTrue(entered.wait(1))
        self.addCleanup(lambda:(release.set(),thread.join(3)))
        actual=self.native.startup_status;seen=[]
        def probe():
            value=actual();seen.append(value)
            if value.get('reason')=='writer-busy':
                timer=threading.Timer(.05,release.set);timer.start();self.addCleanup(timer.join)
            return value
        return patch.object(self.native,'startup_status',side_effect=probe),seen,errors,thread

    def test_actual_start_busy_waits_for_real_admission_before_scheduler(self):
        ns=self.boot()
        class ReachedScheduler(Exception):pass
        def reached(*args,**kwargs):
            self.assertTrue(self.native.active());raise ReachedScheduler()
        ns['SCHED'].add_job.side_effect=reached
        context,seen,errors,thread=self.busy(lambda writer:None)
        with context,self.assertRaises(ReachedScheduler):ns['start']()
        thread.join(1);self.assertFalse(errors);self.assertEqual(seen[0]['reason'],'writer-busy')
        self.assertEqual(ns['SCHED'].add_job.call_count,1)

    def test_actual_queue_busy_waits_then_creates_real_thread_once(self):
        ns=self.boot();done=threading.Event();finish=threading.Event();threads=[]
        self.mylar.PPPOOL=None;ns.update(threading=threading,PP_QUEUE=queue.Queue(),postprocess_main=lambda q:(done.set(),finish.wait(2)))
        context,seen,errors,thread=self.busy(lambda writer:None)
        try:
            with context:ns['queue_schedule']('pp_queue','start')
            self.assertTrue(done.wait(1));threads.append(self.mylar.PPPOOL);self.assertTrue(threads[0].is_alive())
            with self.native.operation():ns['queue_schedule']('pp_queue','start')
            self.assertIs(self.mylar.PPPOOL,threads[0]);self.assertFalse(errors);self.assertEqual(seen[0]['reason'],'writer-busy')
        finally:
            finish.set()
            if self.mylar.PPPOOL is not None:self.mylar.PPPOOL.join(2)
            thread.join(1)

    def test_busy_then_media_pending_revalidates_and_refuses_scheduler(self):
        ns=self.boot();context,seen,errors,thread=self.busy(lambda writer:writer.create_file(writer.release_pending))
        with context,self.assertRaises(self.guard.Unavailable):ns['start']()
        thread.join(1);self.assertFalse(errors);ns['SCHED'].add_job.assert_not_called()
        self.assertTrue((self.root/'media-writer/release-v1.pending').is_file())

    def test_busy_then_authority_removed_refuses_queue_creation(self):
        ns=self.boot();context,seen,errors,thread=self.busy(lambda writer:(writer.root/'publication-v1.json').unlink())
        with context,self.assertRaises(self.guard.Unavailable):ns['queue_schedule']('pp_queue','start')
        thread.join(1);self.assertFalse(errors);ns['threading'].Thread.assert_not_called()

    def test_nonbusy_review_refusal_never_enters_operation(self):
        ns=self.boot()
        for reason in ('media-pending','authority-unavailable','startup-restart-required'):
            with self.subTest(reason=reason),patch.object(self.native,'startup_status',return_value={'state':'held','reason':reason}),patch.object(self.native,'operation',side_effect=AssertionError('review admission entered')):
                self.assertFalse(ns['start']());self.assertFalse(ns['queue_schedule']('pp_queue','start'))
        ns['SCHED'].add_job.assert_not_called();ns['threading'].Thread.assert_not_called()

    def test_busy_cannot_bypass_incomplete_startup(self):
        ns=self.boot();self.native._STARTUP_COMPLETE=False
        context,seen,errors,thread=self.busy(lambda writer:None)
        with context,self.assertRaises(self.guard.Unavailable):ns['start']()
        thread.join(1);self.assertFalse(errors);ns['SCHED'].add_job.assert_not_called()

    def test_exact_prior_guard_upgrade_idempotence_and_drift_refusal(self):
        from patch_publication_startup import patched_source,OLD_START,OLD_QUEUE,START_PREFIX,QUEUE_PREFIX,BUSY_MARKER
        source=(Path(os.environ['MYLAR_WORKFLOW_SOURCE'])/'__init__.py').read_text()
        revised=patched_source(source);self.assertEqual(patched_source(revised),revised)
        self.assertEqual(revised.count(START_PREFIX),1);self.assertEqual(revised.count(QUEUE_PREFIX),1)
        self.assertEqual(revised.count(BUSY_MARKER+'\n'),1)
        prior=revised.replace(BUSY_MARKER+'\n','',1).replace(START_PREFIX,OLD_START,1).replace(QUEUE_PREFIX,OLD_QUEUE,1)
        self.assertEqual(prior.count(OLD_START),1);self.assertEqual(prior.count(OLD_QUEUE),1)
        self.assertEqual(patched_source(prior),revised)
        with self.assertRaises(ValueError):patched_source(prior.replace(OLD_START,OLD_START.replace('return False','return True'),1))
        with self.assertRaises(ValueError):patched_source(prior.replace(OLD_QUEUE,OLD_QUEUE.replace('return False','return True'),1))
        with self.assertRaises(ValueError):patched_source(revised.replace(START_PREFIX,START_PREFIX.replace('return False','return True'),1))
        with self.assertRaises(ValueError):patched_source(revised.replace(QUEUE_PREFIX,QUEUE_PREFIX.replace('return False','return True'),1))
        with self.assertRaises(ValueError):patched_source(revised.replace(BUSY_MARKER,BUSY_MARKER+'\n'+BUSY_MARKER,1))

class BusyRequestTests(unittest.TestCase):
    """Real existing SQLite authority and another thread's actual Writer."""
    setUp=ExistingAdmissionTests.setUp
    authority=ExistingAdmissionTests.authority
    activate=ExistingAdmissionTests.activate
    busy=BusyStartupTests.busy

    def ready(self):
        self.authority();self.assertEqual(self.activate()['state'],'ready')

    def test_actual_HTTP_busy_waits_then_admits_existing_store(self):
        self.ready();calls=[]
        def handler():
            self.assertTrue(self.native.active());calls.append(True)
            return self.native.existing_store(self.root).get('pack','absent')
        context,seen,errors,thread=self.busy(lambda writer:None)
        with context:self.assertIsNone(self.native.publication_http(handler)())
        thread.join(1);self.assertFalse(errors);self.assertEqual(len(calls),1);self.assertEqual(seen[0]['reason'],'writer-busy')
        self.assertEqual(self.native.startup_status()['state'],'ready');self.assertFalse(self.native.active())

    def test_actual_HTTP_busy_then_pending_refuses_handler(self):
        self.ready();calls=Mock()
        context,seen,errors,thread=self.busy(lambda writer:writer.create_file(writer.release_pending))
        with context,self.assertRaises(self.guard.Unavailable):self.native.publication_http(calls)()
        thread.join(1);calls.assert_not_called();self.assertFalse(errors);self.assertEqual(seen[0]['reason'],'writer-busy')
        self.assertTrue((self.root/'media-writer/release-v1.pending').is_file())

    def test_actual_HTTP_busy_then_removed_authority_refuses_handler(self):
        self.ready();calls=Mock()
        context,seen,errors,thread=self.busy(lambda writer:(writer.root/'publication-v1.json').unlink())
        with context,self.assertRaises(self.guard.Unavailable):self.native.publication_http(calls)()
        thread.join(1);calls.assert_not_called();self.assertFalse(errors);self.assertEqual(seen[0]['reason'],'writer-busy')

    def test_actual_HTTP_busy_cannot_bypass_incomplete_startup(self):
        self.ready();self.native._STARTUP_COMPLETE=False;calls=Mock()
        context,seen,errors,thread=self.busy(lambda writer:None)
        with context,self.assertRaises(self.guard.Unavailable):self.native.publication_http(calls)()
        thread.join(1);calls.assert_not_called();self.assertFalse(errors);self.assertEqual(seen[0]['reason'],'writer-busy')

    def test_nonbusy_unknown_HTTP_holds_never_enter_operation(self):
        self.ready();calls=Mock()
        for state,reason in (('held','media-pending'),('held','authority-unavailable'),('held','startup-restart-required'),('unknown','writer-busy'),('held','unknown')):
            with self.subTest(state=state,reason=reason),patch.object(self.native,'startup_status',return_value={'state':state,'reason':reason}),patch.object(self.native,'operation',side_effect=AssertionError('hold entered operation')):
                result=self.native.publication_http(calls)();self.assertIn('processing is held',result)
        calls.assert_not_called()

    def actual_api(self):
        import shutil
        from patch_publication_startup import main
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup);root=Path(temporary.name)
        for name in ('__init__.py','api.py','webserve.py'):shutil.copyfile(Path(os.environ['MYLAR_WORKFLOW_SOURCE'])/name,root/name)
        main(root);tree=ast.parse((root/'api.py').read_text());cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Api');method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='checkParams')
        self.mylar.CONFIG=types.SimpleNamespace(API_ENABLED=True,API_KEY='p'*32);self.mylar.SSE_KEY='s'*32
        ns=dict(mylar=self.mylar,cmd_list=['getIndex','getHealth','retainedDeliveryFinalize'],logger=Mock());exec(compile(ast.Module(body=[method],type_ignores=[]),'<actual native API router>', 'exec'),ns)
        return ns['checkParams'],root

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_API_busy_validates_then_real_fetch_admission(self):
        self.ready();check,_=self.actual_api();handler=types.SimpleNamespace(_failureResponse=lambda message:message,apitype=None);calls=[]
        def fetch(current):
            self.assertTrue(self.native.active());calls.append(True)
            return self.native.existing_store(self.root).get('pack','absent')
        context,seen,errors,thread=self.busy(lambda writer:None)
        with context:
            check(handler,cmd='getIndex',apikey='p'*32);self.assertEqual(handler.data,'OK')
            self.assertIsNone(self.native.publication_api_call(fetch)(handler))
        thread.join(1);self.assertFalse(errors);self.assertEqual(len(calls),1);self.assertEqual(seen[0]['reason'],'writer-busy')

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_API_busy_removed_authority_refuses_fetch(self):
        self.ready();check,_=self.actual_api();handler=types.SimpleNamespace(_failureResponse=lambda message:message,apitype=None);calls=Mock()
        context,seen,errors,thread=self.busy(lambda writer:(writer.root/'publication-v1.json').unlink())
        with context:
            check(handler,cmd='getIndex',apikey='p'*32);self.assertEqual(handler.data,'OK')
            with self.assertRaises(self.guard.Unavailable):self.native.publication_api_call(calls)(handler)
        thread.join(1);calls.assert_not_called();self.assertFalse(errors);self.assertEqual(seen[0]['reason'],'writer-busy')

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_API_self_admitted_busy_retains_predecessor_refusal(self):
        self.ready();check,_=self.actual_api();handler=types.SimpleNamespace(_failureResponse=lambda message:message,apitype=None)
        context,seen,errors,thread=self.busy(lambda writer:None)
        with context:check(handler,cmd='retainedDeliveryFinalize',apikey='p'*32)
        thread.join(1);self.assertIn('authority held',handler.data);self.assertFalse(errors);self.assertEqual(seen[0]['reason'],'writer-busy')

    @unittest.skipUnless(os.environ.get('MYLAR_WORKFLOW_SOURCE'),'actual pinned source required')
    def test_actual_API_prefix_upgrade_idempotence_and_drift_refusal(self):
        from patch_publication_startup import main,API_PREFIX,API_BUSY_MARKER
        _,root=self.actual_api();before=(root/'api.py').read_bytes();main(root);self.assertEqual((root/'api.py').read_bytes(),before)
        text=before.decode();self.assertEqual(text.count(API_BUSY_MARKER),1);self.assertEqual(text.count(API_PREFIX),1)
        (root/'api.py').write_text(text.replace("and self.cmd not in native_writers.SELF_ADMITTED_API", "and True",1))
        with self.assertRaises(ValueError):main(root)

if __name__=='__main__':unittest.main()
