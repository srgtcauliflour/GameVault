import tempfile,threading,unittest
from vault import Vault,H
from packed_store import PackedStore
from pack_compaction import compact
from pack_retirement import retire,reconcile
class RetirementTests(unittest.TestCase):
    def test_quarantine(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();compact(p,0,stop)
            q=retire(p,0,stop)
            self.assertTrue(q.exists());self.assertFalse(p.path(0).exists())
            self.assertEqual(p.get(h),b'abc')

    def test_interrupted_rename_and_collision(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();compact(p,0,stop);q=retire(p,0,stop)
            self.assertTrue(p.occupied(0))
            with p.v.conn() as c:c.execute("UPDATE pack_retirement SET status='prepared' WHERE pack=0")
            p=PackedStore(Vault(d))
            self.assertEqual(p.recovery['restored'],1)
            self.assertTrue(p.path(0).exists());self.assertFalse(q.exists())
            self.assertEqual(p.get(h),b'abc')
            self.assertEqual(reconcile(p)['restored'],0)

    def test_sequence_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d))
            with p.v.conn() as c:a=p.allocate(c,100)
            p=PackedStore(Vault(d))
            with p.v.conn() as c:b=p.allocate(c)
            self.assertEqual((a,b),(100,101))
