import tempfile,unittest,threading
from pathlib import Path
from vault import Vault,server
from auth import challenge,sign_inventory,verify_inventory
from health import inspect
class HealthTests(unittest.TestCase):
    def test_checked_vs_advertised(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=Vault(root/'a');b=Vault(root/'b')
            p=root/'demo';p.write_bytes(b'abc')
            r=a.add(p,dict(title='Demo',platform='Homebrew',region='World',revision='1'),'authorized')
            b.accept(r);h=r['file']['chunks'][0]
            n=challenge();fp,_=verify_inventory(sign_inventory(a,n),n)
            with server(a,'127.0.0.1',0) as s:
                t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
                try:
                    pins={'http://127.0.0.1:'+str(s.server_port):fp}
                    self.assertEqual(inspect(b,pins,0)['segments'][h],dict(advertised=1,checked=0))
                    self.assertEqual(inspect(b,pins,1)['segments'][h],dict(advertised=1,checked=1))
                    (a.chunks/h).write_bytes(b'bad')
                    self.assertEqual(inspect(b,pins,1)['games'][0]['unavailable'],1)
                finally:s.shutdown();t.join()
