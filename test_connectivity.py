import tempfile,unittest
from vault import Vault
from directory import announce,remember,verify
from connectivity import RetryPool,trusted_endpoints
class ConnectivityTests(unittest.TestCase):
    def test_retry(self):
        t=[0];p=RetryPool(clock=lambda:t[0])
        self.assertEqual(p.ready(['a','b']),['a','b'])
        p.update(['a','b'],['b']);self.assertEqual(p.ready(['a','b']),['b'])
        t[0]=5;self.assertEqual(p.ready(['a','b']),['a','b'])
        p.update(['a'],['a']);self.assertEqual(p.ready(['a']),['a'])
    def test_trusted_identity(self):
        with tempfile.TemporaryDirectory() as d:
            from pathlib import Path
            v=Vault(Path(d)/'v');a=Vault(Path(d)/'a');b=Vault(Path(d)/'b')
            ad=announce(a,'https://new.example');remember(v,ad);remember(v,announce(b,'https://unknown.example'))
            pins={'https://old.example':verify(ad)}
            self.assertEqual(trusted_endpoints(v,pins),pins)
            self.assertEqual(trusted_endpoints(v,pins,True),dict(pins,**{'https://new.example':verify(ad)}))
