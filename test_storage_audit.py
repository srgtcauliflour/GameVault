import tempfile,unittest
from unittest.mock import patch
from vault import Vault,H
from storage_audit import scan,SCRUB_AGE
class AuditTests(unittest.TestCase):
    def test_cache_scrub_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);h=H(b'abc');v.put(h,b'abc')
            self.assertEqual(scan(v,now=100)[0],{h:3})
            v=Vault(d)
            with patch.object(v,'get',wraps=v.get) as read:
                self.assertEqual(scan(v,now=101)[0],{h:3})
                read.assert_not_called()
                self.assertEqual(scan(v,now=100+SCRUB_AGE)[0],{h:3})
                read.assert_called_once_with(h)
            (v.chunks/h).write_bytes(b'bad!')
            self.assertEqual(scan(v,now=100+SCRUB_AGE+1)[0],{})
            v.put(h,b'abc')
            self.assertEqual(scan(v,now=100+SCRUB_AGE+2)[0],{h:3})
