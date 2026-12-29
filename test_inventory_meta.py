import tempfile,unittest,hashlib
from urllib.parse import urlsplit,parse_qs
from vault import Vault,H,canonical
from chunk_inventory import refresh
from inventory_exchange import advertise,sign,remote_inventory
class MetadataTests(unittest.TestCase):
    def test_unchanged_peer_only_requests_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            a=Vault(d+'/a');b=Vault(d+'/b');h=H(b'abc')
            a.put(h,b'abc');refresh(a)
            proof=advertise(a,'a'*64)
            pin=hashlib.sha256(bytes.fromhex(proof['public_key'])).hexdigest()
            calls=[]
            def fetch(url,path,limit):
                u=urlsplit(path);q=parse_qs(u.query);calls.append(u.path)
                nonce=q['nonce'][0]
                return canonical(advertise(a,nonce) if u.path.endswith('inventory-meta') else sign(a,nonce,q.get('epoch',[''])[0],int(q['after'][0])))
            self.assertEqual(remote_inventory(b,'https://peer',pin,fetch)['held'],{h:3})
            calls.clear()
            self.assertEqual(remote_inventory(Vault(d+'/b'),'https://peer',pin,fetch)['held'],{h:3})
            self.assertEqual(calls,['/api/inventory-meta'])
