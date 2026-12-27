import tempfile,unittest
from pathlib import Path
from vault import Vault
from downloads import reconstruct
class DownloadTests(unittest.TestCase):
    def test_local_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'demo';p.write_bytes(b'abc');v=Vault(Path(d)/'node')
            r=v.add(p,dict(title='Demo',platform='Homebrew',region='World',revision='1'),'authorized')
            with reconstruct(v,r) as out:self.assertEqual(out.read(),b'abc')
            (v.chunks/r['file']['chunks'][0]).unlink()
            with self.assertRaises(ValueError):reconstruct(v,r)
