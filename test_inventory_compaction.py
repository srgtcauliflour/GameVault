import tempfile,unittest
from vault import Vault,H
from chunk_inventory import refresh,page,compact,validate
from inventory_exchange import apply,cached
class CompactionTests(unittest.TestCase):
    def test_epoch_reset_replaces_remote_cache(self):
        with tempfile.TemporaryDirectory() as d:
            a=Vault(d+'/a');b=Vault(d+'/b')
            h=H(b'abc');a.put(h,b'abc');refresh(a)
            first=page(a);apply(b,'peer',first,'',0)
            self.assertEqual(cached(b,'peer'),{h:3})
            (a.chunks/h).unlink();refresh(a)
            j=H(b'xyz');a.put(j,b'xyz');refresh(a)
            with a.conn() as c:
                c.execute('BEGIN IMMEDIATE')
                self.assertTrue(compact(c,1))
            second=page(a,first['epoch'],1)
            self.assertNotEqual(first['epoch'],second['epoch'])
            self.assertEqual(second['rows'],[[1,j,3]])
            self.assertEqual(validate(second,first['epoch'],1),1)
            apply(b,'peer',second,first['epoch'],1)
            self.assertEqual(cached(b,'peer'),{j:3})
