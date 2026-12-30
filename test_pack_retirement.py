import tempfile,threading,unittest
from vault import Vault,H
from packed_store import PackedStore
from pack_compaction import compact
from pack_retirement import retire
class RetirementTests(unittest.TestCase):
    def test_quarantine(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));h=H(b'abc');p.put(h,b'abc')
            stop=threading.Event();compact(p,0,stop)
            q=retire(p,0,stop)
            self.assertTrue(q.exists());self.assertFalse(p.path(0).exists())
            self.assertEqual(p.get(h),b'abc')
