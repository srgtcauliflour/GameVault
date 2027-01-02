import tempfile,unittest
from unittest.mock import patch
from packed_vault import PackedVault
from pack_append_recovery import inspect
from vault import H

class AppendRecoveryTests(unittest.TestCase):
    def test_failed_directory_sync_retains_intent(self):
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d);h=H(b'abc')
            with patch('packed_store.sync_directory',side_effect=OSError('injected')):
                with self.assertRaises(OSError):v.put(h,b'abc')
            v=PackedVault(d)
            rows=inspect(v.backend.store)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['status'],'recoverable')
            v.put(H(b'xyz'),b'xyz')
            self.assertEqual(v.get(H(b'xyz')),b'xyz')
            self.assertEqual(inspect(v.backend.store),rows)
            self.assertEqual(v.backend.store.path(rows[0]['pack']).stat().st_size,39)
