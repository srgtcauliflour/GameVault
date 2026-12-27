import io,random,unittest
from chunking import chunks,manifest,reconstruct,MAX
class ChunkingTests(unittest.TestCase):
    def test_roundtrip_and_shift(self):
        data=random.Random(29).randbytes(4*1024*1024);store={}
        a=manifest(io.BytesIO(data),store.__setitem__)
        b=manifest(io.BytesIO(b'inserted bytes'+data),store.__setitem__)
        self.assertTrue(set(p['sha256'] for p in a['segments']) & set(p['sha256'] for p in b['segments']))
        for m,expected in ((a,data),(b,b'inserted bytes'+data)):
            out=io.BytesIO();reconstruct(m,store.__getitem__,out);self.assertEqual(out.getvalue(),expected)
            self.assertTrue(all(0<p['size']<=MAX for p in m['segments']))
        store[a['segments'][0]['sha256']]=b'bad'
        with self.assertRaises(ValueError):reconstruct(a,store.__getitem__,io.BytesIO())
    def test_empty(self):
        m=manifest(io.BytesIO(),lambda h,b:None)
        reconstruct(m,lambda h:None,io.BytesIO())
        self.assertEqual(m['segments'],[])
