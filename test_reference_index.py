import tempfile,unittest
from pathlib import Path
from vault import Vault
from identification import identify
from reference_index import import_dat,lookup
class IndexTests(unittest.TestCase):
    def test_persistence_and_disagreement(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault');rom=p/'rom';rom.write_bytes(b'example');f=identify(rom)
            for title in ('Demo','Alternative'):
                dat=p/(title+'.dat')
                dat.write_text('<datafile><game name="'+title+'"><rom size="7" sha1="'+f['sha1']+'"/></game></datafile>')
                self.assertEqual(import_dat(v,dat)['added'],1)
                self.assertEqual(import_dat(v,dat)['added'],0)
            result=lookup(Vault(p/'vault'),f)
            self.assertEqual(len(result['matches']),2)
            self.assertTrue(result['metadata_disagreement'])
            self.assertEqual(result['authenticity'],'unverified')
            self.assertEqual(lookup(v,dict(f,size=8))['status'],'unknown')
