import tempfile,threading,unittest
from vault import Vault,H
from chunk_inventory import refresh,page
from storage_audit import scrub
class BatchedScrubTests(unittest.TestCase):
    def test_corruption_removal_and_cancellation(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);h=H(b'abc');v.put(h,b'abc');refresh(v)
            first=page(v)
            with v.conn() as c:c.execute('UPDATE storage_audit SET verified=0')
            (v.chunks/h).write_bytes(b'bad')
            stop=threading.Event();stop.set()
            self.assertEqual(scrub(v,stop),0)
            stop.clear()
            self.assertEqual(scrub(v,stop,batch=1),1)
            self.assertEqual(page(v,first['epoch'],first['tip'])['rows'],[[2,h,0]])
