import tempfile,unittest
from unittest.mock import patch
from vault import Vault,H
from repair import repair_corrupt
from chunk_inventory import refresh
class CachedRepairTests(unittest.TestCase):
    def test_targeted_repair_skips_healthy_and_checks_bad(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);h=H(b'abc');j=H(b'xyz')
            v.put(h,b'abc');v.put(j,b'xyz')
            refresh(v)
            (v.chunks/j).write_bytes(b'bad!')
            held=refresh(v,budget=0)['held']
            with patch.object(v,'get',wraps=v.get) as read, patch('repair.fetch',return_value=b'xyz'):
                result=repair_corrupt(v,['peer'],held=held,sizes={h:3,j:3})
                self.assertEqual(result['repaired'],[j])
                self.assertNotIn(unittest.mock.call(h),read.call_args_list)
            self.assertEqual(v.get(j),b'xyz')
