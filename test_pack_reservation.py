import tempfile,unittest
from packed_vault import PackedVault
from packed_store import HEADER
from pack_reservation import preflight,required_bytes
from locking import storage_lock
from vault import H

class ReservationTests(unittest.TestCase):
    def test_exact_capacity_and_existing_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d,2*(HEADER.size+3))
            v.put(H(b'abc'),b'abc')
            with storage_lock(v.root/'packs.lock'):
                self.assertEqual(preflight(v.backend.store,[3])['remaining'],0)
                with self.assertRaises(ValueError):preflight(v.backend.store,[4])
            self.assertEqual(v.get(H(b'abc')),b'abc')
    def test_invalid_sizes(self):
        for size in (0,-1,True,1024**2+1):
            with self.assertRaises(ValueError):required_bytes([size])
