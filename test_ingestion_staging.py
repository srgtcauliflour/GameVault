import tempfile,unittest
from pathlib import Path
from vault import Vault
class StagingTests(unittest.TestCase):
    def test_rejected_submission_leaves_no_chunks(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault',quota=100);src=p/'source';src.write_bytes(b'x'*200000)
            game=dict(title='Demo',platform='Test',region='USA',revision='1')
            for metadata,rights in ((game,'invalid'),(dict(game,title=''),'authorized'),(game,'authorized')):
                with self.assertRaises(ValueError):v.add(src,metadata,rights)
                self.assertEqual(list(v.chunks.iterdir()),[])
                self.assertEqual(v.records(),[])
