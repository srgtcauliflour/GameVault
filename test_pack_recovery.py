import tempfile,threading,unittest
from vault import Vault,H
from packed_store import PackedStore,HEADER
from pack_recovery import recover,reset_checkpoints
class PackRecoveryTests(unittest.TestCase):
    def test_resume_and_corrupt_record(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);p=PackedStore(v);stop=threading.Event()
            for b in (b'abc',b'xyz',b'end'):p.put(H(b),b)
            with p.path(0).open('r+b') as f:
                f.seek(HEADER.size);f.write(b'bad')
            with p.path(0).open('ab') as f:f.write(b'tail')
            with v.conn() as c:c.execute('DELETE FROM packed_segments')
            reset_checkpoints(p)
            self.assertEqual(recover(p,stop,1)['corrupt'],1)
            p=PackedStore(Vault(d))
            self.assertEqual(recover(p,stop,1)['recovered'],1)
            self.assertEqual(p.get(H(b'xyz')),b'xyz')
            self.assertEqual(recover(p,stop,4)['blocked'],1)
            self.assertEqual(p.get(H(b'end')),b'end')
            with self.assertRaises(FileNotFoundError):p.get(H(b'abc'))
            stop.set();self.assertEqual(recover(p,stop)['checked'],0)
