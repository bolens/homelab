"""Actual public0644 sources, private copy only, no installed/live grant."""
import hashlib
import contextlib
import io
import importlib.util
import json
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).parent
spec=importlib.util.spec_from_file_location('private_runner',ROOT/'run_reader_recovery_controls.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
PUBLIC=Path(os.environ.get('MYLAR_READER_PUBLIC_FIXES',str(ROOT)))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Controls(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.fixes=self.root/'public';self.fixes.mkdir();self.tree=self.fixes/'reader_recovery';self.tree.mkdir();self.stage=self.root/'private';self.stage.mkdir(mode=0o700)
  module=self.fixes/'publication_reader_admission.py';module.write_text('# fixture canonical disabled admission\n');module.chmod(0o644)
  self.module=module
  writer=self.fixes/'media_writer.py';writer.write_bytes(b'# fixture Writer source\n');writer.chmod(0o644);self.writer=writer
  scope=self.fixes/'publication_native_configured_scope.py';scope.write_bytes(b'# fixture scope source\n');scope.chmod(0o644);self.scope=scope
  source=self.tree/'fixture.py';source.write_text('# fixture bytes\n');source.chmod(0o644);self.source=source
  (self.tree/'source-manifest.json').write_text(json.dumps(dict(version=1,files={'fixture.py':dict(sha256=digest(source))})));(self.tree/'source-manifest.json').chmod(0o644)
  (self.fixes/'publication_reader_cohort.json').write_text(json.dumps(dict(modules={'publication_reader_admission':dict(sha256=digest(module)),'publication_native_configured_scope':dict(sha256=digest(scope))},existing_sdk_closure={'media_writer':dict(tracked_source_sha256=digest(writer))})));(self.fixes/'publication_reader_cohort.json').chmod(0o644)
  for name in ('queue_control.py','worker_health.py'):
   path=self.fixes/name;path.write_text('# fixture native health '+name+'\n');path.chmod(0o644)
  (self.fixes/'standalone_control_sources.json').write_text(json.dumps([dict(path=name,sha256=digest(self.fixes/name)) for name in ('queue_control.py','worker_health.py')]))
 def copy(self):return m.copy_fixtures(self.fixes,self.stage)
 def test_inventory_derives_original_files_modes_ancestors_and_suites(self):
  value=m.source_inventory(self.fixes)
  expected={'reader_recovery/fixture.py','reader_recovery/source-manifest.json',
   'publication_reader_admission.py','media_writer.py','publication_native_configured_scope.py',
   'publication_reader_cohort.json','queue_control.py','worker_health.py','standalone_control_sources.json'}
  self.assertEqual(set(value['files']),expected)
  for name,ref in value['files'].items():
   self.assertEqual(ref,dict(path=str(self.fixes/name),sha256=digest(self.fixes/name),signature9=list(m.sig((self.fixes/name).lstat()))))
  self.assertEqual(set(value['nodes']),{str(q) for name in expected for q in (self.fixes/name).parents})
  self.assertNotIn('tests',value)
  self.assertEqual(value['suites'],list(m.SUITES))
  self.assertFalse(value['controls_executed']);self.assertFalse(value['installed_factory_verified'])
 def test_manifest_growth_is_declared_and_resource_ceiling_is_separate(self):
  size=len(json.loads((PUBLIC/'reader_recovery/source-manifest.json').read_bytes())['files'])+1
  manifest=dict(version=1,files={})
  for i in range(size):
   name='fixture_'+str(i)+'.py';path=self.tree/name;path.write_bytes(b'# public fixture\n')
   manifest['files'][name]=dict(sha256=digest(path))
  (self.tree/'source-manifest.json').write_text(json.dumps(manifest))
  value=m.source_inventory(self.fixes)
  self.assertEqual({n.removeprefix('reader_recovery/') for n in value['files'] if n.startswith('reader_recovery/') and n.endswith('.py')},set(manifest['files']))
  with patch.object(m,'MAX_SOURCE_FILES',size-1),self.assertRaisesRegex(m.Held,'Explicit fixture manifest required'):m.source_inventory(self.fixes)
 def test_inventory_final_hash_callback_drift_refuses(self):
  real=m.digest;copy=m.copy_fixtures;fired=[];copied=[]
  def initial(*args):
   value=copy(*args);copied.append(True);return value
  def changed(raw):
   result=real(raw)
   if copied and raw==b'# fixture bytes\n' and not fired:self.source.chmod(0o640);fired.append(True)
   return result
  with patch.object(m,'copy_fixtures',side_effect=initial),patch.object(m,'digest',side_effect=changed),self.assertRaises(m.Held):m.source_inventory(self.fixes)
  self.assertTrue(fired)
 def test_inventory_cleanup_callback_drift_refuses_after_temporary_removal(self):
  real=m.tempfile.TemporaryDirectory
  class LateCleanup:
   def __init__(inner,**kw):inner.value=real(**kw)
   def __enter__(inner):return inner.value.__enter__()
   def __exit__(inner,*args):
    result=inner.value.__exit__(*args);self.source.chmod(0o640);return result
  with patch.object(m.tempfile,'TemporaryDirectory',LateCleanup),self.assertRaisesRegex(m.Held,'Original source file drift'):m.source_inventory(self.fixes)
 def cleanup_run(self,primary=None,cleanup=None):
  real=m.tempfile.TemporaryDirectory
  class LateCleanup:
   def __init__(inner,**kw):inner.value=real(**kw)
   def __enter__(inner):return inner.value.__enter__()
   def __exit__(inner,*args):
    result=inner.value.__exit__(*args);self.source.chmod(0o640)
    if cleanup is not None:raise cleanup
    return result
  def child(*args,**kw):
   if primary is not None:raise primary
   return subprocess.CompletedProcess(args,0,b'',b'Ran 1 test in 0.01s\n\nOK\n')
  with patch.object(m,'SUITES',('fixture.py',)),patch.object(m.tempfile,'TemporaryDirectory',LateCleanup),patch.object(m.subprocess,'run',side_effect=child):m.run(self.fixes)
 def test_control_run_closes_originals_after_temporary_cleanup(self):
  with self.assertRaisesRegex(m.Held,'Original source file drift'):self.cleanup_run()
 def test_control_run_keeps_primary_failure_when_cleanup_also_drifts(self):
  primary=subprocess.TimeoutExpired(['fixture'],1)
  with self.assertRaises(subprocess.TimeoutExpired) as caught:self.cleanup_run(primary)
  self.assertIs(caught.exception,primary);self.assertIsInstance(caught.exception.__cause__,m.Held)
 def test_child_failure_survives_raising_cleanup_and_final_drift(self):
  primary=subprocess.TimeoutExpired(['fixture'],1);cleanup=OSError('cleanup failure')
  with self.assertRaises(subprocess.TimeoutExpired) as caught:self.cleanup_run(primary,cleanup)
  self.assertIs(caught.exception,primary);self.assertIs(primary.__cause__,cleanup);self.assertIsInstance(cleanup.__cause__,m.Held)
 def test_inventory_read_failure_survives_raising_cleanup(self):
  real=m.tempfile.TemporaryDirectory;primary=OSError('source read failure');cleanup=OSError('cleanup failure')
  class FailedCleanup:
   def __init__(inner,**kw):inner.value=real(**kw)
   def __enter__(inner):return inner.value.__enter__()
   def __exit__(inner,*args):inner.value.__exit__(*args);raise cleanup
  with patch.object(m.tempfile,'TemporaryDirectory',FailedCleanup),patch.object(m,'copy_fixtures',side_effect=primary),self.assertRaises(OSError) as caught:m.source_inventory(self.fixes)
  self.assertIs(caught.exception,primary);self.assertIs(primary.__cause__,cleanup)
 def test_current_operational_semantic_pins_match_actual_sources(self):
  import ast
  root=PUBLIC/'reader_recovery'
  def literal(name,key):
   tree=ast.parse((root/name).read_text())
   values=[n.value for n in tree.body if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)and n.targets[0].id==key]
   self.assertEqual(len(values),1);return ast.literal_eval(values[0])
  for file,key in (('genuine_active_inputs.py','PINS'),('genuine_current_roles.py','SOURCE_PINS')):
   for name,pin in literal(file,key).items():
    source=PUBLIC/name if file=='genuine_current_roles.py' and name=='publication_native_configured_scope.py' else root/name
    self.assertEqual(pin,digest(source),(file,name))
  expected=literal('install_configured_reader_parent.py','EXPECTED')
  self.assertEqual(expected['parent'],digest(root/'comic_reader_lifecycle_parent.py'))
  nfs=literal('install_configured_reader_parent.py','EXPECTED_HOST')
  self.assertEqual(nfs['comic_negative_nfs_active_parent.py'],digest(root/'comic_negative_nfs_active_parent.py'))
  self.assertEqual(literal('comic_reader_lifecycle_parent.py','NFS_ACTIVE_SOURCE_SHA'),digest(root/'comic_negative_nfs_active_parent.py'))
 def test_public644_copy_private600_bytes_same(self):
  before={p: (p.read_bytes(),p.stat().st_mode,p.stat().st_ino) for p in (self.source,self.module,self.scope)};tree,_,_=self.copy();self.assertEqual((tree/'fixture.py').read_bytes(),self.source.read_bytes());self.assertEqual((tree/'fixture.py').stat().st_mode&511,0o600);self.assertEqual((tree.parent/'publication_reader_admission.py').stat().st_mode&511,0o600);self.assertEqual(before,{p:(p.read_bytes(),p.stat().st_mode,p.stat().st_ino) for p in before})
  self.assertEqual((tree.parent/'publication_native_configured_scope.py').read_bytes(),self.scope.read_bytes());self.assertEqual((tree.parent/'publication_native_configured_scope.py').stat().st_mode&511,0o600)
  for name in ('queue_control.py','worker_health.py'):
   self.assertEqual((tree.parent/name).read_bytes(),(self.fixes/name).read_bytes());self.assertEqual((tree.parent/name).stat().st_mode&511,0o600)
 def test_ignored_config_not_copied(self):
  (self.tree/'ignored-secret.ini').write_text('fixture only');tree,_,_=self.copy();self.assertFalse((tree/'ignored-secret.ini').exists())
 def test_unknown_source_hash_refused(self):
  self.source.write_bytes(b'foreign');self.assertRaises(m.Held,self.copy)
  # Keep the existing bad declared-file assertion, then exercise the genuine
  # finite canonical sibling independently in fresh disposable copy targets.
  self.source.write_text('# fixture bytes\n')
  cohort=self.fixes/'publication_reader_cohort.json';original=cohort.read_bytes()
  for bad in (None,'','g'*64):
   with self.subTest(scope_pin=bad):
    value=json.loads(original);value['modules']['publication_native_configured_scope']['sha256']=bad;cohort.write_text(json.dumps(value))
    with tempfile.TemporaryDirectory() as target,self.assertRaisesRegex(m.Held,'Explicit canonical scope source pin required'):m.copy_fixtures(self.fixes,target)
  cohort.write_bytes(original)
  for name in ('queue_control.py','worker_health.py'):
   path=self.fixes/name;before=path.read_bytes();path.write_bytes(b'foreign')
   with tempfile.TemporaryDirectory() as target,self.assertRaisesRegex(m.Held,'Source bytes or incarnation changed'):m.copy_fixtures(self.fixes,target)
   path.write_bytes(before)
  source_map=self.fixes/'standalone_control_sources.json';before=source_map.read_bytes();rows=json.loads(before)
  for changed in (rows[:1],rows+rows[:1],[dict(path=row['path'],sha256=None)for row in rows]):
   source_map.write_text(json.dumps(changed))
   with tempfile.TemporaryDirectory() as target,self.assertRaisesRegex(m.Held,'Explicit native health source pin required'):m.copy_fixtures(self.fixes,target)
  source_map.write_bytes(before)
  cohort.write_bytes(original);self.scope.write_bytes(b'foreign')
  with tempfile.TemporaryDirectory() as target,self.assertRaisesRegex(m.Held,'Source bytes or incarnation changed'):m.copy_fixtures(self.fixes,target)
  self.scope.unlink()
  with tempfile.TemporaryDirectory() as target,self.assertRaises(FileNotFoundError):m.copy_fixtures(self.fixes,target)
 def test_source_link_refused(self):
  self.source.rename(self.root/'saved');self.source.symlink_to(self.root/'saved');self.assertRaises(m.Held,self.copy)
 def test_unsafe_manifest_path_refused(self):
  (self.tree/'source-manifest.json').write_text(json.dumps(dict(version=1,files={'../escape.py':dict(sha256='a'*64)})));self.assertRaisesRegex(m.Held,'Unsafe fixture path',self.copy);self.assertFalse((self.stage/'escape.py').exists())
 def test_last_copy_readback_callback_originalmode_refused(self):
  real=Path.read_bytes;fired=[]
  def changed(p):
   raw=real(p)
   if p==self.stage/'config/publication_reader_admission.py':self.source.chmod(0o640);fired.append(True)
   return raw
  with patch.object(Path,'read_bytes',new=changed),self.assertRaisesRegex(m.Held,'Original source replaced'):self.copy()
  self.assertTrue(fired)
 def test_late_child_callback_originalbyte_drift_refused(self):
  # A real isolated trivial suite mutates only this synthetic source.
  script=self.tree/'test_stub.py';script.write_text("from pathlib import Path\nimport unittest\nclass T(unittest.TestCase):\n def test_one(self):Path("+repr(str(self.source))+ ").write_bytes(b'foreign')\nif __name__=='__main__':unittest.main()\n");manifest=json.loads((self.tree/'source-manifest.json').read_text());manifest['files']['test_stub.py']={'sha256':digest(script)};(self.tree/'source-manifest.json').write_text(json.dumps(manifest))
  with patch.object(m,'SUITES',('test_stub.py',)),self.assertRaisesRegex(m.Held,'Original source file drift'):m.run(self.fixes)
 def test_standalone_cli_emits_owning_result_and_requires_no_bytecode(self):
  value={'kind':'private-build-only-reader-recovery-controls','tests':1};output=io.StringIO()
  with patch.object(m.sys,'dont_write_bytecode',True),patch.object(m,'run',return_value=value) as run,contextlib.redirect_stdout(output):m.main()
  run.assert_called_once_with(m.FIXES);self.assertEqual(json.loads(output.getvalue()),value)
  with patch.object(m.sys,'dont_write_bytecode',False),patch.object(m,'run') as run,self.assertRaisesRegex(m.Held,'require -B'):m.main()
  run.assert_not_called()
 def test_real588_public644_closure_passes_no_source_changes(self):
  # Exact current public files, no ignored config copied.
  actual=self.root/'actual';actual.mkdir();manifest=json.loads((PUBLIC/'reader_recovery/source-manifest.json').read_bytes());tree=actual/'reader_recovery';tree.mkdir()
  rows=json.loads((PUBLIC/'standalone_control_sources.json').read_bytes())
  names={row['path']for row in rows}|{'reader_recovery/'+name for name in manifest['files']}|{'reader_recovery/source-manifest.json','publication_reader_cohort.json','standalone_control_sources.json'}
  for name in names:
   dst=actual/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(PUBLIC/name,dst);dst.chmod(0o644)
  before={str(p.relative_to(actual)):(digest(p),p.stat().st_mode,p.stat().st_ino) for p in actual.rglob('*') if p.is_file()};value=m.run(actual);self.assertEqual(value['tests'],sum(row['count'] for row in value['suites']));self.assertTrue(all(row['count']>=1 and row['skips']==0 for row in value['suites']));self.assertFalse(value['installed_factory_verified']);self.assertEqual(before,{str(p.relative_to(actual)):(digest(p),p.stat().st_mode,p.stat().st_ino) for p in actual.rglob('*') if p.is_file()})
 def extra_source(self):
  p=self.fixes/'extra.py';p.write_bytes(b'# exact explicit source\n');p.chmod(0o644)
  index=self.fixes/'standalone_control_sources.json';rows=json.loads(index.read_bytes());row=dict(path='extra.py',target='alias.py',sha256=digest(p));rows.extend((row,dict(row,target='another-alias.py')));index.write_text(json.dumps(rows));return p,index,rows
 def test_explicit_source_union_copies_paths_not_aliases_and_missing_refuses(self):
  p,index,rows=self.extra_source();(self.fixes/'ignored.ini').write_bytes(b'not declared');tree,_,_=self.copy();self.assertEqual((tree.parent/'extra.py').read_bytes(),p.read_bytes());self.assertFalse((tree.parent/'alias.py').exists());self.assertFalse((tree.parent/'another-alias.py').exists());self.assertFalse((tree.parent/'ignored.ini').exists())
  for name in ('standalone_control_sources.json','publication_reader_cohort.json','reader_recovery/source-manifest.json'):self.assertEqual((tree.parent/name).read_bytes(),(self.fixes/name).read_bytes())
  p.unlink()
  with tempfile.TemporaryDirectory()as target,self.assertRaises(FileNotFoundError):m.copy_fixtures(self.fixes,target)
 def test_explicit_source_union_conflicting_duplicate_and_overlap_refuse(self):
  p,index,rows=self.extra_source();rows[-1]['sha256']='0'*64;index.write_text(json.dumps(rows))
  with self.assertRaisesRegex(m.Held,'Conflicting owning source pins'):self.copy()
  rows[-1]['sha256']=digest(p);rows.append(dict(path='reader_recovery/fixture.py',sha256='1'*64));index.write_text(json.dumps(rows))
  with tempfile.TemporaryDirectory()as target,self.assertRaisesRegex(m.Held,'Conflicting owning source pins'):m.copy_fixtures(self.fixes,target)
 def test_explicit_source_union_final_original_drift_refuses(self):
  p,_,_=self.extra_source();real=Path.read_bytes;fired=[]
  def changed(path):
   raw=real(path)
   if path==self.stage/'config/extra.py':p.write_bytes(b'changed after readback');fired.append(True)
   return raw
  with patch.object(Path,'read_bytes',new=changed),self.assertRaisesRegex(m.Held,'Original source file drift'):self.copy()
  self.assertTrue(fired)
 def parent(self):
  spec=importlib.util.spec_from_file_location('parent_runner',ROOT/'run_publication_reader_controls.py');parent=importlib.util.module_from_spec(spec);spec.loader.exec_module(parent)
  (self.fixes/'publication_negative_namespace_kernel.py').write_text('# disposable budget fixture\n')
  return parent
 def test_aggregate_budget_encloses_actual_serial_child_deadlines(self):
  # Only process scheduling/results are projected; actual fixture-copy and
  # parent runner paths execute. This does not rerun or grant the 1904 controls.
  parent=self.parent();children=[]
  def child(command,**kw):
   children.append(kw['timeout']);count=7
   return subprocess.CompletedProcess(command,0,b'',('Ran %d tests in 0.01s\n\nOK\n'%count).encode())
  with patch.object(m.subprocess,'run',side_effect=child):value=m.run(self.fixes)
  self.assertEqual(value['tests'],7*len(m.SUITES));self.assertEqual(len(children),len(m.SUITES));self.assertEqual(m.SUITES.count('test_transition_consumers.py'),1)
  calls=[]
  def scheduled(command,**kw):calls.append((Path(command[-1]).name,kw));return subprocess.CompletedProcess(command,0)
  with patch.object(parent,'FIXES',self.fixes),patch.object(parent.os,'geteuid',return_value=1000),patch.object(parent.subprocess,'run',side_effect=scheduled),contextlib.redirect_stdout(io.StringIO()):parent.main()
  self.assertEqual([name for name,_ in calls],list(parent.SUITES))
  self.assertEqual([name for name,_ in calls].count('test_publication_reader_recovery_controls.py'),1)
  self.assertNotIn('run_reader_recovery_controls.py',[name for name,_ in calls])
  for name,kw in calls:
   self.assertTrue(kw['check'])
   if name=='test_publication_reader_recovery_controls.py':
    self.assertEqual(kw['timeout'],len(m.SUITES)*m.SUITE_TIMEOUT+60)
    self.assertGreaterEqual(kw['timeout'],sum(children)+60)
   else:self.assertEqual(kw['timeout'],90)
 def test_aggregate_budget_tracks_declared_schedule_growth(self):
  import runpy
  original=runpy.run_path
  def expanded(path,*args,**kw):
   value=original(path,*args,**kw)
   value['SUITES']+=('test_added.py',)
   value['SUITE_TIMEOUT']=137
   return value
  with patch.object(runpy,'run_path',side_effect=expanded):parent=self.parent()
  self.assertEqual(parent.RECOVERY_AGGREGATE_TIMEOUT,(len(m.SUITES)+1)*137+60)
 def test_aggregate_timeout_still_propagates_before_following_proof(self):
  parent=self.parent();calls=[]
  def scheduled(command,**kw):
   name=Path(command[-1]).name;calls.append(name)
   if name=='test_publication_reader_recovery_controls.py':raise subprocess.TimeoutExpired(command,kw['timeout'])
   return subprocess.CompletedProcess(command,0)
  with patch.object(parent,'FIXES',self.fixes),patch.object(parent.os,'geteuid',return_value=1000),patch.object(parent.subprocess,'run',side_effect=scheduled),contextlib.redirect_stdout(io.StringIO()),self.assertRaises(subprocess.TimeoutExpired):parent.main()
  self.assertEqual(calls,list(parent.SUITES));self.assertNotIn('run_reader_recovery_controls.py',calls)
 def test_suite_with_no_tests_or_skips_refused(self):
  for stderr in (b'Ran 0 tests in 0.01s\n\nOK\n',b'Ran 3 tests in 0.01s\n\nOK (skipped=1)\n',b'Ran 3 tests in 0.01s\nRan 2 tests in 0.01s\n\nOK\n'):
   def child(command,**kw):return subprocess.CompletedProcess(command,0,b'',stderr)
   with self.subTest(stderr=stderr),patch.object(m,'SUITES',('fixture.py',)),patch.object(m.subprocess,'run',side_effect=child),contextlib.redirect_stderr(io.TextIOWrapper(io.BytesIO())),self.assertRaisesRegex(m.Held,'collection/result'):m.run(self.fixes)
if __name__=='__main__':unittest.main()
