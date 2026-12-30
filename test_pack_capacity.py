import tempfile,unittest
from vault import Vault,H
from packed_store import PackedStore,HEADER
from pack_capacity import inspect,candidates
class PackCapacityTests(unittest.TestCase):
    def test_physical_quota_and_abandoned_tail(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d,2*(HEADER.size+3)))
            p.put(H(b'abc'),b'abc')
            p.put(H(b'abc'),b'abc')
            self.assertEqual(inspect(p)['logical'],3)
            with p.path(0).open('ab') as f:f.write(b'x')
            self.assertEqual(inspect(p)['unindexed_estimate'],1)
            self.assertEqual(len(candidates(p)),1)
            with self.assertRaises(ValueError):p.put(H(b'xyz'),b'xyz')
            self.assertEqual(p.get(H(b'abc')),b'abc')
