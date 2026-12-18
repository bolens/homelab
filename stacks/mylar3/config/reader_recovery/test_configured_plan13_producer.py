"""Production-shaped source fixtures; no installed/NFS/publication acceptance."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import time
import os
from unittest.mock import patch

import sys
sys.path.insert(0,str(Path(__file__).parent))
import configured_plan13_producer as c
import test_genuine_plan13_producer as legacy


class Controls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.fixture=legacy.Fixture(Path(self.temp.name));f=self.fixture
        old=f.doc;self.document={k:copy.deepcopy(v) for k,v in old.items()
                               if k not in ('bootstrap_plan','bootstrap_result','catalog')}
        self.document['kind']='configured-original-plan13-input'
        f.library.rename(f.common/'comics');f.library=f.common/'comics'
        f.retention.rename(f.common/'.repair');f.retention=f.common/'.repair'
        f.common.chmod(0o777);f.library.chmod(0o777);(f.common/'manga').mkdir(mode=0o775)
        (f.common/'manga').chmod(0o775)
        self.document['publication_geometry']=dict(version=3,kind='configured-common-root-nfs',
            **{role:f.directory(path) for role,path in
               (('common_root',f.common),('library',f.library),('retention',f.retention))},
            source_mount=dict(host=str(f.common),child='/data',write=True),
            namespace={p.name:c.p.five(p.lstat()) for p in f.common.iterdir()})
        current=json.loads(Path(old['current_roles']['path']).read_bytes())
        for name,row in current['roles'].items():
            row['profile']['Name']='/configured-'+name
            row['profile']['Config']['Labels']={}
            row['epoch']=dict(Status='created' if name=='worker' else 'running',
                Running=name!='worker',Pid=0 if name=='worker' else 123,
                StartedAt='fixture',FinishedAt='',ExitCode=0,Error='',
                Paused=False,Restarting=False,Dead=False,OOMKilled=False)
        current['roles']['native']['profile']['Mounts']=[
            dict(Type='volume',Driver='local',Source=str(f.data),Destination='/config',RW=True),
            dict(Type='bind',Source=str(f.common),Destination='/data',RW=True)]
        current['roles']['reader']['profile']['Mounts']=[
            dict(Type='bind',Source=str(f.common/name),Destination='/data/'+name,RW=False)
            for name in ('comics','manga')]
        self.reader_config=f.state/'reader-config';self.reader_config.mkdir(mode=0o700)
        current['roles']['reader']['profile']['Mounts'].append(
            dict(Type='bind',Source=str(self.reader_config),Destination='/config',RW=True))
        self.document['current_roles']=f.put(current)
        self.document['native']=dict(data='/config',roots=['/data/comics'])
        self.document['native_config']=f.raw(f.data/'config.ini',b'[General]\ndestination_dir = /data/comics\n')
        self.document['archive_original']=f.raw(f.library/'target.cbz',b'source-mode-target')
        self.document['archive_scopes']=f.put(dict(version=1,scratch=str(f.scratch),retention_root=str(f.retention)))
        self.document['mounts']=[dict(host=str(path),child=child,write=True) for path,child in
            ((f.common,'/data'),(f.data,'/config'),(f.scratch,'/scratch'),(f.state/'operation','/_operation'))]
        self.document['mounts'].append(dict(host=str(self.reader_config),child='/reader-config',write=False))

    def compose(self,document=None):
        frame=c.Originals();installation=c.shared.checked_installation(frame,self.fixture.install_ref,self.fixture.base_manifest)
        return c.compose(copy.deepcopy(document or self.document),frame,installation),frame

    def test_existing_native_volume_and_media_bind_compose_without_bootstrap_authority(self):
        (plan,_,_,_),frame=self.compose()
        self.assertEqual(plan['version'],13)
        self.assertEqual(plan['native'],dict(data='/config',roots=['/data/comics']))
        self.assertEqual(plan['configured_original'],self.document['archive_original'])
        self.assertNotIn('fixture_transition',plan)
        current=json.loads(Path(self.document['current_roles']['path']).read_bytes())
        for row in current['roles'].values():
            self.assertEqual(row['profile'],c.p.static(row['profile']))
            c.p.lifecycle_state({'State':row['epoch']})
        frame.close()

    def test_appdata_backup_selects_installed_restic_sources(self):
        f=self.fixture;value=copy.deepcopy(self.document)
        worker=f.raw(f.state/'worker-config.json',b'{"mylar": {}}')
        value['appdata_backup']=dict(version=2,kind='archive-root-restic-appdata-v2',
                                     native_config_ref=copy.deepcopy(self.document['native_config']),worker_config_ref=worker)
        (plan,_,_,_),frame=self.compose(value)
        self.assertEqual(plan['appdata_backup'],value['appdata_backup'])
        self.assertEqual(set(plan['appdata_sources']),set(c.p.APPDATA_HOST_SOURCE_PINS))
        for name,ref in plan['appdata_sources'].items():
            self.assertEqual(ref['sha256'],c.p.APPDATA_HOST_SOURCE_PINS[name]);self.assertEqual(Path(ref['path']).name,name)
        frame.close()
        (plain,_,_,_),frame=self.compose();self.assertNotIn('appdata_sources',plain);frame.close()

    def test_appdata_backup_needs_current_configuration_refs(self):
        f=self.fixture;value=copy.deepcopy(self.document)
        worker=f.raw(f.state/'worker-config.json',b'{"mylar": {}}');worker['sha256']='0'*64
        value['appdata_backup']=dict(version=2,kind='archive-root-restic-appdata-v2',
                                     native_config_ref=copy.deepcopy(self.document['native_config']),worker_config_ref=worker)
        with self.assertRaisesRegex(c.p.Held,'ref-hash'):self.compose(value)

    def test_malformed_appdata_profile_refused_at_composition(self):
        f=self.fixture
        worker=f.raw(f.state/'worker-config.json',b'{"mylar": {}}')
        good=dict(version=2,kind='archive-root-restic-appdata-v2',
                  native_config_ref=copy.deepcopy(self.document['native_config']),worker_config_ref=worker)
        for change in ({'bogus':True},{'version':1},{'kind':'other'}):
            value=copy.deepcopy(self.document);value['appdata_backup']=dict(good,**change)
            with self.subTest(change=change),self.assertRaisesRegex(ValueError,'appdata-profile-schema'):self.compose(value)

    def test_embedded_lifecycle_state_cannot_replace_static_profile(self):
        current=json.loads(Path(self.document['current_roles']['path']).read_bytes())
        current['roles']['reader']['profile']['State']=copy.deepcopy(current['roles']['reader']['epoch'])
        value=copy.deepcopy(self.document);value['current_roles']=self.fixture.put(current)
        with self.assertRaisesRegex(ValueError,'configured-producer-original-role'):self.compose(value)

    def test_epoch_remains_complete_typed_and_without_health(self):
        for change in ('missing','health','type'):
            with self.subTest(change=change):
                current=json.loads(Path(self.document['current_roles']['path']).read_bytes())
                state=current['roles']['native']['epoch']
                if change=='missing':del state['FinishedAt']
                elif change=='health':state['Health']={'Status':'healthy'}
                else:state['Pid']=True
                value=copy.deepcopy(self.document);value['current_roles']=self.fixture.put(current)
                with self.assertRaises(ValueError):self.compose(value)

    def test_role_phase_drift_refuses(self):
        for role in ('native','reader','worker'):
            with self.subTest(role=role):
                current=json.loads(Path(self.document['current_roles']['path']).read_bytes())
                state=current['roles'][role]['epoch']
                state.update(Status='running'if role=='worker'else'exited',Running=role=='worker',Pid=123 if role=='worker'else 0)
                value=copy.deepcopy(self.document);value['current_roles']=self.fixture.put(current)
                with self.assertRaisesRegex(ValueError,'configured-producer-role-phase'):self.compose(value)

    def test_named_reader_volume_uses_exact_readonly_backup_projection(self):
        current=json.loads(Path(self.document['current_roles']['path']).read_bytes())
        current['roles']['reader']['profile']['Mounts'][-1].update(Type='volume',Driver='local',Name='reader_config')
        self.document['current_roles']=self.fixture.put(current)
        before=copy.deepcopy(current['roles']['reader']['profile'])
        (plan,_,_,_),frame=self.compose()
        self.assertEqual(plan['reader']['profile'],before)
        self.assertIn(dict(host=str(self.reader_config),child='/reader-config',write=False),plan['mounts'])
        frame.close()

    def test_missing_or_writable_reader_backup_projection_refuses_before_entry(self):
        for fault in ('missing','writable'):
            value=copy.deepcopy(self.document)
            if fault=='missing':value['mounts'].pop()
            else:value['mounts'][-1]['write']=True
            with self.subTest(fault=fault),self.assertRaisesRegex(ValueError,'configured-producer-reader-backup-projection'):self.compose(value)

    def test_reader_backup_rejects_nested_helper_directory_and_database_mounts(self):
        for child in ('/reader-config/subdir','/reader-config/database.sqlite'):
            value=copy.deepcopy(self.document);value['mounts'].append(dict(host=str(self.fixture.scratch/'foreign'),child=child,write=False))
            with self.subTest(child=child),self.assertRaisesRegex(ValueError,'configured-producer-reader-backup-shadow'):self.compose(value)

    def test_reader_backup_cannot_shadow_native_state(self):
        value=copy.deepcopy(self.document);value['mounts'][-1]['child']='/config/reader'
        with self.assertRaisesRegex(ValueError,'configured-producer-reader-backup-shadow'):self.compose(value)

    def test_disposable_kind_cannot_borrow_configured_geometry(self):
        value=copy.deepcopy(self.document);value['kind']='disposable-original-plan13-input'
        with self.assertRaises(ValueError):self.compose(value)

    def test_caller_cannot_substitute_series_directory_for_configured_library(self):
        value=copy.deepcopy(self.document);value['native']['roots']=['/data/comics/Series']
        with self.assertRaises(ValueError):self.compose(value)

    def test_extra_child_shadow_refuses(self):
        value=copy.deepcopy(self.document);value['mounts'].append(dict(host=str(self.fixture.scratch),child='/data/comics',write=False))
        with self.assertRaises(ValueError):self.compose(value)

    def test_foreign_retention_does_not_match_original_scopes(self):
        value=copy.deepcopy(self.document);value['publication_geometry']['retention']['path']=str(self.fixture.scratch)
        with self.assertRaises(ValueError):self.compose(value)

    def test_changed_original_archive_identity_refuses_before_entry(self):
        _,frame=self.compose();target=Path(self.document['archive_original']['path'])
        target.chmod(0o640)
        with self.assertRaises(ValueError):frame.close()

    def test_changed_original_namespace_refuses_before_composition(self):
        (self.fixture.common/'foreign').mkdir()
        with self.assertRaises(ValueError):self.compose()

    def test_fixture_request_cannot_enter_production_constructor(self):
        value=copy.deepcopy(self.document)
        request=json.loads(Path(value['archive_request']['path']).read_bytes())
        request.update(version=3,fixture_transition={});value['archive_request']=self.fixture.put(request)
        with self.assertRaises(ValueError):self.compose(value)

    def test_unknown_constructor_fields_refuse(self):
        value=copy.deepcopy(self.document);value['bootstrap_result']={}
        with self.assertRaises(ValueError):self.compose(value)

    def test_no_selected_original_refresh_is_allowed(self):
        _,frame=self.compose();ref=copy.deepcopy(self.document['archive_original']);ref['sha256']='a'*64
        with self.assertRaises(ValueError):frame.select(ref)


    def test_slow_installation_does_not_expire_same_original_preparation(self):
        document=copy.deepcopy(self.document);ref=self.fixture.put(document);clock=[time.time()];real=c.shared.checked_installation
        def slow(*args):
            result=real(*args);clock[0]+=3600;return result
        with patch.object(c.time,'time',lambda:clock[0]),patch.object(c.shared,'checked_installation',slow):
            owner=c.Producer(ref,self.fixture.root/'slow-attempt')
            try:
                self.assertEqual(owner.document,document);self.assertEqual(owner.tape,c.p.encode(document))
                with self.assertRaisesRegex(ValueError,'schema'):
                    c.compose(document,None,None)
                with self.assertRaisesRegex(ValueError,'schema'):
                    c.Producer(ref,self.fixture.root/'second-attempt')
            finally:c.p.release_owner_reads(owner.owner_reads)
        self.assertFalse(owner.output.exists())

    def test_stale_and_future_requests_refuse_before_installation_checks(self):
        for delta in (-121,3600):
            with self.subTest(delta=delta):
                document=copy.deepcopy(self.document);document['observed']+=delta;ref=self.fixture.put(document)
                with patch.object(c.shared,'checked_installation',side_effect=AssertionError('installation before admission'))as checked:
                    with self.assertRaisesRegex(ValueError,'schema'):c.Producer(ref,self.fixture.root/'unentered')
                    checked.assert_not_called()
                self.assertFalse((self.fixture.root/'unentered').exists())

    def test_request_replaced_during_installation_refuses_original_identity(self):
        ref=self.fixture.put(copy.deepcopy(self.document));real=c.shared.checked_installation
        def changed(*args):
            result=real(*args);path=Path(ref['path']);other=path.with_suffix('.replacement')
            other.write_bytes(path.read_bytes());other.chmod(0o600);os.replace(other,path);return result
        with patch.object(c.shared,'checked_installation',changed),self.assertRaises(ValueError):c.Producer(ref,self.fixture.root/'unentered-replaced')
        self.assertFalse((self.fixture.root/'unentered-replaced').exists())

    def test_postbind_composition_failure_releases_unprivileged_owner_scope(self):
        # This source-mode constructor runs as UID1000, so no Root mask actor
        # is created. The Root actor/FD branch has the owning common-root test.
        self.assertIsNone(c.p._OWNER_READS)
        with patch.object(c.p,'release_owner_reads',wraps=c.p.release_owner_reads)as release, \
                patch.object(c,'_compose',side_effect=ValueError('configured postbind refusal')):
            with self.assertRaisesRegex(ValueError,'configured postbind refusal'):
                c.Producer(self.fixture.put(copy.deepcopy(self.document)),self.fixture.root/'unentered-postbind')
            release.assert_called_once_with(None)
        self.assertIsNone(c.p._OWNER_READS)


if __name__=='__main__':unittest.main()
