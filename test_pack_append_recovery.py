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
            rows=inspect(v.backend.store)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['status'],'recoverable')
            v.put(H(b'xyz'),b'xyz')
            self.assertEqual(v.get(H(b'xyz')),b'xyz')
            self.assertEqual(inspect(v.backend.store),rows)
            self.assertEqual(v.backend.store.path(rows[0]['pack']).stat().st_size,39)

    def test_reconcile_verified_frame(self):
        from pack_append_recovery import reconcile
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d);h=H(b'abc')
            with patch('packed_store.sync_directory',side_effect=OSError('injected')):
                with self.assertRaises(OSError):v.put(h,b'abc')
            v=PackedVault(d)
            self.assertEqual(v.backend.store.append_recovery['recovered'],1)
            self.assertEqual(v.get(h),b'abc')
            self.assertEqual(inspect(v.backend.store),[])
            self.assertEqual(reconcile(v.backend.store)['recovered'],0)
    def test_corrupt_frame_remains_blocked(self):
        from pack_append_recovery import reconcile
        from packed_store import HEADER
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d);h=H(b'abc')
            with patch('packed_store.sync_directory',side_effect=OSError('injected')):
                with self.assertRaises(OSError):v.put(h,b'abc')
            with v.backend.store.path(0).open('r+b') as f:
                f.seek(HEADER.size);f.write(b'bad')
            v=PackedVault(d)
            self.assertEqual(v.backend.store.append_recovery['blocked'],1)
            self.assertEqual(len(inspect(v.backend.store)),1)

    def test_cursor_advances_past_blocked_intents(self):
        from pack_append_recovery import reconcile
        from packed_store import HEADER
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d);store=v.backend.store
            h=H(b'abc')
            with v.conn() as c:
                c.execute('INSERT INTO pack_append_intent VALUES (?,?,?,?)',(0,0,H(b'bad'),3))
                c.execute('INSERT INTO pack_append_intent VALUES (?,?,?,?)',(1,0,h,3))
            store.path(1).write_bytes(HEADER.pack(bytes.fromhex(h),3)+b'abc')
            self.assertEqual(reconcile(store,budget=1)['blocked'],1)
            self.assertEqual(reconcile(store,budget=1)['recovered'],1)
            self.assertEqual(v.get(h),b'abc')
            self.assertEqual(reconcile(store,budget=1)['blocked'],1)
