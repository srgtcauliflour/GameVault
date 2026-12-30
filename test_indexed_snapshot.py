import tempfile,unittest
from unittest.mock import patch
from vault import Vault,H
from chunk_inventory import snapshot,refresh
class IndexedSnapshotTests(unittest.TestCase):
    def test_write_through_and_expiry(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);refresh(v)
            h=H(b'abc');v.put(h,b'abc')
            with patch('chunk_inventory.refresh',side_effect=AssertionError('unexpected scan')):
                self.assertEqual(snapshot(v)['held'],{h:3})
            (v.chunks/h).unlink()
            self.assertEqual(snapshot(v,max_age=0)['held'],{})
