import tempfile,unittest,hashlib
from vault import Vault
from ledger_proof import sign,verify
class LedgerProofTests(unittest.TestCase):
    def test_binding(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);nonce='a'*64;p=sign(v,nonce,0,'')
            pin=hashlib.sha256(bytes.fromhex(p['public_key'])).hexdigest()
            self.assertEqual(verify(p,nonce,0,'',pin),p['page'])
            for args in [('b'*64,0,'',pin),(nonce,1,'',pin),(nonce,0,'','c'*64)]:
                with self.assertRaises(ValueError):verify(p,*args)
            p['page']['tip']=1
            with self.assertRaises(ValueError):verify(p,nonce,0,'',pin)
