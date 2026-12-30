import tempfile,unittest
from vault import Vault,H
from packed_store import PackedStore,HEADER
class PackedTests(unittest.TestCase):
    def test_independent_reads_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);p=PackedStore(v)
            a,b=H(b'abc'),H(b'xyz')
            p.put(a,b'abc');p.put(b,b'xyz');p.put(a,b'abc')
            self.assertEqual(len(list(p.root.glob('*.pack'))),1)
            self.assertEqual(p.path(0).stat().st_size,2*(HEADER.size+3))
            p=PackedStore(Vault(d))
            self.assertEqual(p.get(a),b'abc')
            with p.path(0).open('r+b') as f:f.seek(HEADER.size);f.write(b'bad')
            with self.assertRaises(ValueError):p.get(a)
            self.assertEqual(p.get(b),b'xyz')
            p.put(a,b'abc');self.assertEqual(p.get(a),b'abc')
    def test_interrupted_tail(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));a,b=H(b'abc'),H(b'xyz')
            p.put(a,b'abc')
            with p.path(0).open('ab') as f:f.write(b'interrupted')
            p.put(b,b'xyz')
            self.assertEqual(p.get(a),b'abc')
            self.assertEqual(p.get(b),b'xyz')
            self.assertTrue(p.path(1).exists())
