import tempfile,threading,unittest
from unittest.mock import patch
from vault import Vault,H
from packed_backend import PackedBackend
from packed_store import HEADER
from pack_audit import step

class BackendTests(unittest.TestCase):
    def test_repair(self):
        with tempfile.TemporaryDirectory() as d:
            b=PackedBackend(Vault(d));h=H(b'abc');b.put(h,b'abc')
            with b.store.path(0).open('r+b') as f:f.seek(HEADER.size);f.write(b'bad')
            stop=threading.Event()
            self.assertEqual(step(b.store,stop)['corrupt'],1)
            self.assertEqual(b.repair(['bad'],lambda *args:b'bad',stop)['failed'],1)
            self.assertEqual(b.repair(['bad','good'],lambda peer,*args:b'abc' if peer=='good' else b'bad',stop)['repaired'],1)
            self.assertEqual(b.get(h),b'abc')
    def test_worker_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            b=PackedBackend(Vault(d));called=threading.Event()
            def audit(*args):
                called.set();return dict(checked=0)
            with patch('packed_worker.step',side_effect=audit):
                with b.audit_worker(.01) as worker:
                    self.assertTrue(called.wait(5))
                self.assertFalse(worker.thread.is_alive())
