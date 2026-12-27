import unittest,tempfile
from pathlib import Path
from vault import Vault
from release_hints import classify
from reference_index import import_dat,catalogue_claims
class HintsTests(unittest.TestCase):
    def test_labels(self):
        h=classify('Example (USA, Europe) (Rev 1) (Proto) [PAL]')
        self.assertEqual(h['regions'],['Europe','USA'])
        self.assertEqual(h['revisions'],['rev 1'])
        self.assertEqual(h['release_types'],['proto'])
        self.assertEqual(h['video_standards'],['PAL'])
        self.assertEqual(classify('Example (Japan) [Translation]')['release_types'],['fan-translation'])
        self.assertEqual(classify('PAL Adventure')['video_standards'],[])
    def test_catalogue_claims(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault');src=p/'rom';src.write_bytes(b'example')
            r=v.add(src,dict(title='Original',platform='Test',region='Unknown',revision='Unknown'),'authorized')
            dat=p/'ref.dat';dat.write_text('<datafile><game name="Demo (USA)"><rom size="7" sha256="'+r['file']['sha256']+'"/></game></datafile>')
            import_dat(v,dat)
            result=catalogue_claims(v,v.records())[r['file']['sha256']]
            self.assertEqual(result['claims'][0]['hints']['regions'],['USA'])
            self.assertEqual(result['authenticity'],'unverified')
            self.assertEqual(v.records()[0]['game']['title'],'Original')
