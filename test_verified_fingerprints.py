import tempfile,unittest
from pathlib import Path
from vault import Vault
from verified_fingerprints import verify,cached
from reference_index import import_dat,catalogue_claims
class FingerprintTests(unittest.TestCase):
    def test_legacy_match_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault');src=p/'rom';src.write_bytes(b'example')
            r=v.add(src,dict(title='Demo',platform='Test',region='Unknown',revision='Unknown'),'authorized')
            f=verify(v,r);self.assertEqual(cached(Vault(p/'vault'),f['sha256'],7),f)
            dat=p/'ref.dat';dat.write_text('<datafile><game name="Demo (USA)"><rom size="7" sha1="'+f['sha1']+'"/></game></datafile>')
            import_dat(v,dat)
            result=catalogue_claims(v,v.records())[f['sha256']]
            self.assertEqual(result['claims'][0]['strength'],'legacy-hash')
            self.assertTrue(result['binary_fingerprint_verified'])
            (v.chunks/r['file']['chunks'][0]).write_bytes(b'bad')
            with self.assertRaises(ValueError):verify(v,r)
