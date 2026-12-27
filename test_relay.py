import threading,time,unittest,tempfile
from relay import Broker,allowed
from relay_agent import respond
from vault import Vault,H
class RelayTests(unittest.TestCase):
    def test_broker(self):
        b=Broker(timeout=2);out=[]
        t=threading.Thread(target=lambda:out.append(b.request('a','/api/records')));t.start()
        try:
            job=None
            for _ in range(100):
                job=b.poll('a')
                if job:break
                time.sleep(.01)
            self.assertIsNotNone(job)
            self.assertFalse(b.complete('b',job['id'],200,b'[]'))
            self.assertTrue(b.complete('a',job['id'],200,b'[]'))
        finally:t.join()
        self.assertEqual(out,[(200,b'[]')])
    def test_allowlist(self):
        self.assertFalse(allowed('/download/anything'))
        self.assertFalse(allowed('/chunks/../secret'))
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);h=H(b'demo');v.put(h,b'demo')
            self.assertEqual(respond(v,'/chunks/'+h),b'demo')
            with self.assertRaises(ValueError):respond(v,'/etc/passwd')

class RateTests(unittest.TestCase):
    def test_refill_and_burst(self):
        from relay import RateLimit
        t=[0];b=RateLimit(2,4,lambda:t[0])
        self.assertTrue(b.take(4));self.assertFalse(b.take())
        t[0]=1;self.assertTrue(b.take(2));self.assertFalse(b.take())
        t[0]=100;self.assertFalse(b.take(5));self.assertTrue(b.take(4))
