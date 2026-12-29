import tempfile,unittest
from vault import Vault
from reconcile_scheduler import tick
class RetryTests(unittest.TestCase):
    def test_failure_cooldown(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);calls=[]
            def fetch(*args):
                calls.append(args);raise OSError('offline')
            with self.assertRaises(OSError):tick(v,'http://peer',fetch,now=100)
            self.assertIsNone(tick(Vault(d),'http://peer',fetch,now=399))
            self.assertEqual(len(calls),1)
            with self.assertRaises(OSError):tick(v,'http://peer',fetch,now=400)
            self.assertEqual(len(calls),2)
