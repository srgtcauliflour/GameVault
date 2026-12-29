import tempfile,unittest
from pathlib import Path
from vault import Vault
from ledger_merkle import summary
class MerkleTests(unittest.TestCase):
    def test_incremental_and_rebuild(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault')
            empty=summary(v,'')
            for i in range(3):
                f=p/str(i);f.write_bytes(bytes([i]))
                v.add(f,dict(title=str(i),platform='Test',region='USA',revision='0'),'authorized')
                root=summary(v,'')
                self.assertEqual(root['count'],i+1)
                self.assertEqual(root,summary(v,''))
            self.assertNotEqual(empty,root)
            with v.conn() as c:
                c.execute('DROP TRIGGER merkle_insert')
                c.execute('DROP TRIGGER merkle_delete')
                c.execute('DELETE FROM merkle_cache')
            self.assertEqual(root,summary(v,''))
