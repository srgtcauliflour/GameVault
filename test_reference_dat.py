import tempfile,unittest
from pathlib import Path
from reference_dat import load,validate
from identification import identify,match
class DatTests(unittest.TestCase):
    def test_import_and_match(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);rom=p/'rom';rom.write_bytes(b'example');f=identify(rom)
            dat=p/'ref.dat';dat.write_text('<datafile><header><name>Local test</name></header><game name="Demo"><rom name="demo.bin" size="7" sha1="'+f['sha1']+'"/></game></datafile>')
            refs=load(dat);self.assertEqual(len(refs),1)
            self.assertEqual(match(f,refs)['status'],'reference-match')
            self.assertEqual(refs[0]['source']['name'],'Local test')
            dat.write_text('<!DOCTYPE datafile [<!ENTITY x "bad">]><datafile/>')
            with self.assertRaises(ValueError):load(dat)
            with self.assertRaises(ValueError):validate(dict(size=7,sha1='bad'))
