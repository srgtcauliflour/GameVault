import tempfile,threading,unittest
from vault import Vault,H
from packed_store import PackedStore,HEADER
from pack_compaction import compact
from pack_retirement import retire
from pack_reclamation import preflight,prepare,purge

class ReclamationTests(unittest.TestCase):
    def test_preflight_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();target=compact(p,0,stop)['target']
            q=retire(p,0,stop)
            result=preflight(p,0,stop)
            self.assertEqual(result['reclaimable_bytes'],HEADER.size+3)
            self.assertFalse(result['deleted'])
            stop.set()
            with self.assertRaises(InterruptedError):preflight(p,0,stop)
            stop.clear()
            with p.path(target).open('r+b') as f:
                f.seek(HEADER.size);f.write(b'bad')
            with self.assertRaises(ValueError):preflight(p,0,stop)
            self.assertTrue(q.exists())

    def test_intent_restart(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();compact(p,0,stop);q=retire(p,0,stop)
            self.assertTrue(prepare(p,0,stop)['prepared'])
            p=PackedStore(Vault(d))
            self.assertEqual(p.purge_recovery,1)
            with p.v.conn() as c:
                self.assertEqual(c.execute('SELECT status FROM pack_purge_intent WHERE pack=0').fetchone()[0],'recheck')
            self.assertTrue(q.exists());self.assertEqual(p.get(h),b'abc')

    def test_reservation_without_database_state(self):
        from locking import storage_lock
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d))
            with storage_lock(p.v.root/'packs.lock'):
                marker=p.reserve_id(0)
            self.assertTrue(marker.is_file())
            with p.v.conn() as c:
                c.execute('DROP TABLE IF EXISTS pack_sequence')
                c.execute('DELETE FROM pack_purge_intent')
            p=PackedStore(Vault(d))
            self.assertTrue(p.occupied(0))
            h=H(b'abc');p.put(h,b'abc')
            self.assertFalse(p.path(0).exists())
            self.assertEqual(p.get(h),b'abc')
            self.assertTrue(marker.exists())

    def test_explicit_purge(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();compact(p,0,stop);q=retire(p,0,stop)
            prepare(p,0,stop)
            with self.assertRaises(ValueError):purge(p,0,stop)
            result=purge(p,0,stop,confirm=True)
            self.assertTrue(result['deleted']);self.assertFalse(q.exists())
            self.assertEqual(result['capacity']['physical'],HEADER.size+3)
            self.assertTrue(p.occupied(0));self.assertEqual(p.get(h),b'abc')

    def test_purge_rechecks_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();target=compact(p,0,stop)['target'];q=retire(p,0,stop)
            prepare(p,0,stop)
            with p.path(target).open('r+b') as f:
                f.seek(HEADER.size);f.write(b'bad')
            with self.assertRaises(ValueError):purge(p,0,stop,confirm=True)
            self.assertTrue(q.exists())

    def test_unlink_failure_requires_fresh_prepare(self):
        from unittest.mock import patch
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();compact(p,0,stop);q=retire(p,0,stop)
            prepare(p,0,stop)
            with patch.object(Path,'unlink',side_effect=OSError('injected')):
                with self.assertRaises(OSError):purge(p,0,stop,confirm=True)
            p=PackedStore(Vault(d))
            self.assertTrue(q.exists())
            with self.assertRaises(ValueError):purge(p,0,stop,confirm=True)
            prepare(p,0,stop)
            self.assertTrue(purge(p,0,stop,confirm=True)['deleted'])

    def test_failure_after_unlink_blocks_intent(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();compact(p,0,stop);q=retire(p,0,stop)
            prepare(p,0,stop)
            with patch('pack_reclamation.sync_directory',side_effect=OSError('injected')):
                with self.assertRaises(OSError):purge(p,0,stop,confirm=True)
            p=PackedStore(Vault(d))
            self.assertFalse(q.exists());self.assertTrue(p.occupied(0))
            self.assertEqual(p.get(h),b'abc')
            with p.v.conn() as c:
                self.assertEqual(c.execute('SELECT status FROM pack_purge_intent WHERE pack=0').fetchone()[0],'blocked')
