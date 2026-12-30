import tempfile,unittest
from vault import Vault,H
from capacity import reserve
class CapacityTests(unittest.TestCase):
    def test_quota_and_dirty_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d,6)
            v.put(H(b'abc'),b'abc')
            reserve(v,0,3) # simulate interrupted reservation before publication
            v=Vault(d,6)
            v.put(H(b'xyz'),b'xyz')
            with self.assertRaises(ValueError):v.put(H(b'q'),b'q')
            with v.conn() as c:
                self.assertEqual(c.execute('SELECT used,dirty FROM capacity_state').fetchone(),(6,0))
