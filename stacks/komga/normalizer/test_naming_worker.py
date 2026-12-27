"""Native uncertainty is reconciled once and reader progress gates cleanup."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from contextlib import contextmanager
from naming_worker import Naming, token
from publication_guard import Unavailable
from normalize import digest, save


class CombinedWorkerTests(unittest.TestCase):
    """Separate lineage is required after an unchanged-hash reader move."""
    def setUp(self):
        import combined_handoff
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root/'Old.cbz'
        self.target = self.root/'Old.001.(2020).cbz'
        self.source.write_bytes(b'before')
        self.sha = digest(self.source)
        self.owner = dict(table='issues', issueid='1', parentcomicid='2', releasecomicid='2')
        self.census = dict(epoch='epoch', revision=1, keys=[])
        self.request = dict(version=1, source=str(self.source), target=self.target.name,
                            sha256=self.sha, issueid='1', comicid='2')
        self.before = self.proof(self.sha)
        self.reader = dict(id='old', hash='old-reader-hash', pages=2, libraryid='lib',
                           seriesid='series', progress={'page':1})
        self.entry = dict(phase='planned', source=str(self.source), request=self.request, reader=self.reader)
        self.worker = SimpleNamespace(state=self.root, config={}, reader=Mock())
        @contextmanager
        def authority():
            yield SimpleNamespace(mappings=[(self.root, self.root)])
        self.naming = SimpleNamespace(worker=self.worker, authority=authority,
            publication=Mock(return_value=self.before), reader_proof=Mock(return_value=self.reader), api=Mock())
        self.joint = combined_handoff.Combined(self.naming)
        self.scan = patch.object(self.joint,'scan')
        self.scan_mock = self.scan.start()
        self.addCleanup(self.scan.stop)
        self.book = dict(id='moved', url=str(self.target), deleted=False, fileHash=self.reader['hash'],
            libraryId='lib', seriesId='series', media={'status':'READY','pagesCount':2}, readProgress={'page':1})
        self.books = patch('naming_worker.all_books', return_value=[self.book])
        self.books.start()
        self.addCleanup(self.books.stop)
        self.hash = patch('naming_worker.reader_hash', return_value=self.reader['hash'])
        self.hash_mock=self.hash.start()
        self.addCleanup(self.hash.stop)
        self.folder = self.joint.prepare(self.entry, {}, 'b'*64)
        self.job = self.joint.read(self.folder)
        self.native = dict(version=1, protocol='combined-root-v1', token=self.job['native_token'],
            binding='c'*64, request=self.job['request'], owner=self.owner, payload='payload', census=self.census,
            before=self.sha, after=self.sha, lineage='d'*64, phase='prepared')

    def proof(self, checksum):
        return dict(source=dict(authority=dict(owner=self.owner,census=self.census),
                                inventory=dict(payload='payload',source_sha256=checksum)))

    def write(self, phase, native=None):
        self.job.update(phase=phase)
        if native is not None:
            self.job['native'] = native
        save(self.folder/'receipt.json', self.job)

    def renamed(self):
        self.source.rename(self.target)
        self.native.update(phase='renamed',lineage='e'*64)
        self.write('reader-move-pending',dict(self.native))
        self.naming.api.return_value = dict(self.native)

    def test_reader_pending_first_receipt_does_not_starve_later_status_recovery(self):
        import combined_handoff
        other_source = self.root/'Other.cbz'
        other_source.write_bytes(b'before')
        other_request = dict(self.request, source=str(other_source), target='Other.001.cbz')
        other_entry = dict(self.entry, source=str(other_source), request=other_request)
        other_folder = self.joint.prepare(other_entry, {}, 'b'*64)
        first, later = sorted([self.folder, other_folder])
        jobs = {folder:self.joint.read(folder) for folder in (first, later)}
        replies = {}
        for folder, job in jobs.items():
            native = dict(self.native, token=job['native_token'], request=job['request'])
            if folder == first:
                source = Path(job['entry']['request']['source'])
                source.rename(source.with_name(job['entry']['request']['target']))
                native.update(phase='renamed',lineage='e'*64)
                job.update(phase='reader-move-pending',native=native)
            else:
                job.update(phase='prepare-uncertain')
            replies[job['native_token']] = native
            save(folder/'receipt.json',job)
        self.naming.api.side_effect = lambda command, **values: replies[json.loads(values['request'])['arguments']['token']]
        with patch('naming_worker.all_books',return_value=[]):
            self.assertTrue(self.joint.reconcile())
            self.assertEqual(self.joint.read(first)['phase'],'reader-move-pending')
            # The daemon constructs a new Combined for each tick.
            next_tick = combined_handoff.Combined(self.naming)
            self.assertTrue(next_tick.reconcile())
        self.assertEqual(self.joint.read(later)['phase'],'native-prepared')
        self.assertEqual(self.naming.api.call_count,2)
        self.assertEqual(self.naming._combined_cursor,later.name)

    def test_error_receipt_rotation_is_retained_for_next_tick(self):
        import combined_handoff
        other_source = self.root/'Other.cbz';other_source.write_bytes(b'before')
        other_request = dict(self.request,source=str(other_source),target='Other.001.cbz')
        other_folder = self.joint.prepare(dict(self.entry,source=str(other_source),request=other_request),{},'b'*64)
        first,later = sorted([self.folder,other_folder])
        self.naming.api.side_effect = RuntimeError('unavailable')
        with self.assertRaises(RuntimeError):self.joint.reconcile()
        self.assertEqual(self.naming._combined_cursor,first.name)
        self.naming.api.side_effect = None;self.naming.api.return_value = {}
        self.assertTrue(combined_handoff.Combined(self.naming).reconcile())
        self.assertEqual(self.naming._combined_cursor,later.name)
        self.assertEqual(self.joint.read(first)['phase'],'prepared')
        self.assertEqual(self.joint.read(later)['phase'],'prepared')

    def test_missing_feature_keeps_prepared_without_native_copy_or_mutation_request(self):
        self.naming.api.return_value = {'combined_publication':False}
        self.assertEqual(self.joint.advance(self.folder)['phase'],'prepared')
        self.naming.api.assert_called_once_with('getHealth')
        self.assertTrue(self.source.exists())

    def test_old_reader_path_or_hash_blocks_metadata_submission(self):
        self.renamed()
        self.book['url']=str(self.source)
        self.assertEqual(self.joint.advance(self.folder)['phase'],'reader-move-pending')
        self.assertEqual(self.naming.api.call_count,1)
        self.scan_mock.assert_called_once()
        self.book['url']=str(self.target);self.book['fileHash']='wrong'
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        self.assertEqual(self.naming.api.call_count,2)

    def test_verified_move_is_durable_before_metadata_http_and_uncertainty_never_replays(self):
        self.renamed()
        def request(command,**kwargs):
            value=json.loads(kwargs['request'])
            if value['action']=='status':return dict(self.native)
            self.assertEqual(self.joint.read(self.folder)['phase'],'metadata-uncertain')
            self.assertEqual(value['arguments']['reader_move']['sha256'],self.sha)
            raise RuntimeError('lost metadata response')
        self.naming.api.side_effect=request
        with self.assertRaises(RuntimeError):self.joint.advance(self.folder)
        self.assertEqual(self.joint.read(self.folder)['phase'],'metadata-uncertain')
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        actions=[json.loads(call.kwargs['request'])['action'] for call in self.naming.api.call_args_list]
        self.assertEqual(actions,['status','metadata','status'])

    def test_final_fresh_native_lineage_is_required_even_with_matching_reader_and_payload(self):
        self.renamed()
        self.native.update(phase='complete',after=self.sha,lineage='f'*64)
        self.write('reader-final-pending',dict(self.native))
        self.naming.api.return_value=dict(self.native,lineage='0'*64)
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        self.assertEqual(self.joint.read(self.folder)['phase'],'reader-final-pending')

    def test_terminal_descendant_preserves_original_prepared_proof(self):
        self.renamed()
        self.target.write_bytes(b'after metadata');after=digest(self.target)
        self.native.update(phase='complete',after=after,lineage='f'*64)
        self.write('reader-final-pending',dict(self.native))
        self.naming.api.return_value=dict(self.native)
        self.naming.publication.return_value=self.proof(after)
        self.book['fileHash']='new-reader-hash';self.hash_mock.return_value='new-reader-hash'
        result=self.joint.advance(self.folder)
        self.assertEqual(result['phase'],'done')
        self.assertEqual(result['before'],self.before)
        self.assertEqual(result['final_publication']['source']['inventory']['source_sha256'],after)

    def test_changed_policy_and_unverified_credits_cannot_refresh_preparation(self):
        with self.assertRaises(ValueError):self.joint.prepare(self.entry,{'AgeRating':'Teen'},'b'*64)
        receipt=self.folder/'receipt.json';job=self.joint.read(self.folder)
        job['policy']={'AgeRating':'Teen'};save(receipt,job)
        with self.assertRaises(ValueError):self.joint.read(self.folder)

    def test_network_callback_cannot_overwrite_new_receipt_facts(self):
        def request(command,**kwargs):
            if command=='getHealth':return {'combined_publication':1}
            retained=self.joint.read(self.folder);retained['review']='new independent review'
            save(self.folder/'receipt.json',retained)
            return dict(self.native)
        self.naming.api.side_effect=request
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        kept=self.joint.read(self.folder)
        self.assertEqual(kept['phase'],'prepare-uncertain')
        self.assertEqual(kept['review'],'new independent review')
        self.assertTrue(self.source.exists())

    def test_before_rename_source_hash_drift_retains_prepared_native_job(self):
        self.write('native-prepared',dict(self.native))
        self.source.write_bytes(b'changed archive')
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        self.assertEqual(self.joint.read(self.folder)['phase'],'native-prepared')
        self.naming.api.assert_not_called()

    def test_http_never_runs_under_actual_shared_writer(self):
        from media_writer import Writer
        from publication_guard import Unavailable
        writer=Writer(self.root/'shared-writer',create=True)
        self.worker.config['writer_state']=str(writer.root)
        with writer.hold(),self.assertRaises(Unavailable):self.joint.api('status',token=self.job['native_token'])
        self.naming.api.assert_not_called()

    def test_pretag_reader_hash_waits_for_metadata_refresh_without_false_completion(self):
        self.renamed();self.target.write_bytes(b'after metadata');after=digest(self.target)
        self.native.update(phase='complete',after=after,lineage='f'*64)
        self.write('reader-final-pending',dict(self.native))
        self.naming.api.return_value=dict(self.native);self.naming.publication.return_value=self.proof(after)
        self.hash_mock.return_value='new-reader-hash'
        self.assertEqual(self.joint.advance(self.folder)['phase'],'reader-final-pending')
        self.scan_mock.assert_called_once()
        self.assertNotIn('final_reader',self.joint.read(self.folder))

    def test_final_notification_uses_known_restored_book_metadata_refresh(self):
        self.renamed();job=self.joint.read(self.folder)
        job.update(phase='reader-final-pending',reader_move={'bookid':'restored-book'})
        with patch('reader_handoff.queue') as queue:
            self.scan.stop();self.joint.scan(job)
            queue.assert_called_once_with(self.worker,'metadata_refresh',[
                dict(source=str(self.target),target=str(self.target),match={'issueid':'1','comicid':'2'})],
                book_id='restored-book')

    def cleanup_job(self):
        self.renamed();self.native.update(phase='complete',after=self.sha,lineage='f'*64)
        self.job['reader_move']=self.joint.ready(dict(self.job,native=self.native),self.sha,moved=False)
        self.write('done',dict(self.native))
        self.job=self.joint.read(self.folder)

    def test_old_image_keeps_done_pair_acceptance_unspent(self):
        self.cleanup_job();self.naming.api.return_value={'combined_cleanup':False}
        self.assertEqual(self.joint.advance(self.folder)['phase'],'done')
        self.naming.api.assert_called_once_with('getHealth')

    def test_cleanup_request_is_durable_before_http_and_lost_response_is_status_only(self):
        self.cleanup_job()
        def request(command,**kwargs):
            if command=='getHealth':return {'combined_cleanup':1}
            value=json.loads(kwargs['request'])
            if value['action']=='status':return dict(self.native)
            self.assertEqual(value['action'],'cleanup')
            self.assertEqual(self.joint.read(self.folder)['phase'],'cleanup-uncertain')
            self.assertEqual(value['arguments']['reader']['sha256'],self.sha)
            raise RuntimeError('lost cleanup response')
        self.naming.api.side_effect=request
        with self.assertRaises(RuntimeError):self.joint.advance(self.folder)
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        actions=[json.loads(call.kwargs['request'])['action'] for call in self.naming.api.call_args_list if call.args[0]!='getHealth']
        self.assertEqual(actions,['status','cleanup','status'])
        self.assertEqual(self.joint.read(self.folder)['phase'],'cleanup-uncertain')

    def test_actual_reader_and_native_retirement_complete_without_replacing_before_proof(self):
        self.cleanup_job()
        def request(command,**kwargs):
            if command=='getHealth':return {'combined_cleanup':1}
            value=json.loads(kwargs['request'])
            if value['action']=='status':return dict(self.native)
            from publication_evidence import canonical_digest
            return dict(self.native,cleanup=dict(version=1,phase='complete',token=canonical_digest(value['arguments']),digest='a'*64))
        self.naming.api.side_effect=request
        result=self.joint.advance(self.folder)
        self.assertEqual(result['phase'],'cleanup-complete');self.assertEqual(result['before'],self.before)
        self.assertEqual(result['final_reader']['hash'],self.reader['hash'])

    def test_cleanup_http_callback_cannot_overwrite_new_receipt(self):
        self.cleanup_job()
        def request(command,**kwargs):
            if command=='getHealth':return {'combined_cleanup':1}
            value=json.loads(kwargs['request'])
            if value['action']=='status':return dict(self.native)
            from publication_evidence import canonical_digest
            retained=self.joint.read(self.folder);retained['review']='new cleanup review'
            save(self.folder/'receipt.json',retained)
            return dict(self.native,cleanup=dict(version=1,phase='complete',token=canonical_digest(value['arguments']),digest='a'*64))
        self.naming.api.side_effect=request
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        retained=self.joint.read(self.folder)
        self.assertEqual(retained['phase'],'cleanup-uncertain');self.assertEqual(retained['review'],'new cleanup review')

    def test_cleanup_false_reader_and_boolean_terminal_versions_cannot_complete(self):
        self.cleanup_job();self.book['fileHash']='foreign'
        self.naming.api.side_effect=lambda command,**kwargs: {'combined_cleanup':1} if command=='getHealth' else dict(self.native)
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        self.assertEqual(self.joint.read(self.folder)['phase'],'done')
        self.book['fileHash']=self.reader['hash']
        def response(command,**kwargs):
            if command=='getHealth':return {'combined_cleanup':1}
            value=json.loads(kwargs['request'])
            if value['action']=='status':return dict(self.native)
            from publication_evidence import canonical_digest
            return dict(self.native,cleanup=dict(version=True,phase='complete',token=canonical_digest(value['arguments']),digest='a'*64))
        self.naming.api.side_effect=response
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        self.assertEqual(self.joint.read(self.folder)['phase'],'cleanup-uncertain')

    def test_completed_cleanup_reapplication_requires_current_reader_and_native_proof(self):
        self.cleanup_job();closed={}
        def request(command,**kwargs):
            if command=='getHealth':return {'combined_cleanup':1}
            value=json.loads(kwargs['request'])
            if value['action']=='status':return dict(self.native,**({'cleanup':closed} if closed else {}))
            from publication_evidence import canonical_digest
            closed.update(version=1,phase='complete',token=canonical_digest(value['arguments']),digest='a'*64)
            return dict(self.native,cleanup=dict(closed))
        self.naming.api.side_effect=request
        self.assertEqual(self.joint.advance(self.folder)['phase'],'cleanup-complete')
        self.assertEqual(self.joint.advance(self.folder)['phase'],'cleanup-complete')
        self.book['media']['status']='UNKNOWN'
        with self.assertRaises(ValueError):self.joint.advance(self.folder)
        actions=[json.loads(call.kwargs['request'])['action'] for call in self.naming.api.call_args_list if call.args[0]!='getHealth']
        self.assertEqual(actions.count('cleanup'),1)


class NamingWorkerTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.source=self.root/'Old 001 (2020).cbz';self.source.write_bytes(b'original')
        self.target=self.root/'Old.001.(2020).cbz'
        self.worker=SimpleNamespace(config={'mylar':{'config_dir':str(self.root)},'writer_state':str(self.root/'writer')},
                                     state=self.root,roots=[self.root],reader=Mock())
        from media_writer import Writer
        Writer(self.root/'writer',create=True)
        self.naming=Naming(self.worker)
        self.request=dict(version=1,source=str(self.source),target=self.target.name,sha256=digest(self.source),issueid='1',comicid='2')
        self.folder=self.naming.root/token(self.request);self.folder.mkdir(mode=0o700)
        self.book=dict(id='new',url=str(self.target),libraryId='library',seriesId='series',deleted=False,fileHash='hash',
                       media={'status':'READY','pagesCount':20},readProgress={'page':7,'completed':False})
        self.job=dict(source=str(self.source),phase='prepared',request=self.request,key=token(self.request),reader=dict(libraryid='library',hash='hash',pages=20,progress={'page':7,'completed':False}))
        save(self.folder/'receipt.json',self.job)
        (self.folder/'original.cbz').write_bytes(b'original');(self.folder/'restore.cbz').write_bytes(b'original')
        self.naming.publication=Mock(return_value=None)
        self.naming.scan=Mock(side_effect=lambda folder,job:self.worker.reader.call('/api/v1/libraries/'+job['reader']['libraryid']+'/scan', {}))
        self.naming.api=Mock()
        self.naming.catalog=Mock(return_value={'issues:1':dict(issueid='1',comicid='2',source=str(self.target))})

    def publish(self):self.source.rename(self.target)

    def test_uncertain_native_mutation_is_never_replayed(self):
        self.naming.api.side_effect=TimeoutError()
        self.assertEqual(self.naming.advance(self.folder)['phase'],'native-uncertain')
        self.naming.api.side_effect=None;self.naming.api.return_value={'phase':'absent','version':1,'key':self.job['key']}
        self.assertEqual(self.naming.advance(self.folder)['phase'],'review')
        self.assertEqual([c.args[0] for c in self.naming.api.call_args_list],['renameLibraryFile','releaseNamingStatus'])
        self.assertTrue((self.folder/'original.cbz').exists())

    def rejected_fixture(self):
        import shutil,zipfile
        self.naming.rules['enabled']=True
        with zipfile.ZipFile(self.source,'w') as archive:archive.writestr('page.jpg',b'page')
        self.request['sha256']=digest(self.source)
        parent=token(self.request);folder=self.naming.root/parent;folder.mkdir(mode=0o700)
        reader=dict(id='old',hash='hash',pages=1,seriesid='series',libraryid='library',progress={'page':1})
        old=dict(self.job,phase='review',key=parent,request=self.request,reader=reader)
        save(folder/'receipt.json',old)
        for name in ('original.cbz','restore.cbz'):shutil.copy2(self.source,folder/name)
        proposal=dict(version=1,source=str(self.source),sha256=digest(self.source),issueid='1',comicid='2',
                      series='Old',number='1',year='2020',type='Print',volume=None,group=None)
        self.naming.reader_proof=Mock(return_value=reader)
        self.naming.api.side_effect=lambda command,**values: {'phase':'rejected'} if command=='releaseNamingStatus' else proposal
        return parent,folder,old

    def test_explicit_recovery_prepares_new_copies_and_keeps_parent_review(self):
        from media_writer import Writer
        parent,folder,old=self.rejected_fixture();Writer(self.root/'writer',create=True)
        before=(folder/'receipt.json').read_bytes()
        with patch('naming_worker.all_books',return_value=[]):
            entry=self.naming.recovery_entry(parent);child=self.naming.prepare(entry)
        self.assertEqual(entry['request']['version'],2);self.assertEqual(entry['request']['retry_of'],parent)
        self.assertNotEqual(child,folder)
        self.assertEqual((folder/'receipt.json').read_bytes(),before)
        self.assertEqual(digest(child/'restore.cbz'),old['request']['sha256'])
        self.assertFalse(self.target.exists());self.assertTrue(self.source.exists())

    def test_recovery_rejects_changed_or_linked_retained_copies(self):
        parent,folder,_=self.rejected_fixture()
        (folder/'restore.cbz').write_bytes(b'changed')
        with self.assertRaises(ValueError):self.naming.recovery_entry(parent)
        (folder/'restore.cbz').unlink();(folder/'restore.cbz').symlink_to(self.source)
        with self.assertRaises(ValueError):self.naming.recovery_entry(parent)
        self.assertFalse(self.target.exists())

    def test_combined_linked_holds_require_explicit_detached_verified_copies(self):
        import os,shutil
        parent,folder,_=self.rejected_fixture()
        joint=self.root/'combined';joint.mkdir(mode=0o700)
        detached=self.root/'detached';detached.mkdir(mode=0o700)
        for name in ('original.cbz','restore.cbz'):
            os.link(folder/name,joint/name);shutil.copy2(joint/name,detached/name)
        with self.assertRaises(ValueError):self.naming.recovery_entry(parent)
        preservation=dict(original=str(detached/'original.cbz'),restore=str(detached/'restore.cbz'))
        with patch('naming_worker.all_books',return_value=[]):entry=self.naming.recovery_entry(parent,preservation)
        self.assertEqual(entry['preservation'],preservation)
        self.assertEqual((folder/'original.cbz').stat().st_nlink,2)
        self.assertEqual((detached/'original.cbz').stat().st_nlink,1)

    def test_recovery_rejects_preservation_traversal_outside_state(self):
        import shutil
        parent,folder,_=self.rejected_fixture()
        with tempfile.TemporaryDirectory(dir=self.root.parent) as outside:
            for name in ('original.cbz','restore.cbz'):shutil.copy2(folder/name,Path(outside)/name)
            traversal=self.root/'..'/Path(outside).name
            copies=dict(original=str(traversal/'original.cbz'),restore=str(traversal/'restore.cbz'))
            with self.assertRaises(ValueError):self.naming.recovery_entry(parent,copies)

    def test_recovery_rejects_absent_native_parent_or_reader_progress_loss(self):
        parent,_,_=self.rejected_fixture()
        self.naming.api.side_effect=lambda command,**values:{'phase':'absent'}
        with self.assertRaises(ValueError):self.naming.recovery_entry(parent)
        parent,_,_=self.rejected_fixture_again(parent)

    def rejected_fixture_again(self,parent):
        # Reuse the held fixture to check a fresh reader proof without replacing receipts.
        folder=self.naming.root/parent;old=json.loads((folder/'receipt.json').read_text())
        proposal=dict(version=1,source=str(self.source),sha256=digest(self.source),issueid='1',comicid='2',
                      series='Old',number='1',year='2020',type='Print',volume=None,group=None)
        self.naming.api.side_effect=lambda command,**values:{'phase':'rejected'} if command=='releaseNamingStatus' else proposal
        self.naming.reader_proof.return_value=dict(old['reader'],progress={'page':0})
        with patch('naming_worker.all_books',return_value=[]):
            with self.assertRaises(ValueError):self.naming.recovery_entry(parent)
        return parent,folder,old

    def test_committed_journal_reconciles_and_reader_proof_removes_only_copies(self):
        self.publish();self.job['phase']='native-uncertain';save(self.folder/'receipt.json',self.job)
        self.naming.api.return_value={'phase':'committed','version':1,'key':self.job['key']}
        with patch('naming_worker.all_books',return_value=[self.book]):
            result=self.naming.advance(self.folder)
        self.assertEqual(result['phase'],'done');self.assertEqual(self.target.read_bytes(),b'original')
        self.assertTrue((self.folder/'receipt.json').exists());self.assertFalse((self.folder/'original.cbz').exists())
        self.assertFalse((self.folder/'restore.cbz').exists())

    def test_lost_progress_retains_originals_and_pending_receipt(self):
        self.publish();self.job['phase']='reader-pending';save(self.folder/'receipt.json',self.job)
        self.book['readProgress']['page']=0
        with patch('naming_worker.all_books',return_value=[self.book]):
            with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.assertTrue((self.folder/'original.cbz').exists())
        self.assertEqual(json.loads((self.folder/'receipt.json').read_text())['phase'],'reader-pending')

    def test_stale_or_historical_duplicate_hash_prevents_reader_move(self):
        book=dict(self.book,url=str(self.source))
        with patch('naming_worker.reader_hash',return_value='hash'):
            self.assertEqual(self.naming.reader_proof(self.source,[book])['hash'],'hash')
            with self.assertRaises(ValueError):self.naming.reader_proof(self.source,[book,dict(book,id='old',deleted=True)])
            with self.assertRaises(ValueError):self.naming.reader_proof(self.source,[dict(book,fileHash='stale')])

    def test_baseline_and_bounded_pending_do_not_lose_later_entries(self):
        (self.folder/'receipt.json').unlink()
        rows={str(i):dict(source=str(self.root/(str(i)+'.cbz')),issueid=str(i),comicid='2') for i in range(3)}
        self.naming.catalog.return_value={};self.naming.tick()
        self.naming.catalog.return_value=rows
        self.naming.rules['batch_size']=1
        self.naming.api.side_effect=lambda command,**kwargs:dict(series='Old',number='1',year='2020',type='Print',volume=None,group=None,
                     source=kwargs['source'],issueid=Path(kwargs['source']).stem,comicid='2',version=1,sha256='a'*64)
        self.naming.reader_proof=Mock(return_value={});self.naming.prepare=Mock(return_value=self.folder)
        self.naming.advance=Mock(return_value={'phase':'done'})
        with patch('naming_worker.all_books',return_value=[]):self.naming.tick()
        self.assertEqual(len(self.naming.state['known']),1)
        with patch('naming_worker.all_books',return_value=[]):self.naming.tick()
        self.assertEqual(len(self.naming.state['known']),2)

    def test_ambiguous_arrival_does_not_starve_later_verified_publication(self):
        (self.folder/'receipt.json').unlink()
        self.naming.state = dict(version=1, known={})
        rows={str(i):dict(source=str(self.root/(str(i)+'.cbz')),issueid=str(i),comicid='2') for i in range(2)}
        self.naming.catalog.return_value=rows
        self.naming.rules['batch_size']=1
        def proposal(command, **kwargs):
            if Path(kwargs['source']).stem == '0':raise ValueError('Ambiguous identity')
            return dict(series='Old',number='1',year='2020',type='Print',volume=None,group=None,
                        source=kwargs['source'],issueid='1',comicid='2',version=1,sha256='a'*64)
        self.naming.api.side_effect=proposal
        self.naming.reader_proof=Mock(return_value={});self.naming.prepare=Mock(return_value=self.folder)
        self.naming.advance=Mock(return_value={'phase':'done'})
        with patch('naming_worker.all_books',return_value=[]):self.naming.tick()
        self.assertEqual(self.naming.state['known'],{'1':rows['1']})
        self.assertEqual(self.naming.state['waiting'][rows['0']['source']]['reason'],'Ambiguous identity')
        self.assertNotIn('0',self.naming.state['known'])
        self.naming.prepare.assert_called_once()

    def test_interrupted_copy_does_not_publish_an_incomplete_preparation(self):
        import zipfile
        from media_writer import Writer
        with zipfile.ZipFile(self.source,'w') as archive:
            archive.writestr('page.jpg',b'page fixture')
            archive.writestr('ComicInfo.xml','<ComicInfo/>')
        self.request['sha256']=digest(self.source)
        proposal=dict(version=1,source=str(self.source),sha256=digest(self.source),issueid='1',comicid='2',
                      series='Old',number='1',year='2020',type='Print',volume=None,group=None)
        self.naming.api.return_value=proposal;self.naming.reader_proof=Mock(return_value=self.job['reader'])
        Writer(self.root/'writer',create=True)
        entry=dict(source=str(self.source),proposal=proposal,request=self.request,reader=self.job['reader'])
        with patch('naming_worker.all_books',return_value=[]), patch('naming_worker.shutil.copy2',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.naming.prepare(entry)
        self.assertFalse((self.naming.root/token(self.request)).exists())
        with patch('naming_worker.all_books',return_value=[]):folder=self.naming.prepare(entry)
        self.assertEqual(json.loads((folder/'receipt.json').read_text())['phase'],'prepared')
        self.assertEqual(digest(folder/'restore.cbz'),digest(self.source))
        self.assertTrue(self.source.exists());self.assertFalse(self.target.exists())

    def test_prepare_verifies_isolated_archive_copies_without_native_mutation(self):
        import zipfile
        from media_writer import Writer
        with zipfile.ZipFile(self.source,'w') as archive:
            archive.writestr('page.jpg',b'page fixture')
            archive.writestr('ComicInfo.xml','<ComicInfo><Series>Old</Series><Number>1</Number></ComicInfo>')
        self.request['sha256']=digest(self.source)
        proposal=dict(version=1,source=str(self.source),sha256=digest(self.source),issueid='1',comicid='2',
                      series='Old',number='1',year='2020',type='Print',volume=None,group=None)
        self.naming.api.return_value=proposal;self.naming.reader_proof=Mock(return_value=self.job['reader'])
        Writer(self.root/'writer',create=True)
        entry=dict(source=str(self.source),proposal=proposal,request=self.request,reader=self.job['reader'])
        with patch('naming_worker.all_books',return_value=[]):folder=self.naming.prepare(entry)
        for name in ('original.cbz','restore.cbz'):self.assertEqual(digest(folder/name),digest(self.source))
        self.assertEqual(json.loads((folder/'receipt.json').read_text())['phase'],'prepared')
        self.assertTrue(self.source.exists());self.assertFalse(self.target.exists())
        self.assertEqual([call.args[0] for call in self.naming.api.call_args_list],['getReleaseNaming'])

    def test_bulk_batches_one_scan_and_dispatches_after_later_preflight_failure(self):
        (self.folder/'receipt.json').unlink()
        entries=[dict(source=str(self.source),phase='planned',request=dict(self.request,issueid=str(n))) for n in (1,2)]
        self.naming.prepare=Mock(side_effect=[self.folder,ValueError('stale source')])
        self.naming.advance=Mock(return_value=dict(self.job,phase='reader-pending'))
        with self.assertRaises(ValueError):self.naming.apply(dict(version=1,entries=entries),2)
        self.worker.reader.call.assert_called_once_with('/api/v1/libraries/library/scan',{})
        self.assertEqual(self.naming.advance.call_count,1)

    def test_bulk_pending_batch_prevents_more_mutations_and_terminal_entries_skip(self):
        self.naming.advance=Mock(return_value=dict(self.job,phase='reader-pending'))
        self.naming.prepare=Mock()
        with patch('naming_worker.all_books',return_value=[]):
            self.assertEqual(self.naming.apply(dict(version=1,entries=[]))[0]['phase'],'reader-pending')
        self.naming.prepare.assert_not_called()
        job=dict(self.job,phase='done');save(self.folder/'receipt.json',job)
        destination=self.naming.root/token(self.request);destination.mkdir(mode=0o700,exist_ok=True);save(destination/'receipt.json',job)
        self.assertEqual(self.naming.apply(dict(version=1,entries=[dict(phase='planned',request=self.request)])),[])
        self.naming.prepare.assert_not_called()

    def test_stale_manifest_does_not_create_preservation_or_native_mutation(self):
        import shutil
        shutil.rmtree(self.folder)
        entry=dict(source=str(self.source),request=self.request,proposal={'old':'proposal'},reader={})
        self.naming.api.return_value=dict(version=1,source=str(self.source),sha256=digest(self.source),issueid='1',comicid='2',
                                          series='Changed',number='1',year='2020',type='Print',volume=None,group=None)
        with self.assertRaises(ValueError):self.naming.prepare(entry)
        self.assertFalse((self.naming.root/token(self.request)).exists())
        self.assertEqual([call.args[0] for call in self.naming.api.call_args_list],['getReleaseNaming'])

    def test_completed_release_manifest_is_idempotent(self):
        self.source.rename(self.target)
        self.naming.catalog.return_value={'issues:1':dict(source=str(self.target),issueid='1',comicid='2')}
        self.naming.api.return_value=dict(version=1,source=str(self.target),sha256=digest(self.target),issueid='1',comicid='2',
                                          series='Old',number='1',year='2020',type='Print',volume=None,group=None)
        with patch('naming_worker.all_books',return_value=[]):result=self.naming.plan()
        self.assertEqual(result['entries'][0]['phase'],'unchanged')

    def prepare_fixture(self):
        import zipfile
        with zipfile.ZipFile(self.source, 'w') as archive:
            archive.writestr('page.jpg', b'page')
        self.request['sha256'] = digest(self.source)
        proposal = dict(version=1, source=str(self.source), sha256=digest(self.source), issueid='1', comicid='2',
                        series='Old', number='1', year='2020', type='Print', volume=None, group=None)
        self.naming.api.return_value = proposal
        self.naming.reader_proof = Mock(return_value=self.job['reader'])
        return dict(source=str(self.source), request=self.request, proposal=proposal, reader=self.job['reader'])

    def test_wrong_current_owner_holds_before_any_preservation(self):
        entry = self.prepare_fixture()
        self.naming.publication.side_effect = ValueError('Rejected publication owner')
        with patch('naming_worker.all_books', return_value=[]):
            with self.assertRaises(ValueError):self.naming.prepare(entry)
        self.assertFalse((self.naming.root/token(self.request)).exists())
        self.assertEqual(list(self.naming.root.glob('*.preparing-*')), [])
        self.assertTrue(self.source.exists())

    def test_authority_drift_during_copy_keeps_source_and_incomplete_evidence(self):
        entry = self.prepare_fixture()
        before = {'census':'original'}
        self.naming.publication.side_effect = [before, before, {'census':'changed'}]
        with patch('naming_worker.all_books', return_value=[]):
            with self.assertRaises(ValueError):self.naming.prepare(entry)
        self.assertFalse((self.naming.root/token(self.request)).exists())
        self.assertTrue(self.source.exists())
        copies = list(self.naming.root.glob('*.preparing-*'))
        self.assertEqual(len(copies), 1)
        self.assertEqual(digest(copies[0]/'restore.cbz'), digest(self.source))

    def test_prepared_ownership_drift_never_submits_native_mutation(self):
        self.job['publication'] = {'census':'old'}
        save(self.folder/'receipt.json', self.job)
        self.naming.publication.return_value = {'census':'new'}
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.naming.api.assert_not_called()
        self.assertEqual(json.loads((self.folder/'receipt.json').read_text())['phase'], 'prepared')

    def test_matching_bytes_cannot_replace_preservation_identity(self):
        self.job['preservation_facts'] = self.naming.copies(self.folder, self.request)
        save(self.folder/'receipt.json', self.job)
        kept = self.folder/'restore.cbz'
        kept.rename(self.folder/'foreign-before.cbz')
        kept.write_bytes(b'original')
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.naming.api.assert_not_called()
        self.assertTrue((self.folder/'original.cbz').exists())

    def test_changed_or_linked_copy_blocks_reader_completion(self):
        self.publish();self.job['phase'] = 'reader-pending';save(self.folder/'receipt.json', self.job)
        kept = self.folder/'restore.cbz';kept.unlink();kept.symlink_to(self.target)
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.assertTrue(kept.is_symlink());self.assertTrue((self.folder/'original.cbz').exists())
        self.assertEqual(self.target.read_bytes(), b'original')

    def test_changed_catalog_before_cleanup_retains_both_copies(self):
        self.publish();self.job['phase'] = 'reader-pending';save(self.folder/'receipt.json', self.job)
        self.naming.publication.side_effect = [{'census':'old'}, {'census':'changed'}]
        with patch('naming_worker.all_books', return_value=[self.book]):
            with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.assertTrue((self.folder/'restore.cbz').exists());self.assertTrue((self.folder/'original.cbz').exists())
        self.assertEqual(json.loads((self.folder/'receipt.json').read_text())['phase'], 'reader-pending')

    def test_reader_library_or_duplicate_hash_blocks_cleanup(self):
        self.publish();self.job['phase'] = 'reader-pending';save(self.folder/'receipt.json', self.job)
        for books in ([dict(self.book, libraryId='foreign')], [self.book, dict(self.book,id='duplicate',deleted=True)]):
            with patch('naming_worker.all_books', return_value=books):
                with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.assertTrue((self.folder/'restore.cbz').exists())

    def test_unsafe_receipt_target_is_rejected_before_native_or_reader_calls(self):
        self.job['request']['target'] = '../foreign.cbz'
        self.job['key'] = token(self.job['request']);save(self.folder/'receipt.json', self.job)
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.naming.api.assert_not_called();self.worker.reader.call.assert_not_called()

    def test_linked_receipt_and_boolean_protocol_never_recover(self):
        receipt = self.folder/'receipt.json';receipt.rename(self.folder/'saved.json');receipt.symlink_to(self.folder/'saved.json')
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        receipt.unlink();self.job['request']['version'] = True;self.job['key'] = token(self.job['request']);save(receipt,self.job)
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.naming.api.assert_not_called()

    def test_interrupted_preparation_folders_are_never_removed_by_other_completion(self):
        self.publish();self.job['phase'] = 'reader-pending';save(self.folder/'receipt.json', self.job)
        orphan = self.naming.root/('.'+self.job['key']+'.preparing-foreign');orphan.mkdir(mode=0o700)
        (orphan/'original.cbz').write_bytes(b'foreign evidence')
        with patch('naming_worker.all_books', return_value=[self.book]):
            self.assertEqual(self.naming.advance(self.folder)['phase'], 'done')
        self.assertTrue((orphan/'original.cbz').exists())

    def test_scan_uses_exact_catalog_destination_in_durable_handoff(self):
        from contextlib import nullcontext
        import sys
        self.publish();self.job['phase'] = 'reader-pending'
        self.naming.authority = Mock(return_value=nullcontext())
        queue = Mock(return_value=None)
        with patch.dict(sys.modules, {'reader_handoff':SimpleNamespace(queue=queue)}):
            self.assertIsNone(Naming.scan(self.naming,self.folder,self.job))
        queue.assert_called_once_with(self.worker, 'library_scan', [dict(source=str(self.target), target=str(self.target),
            match={'issueid':'1','comicid':'2'})], folder=self.target.parent)
        self.assertNotIn('scan_at', self.job)
        self.worker.reader.call.assert_not_called()

    def test_reader_calls_are_refused_under_writer_before_receipt_transition(self):
        from media_writer import Writer
        with Writer(self.root/'writer').hold():
            with self.assertRaises(Unavailable):self.naming.advance(self.folder)
        self.assertEqual(json.loads((self.folder/'receipt.json').read_text())['phase'],'prepared')
        self.naming.api.assert_not_called();self.worker.reader.call.assert_not_called()

    def test_publication_requires_exact_target_owner_before_confirmation(self):
        from contextlib import nullcontext
        authority = Mock();authority.target_match.return_value = {'issueid':'9','comicid':'2'}
        self.naming.authority = Mock(return_value=nullcontext(authority))
        with self.assertRaises(ValueError):Naming.publication(self.naming,self.source,self.request)
        authority.confirmation_check.assert_not_called()
        authority.target_match.return_value = {'issueid':'1','comicid':'2'}
        expected = {'current':'complete-census-and-source'};authority.confirmation_check.return_value = expected
        self.assertEqual(Naming.publication(self.naming,self.source,self.request), expected)
        authority.confirmation_check.assert_called_once_with(self.source,self.source,{'issueid':'1','comicid':'2'})

    def test_catalog_maps_native_paths_before_source_admission(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.root/'mylar.db')) as db:
            db.executescript("CREATE TABLE comics(ComicID TEXT,ComicLocation TEXT);"
                             "CREATE TABLE issues(IssueID TEXT,ComicID TEXT,Location TEXT,Status TEXT);"
                             "CREATE TABLE annuals(IssueID TEXT,ComicID TEXT,Location TEXT,Status TEXT,Deleted INTEGER);")
            db.execute('INSERT INTO comics VALUES (?,?)',('2','/native/comics'))
            db.execute('INSERT INTO issues VALUES (?,?,?,?)',('1','2',self.source.name,'Downloaded'))
            db.commit()
        authority = Mock();authority.mapped.return_value = self.source
        result = self.naming.catalog_rows(authority)
        self.assertEqual(result, {'issues:1':dict(issueid='1',comicid='2',source=str(self.source))})
        authority.mapped.assert_called_once_with('/native/comics/'+self.source.name)

    def test_cleanup_resumes_after_either_unlink_and_directory_sync(self):
        from contextlib import ExitStack
        for boundary in ('original.cbz','restore.cbz','sync'):
            with self.subTest(boundary=boundary), ExitStack():
                if boundary!='original.cbz':
                    self.tearDown() if hasattr(self,'tearDown') else None
                    self.setUp()
                self.publish();self.job['phase']='reader-pending';save(self.folder/'receipt.json',self.job)
                unlink=Path.unlink
                def interrupt(path,*args,**kwargs):
                    result=unlink(path,*args,**kwargs)
                    if path.name==boundary:raise OSError('synthetic crash after unlink')
                    return result
                with patch('naming_worker.all_books',return_value=[self.book]):
                    if boundary=='sync':
                        import naming_worker
                        sync=naming_worker.sync_directory
                        def fail_sync(path):
                            sync(path)
                            if not (self.folder/'original.cbz').exists():raise OSError('synthetic directory sync failure')
                        with patch('naming_worker.sync_directory',side_effect=fail_sync):
                            with self.assertRaises(OSError):self.naming.advance(self.folder)
                    else:
                        with patch.object(Path,'unlink',interrupt):
                            with self.assertRaises(OSError):self.naming.advance(self.folder)
                    self.assertEqual(self.naming.read_receipt(self.folder)['phase'],'cleanup-pending')
                    self.assertEqual(self.naming.advance(self.folder)['phase'],'done')
                    self.assertFalse((self.folder/'original.cbz').exists())
                    self.assertFalse((self.folder/'restore.cbz').exists())
                    self.assertEqual(self.naming.advance(self.folder)['phase'],'done')

    def test_cleanup_rechecks_source_absence_after_reader_callback(self):
        self.publish();self.job['phase']='reader-pending';save(self.folder/'receipt.json',self.job)
        def changed_reader(*args,**kwargs):
            if self.naming.read_receipt(self.folder)['phase']=='cleanup-pending':self.source.write_bytes(b'foreign')
            return [self.book]
        with patch('naming_worker.all_books',side_effect=changed_reader):
            with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.assertEqual(self.naming.read_receipt(self.folder)['phase'],'cleanup-pending')
        self.assertTrue(self.source.exists());self.assertTrue((self.folder/'original.cbz').exists())
        self.assertTrue((self.folder/'restore.cbz').exists())

    def test_reader_census_uses_bounded_HTTP_and_aggregate_bytes(self):
        from normalize import Reader,complete_reader_books,READER_PAGE_BYTES
        reader=Reader(dict(url='http://unused',api_key='fixture'))
        response=Mock();response.read.return_value=b'x'*(READER_PAGE_BYTES+1)
        response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
        with patch('normalize.urllib.request.urlopen',return_value=response):
            with self.assertRaises(ValueError):reader.books()
        response.read.assert_called_once_with(READER_PAGE_BYTES+1)
        with patch.object(reader,'call',return_value=dict(content=[self.book],last=True)), \
             patch('normalize.READER_CATALOG_BYTES',1):
            with self.assertRaises(ValueError):complete_reader_books(reader)

    def test_cleanup_refuses_foreign_remaining_copy(self):
        self.publish();self.job['phase']='reader-pending';save(self.folder/'receipt.json',self.job)
        unlink=Path.unlink
        def interrupt(path,*args,**kwargs):
            if path.name=='restore.cbz':raise OSError('synthetic interruption')
            return unlink(path,*args,**kwargs)
        with patch('naming_worker.all_books',return_value=[self.book]):
            with patch.object(Path,'unlink',interrupt):
                with self.assertRaises(OSError):self.naming.advance(self.folder)
            remaining=self.folder/'restore.cbz'
            with remaining.open('rb'):  # Prevent inode reuse on same-tick replacement.
                remaining.unlink()
                remaining.write_bytes(b'original')
            with self.assertRaises(ValueError):self.naming.advance(self.folder)
            self.assertTrue(remaining.exists())
            self.assertEqual(self.naming.read_receipt(self.folder)['phase'],'cleanup-pending')

    def test_reader_collectors_require_explicit_complete_pages(self):
        from normalize import Reader
        from naming_worker import all_books
        reader = Reader({'url':'http://unused','api_key':'fixture'})
        book = dict(self.book)
        for collect in (lambda:all_books(reader), reader.books):
            for response in (dict(content=[book]), dict(content=[book],last=1),
                             dict(content=[book,book],last=True),
                             dict(content=[],last=False)):
                with self.subTest(response=response), patch.object(reader,'call',return_value=response):
                    with self.assertRaises(ValueError):collect()
            other=dict(book,id='second',url=str(self.root/'second.cbz'))
            with patch.object(reader,'call',side_effect=[dict(content=[book],last=False),dict(content=[other],last=True)]):
                self.assertEqual(len(collect()),2)

    def test_completion_rejects_partial_reader_catalog(self):
        self.publish();self.job['phase']='reader-pending';save(self.folder/'receipt.json',self.job)
        self.worker.reader.call.return_value=dict(content=[self.book])
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.assertEqual(self.naming.read_receipt(self.folder)['phase'],'reader-pending')
        self.assertTrue((self.folder/'original.cbz').exists())

    def test_reader_catalog_bounds_and_false_protocol_do_not_truncate_proof(self):
        from naming_worker import all_books
        self.worker.reader.call.return_value = dict(content=[],last='false')
        with self.assertRaises(ValueError):all_books(self.worker.reader)
        self.worker.reader.call.return_value = dict(content=[{}]*501,last=True)
        with self.assertRaises(ValueError):all_books(self.worker.reader)

    def test_foreign_native_status_keeps_uncertain_attempt_and_originals(self):
        self.job['phase'] = 'native-uncertain';save(self.folder/'receipt.json',self.job)
        self.naming.api.return_value = dict(version=1,key='f'*64,phase='committed')
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.assertEqual(json.loads((self.folder/'receipt.json').read_text())['phase'],'native-uncertain')
        self.assertTrue((self.folder/'original.cbz').exists())

    def test_replacing_prepared_proof_without_its_original_binding_is_held(self):
        self.job.update(publication={'census':'old'}, preservation_facts=self.naming.copies(self.folder,self.request))
        self.job['preparation_binding'] = self.naming.preparation_binding(self.job)
        self.job['publication'] = {'census':'new'}
        save(self.folder/'receipt.json',self.job)
        self.naming.publication.return_value = {'census':'new'}
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.naming.publication.assert_not_called();self.naming.api.assert_not_called()
        self.assertTrue((self.folder/'restore.cbz').exists())

    def test_legacy_publication_fields_without_preparation_binding_remain_held(self):
        self.job['publication'] = {'census':'old'};save(self.folder/'receipt.json',self.job)
        with self.assertRaises(ValueError):self.naming.advance(self.folder)
        self.naming.api.assert_not_called()


class CanonicalCombinedPlanTest(unittest.TestCase):
    def setUp(self):
        import zipfile
        from media_writer import Writer
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.source=self.root/'Old.001.(2020).cbz'
        with zipfile.ZipFile(self.source,'w') as archive:
            archive.writestr('page.jpg',b'unchanged page payload')
            archive.writestr('ComicInfo.xml','<ComicInfo><Publisher>Example</Publisher></ComicInfo>')
        self.sha=digest(self.source)
        self.worker=SimpleNamespace(config={'mylar':{'config_dir':str(self.root)},'writer_state':str(self.root/'writer')},
            state=self.root,roots=[self.root],reader=Mock())
        Writer(self.root/'writer',create=True)
        self.naming=Naming(self.worker)
        self.proposal=dict(version=1,source=str(self.source),sha256=self.sha,issueid='1',comicid='2',
            series='Old',number='1',year='2020',type='Print',volume=None,group=None)
        self.naming.api=Mock(side_effect=self.protocol)
        self.naming.catalog=Mock(return_value={'issues:1':dict(source=str(self.source),issueid='1',comicid='2')})
        self.owner=dict(table='issues',issueid='1',parentcomicid='2',releasecomicid='2')
        self.census=dict(epoch='epoch',revision=1,keys=[])
        self.naming.publication=Mock(side_effect=lambda path,request:dict(source=dict(
            authority=dict(owner=self.owner,census=self.census),
            inventory=dict(payload='same-page-payload',source_sha256=digest(path)))))
        @contextmanager
        def authority():yield SimpleNamespace(mappings=[(self.root,self.root)])
        self.naming.authority=authority
        self.book=dict(id='book',url=str(self.source),deleted=False,fileHash=self.sha,
            media={'status':'READY','pagesCount':1},libraryId='library',seriesId='series',readProgress={'page':1})
        self.books=patch('naming_worker.all_books',return_value=[self.book]);self.books.start();self.addCleanup(self.books.stop)
        self.hash=patch('naming_worker.reader_hash',side_effect=digest);self.hash.start();self.addCleanup(self.hash.stop)
        self.preview=dict(version=1,policy={},reviews=[dict(source=str(self.source),source_sha256=self.sha,
            status='verified',evidence='a'*64,additions={'SeriesGroup':'Publisher: Example'})])

    def protocol(self,command,**values):
        if command=='getHealth':return dict(combined_preview=1,combined_publication=1)
        if command=='getReleaseNaming':return self.proposal
        value=json.loads(values['request'])
        self.assertEqual(value['action'],'preview')
        import zipfile,xml.etree.ElementTree as ET
        import publication_evidence as evidence
        with zipfile.ZipFile(self.source) as archive:xml=ET.fromstring(archive.read('ComicInfo.xml'))
        additions={} if xml.findtext('SeriesGroup') else {'SeriesGroup':'Publisher: '+xml.findtext('Publisher')}
        request=dict(self.proposal,target=self.source.name)
        request={key:request[key] for key in ('version','source','target','sha256','issueid','comicid')}
        result=dict(version=1,protocol='combined-preview-v1',request=request,policy=value['arguments']['policy'],
            owner=self.owner,census=self.census,payload='same-page-payload',observed=[],writer=[1,2,3,4],
            source_signature=evidence.signature(self.source.lstat()),additions=additions)
        result['binding']=evidence.canonical_digest(result)
        return json.loads(json.dumps(result))

    def make_correct(self):
        import zipfile
        with zipfile.ZipFile(self.source,'w') as archive:
            archive.writestr('page.jpg',b'unchanged page payload')
            archive.writestr('ComicInfo.xml','<ComicInfo><Publisher>Example</Publisher><SeriesGroup>Publisher: Example</SeriesGroup></ComicInfo>')
        self.sha=digest(self.source);self.proposal['sha256']=self.sha;self.book['fileHash']=self.sha
        self.preview['reviews'][0].update(source_sha256=self.sha,additions={})

    def planned(self):return self.naming.plan(combined=self.preview)

    def test_canonical_missing_metadata_retains_exact_combined_request_and_reader(self):
        manifest=self.planned();entry=manifest['entries'][0]
        self.assertEqual(manifest['kind'],'combined-root-v1');self.assertEqual(entry['phase'],'planned')
        self.assertEqual(entry['request']['source'],str(self.source))
        self.assertEqual(entry['request']['target'],self.source.name)
        self.assertEqual(entry['reader']['hash'],self.sha)
        self.assertEqual(entry['metadata_plan']['additions'],{'SeriesGroup':'Publisher: Example'})
        from combined_handoff import Combined
        joint=Combined(self.naming)
        self.naming.api.side_effect=lambda command,**values: ({'combined_preview':1,'combined_publication':False}
            if command=='getHealth' else self.protocol(command,**values))
        result=self.naming.apply(manifest)
        self.assertEqual(result[0]['phase'],'prepared')
        self.assertEqual(joint.read(joint.root/result[0]['native_token'])['request']['target'],self.source.name)

    def test_already_correct_canonical_preview_is_noop_and_ordinary_plan_unchanged(self):
        self.make_correct()
        self.assertEqual(self.planned()['entries'][0]['phase'],'unchanged')
        self.assertEqual(self.naming.plan()['entries'][0]['phase'],'unchanged')
        self.naming.api.reset_mock()
        self.assertEqual(self.naming.apply(self.planned()),[])
        self.assertEqual([c.args[0] for c in self.naming.api.call_args_list],['getHealth','getReleaseNaming','combinedPublication'])
        self.assertFalse(list((self.root/'combined-release-v1').glob('*/receipt.json')))

    def test_stale_preview_source_and_unverified_credits_are_not_planned(self):
        self.preview['reviews'][0]['source_sha256']='0'*64
        self.assertEqual(self.planned()['entries'][0]['phase'],'review')
        self.preview['reviews'][0]['source_sha256']=self.sha
        self.preview['reviews'][0]['status']='deferred'
        with self.assertRaises(ValueError):self.planned()
        self.preview['reviews']=[]
        self.assertEqual(self.planned()['entries'][0]['phase'],'review')

    def test_stale_reader_and_source_changed_during_reader_proof_are_held(self):
        self.book['fileHash']='stale'
        self.assertEqual(self.planned()['entries'][0]['phase'],'review')
        self.book['fileHash']=self.sha
        actual=self.naming.reader_proof
        def changed(path,books):
            result=actual(path,books);self.source.write_bytes(b'changed');return result
        self.naming.reader_proof=changed
        self.assertEqual(self.planned()['entries'][0]['phase'],'review')
        self.assertFalse((self.root/'combined-release-v1').exists())

    def test_apply_rechecks_review_policy_reader_and_original_before_private_receipt(self):
        from combined_handoff import Combined
        manifest=self.planned();joint=Combined(self.naming)
        for edit in ('review','policy','reader','source'):
            candidate=json.loads(json.dumps(manifest))
            if edit=='review':candidate['entries'][0].pop('metadata_review')
            if edit=='policy':candidate['policy']={'AgeRating':'Teen'}
            if edit=='reader':candidate['entries'][0]['reader']['hash']='foreign'
            if edit=='source':self.source.write_bytes(b'foreign source')
            with self.subTest(edit=edit),self.assertRaises(ValueError):joint.apply(candidate,1)
            self.assertFalse(list(joint.root.glob('*/receipt.json')))

    def test_canonical_metadata_lost_response_uses_status_and_preserves_page_payload(self):
        import zipfile
        from combined_handoff import Combined
        manifest=self.planned();joint=Combined(self.naming)
        folder=joint.prepare(manifest['entries'][0],{},'b'*64);job=joint.read(folder)
        native=dict(version=1,protocol='combined-root-v1',token=job['native_token'],binding='c'*64,
            request=job['request'],owner=self.owner,census=self.census,payload='same-page-payload',
            before=self.sha,after=self.sha,lineage='d'*64,phase='renamed')
        job.update(phase='reader-move-pending',native=native);save(folder/'receipt.json',job)
        calls=[]
        def api(command,**values):
            value=json.loads(values['request']);calls.append(value['action'])
            if value['action']=='status':return dict(native)
            self.assertEqual(value['action'],'metadata')
            self.assertEqual(joint.read(folder)['phase'],'metadata-uncertain')
            self.assertEqual(value['arguments']['reader_move']['sha256'],self.sha)
            with zipfile.ZipFile(self.source) as archive:page=archive.read('page.jpg')
            with zipfile.ZipFile(self.source,'w') as archive:
                archive.writestr('page.jpg',page)
                archive.writestr('ComicInfo.xml','<ComicInfo><Publisher>Example</Publisher><SeriesGroup>Publisher: Example</SeriesGroup></ComicInfo>')
            native.update(phase='complete',after=digest(self.source),lineage='e'*64)
            raise TimeoutError('response lost')
        self.naming.api.side_effect=api
        with patch.object(joint,'scan'),self.assertRaises(TimeoutError):joint.advance(folder)
        self.assertEqual(joint.read(folder)['phase'],'metadata-uncertain')
        with patch.object(joint,'scan'):self.assertEqual(joint.advance(folder)['phase'],'reader-final-pending')
        self.book['fileHash']=digest(self.source)
        self.assertEqual(joint.advance(folder)['phase'],'done')
        self.assertEqual(calls.count('metadata'),1)
        with zipfile.ZipFile(self.source) as archive:
            self.assertEqual(archive.read('page.jpg'),b'unchanged page payload')
            self.assertIn(b'<SeriesGroup>',archive.read('ComicInfo.xml'))
        self.assertEqual(self.source.name,'Old.001.(2020).cbz')

    def test_canonical_empty_additions_cannot_be_forced_into_publication(self):
        from combined_handoff import Combined
        manifest=self.planned();manifest['entries'][0]['metadata_plan']['additions']={}
        joint=Combined(self.naming)
        self.naming.api.reset_mock()
        with self.assertRaises(ValueError):joint.apply(manifest,1)
        self.naming.api.assert_not_called()
        self.assertFalse(list(joint.root.glob('*/receipt.json')))

    def test_canonical_uncertain_status_archive_drift_retains_receipt_without_replay(self):
        from combined_handoff import Combined
        manifest=self.planned();joint=Combined(self.naming)
        folder=joint.prepare(manifest['entries'][0],{},'b'*64);job=joint.read(folder)
        native=dict(version=1,protocol='combined-root-v1',token=job['native_token'],binding='c'*64,
            request=job['request'],owner=self.owner,census=self.census,payload='same-page-payload',
            before=self.sha,after=self.sha,lineage='d'*64,phase='complete')
        job.update(phase='metadata-uncertain',native=dict(native,phase='renamed'))
        save(folder/'receipt.json',job);before=(folder/'receipt.json').read_bytes()
        self.naming.api.side_effect=None;self.naming.api.return_value=native
        self.source.write_bytes(b'foreign publication')
        with self.assertRaises(ValueError):joint.advance(folder)
        self.assertEqual((folder/'receipt.json').read_bytes(),before)
        self.assertEqual(json.loads(self.naming.api.call_args.kwargs['request'])['action'],'status')
        self.assertEqual(self.naming.api.call_count,5)  # Health/proposal, two previews, then passive status.

    def test_unsupported_or_mismatched_additions_never_plan_or_prepare(self):
        for additions in ({'UnsupportedField':'not native derived'},{'SeriesGroup':'Publisher: Wrong'}):
            self.preview['reviews'][0]['additions']=additions
            with self.subTest(additions=additions):
                self.assertEqual(self.planned()['entries'][0]['phase'],'review')
                self.assertFalse((self.root/'combined-release-v1').exists())
        self.make_correct();self.preview['reviews'][0]['additions']={'AgeRating':'Teen'}
        self.assertEqual(self.planned()['entries'][0]['phase'],'review')

    def test_native_preview_census_drift_blocks_worker_private_preparation(self):
        from combined_handoff import Combined
        manifest=self.planned();self.census['revision']=2
        joint=Combined(self.naming)
        with self.assertRaises(ValueError):joint.apply(manifest,1)
        self.assertFalse(list(joint.root.glob('*/receipt.json')))

    def test_duplicate_preview_and_boolean_version_are_refused(self):
        self.preview['reviews'].append(dict(self.preview['reviews'][0]))
        with self.assertRaises(ValueError):self.planned()
        self.preview['reviews'].pop();self.preview['version']=True
        with self.assertRaises(ValueError):self.planned()

    def test_preview_loader_refuses_duplicate_nonfinite_deep_and_oversized_json(self):
        from combined_handoff import load_reviewed_preview
        path=self.root/'preview.json'
        for raw in (b'{"version":1,"version":1}',b'{"version":NaN}',b'{"version":1.0}',b'{"version":'+b'9'*1000+b'}',b'['*2000+b']'*2000,b' '* (16*1024*1024+1)):
            with self.subTest(size=len(raw)):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):load_reviewed_preview(path)
        save(path,self.preview)
        self.assertEqual(load_reviewed_preview(path),self.preview)

    def test_reviewed_preview_cli_is_explicit_and_keeps_plain_planning_compatible(self):
        import normalize
        preview=self.root/'preview.json';save(preview,self.preview)
        config=self.root/'config.json';save(config,{'state':str(self.root)})
        manifest=self.root/'manifest.json'
        worker=SimpleNamespace(config={},naming_rules={'enabled':False},naming=None)
        naming=Mock();naming.plan.return_value={'version':1,'entries':[]}
        arguments=['normalize','--config',str(config),'--naming-plan',str(manifest)]
        with patch('normalize.Normalizer',return_value=worker),patch('naming_worker.Naming',return_value=naming),patch('sys.argv',arguments):
            normalize.main()
        naming.plan.assert_called_once_with();naming.plan.reset_mock()
        with patch('normalize.Normalizer',return_value=worker),patch('naming_worker.Naming',return_value=naming),patch('sys.argv',arguments+['--naming-reviewed-preview',str(preview)]):
            normalize.main()
        naming.plan.assert_called_once_with(combined=self.preview)
        with patch('sys.argv',['normalize','--naming-reviewed-preview',str(preview)]),self.assertRaises(SystemExit):normalize.main()


if __name__ == '__main__':unittest.main()
