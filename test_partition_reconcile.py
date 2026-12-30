import tempfile,threading,unittest
from vault import Vault,H
from chunk_inventory import page
from partition_reconcile import step
class PartitionTests(unittest.TestCase):
    def test_discovery_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);h=H(b'abc');p=v.chunks/h
            p.parent.mkdir(parents=True);p.write_bytes(b'abc')
            with v.conn() as c:
                c.execute('CREATE TABLE partition_cursor(slot INTEGER PRIMARY KEY,next INTEGER NOT NULL)')
                c.execute('INSERT INTO partition_cursor VALUES (1,?)',(int(h[:4],16),))
            stop=threading.Event()
            self.assertEqual(step(v,stop,1),1)
            self.assertEqual(page(v)['rows'],[[1,h,3]])
            v=Vault(d)
            with v.conn() as c:self.assertEqual(c.execute('SELECT next FROM partition_cursor').fetchone()[0],(int(h[:4],16)+1)%65536)
            stop.set();self.assertEqual(step(v,stop,1),0)
