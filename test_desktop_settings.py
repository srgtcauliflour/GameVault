import tempfile,unittest
from pathlib import Path
from desktop_settings import defaults,save,load,command,statistics
from vault import Vault,H
class SettingsTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json';s=defaults();s['root']=d;s['quota']=2
            save(p,s);self.assertEqual(load(p),s)
            self.assertIn(str(2*1024**3),command(s))
            s['peers']='--host';self.assertRaises(ValueError,command,s)
    def test_secure_and_stats(self):
        with tempfile.TemporaryDirectory() as d:
            s=defaults();s['secure']=True
            self.assertRaises(ValueError,command,s)
            v=Vault(d);v.put(H(b'abc'),b'abc')
            self.assertEqual(statistics(v)['used'],3)

class FrozenCommandTests(unittest.TestCase):
    def test_frozen_dispatch(self):
        from unittest.mock import patch
        import sys
        from desktop_settings import command,defaults
        with patch.object(sys,'frozen',True,create=True):
            args=command(defaults())
        self.assertEqual(args[:2],[sys.executable,'--node'])
        self.assertIn('--root',args)
