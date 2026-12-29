import tempfile,unittest
from vault import Vault,H
from chunk_inventory import refresh,page,validate
class InventoryJournalTests(unittest.TestCase):
    def test_add_corrupt_repair(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);b=b'abc';h=H(b)
            v.put(h,b);refresh(v)
            p=page(v);self.assertEqual(p['rows'],[[1,h,3]])
            self.assertEqual(validate(p,'',0),1)
            refresh(v);self.assertEqual(page(v,p['epoch'],1)['rows'],[])
            (v.chunks/h).write_bytes(b'bad');refresh(v)
            self.assertEqual(page(v,p['epoch'],1)['rows'],[[2,h,0]])
            v.put(h,b);refresh(v)
            self.assertEqual(page(Vault(d),p['epoch'],2)['rows'],[[3,h,3]])
