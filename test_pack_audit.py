import tempfile,threading,unittest
from vault import Vault,H
from packed_store import PackedStore,HEADER
from pack_audit import step
from locking import storage_lock
class PackedAuditTests(unittest.TestCase):
    def test_resume_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));p.put(H(b'abc'),b'abc');p.put(H(b'xyz'),b'xyz')
            with p.path(0).open('r+b') as f:f.seek(HEADER.size);f.write(b'bad')
            stop=threading.Event()
            a=step(p,stop,1);p=PackedStore(Vault(d));b=step(p,stop,1)
            self.assertEqual(a['checked']+b['checked'],2)
            self.assertEqual(a['corrupt']+b['corrupt'],1)
            self.assertEqual(step(p,stop,1)['checked'],0)
            stop.set();self.assertEqual(step(p,stop,1)['checked'],0)
    def test_lock_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            p=PackedStore(Vault(d));p.put(H(b'abc'),b'abc')
            with storage_lock(p.v.root/'packs.lock'):
                self.assertTrue(step(p,threading.Event(),1)['busy'])
