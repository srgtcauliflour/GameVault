import tempfile,unittest
from packed_vault import PackedVault
from packed_store import HEADER
from pack_scan import page
from vault import H

class ScanTests(unittest.TestCase):
    def test_pages_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d);a,b=H(b'abc'),H(b'xyz')
            v.put(a,b'abc');v.put(b,b'xyz')
            with v.backend.store.path(0).open('r+b') as f:
                f.seek(HEADER.size);f.write(b'bad')
            first=page(v.backend.store,budget=1)
            second=page(v.backend.store,first['after'],1)
            self.assertTrue(first['more']);self.assertFalse(second['more'])
            self.assertEqual(first['verified']|second['verified'],{b:3})
            self.assertEqual(first['corrupt']+second['corrupt'],[a])
    def test_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d)
            for budget in (0,4097,True):
                with self.assertRaises(ValueError):page(v.backend.store,budget=budget)
