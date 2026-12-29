import tempfile,unittest,hashlib
from urllib.parse import urlsplit,parse_qs
from vault import Vault,canonical
from reconcile_scheduler import sign,verify,tick
class SchedulerTests(unittest.TestCase):
    def test_signed_round_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            a=Vault(d+'/a');b=Vault(d+'/b')
            p=sign(a,'summary','','a'*64)
            pin=hashlib.sha256(bytes.fromhex(p['public_key'])).hexdigest()
            self.assertEqual(verify(p,'summary','','a'*64,pin)['count'],0)
            with self.assertRaises(ValueError):verify(p,'summary','','b'*64,pin)
            calls=[]
            def fetch(url,path,limit):
                calls.append(path);u=urlsplit(path);q=parse_qs(u.query)
                return canonical(sign(a,u.path.rsplit('-',1)[1],q.get('prefix',[''])[0],q['nonce'][0]))
            tick(b,'https://peer',fetch,pin,now=100)
            self.assertEqual(len(calls),1)
            tick(Vault(d+'/b'),'https://peer',fetch,pin,now=101)
            self.assertEqual(len(calls),1)
            tick(b,'https://peer',fetch,pin,now=3700)
            self.assertEqual(len(calls),2)
