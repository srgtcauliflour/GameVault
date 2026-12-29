import tempfile,unittest,hashlib
from vault import Vault,H,canonical
from chunk_inventory import refresh
from inventory_exchange import sign,verify,pull,cached
from urllib.parse import urlsplit,parse_qs
class ExchangeTests(unittest.TestCase):
    def test_signed_delta_restart(self):
        with tempfile.TemporaryDirectory() as d:
            a=Vault(d+'/a');b=Vault(d+'/b');h=H(b'abc')
            a.put(h,b'abc');refresh(a)
            p=sign(a,'a'*64,'',0)
            pin=hashlib.sha256(bytes.fromhex(p['public_key'])).hexdigest()
            with self.assertRaises(ValueError):verify(p,'b'*64,'',0,pin)
            def fetch(url,path,limit):
                q=parse_qs(urlsplit(path).query)
                return canonical(sign(a,q['nonce'][0],q.get('epoch',[''])[0],int(q['after'][0])))
            self.assertTrue(pull(b,'https://peer',pin,fetch))
            self.assertEqual(cached(b,pin),{h:3})
            (a.chunks/h).unlink();refresh(a)
            b=Vault(d+'/b')
            self.assertTrue(pull(b,'https://peer',pin,fetch))
            self.assertEqual(cached(b,pin),{})
