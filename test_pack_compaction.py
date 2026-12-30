import tempfile,threading,unittest
from vault import Vault,H
from packed_store import PackedStore,HEADER
from pack_compaction import compact
class PackCompactionTests(unittest.TestCase):
    def test_copy_preserves_unindexed_and_original(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);p=PackedStore(v);a,b=H(b'abc'),H(b'xyz')
            p.put(a,b'abc');p.put(b,b'xyz')
            with v.conn() as c:c.execute('DELETE FROM packed_segments WHERE hash=?',(b,))
            result=compact(p,0,threading.Event())
            self.assertFalse(result['retired'])
            self.assertTrue(p.path(0).exists())
            self.assertEqual(p.get(a),b'abc')
            self.assertEqual(p.get(b),b'xyz')
            with v.conn() as c:self.assertEqual(c.execute('SELECT DISTINCT pack FROM packed_segments').fetchall(),[(result['target'],)])
    def test_headroom(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d,HEADER.size+3));p.put(H(b'abc'),b'abc')
            with self.assertRaises(ValueError):compact(p,0,threading.Event())
            self.assertEqual(p.get(H(b'abc')),b'abc')
