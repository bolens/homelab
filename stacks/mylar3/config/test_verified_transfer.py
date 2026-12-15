"""Real ZIP/CRC fixtures, interrupted writes, and HTTP resume safety."""
import io
import base64
import shutil
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile
import verified_transfer as transfer
import cache_admission
import queue_control
from test_status_retention import DB
import patch_ddl_status_retention as status_patch

if len(sys.argv)>1:
    sys.argv.pop(1)


class TransferTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.final = self.root/'comic.cbz'
        stream = io.BytesIO()
        with zipfile.ZipFile(stream,'w') as z:
            z.writestr('001.png', b'image fixture')
        self.body = stream.getvalue()
        self.state = queue_control.Store(self.root)
        self.state.begin({'id':'1','issueid':'2','mainlink':'fixture'})
        self.database = DB(); self.addCleanup(self.database.connection.close)
        self.database.action('ALTER TABLE ddl_info ADD COLUMN tmp_filename TEXT')
        self.database.action('ALTER TABLE ddl_info ADD COLUMN filename TEXT')
        self.database.action('ALTER TABLE ddl_info ADD COLUMN size TEXT')
        self.database.upsert('ddl_info', dict(status='Downloading', updated_date='original', issueid='2', comicid='3',
                                           link='https://fixture.invalid/source', mainlink='https://fixture.invalid/release',
                                           site='DDL(GetComics)', series='Fixture #2', link_type='GC-Main'), {'id':'1'})
        self.database.upsert('ddl_info', dict(self.database.selectone('SELECT * FROM ddl_info WHERE ID=?',['1']).fetchone(), ID='2'), {'id':'2'})
        native_status = {}; exec(status_patch.HELPERS, native_status)
        context = patch.object(queue_control, '_STORE', self.state); context.start(); self.addCleanup(context.stop)
        mylar = SimpleNamespace(DATA_DIR=str(self.root), CONFIG=SimpleNamespace(CACHE_DIR=str(self.root), DDL_LOCATION=str(self.root)), cache_admission=cache_admission, queue_control=queue_control,
                                db=SimpleNamespace(DBConnection=lambda:self.database))
        context = patch.dict(sys.modules, {'mylar':mylar, 'mylar.queues.ddl':SimpleNamespace(**native_status)});context.start();self.addCleanup(context.stop)
        # Disposable tmpfs is smaller than the production reserve; capacity alone is projected.
        free = patch.object(cache_admission.os, 'fstatvfs', return_value=SimpleNamespace(f_bavail=100 * cache_admission.GIB, f_frsize=1));free.start();self.addCleanup(free.stop)

    def response(self, body=None, status=200, headers=None):
        body = self.body if body is None else body
        return SimpleNamespace(status_code=status,headers=headers or {'Content-Length':str(len(body))},iter_content=lambda **kw:iter([body]))

    @unittest.skipUnless(shutil.which('pdfinfo'), 'Poppler PDF inspection required')
    def test_pdf_transfer_and_pack_preserve_valid_documents(self):
        body = base64.b64decode('JVBERi0xLjQKMSAwIG9iago8PCAvVHlwZSAvQ2F0YWxvZyAvUGFnZXMgMiAwIFIgPj4KZW5kb2JqCjIgMCBvYmoKPDwgL1R5cGUgL1BhZ2VzIC9LaWRzIFszIDAgUiA1IDAgUl0gL0NvdW50IDIgPj4KZW5kb2JqCjMgMCBvYmoKPDwgL1R5cGUgL1BhZ2UgL1BhcmVudCAyIDAgUiAvTWVkaWFCb3ggWzAgMCAyMDAgMTAwXSAvUmVzb3VyY2VzIDw8IC9Gb250IDw8IC9GMSA3IDAgUiA+PiA+PiAvQ29udGVudHMgNCAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwgL0xlbmd0aCA3MyA+PgpzdHJlYW0KMSAwIDAgcmcgMCAwIDIwMCAxMDAgcmUgZiAwIDAgMCByZyBCVCAvRjEgMTYgVGYgMTAgNDAgVGQgKFBhZ2Ugb25lKSBUaiBFVAplbmRzdHJlYW0KZW5kb2JqCjUgMCBvYmoKPDwgL1R5cGUgL1BhZ2UgL1BhcmVudCAyIDAgUiAvTWVkaWFCb3ggWzAgMCAxMDAgMjAwXSAvUm90YXRlIDkwIC9SZXNvdXJjZXMgPDwgPj4gL0NvbnRlbnRzIDYgMCBSID4+CmVuZG9iago2IDAgb2JqCjw8IC9MZW5ndGggMjUgPj4Kc3RyZWFtCjAgMCAxIHJnIDAgMCAxMDAgMjAwIHJlIGYKZW5kc3RyZWFtCmVuZG9iago3IDAgb2JqCjw8IC9UeXBlIC9Gb250IC9TdWJ0eXBlIC9UeXBlMSAvQmFzZUZvbnQgL0hlbHZldGljYSA+PgplbmRvYmoKeHJlZgowIDgKMDAwMDAwMDAwMCA2NTUzNSBmIAowMDAwMDAwMDA5IDAwMDAwIG4gCjAwMDAwMDAwNTggMDAwMDAgbiAKMDAwMDAwMDEyMSAwMDAwMCBuIAowMDAwMDAwMjQ3IDAwMDAwIG4gCjAwMDAwMDAzNzAgMDAwMDAgbiAKMDAwMDAwMDQ4NSAwMDAwMCBuIAowMDAwMDAwNTYwIDAwMDAwIG4gCnRyYWlsZXIKPDwgL1NpemUgOCAvUm9vdCAxIDAgUiA+PgpzdGFydHhyZWYKNjMwCiUlRU9GCg==')
        self.final = self.root / 'art book.pdf'
        transfer.receive(self.response(body), self.final, None, '1')
        self.assertEqual(self.final.read_bytes(), body)
        pack = self.root / 'art-pack.zip'
        with zipfile.ZipFile(pack, 'w') as archive:
            archive.writestr('art.pdf', body)
        result = transfer.unpack('1', pack, pack.name)
        self.assertEqual((Path(result['path'])/'art.pdf').read_bytes(), body)
        self.final = self.root / 'broken.pdf'
        with self.assertRaises(ValueError):
            transfer.receive(self.response(b'%PDF-1.7 broken document'), self.final, None, '2')
        self.assertFalse(self.final.exists())
        self.assertTrue(self.final.with_suffix('.pdf.part').exists())

    def test_verified_transfer_promotes_only_complete_archive(self):
        transfer.receive(self.response(), self.final, None, '1')
        self.assertEqual(self.final.read_bytes(), self.body)
        self.assertFalse(self.final.with_suffix('.cbz.part').exists())

    def test_truncated_transfer_stays_partial(self):
        with self.assertRaises(ValueError):
            transfer.receive(self.response(self.body[:20],headers={'Content-Length':str(len(self.body))}),self.final,None,'1')
        self.assertFalse(self.final.exists())
        self.assertEqual(self.final.with_suffix('.cbz.part').read_bytes(),self.body[:20])

    def test_resume_checks_offset_and_preserves_prefix(self):
        partial = self.final.with_suffix('.cbz.part');partial.write_bytes(self.body[:20])
        headers={'Content-Range':'bytes 20-%s/%s'%(len(self.body)-1,len(self.body)), 'Content-Length':str(len(self.body)-20)}
        transfer.receive(self.response(self.body[20:],206,headers),self.final,20,'1')
        self.assertEqual(self.final.read_bytes(),self.body)

    def test_wrong_offset_and_ignored_range_retain_original(self):
        self.final.write_bytes(self.body[:20])
        with self.assertRaises(ValueError):
            transfer.receive(self.response(self.body,206,{'Content-Range':'bytes 0-99/100'}),self.final,20,'1')
        self.assertEqual(self.final.read_bytes(),self.body[:20])
        transfer.receive(self.response(),self.final,20,'1')
        self.assertEqual(self.final.read_bytes(),self.body)
        self.assertEqual(next(self.root.glob('*.retained-*')).read_bytes(),self.body[:20])

    def test_corrupt_archive_never_promoted(self):
        with self.assertRaises(ValueError):
            transfer.receive(self.response(b'<html>not a comic</html>'),self.final,None,'1')
        self.assertFalse(self.final.exists())
        self.assertTrue(self.final.with_suffix('.cbz.part').exists())

    def test_pack_validates_members_before_publishing(self):
        pack=self.root/'pack.zip'
        with zipfile.ZipFile(pack,'w') as z:z.writestr('comic.cbz',self.body)
        result=transfer.unpack('1',pack,pack.name)
        self.assertEqual((Path(result['path'])/'comic.cbz').read_bytes(),self.body)
        self.assertTrue(pack.exists())
        bad=self.root/'bad.zip'
        with zipfile.ZipFile(bad,'w') as z:z.writestr('bad.cbr',b'not a rar')
        with self.assertRaises(ValueError):transfer.unpack('2',bad,bad.name)
        self.assertTrue(bad.exists());self.assertFalse(bad.with_suffix('').exists())

    def test_unsafe_member_rejected_before_extraction(self):
        pack=self.root/'unsafe.zip'
        with zipfile.ZipFile(pack,'w') as z:z.writestr('../outside.cbz',self.body)
        with self.assertRaises(ValueError):transfer.unpack('1',pack,pack.name)
        self.assertFalse((self.root.parent/'outside.cbz').exists())

    def test_crc_failure_detected(self):
        data=bytearray(self.body);index=data.index(b'image fixture');data[index]^=1
        self.final.write_bytes(data)
        with self.assertRaises(ValueError):transfer.checked(self.final)


if __name__ == '__main__':
    unittest.main()
