import tempfile,threading,unittest
from pathlib import Path
from vault import Vault,server
from network import cycle
class NetworkTests(unittest.TestCase):
    def test_http_replication_and_repair(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=Vault(root/'a');b=Vault(root/'b',3)
            p=root/'demo';p.write_bytes(b'abc')
            r=a.add(p,dict(title='Demo',platform='Homebrew',region='World',revision='1'),'authorized')
            h=r['file']['chunks'][0]
            with server(a,'127.0.0.1',0) as s:
                t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
                try:
                    url='http://127.0.0.1:'+str(s.server_port)
                    self.assertEqual(cycle(b,[url],2)['fetched'],[h])
                    self.assertEqual(b.get(h),b'abc')
                    self.assertEqual(cycle(b,[url],2)['deficits'],{})
                    (b.chunks/h).write_bytes(b'')
                    self.assertEqual(cycle(b,[url],2)['repaired'],[h])
                finally:s.shutdown();t.join()
