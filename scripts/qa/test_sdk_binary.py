"""Binary dependency and unsigned DEX boundary regressions."""
import hashlib
import io
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sdk_binary as sdk
from module_sources import manifest
sys.path.insert(0,str(sdk.ROOT/'tools'))
import check


def archive(files):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,raw in files.items():z.writestr(name,raw)
    return buf.getvalue()


def rebind(raw, lock):
    return dict(lock,archive_size=len(raw),archive_sha256=sdk.digest(raw))


def dex_fixture(names):
    # A minimal table fixture for the header/class-descriptor verifier only.
    # Hosted D8 independently exercises actual DEX generation.
    n=len(names);so=112;to=so+4*n;co=to+4*n
    data=bytearray(co+32*n)
    data[:8]=b'dex\n035\0'
    for header,count,offset in ((56,n,so),(64,n,to),(96,n,co)):
        struct.pack_into('<II',data,header,count,offset)
    for i,name in enumerate(names):
        assert len(name)<128
        struct.pack_into('<I',data,so+4*i,len(data))
        struct.pack_into('<I',data,to+4*i,i)
        struct.pack_into('<I',data,co+32*i,i)
        data.extend(bytes((len(name),))+name+b'\0')
    struct.pack_into('<III',data,32,len(data),112,0x12345678)
    data[12:32]=hashlib.sha1(data[32:]).digest()
    struct.pack_into('<I',data,8,zlib.adler32(data[12:]))
    return data


class BinaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock=sdk.reviewed_lock()
        cls.raw=sdk.acquire(cls.lock)
        cls.data=sdk.verify_bytes(cls.raw,cls.lock)

    def test_exact_published_archive_and_materialization(self):
        self.assertEqual(set(self.data),sdk.member_inventory(self.lock['version']))
        with mock.patch.object(sdk,'acquire',return_value=self.raw),sdk.dependency() as (binary,lock):
            self.assertEqual(lock,self.lock)
            self.assertEqual(manifest('merlin',binary)['sdk_max'],lock['sdk_version'])
            self.assertEqual({p.relative_to(binary).as_posix() for p in binary.rglob('*') if p.is_file()},sdk.member_inventory(self.lock['version']))
            for name,raw in self.data.items():self.assertEqual((binary/name).read_bytes(),raw)
        self.assertFalse(binary.exists())

    def test_unsigned_receipt_replay_refuses_drift(self):
        identity={'source_sha':'a'*40,'source_tree':'b'*40}
        with mock.patch.object(sdk,'acquire',return_value=self.raw),sdk.dependency() as (binary,lock),tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            (out/'classes.dex').write_bytes(dex_fixture([b'Lcom/mikeyphw/hooklab/modules/merlin/Entrypoint;']))
            (out/'manifest.json').write_bytes(sdk.canonical(manifest('merlin',binary)))
            expected=check.receipt(out,lock,identity)
            (out/'receipt.json').write_bytes(sdk.canonical(expected))
            check.verify_materialized(out,binary,lock,identity)
            (out/'receipt.json').write_bytes(sdk.canonical(dict(expected,sdk_archive_sha256='0'*64)))
            with self.assertRaises(ValueError):check.verify_materialized(out,binary,lock,identity)
            (out/'receipt.json').write_bytes(sdk.canonical(expected))
            (out/'manifest.json').write_bytes(b'{}')
            with self.assertRaises(ValueError):check.verify_materialized(out,binary,lock,identity)

    def test_obtainx_receipt_refuses_merlin_manifest_even_when_rehashed(self):
        identity={'source_sha':'a'*40,'source_tree':'b'*40}
        with mock.patch.object(sdk,'acquire',return_value=self.raw),sdk.dependency() as (binary,lock),tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            (out/'classes.dex').write_bytes(dex_fixture([b'Lcom/mikeyphw/hooklab/modules/obtainx/Entrypoint;']))
            (out/'manifest.json').write_bytes(sdk.canonical(manifest('obtainx',binary)))
            (out/'receipt.json').write_bytes(sdk.canonical(check.receipt(out,lock,identity)))
            check.verify_materialized(out,binary,lock,identity,'obtainx')
            (out/'manifest.json').write_bytes(sdk.canonical(manifest('merlin',binary)))
            (out/'receipt.json').write_bytes(sdk.canonical(check.receipt(out,lock,identity)))
            with self.assertRaises(ValueError):check.verify_materialized(out,binary,lock,identity,'obtainx')

    def test_wrong_lock_and_archive_rejected(self):
        for k,v in {'source_sha':'0'*40,'source_tree':'0'*40,'version':'1.0.1','api':103,'sdk_version':2,
                    'archive_sha256':'0'*64,'inputs_sha256':'0'*64,'archive_size':len(self.raw)+1}.items():
            with self.subTest(k=k),self.assertRaises(ValueError):sdk.verify_bytes(self.raw,dict(self.lock,**{k:v}))
        with self.assertRaises(ValueError):sdk.verify_bytes(self.raw+b'x',self.lock)

    def test_rehashed_malformed_archive_rejected(self):
        for name in ('../escape','unknown.jar'):
            with self.subTest(name=name):
                raw=archive(dict(self.data,**{name:b'bad'}))
                with self.assertRaises(ValueError):sdk.verify_bytes(raw,rebind(raw,self.lock))
        files=dict(self.data);files.pop(sdk.JARS[1]);raw=archive(files)
        with self.assertRaises(ValueError):sdk.verify_bytes(raw,rebind(raw,self.lock))

    def test_rehashed_foreign_jar_rejected(self):
        files=dict(self.data);name=sdk.JARS[0];classes=sdk.jar_classes(files[name],'com/mikeyphw/hooklab/sdk/')
        classes['com/mikeyphw/hooklab/runtime/Forged.class']=next(iter(classes.values()))
        files[name]=archive(classes)
        manifest_data=sdk.strict(files[sdk.MANIFEST])
        manifest_data['files'][name]={'sha256':sdk.digest(files[name]),'size':len(files[name])}
        files[sdk.MANIFEST]=sdk.canonical(manifest_data)
        raw=archive(files)
        with self.assertRaises(ValueError):sdk.verify_bytes(raw,rebind(raw,self.lock))

    def test_redirect_rejects_untrusted_or_insecure_destinations(self):
        handler=sdk.ReleaseRedirect();request=sdk.urllib.request.Request('https://github.com/example')
        for url in ('http://github.com/example','https://evil.invalid/file','https://user@github.com/file'):
            with self.subTest(url=url),self.assertRaises(ValueError):
                handler.redirect_request(request,None,302,'',{},url)

    def test_offline_override_is_verified_not_trusted(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'archive';p.write_bytes(self.raw)
            with sdk.dependency(p) as (binary,lock):self.assertEqual(lock,self.lock)
            p.write_bytes(self.raw+b'tamper')
            with self.assertRaises(ValueError),sdk.dependency(p):pass


class DexBoundaryTests(unittest.TestCase):
    def test_only_module_classes_are_admitted(self):
        entry=b'Lcom/mikeyphw/hooklab/modules/merlin/Entrypoint;'
        good=[entry,b'Lcom/mikeyphw/hooklab/modules/merlin/DetectionTracker;']
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'classes.dex';p.write_bytes(dex_fixture(good));check.verify_dex(p)
            for names in ([good[1]],good+[entry],good+[b'Lcom/mikeyphw/hooklab/sdk/HookSdk;'],
                          good+[b'Lcom/mikeyphw/hooklab/runtime/pack/PackHookTransaction;']):
                with self.subTest(names=names),self.assertRaises(ValueError):
                    p.write_bytes(dex_fixture(names));check.verify_dex(p)

    def test_obtainx_namespace_and_receipt_are_not_interchangeable(self):
        obtainx=b'Lcom/mikeyphw/hooklab/modules/obtainx/Entrypoint;'
        merlin=b'Lcom/mikeyphw/hooklab/modules/merlin/Entrypoint;'
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'classes.dex'
            p.write_bytes(dex_fixture([obtainx,b'Lcom/mikeyphw/hooklab/modules/obtainx/SourcePolicy-IA;',
                b'Lcom/mikeyphw/hooklab/modules/obtainx/SourcePolicy-CC;']));check.verify_dex(p,'obtainx')
            for foreign in (b'Lcom/mikeyphw/hooklab/modules/merlin/SourcePolicy-IA;',
                            b'Lcom/mikeyphw/hooklab/modules/obtainx//SourcePolicy-IA;',
                            b'Lcom/mikeyphw/hooklab/modules/obtainx/SourcePolicy.IA;'):
                p.write_bytes(dex_fixture([obtainx,foreign]))
                with self.assertRaises(ValueError):check.verify_dex(p,'obtainx')
            p.write_bytes(dex_fixture([obtainx]));check.verify_dex(p,'obtainx')
            with self.assertRaises(ValueError):check.verify_dex(p,'merlin')
            p.write_bytes(dex_fixture([obtainx,merlin]))
            with self.assertRaises(ValueError):check.verify_dex(p,'obtainx')
            p.write_bytes(dex_fixture([obtainx,b'Lcom/mikeyphw/hooklab/sdk/HookSdk;']))
            with self.assertRaises(ValueError):check.verify_dex(p,'obtainx')

    def test_receipt_binds_exact_binary_lock(self):
        lock=sdk.reviewed_lock()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);(out/'classes.dex').write_bytes(b'fixture');(out/'manifest.json').write_bytes(b'{}')
            identity={'source_sha':'a'*40,'source_tree':'b'*40}
            receipt=check.receipt(out,lock,identity)
            self.assertEqual(receipt['sdk_lock_sha256'],sdk.digest(sdk.canonical(lock)))
            self.assertEqual(receipt['sdk_archive_sha256'],lock['archive_sha256'])
            self.assertNotEqual(receipt,check.receipt(out,dict(lock,source_sha='c'*40),identity))


if __name__=='__main__':unittest.main()
