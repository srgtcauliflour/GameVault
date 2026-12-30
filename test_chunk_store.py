import tempfile,unittest
from pathlib import Path
from vault import Vault,H
from chunk_inventory import refresh
class ChunkStoreTests(unittest.TestCase):
    def test_sharded_write_and_flat_read(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);h=H(b'abc');j=H(b'xyz')
            v.put(h,b'abc')
            self.assertEqual(v.chunks/h,Path(d)/'chunks'/h[:2]/h[2:4]/h)
            self.assertEqual(v.get(h),b'abc')
            (Path(d)/'chunks'/j).write_bytes(b'xyz')
            self.assertEqual(v.get(j),b'xyz')
            self.assertEqual(refresh(v)['held'],{h:3,j:3})
