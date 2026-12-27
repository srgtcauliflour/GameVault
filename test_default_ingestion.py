import tempfile,unittest
from pathlib import Path
from vault import Vault
class DefaultIngestion(unittest.TestCase):
    def test_default_and_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault');src=p/'source';src.write_bytes(b'example'*100000)
            game=dict(title='Demo',platform='Test',region='USA',revision='1')
            a=v.add(src,game,'authorized')
            self.assertEqual(a['version'],2)
            before=set(v.chunks.iterdir())
            self.assertEqual(v.add(src,game,'authorized'),a)
            b=v.add(src,dict(game,region='Europe'),'authorized')
            self.assertNotEqual(a['id'],b['id']);self.assertEqual(a['file'],b['file'])
            self.assertEqual(before,set(v.chunks.iterdir()))
            v.restore(b,p/'out');self.assertEqual(src.read_bytes(),(p/'out').read_bytes())
