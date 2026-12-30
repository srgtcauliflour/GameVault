import tempfile,unittest
from vault import Vault,H
from chunk_inventory import page,refresh
class DirectInventoryTests(unittest.TestCase):
    def test_publication_and_reconciliation(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);h=H(b'abc')
            v.put(h,b'abc')
            first=page(v)
            self.assertEqual(first['rows'],[[1,h,3]])
            v.put(h,b'abc')
            self.assertEqual(page(v)['tip'],1)
            (v.chunks/h).unlink()
            refresh(v)
            self.assertEqual(page(v,first['epoch'],1)['rows'],[[2,h,0]])
            v.put(h,b'abc')
            self.assertEqual(page(v,first['epoch'],2)['rows'],[[3,h,3]])
