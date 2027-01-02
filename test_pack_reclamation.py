import tempfile,threading,unittest
from vault import Vault,H
from packed_store import PackedStore,HEADER
from pack_compaction import compact
from pack_retirement import retire
from pack_reclamation import preflight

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
