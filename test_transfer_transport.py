import tempfile,unittest,json,hashlib,threading,urllib.request
from pathlib import Path
from vault import Vault,canonical,server
from transfer_transport import sign
from version_negotiation import remember,VERSION
from version_policy import DOMAIN
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
class TransportTests(unittest.TestCase):
    def test_http_session(self):
        import time
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'server');client=Vault(p/'client');src=p/'rom';src.write_bytes(b'example')
            r=v.add(src,dict(title='Demo',platform='Test',region='Unknown',revision='Unknown'),'authorized')
            now=int(time.time());b=dict(epoch=1,version=VERSION,published=now-10,deadline=now+100,drain_until=now+200)
            keys=[Ed25519PrivateKey.generate() for _ in range(2)]
            e=dict(body=b,signatures={k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex():k.sign(DOMAIN+canonical(b)).hex() for k in keys})
            trusted=set(e['signatures']);remember(v,e,trusted)
            req=sign(client,'begin',r['id'])
            pin=hashlib.sha256(bytes.fromhex(req['body']['public_key'])).hexdigest()
            with server(v,'127.0.0.1',0,pins={'client':pin},release_keys=trusted,enforce_version=True) as s:
                t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
                try:
                    def post(q):
                        with urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:'+str(s.server_port)+'/api/transfer',data=canonical(q)),timeout=5) as response:return response.read()
                    with self.assertRaises(urllib.error.HTTPError) as denied:
                        urllib.request.urlopen('http://127.0.0.1:'+str(s.server_port)+'/chunks/'+r['file']['chunks'][0],timeout=5)
                    self.assertEqual(denied.exception.code,403)
                    token=json.loads(post(req))['token']
                    with self.assertRaises(urllib.error.HTTPError):post(req)
                    self.assertEqual(post(sign(client,'chunk',r['id'],token,r['file']['chunks'][0])),b'example')
                    with self.assertRaises(urllib.error.HTTPError):post(sign(client,'chunk',r['id'],token,'0'*64))
                    post(sign(client,'close',r['id'],token))
                    with self.assertRaises(urllib.error.HTTPError):post(sign(client,'chunk',r['id'],token,r['file']['chunks'][0]))
                finally:s.shutdown();t.join()
