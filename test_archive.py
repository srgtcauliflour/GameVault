import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from vault import Vault
from archive import stage
from mirror import sign,verify,recover
from directory import announce,verify as verify_peer,remember,entries
import json,time
class ArchiveTests(unittest.TestCase):
    def test_signed_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=Vault(root/'a');b=Vault(root/'b',3);p=root/'demo';p.write_bytes(b'abc')
            r=a.add(p,dict(title='Demo',platform='Homebrew',region='World',revision='1'),'authorized')
            h=r['file']['chunks'][0];m=root/'mirror';stage(a,m);pin=sign(a,m)
            proof=json.loads((m/'signed-manifest.json').read_bytes())
            self.assertEqual(verify(proof,pin)['chunks'][h]['size'],3)
            with self.assertRaises(ValueError):verify(proof,'0'*64)
            def fetch(url,path,limit):return (m/path.lstrip('/')).read_bytes()
            with patch('mirror.fetch',fetch):
                result=recover(b,{'https://example.org':pin},import_records=True)
            self.assertEqual(result['recovered'],[h]);self.assertEqual(b.get(h),b'abc')
    def test_directory(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);ad=announce(v,'https://example.org')
            self.assertEqual(remember(v,ad),verify_peer(ad))
            self.assertEqual(entries(v),[ad])
            with self.assertRaises(ValueError):verify_peer(dict(ad,url='https://other.example'))
            with self.assertRaises(ValueError):verify_peer(ad,now=ad['expires'])
