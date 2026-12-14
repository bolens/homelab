"""Offline acceptance against the real pinned console command, not a mocked CLI."""
import hashlib
import io
import platform
import subprocess
from importlib import metadata, util, import_module
import json
import os
import platform
import re
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import tarfile
from contextlib import contextmanager
from types import ModuleType
import unittest
from unittest.mock import patch
import zipfile
import zlib

from tagger_cli import EXECUTABLE, VERSION, save, version_supported, saved_result
from tagger_metadata import overrides, parse, reconcile
from tagger_runtime import ProcessResult, run
from tagger_archive import prepare, snapshot
from tagger_adapter import Publisher


def png():
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', 2, 2, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress((b'\0' + b'\xff\0\0' * 2) * 2)) + chunk(b'IEND', b''))


def contents(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        return {n: hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist() if n != 'ComicInfo.xml'}, archive.comment


class ModernTaggerTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.original = self.root/'original.cbz'
        self.stage = self.root/'stage'
        self.stage.mkdir()
        self.archive = self.stage/'Étoile #1.cbz'

    def fixture(self, xml=None):
        with zipfile.ZipFile(self.original, 'w') as archive:
            archive.writestr('001.png', png())
            archive.writestr('002.png', png())
            archive.writestr('extras/credit.txt', 'Fixture credit: preserve verbatim')
            archive.comment = json.dumps({'ComicBookInfo/1.0': {'title': 'Legacy title'}}).encode()
            if xml is not None:
                archive.writestr('ComicInfo.xml', xml)
        self.original.chmod(0o640)
        shutil.copy2(self.original, self.archive)
        return hashlib.sha256(self.original.read_bytes()).hexdigest(), contents(self.archive)

    def test_canonical_sdk_cbr_conversion_with_daemon_python(self):
        sdk = Path('/opt/archiving-utils/bin/archiving-utils')
        self.assertTrue(sdk.is_file())
        home = self.root/'sdk-home'
        home.mkdir(mode=0o700)
        env = {key:value for key,value in os.environ.items() if not key.startswith('PYTHON')}
        env.update(HOME=str(home), TMPDIR=str(self.root),
                   PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
        for key in ('XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'XDG_CACHE_HOME',
                    'XDG_DATA_HOME', 'XDG_RUNTIME_DIR'):
            directory = home/key
            directory.mkdir(mode=0o700)
            env[key] = str(directory)
        # The canonical Bash wrapper selects python3 from this unchanged PATH.
        daemon = shutil.which('python3', path=env['PATH'])
        self.assertIsNotNone(daemon)
        probe = subprocess.run([daemon, '-c', 'import sys; print(sys.version_info[:2])'],
                               env=env, capture_output=True, text=True, timeout=10, check=True)
        self.assertEqual(probe.stdout.strip(), '(3, 10)')
        members = {'001.png':png(), '002.png':png(),
                   'extras/credit.txt':b'Fixture credit: preserve verbatim',
                   'ComicInfo.xml':b'<ComicInfo><Notes>Keep notes</Notes><Extension keep="yes"/></ComicInfo>'}

        def header(kind, flags, body):
            raw = struct.pack('<BHH', kind, flags, 7+len(body)) + body
            return struct.pack('<H', zlib.crc32(raw) & 0xffff) + raw

        raw = b'Rar!\x1a\x07\x00' + header(0x73, 0, bytes(6))
        for name, data in members.items():
            name = name.encode('ascii')
            body = struct.pack('<IIBIIBBHI', len(data), len(data), 3,
                               zlib.crc32(data), 0, 20, 0x30, len(name), 0o100644)
            raw += header(0x74, 0x8000, body+name) + data
        raw += header(0x7b, 0, b'')
        source = self.root/'genuine.cbr'
        source.write_bytes(raw)
        source.chmod(0o640)

        def frame(path):
            value = path.stat()
            return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
                    value.st_ctime_ns, value.st_mode, value.st_uid, value.st_gid, value.st_nlink)

        before = frame(source)
        self.assertFalse(zipfile.is_zipfile(source))

        def cli(*args, code=0):
            result = subprocess.run([str(sdk), *map(str, args)], env=env,
                                    capture_output=True, text=True, timeout=60)
            self.assertLessEqual(len(result.stdout)+len(result.stderr), 65536)
            self.assertEqual(result.returncode, code, (result.stdout+result.stderr)[-8000:])
            return json.loads(result.stdout)

        normalized = self.root/'normalized.cbz'
        response = cli('comic-to-cbz', '--apply', '-o', normalized, source)
        self.assertEqual(response['failures'], [])
        self.assertEqual(response['results'][0]['status'], 'written')
        with zipfile.ZipFile(normalized) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(len(archive.namelist()), len(set(archive.namelist())))
            directories = {name for name in archive.namelist() if name.endswith('/')}
            self.assertEqual(directories, {'extras/'})
            self.assertEqual(archive.read('extras/'), b'')
            self.assertEqual({name:archive.read(name) for name in archive.namelist()
                              if not name.endswith('/')}, members)
        self.assertEqual(cli('comic-info', source)['results'][0]['result']['page_count'], 2)
        bad = self.root/'bad-crc.cbr'
        self.assertEqual(raw.count(members['extras/credit.txt']), 1)
        corrupt = raw.replace(members['extras/credit.txt'], b'X'+members['extras/credit.txt'][1:])
        bad.write_bytes(corrupt)
        bad.chmod(0o640)
        bad_before = frame(bad)
        refused = self.root/'must-not-exist.cbz'
        rejected = cli('comic-to-cbz', '--apply', '-o', refused, bad, code=1)
        self.assertTrue(rejected['failures'])

        def crc_failure(failure):
            message = failure.get('error')
            return isinstance(message, str) and ('crc' in message.lower() or 'checksum' in message.lower())

        self.assertFalse(crc_failure({'path':'bad-crc.cbr', 'error':'unrelated failure'}))
        self.assertTrue(any(crc_failure(failure) for failure in rejected['failures']))
        self.assertFalse(refused.exists())
        self.assertEqual(bad.read_bytes(), corrupt)
        self.assertEqual(frame(bad), bad_before)
        self.assertEqual(source.read_bytes(), raw)
        self.assertEqual(frame(source), before)

    def test_pinned_version_and_headless_dependencies(self):
        self.assertEqual(metadata.version('comictagger'), VERSION)
        self.assertEqual(metadata.version('Pillow'), '13.0.0')
        import icu
        self.assertEqual(icu.ICU_VERSION, '70.1')
        installed = {d.metadata['Name'].lower() for d in metadata.distributions()}
        self.assertFalse(installed & {'pyqt6', 'pyqt6-webengine', 'pyside6', 'setuptools', 'wheel', 'pip'})
        result = run([EXECUTABLE, '--config', str(self.root/'config'), '--version'], cwd=self.root, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(version_supported(result))

    def test_private_interpreter_and_final_image_elf_closure(self):
        self.assertEqual(sys.version_info[:3], (3, 13, 16))
        self.assertTrue(sys._is_gil_enabled())
        self.assertEqual(Path(sys.base_prefix), Path('/opt/tagger-python'))
        self.assertEqual(Path(sys.executable).resolve(), Path('/opt/tagger-python/bin/python3.13').resolve())
        self.assertEqual(platform.machine(), 'x86_64')
        self.assertEqual(os.confstr('CS_GNU_LIBC_VERSION'), 'glibc 2.35')
        daemon = subprocess.run(['/usr/bin/python3', '-I', '-B', '-c',
                                 'import sys; print(sys.version_info[:2])'],
                                capture_output=True, text=True, timeout=10, check=True)
        self.assertEqual(daemon.stdout.strip(), '(3, 10)')
        root = Path('/opt/tagger-python')
        self.assertIn('PYTHON SOFTWARE FOUNDATION LICENSE', (root/'LICENSE').read_text())
        self.assertIn('Licenses and Acknowledgements for Incorporated Software', (root/'LICENSES.rst').read_text())
        self.assertFalse((root/'include').exists())
        self.assertFalse(list(root.rglob('libpython*.a')))
        self.assertFalse((root/'lib/python3.13/ensurepip').exists())
        self.assertFalse(list((root/'lib/python3.13/site-packages').glob('pip*')))
        binaries = [root/'bin/python3.13']
        binaries += sorted((root/'lib/python3.13/lib-dynload').glob('*.so'))
        binaries += sorted(Path('/opt/comictagger/lib/python3.13/site-packages').rglob('*.so'))
        self.assertGreater(len(binaries), 20)
        for binary in binaries:
            with self.subTest(binary=binary.name):
                with binary.open('rb') as stream:
                    header = stream.read(20)
                self.assertEqual(header[:6], b'\x7fELF\x02\x01')
                self.assertEqual(int.from_bytes(header[18:20], 'little'), 62)
                result = subprocess.run(['/usr/bin/ldd', str(binary)],
                                        capture_output=True, text=True, timeout=10, check=True)
                self.assertNotIn('not found', result.stdout + result.stderr)
                self.assertNotIn('/tmp/', result.stdout)
                self.assertNotIn('/opt/tagger-build/', result.stdout)
        import bz2, ctypes, lzma, sqlite3, ssl
        payload = b'isolated runtime codec closure'
        self.assertEqual(bz2.decompress(bz2.compress(payload)), payload)
        self.assertEqual(lzma.decompress(lzma.compress(payload)), payload)
        self.assertEqual(ctypes.sizeof(ctypes.c_void_p), 8)
        self.assertGreaterEqual(sqlite3.sqlite_version_info, (3, 15, 2))
        self.assertEqual(ssl.OPENSSL_VERSION_INFO[:2], (3, 0))

    def test_real_jpeg_tiff_pages_survive_metadata_write(self):
        from PIL import Image, features
        self.assertTrue(features.check('jpg'))
        self.assertTrue(features.check('libtiff'))
        for fmt, extension in (('JPEG', 'jpg'), ('TIFF', 'tif')):
            with self.subTest(format=fmt):
                image = Image.new('RGB', (32, 24), (32, 96, 144))
                stream = io.BytesIO()
                image.save(stream, format=fmt)
                page = stream.getvalue()
                with zipfile.ZipFile(self.original, 'w') as archive:
                    archive.writestr('001.' + extension, page)
                    archive.writestr('extras/credit.txt', b'preserve verbatim')
                    archive.comment = b'preserve archive comment'
                self.original.chmod(0o640)
                shutil.copy2(self.original, self.archive)
                before = hashlib.sha256(self.original.read_bytes()).hexdigest()
                members = contents(self.original)
                self.assertEqual(save(self.archive, {'series':'Fixture', 'issue':'1'},
                                      workdir=self.stage).state, 'saved')
                output = self.stage/('verified-' + extension + '.cbz')
                self.assertEqual(prepare(self.original, self.archive, output), 'added')
                self.assertEqual(contents(output), members)
                self.assertEqual(snapshot(output).mode, 0o640)
                self.assertEqual(parse(snapshot(output).xml).findtext('Series'), 'Fixture')
                self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), before)
                with zipfile.ZipFile(output) as archive:
                    with Image.open(io.BytesIO(archive.read('001.' + extension))) as decoded:
                        decoded.load()
                        self.assertEqual(decoded.size, (32, 24))
                        self.assertEqual(decoded.mode, 'RGB')

    def test_real_cli_publication_and_repeated_job(self):
        _, before = self.fixture()
        owner = Publisher(self.root/'journal')
        metadata = {'series':'Fixture', 'issue':'1', 'volume':1}
        result = owner.tag(self.original, metadata, token='a'*32)
        self.assertEqual((result.state, result.metadata), ('committed', 'added'))
        self.assertEqual(contents(self.original), before)
        self.assertEqual(snapshot(self.original).mode, 0o640)
        self.assertEqual(parse(snapshot(self.original).xml).findtext('Volume'), '1')
        self.assertEqual(owner.tag(self.original, metadata, token='a'*32), result)
        repeated = owner.tag(self.original, metadata, token='b'*32)
        self.assertEqual((repeated.state, repeated.metadata), ('unchanged', 'unchanged'))
        self.assertFalse(list(self.root.glob('.mylar-tag-*')))
        spec = util.spec_from_file_location('mylar.tagger_handoff', '/app/mylar3/mylar/tagger_handoff.py')
        native = util.module_from_spec(spec)
        package = ModuleType('mylar'); package.__path__ = ['/app/mylar3/mylar']
        with patch.dict(sys.modules, {'mylar':package, 'mylar.tagger_handoff':native}):
            spec.loader.exec_module(native)
            handoff = native.capture(owner, 'b'*32)
            self.assertEqual((handoff.state, handoff.metadata), ('unchanged', 'unchanged'))
            self.assertTrue(handoff.valid_for(self.original))
            with self.assertRaises(RuntimeError):
                native.automatic(handoff)

    def test_initial_metadata_reuses_verified_cli_archive(self):
        _, before = self.fixture()
        with patch('tagger_archive.rebuild', side_effect=AssertionError('Unnecessary recompression')):
            result = Publisher(self.root/'journal').tag(
                self.original, {'series':'Fixture', 'issue':'1'}, token='a'*32)
        self.assertEqual((result.state, result.metadata), ('committed', 'added'))
        self.assertEqual(contents(self.original), before)

    def test_native_service_real_cli_manual_and_automatic(self):
        _, before = self.fixture()
        package = ModuleType('mylar'); package.__path__ = ['/app/mylar3/mylar']
        with patch.dict(sys.modules, {'mylar':package}):
            package.native_writers = import_module('mylar.native_writers')
            self.assertFalse(package.native_writers.publication_mode())
            service_module = import_module('mylar.tagger_service')
            adapter = import_module('mylar.tagger_adapter')
            handoff = import_module('mylar.tagger_handoff')
            lookup = import_module('mylar.tagger_lookup')
            cli = import_module('mylar.tagger_cli')
            from test_tagger_lookup import ISSUE, VOLUME
            fields = lookup.mapping(ISSUE, VOLUME, '123', '456')
            @contextmanager
            def coordinate():yield
            cache = self.root/'cache'; cache.mkdir(mode=0o700)
            owner = adapter.Publisher(self.root/'native-journal')
            service = service_module.Service(owner, cache, lambda **kwargs:lookup.LookupResult('ok', fields), handoff, coordinate)
            automatic = service.tag(self.original, issueid='123', volumeid='456', volume='1')
            self.assertNotEqual(automatic, 'fail')
            self.assertEqual(contents(Path(automatic)), before)
            self.assertIsNone(snapshot(self.original).xml)
            manual = service.tag(self.original, issueid='123', volumeid='456', manualmeta=True, volume='1')
            self.assertIsInstance(manual, handoff.Published)
            self.assertTrue(manual.valid_for(self.original))
            root = parse(snapshot(self.original).xml)
            self.assertEqual(root.findtext('Writer'), 'Creator')
            self.assertEqual(root.findtext('Penciller'), 'Creator')
            self.assertEqual(root.findtext('Series'), 'Fixture Annual')
            self.assertEqual(root.findtext('Volume'), '1')
            self.assertEqual(contents(self.original), before)
            with patch.object(cli, 'run', side_effect=AssertionError('No overwrite')):
                result = service.tag(self.original, issueid='123', volumeid='456', manualmeta=True)
            self.assertEqual(result.state, 'unchanged')

    def test_final_image_contains_the_verified_inactive_helpers(self):
        for name in ('tagger_runtime.py', 'tagger_metadata.py', 'tagger_cli.py',
                     'tagger_archive.py', 'tagger_adapter.py'):
            self.assertEqual((Path('/opt/mylar3-fixes')/name).read_bytes(),
                             Path(__file__).with_name(name).read_bytes())

    def test_native_handoff_module_matches_tested_source(self):
        for name in ('tagger_handoff.py', 'tagger_attributes.py', 'tagger_nfs.py'):
            self.assertEqual((Path('/app/mylar3/mylar')/name).read_bytes(),
                             Path(__file__).with_name(name).read_bytes())

    def test_hardlinked_staging_cannot_modify_external_original(self):
        original, _ = self.fixture()
        self.archive.unlink()
        os.link(self.original, self.archive)
        with patch('tagger_cli.run', side_effect=AssertionError('Child must not run')):
            with self.assertRaises(ValueError):
                save(self.archive, {'series':'Fixture'}, workdir=self.stage)
        self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), original)

    def test_legacy_tagger_remains_independent(self):
        result = run(['/lsiopy/bin/python3', '/app/mylar3/comictagger.py', '--configfolder', str(self.root/'legacy'), '--version'], cwd=self.root, timeout=10)
        self.assertEqual(result.state, 'ok')
        self.assertIn(b'ComicTagger 1.3.5', result.stdout)

    def test_modern_cli_ignores_inherited_legacy_python_environment(self):
        original, before = self.fixture()
        inherited = {'PYTHONPATH':'/app/mylar3:/app/mylar3/lib',
                     'PYTHONHOME':'/no/such/python-home',
                     'PYTHONUSERBASE':str(self.root/'user-site'), 'PYTHONINSPECT':'1'}
        with patch.dict(os.environ, inherited):
            result = save(self.archive, {'series':'Fixture', 'issue':'1'}, workdir=self.stage)
            self.assertEqual(result.state, 'saved')
            self.assertTrue(all(os.environ[key] == value for key, value in inherited.items()))
        self.assertEqual(contents(self.archive), before)
        self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), original)

    def test_wrong_version_and_error_banner_rejected(self):
        for result in (ProcessResult('failed', 1, b'ComicTagger 1.5.5:  Copyright x'),
                       ProcessResult('failed', 2, b'ComicTagger '+VERSION.encode()+b':  Copyright x'),
                       ProcessResult('timed_out', -9, b'ComicTagger '+VERSION.encode()+b':  Copyright x')):
            self.assertFalse(version_supported(result))

    def test_regular_annual_variant_and_unicode_archives(self):
        for extra in ({'volume':1}, {'format':'Annual'}, {'scan_info':'Variant B'}, {'title':'Étoile & 月'}):
            with self.subTest(extra=extra):
                original, before = self.fixture()
                value = dict(series='Fixture', issue='1', **extra)
                result = save(self.archive, value, workdir=self.stage)
                self.assertEqual(result.state, 'saved')
                self.assertEqual(contents(self.archive), before)
                self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), original)
                self.assertEqual(self.original.stat().st_mode & 0o777, 0o640)
                with zipfile.ZipFile(self.archive) as archive:
                    root = parse(archive.read('ComicInfo.xml'))
                self.assertEqual(root.findtext('Series'), 'Fixture')
                self.assertEqual(root.findtext('Number'), '1')
                field = {'volume':'Volume', 'format':'Format', 'scan_info':'ScanInformation', 'title':'Title'}
                for key, expected in extra.items():self.assertEqual(root.findtext(field[key]), str(expected))
                self.assertFalse(list(self.stage.glob('.tagger-*')))

    def test_existing_metadata_and_arcs_reconcile_after_real_write(self):
        old = b'<ComicInfo><Series>Original</Series><Notes>Keep notes</Notes><Web>https://example.org/comic</Web><StoryArc>Old</StoryArc><StoryArcNumber>9</StoryArcNumber><Pages><Page Image="0" Bookmark="Cover"/></Pages><Extension keep="yes">Extra</Extension></ComicInfo>'
        original, before = self.fixture(old)
        result = save(self.archive, {'series':'Fixture','issue':'1','story_arcs':['First','Second']}, workdir=self.stage)
        self.assertEqual(result.state, 'saved')
        with zipfile.ZipFile(self.archive) as archive:tagged = archive.read('ComicInfo.xml')
        # The actual built-in writer does not supply the new sequence numbers.
        self.assertNotEqual(parse(tagged).findtext('StoryArcNumber'), '1,2')
        merged = reconcile(old, tagged, updates=overrides(volume=1, reading_order=[('First',1),('Second',2)]))
        output = self.stage/'verified.cbz'
        self.assertEqual(prepare(self.original, self.archive, output,
            updates=overrides(volume=1, reading_order=[('First',1),('Second',2)])), 'updated')
        verified = snapshot(output)
        self.assertEqual(verified.xml, merged)
        self.assertEqual(contents(output), before)
        self.assertEqual(verified.mode, 0o640)
        root = parse(verified.xml)
        self.assertEqual(root.findtext('Notes'), 'Keep notes')
        self.assertEqual(root.findtext('Web'), 'https://example.org/comic')
        self.assertEqual(root.findtext('StoryArc'), 'First,Second')
        self.assertEqual(root.findtext('StoryArcNumber'), '1,2')
        self.assertEqual(root.find('Pages/Page').get('Bookmark'), 'Cover')
        self.assertEqual(root.findtext('Extension'), 'Extra')
        self.assertEqual(contents(self.archive), before)
        self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), original)

    def test_repeated_tagging_with_preservation_policy_is_unchanged(self):
        self.fixture()
        fields = {'series':'Fixture','issue':'1','volume':1}
        self.assertEqual(save(self.archive, fields, workdir=self.stage).state, 'saved')
        output = self.stage/'verified.cbz'
        self.assertEqual(prepare(self.original, self.archive, output), 'added')
        first = snapshot(output).xml
        verified_hash = hashlib.sha256(output.read_bytes()).hexdigest()
        self.assertEqual(save(self.archive, fields, workdir=self.stage).state, 'saved')
        with zipfile.ZipFile(self.archive) as archive:second = archive.read('ComicInfo.xml')
        normalized = reconcile(first, second)
        self.assertEqual(reconcile(first, normalized), normalized)
        self.assertEqual(parse(normalized).findtext('Notes'), parse(first).findtext('Notes'))
        repeated = self.stage/'repeated.cbz'
        self.assertEqual(prepare(output, self.archive, repeated), 'unchanged')
        self.assertFalse(repeated.exists())
        self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(), verified_hash)

    def test_corrupt_archive_is_not_success(self):
        self.archive.write_bytes(b'not a comic archive')
        self.assertEqual(save(self.archive, {'series':'Fixture'}, workdir=self.stage).state, 'failed')
        self.assertEqual(self.archive.read_bytes(), b'not a comic archive')

    def test_unavailable_executable_preserves_staged_and_original(self):
        original, before = self.fixture()
        self.assertEqual(save(self.archive, {'series':'Fixture'}, workdir=self.stage, executable='/no/such/tagger').state, 'unavailable')
        self.assertEqual(contents(self.archive), before)
        self.assertEqual(hashlib.sha256(self.original.read_bytes()).hexdigest(), original)

    def test_malformed_or_wrong_target_result_is_not_success(self):
        self.fixture()
        cases = ('not-json', '[]', json.dumps({'action':'save','status':'success','tags_written':['cr'],'original_path':'/wrong.cbz','renamed_path':None}))
        for output in cases:
            self.assertFalse(saved_result(ProcessResult('ok', 0, output.encode()), self.archive))

    def test_corresponding_sources_match_installed_distributions(self):
        sources = Path('/opt/comictagger/sources')
        manifest = json.loads((sources/'manifest.json').read_text())
        self.assertEqual({row['name'] for row in manifest}, {'comicfn2dict','chardet','isocodes','cpython'})
        self.assertEqual(len(manifest), 4)
        for row in manifest:
            version = '.'.join(map(str, sys.version_info[:3])) if row['name'] == 'cpython' else metadata.version(row['name'])
            self.assertEqual(row['version'], version)
            self.assertEqual(hashlib.sha256((sources/row['filename']).read_bytes()).hexdigest(), row['sha256'])

    def test_symlink_non_cbz_and_outside_workspace_rejected(self):
        self.fixture()
        link = self.stage/'link.cbz'
        link.symlink_to(self.original)
        for path in (link, self.original):
            with self.assertRaises(ValueError):save(path, {'series':'Fixture'}, workdir=self.stage)
        renamed = self.stage/'comic.cbr'
        renamed.write_bytes(self.archive.read_bytes())
        with self.assertRaises(ValueError):save(renamed, {'series':'Fixture'}, workdir=self.stage)


if __name__ == '__main__':
    unittest.main()
