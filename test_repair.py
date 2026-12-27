import tempfile,unittest,threading
from pathlib import Path
from vault import Vault,server
from network import cycle
from repair import audit
class RepairTests(unittest.TestCase):
    def test_full_quota_and_offline_replacement(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=Vault(root/'a');b=Vault(root/'b',3);c=Vault(root/'c',3)
            p=root/'demo';p.write_bytes(b'abc')
            r=a.add(p,dict(title='Demo',platform='Homebrew',region='World',revision='1'),'authorized')
            h=r['file']['chunks'][0]
            with server(a,'127.0.0.1',0) as s:
                t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
                try:
                    url='http://127.0.0.1:'+str(s.server_port)
                    cycle(b,[url],2)
                    (b.chunks/h).write_bytes(b'xyz')
                    self.assertEqual(audit(b)['corrupt'],[h])
                    self.assertEqual(cycle(b,[url],2)['repaired'],[h])
                    self.assertEqual(b.get(h),b'abc')
                finally:s.shutdown();t.join()
            with server(b,'127.0.0.1',0) as s:
                t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
                try:
                    result=cycle(c,['http://127.0.0.1:'+str(s.server_port)],2)
                    self.assertEqual(result['fetched'],[h])
                    self.assertEqual(result['deficits'],{})
                    self.assertEqual(c.get(h),b'abc')
                finally:s.shutdown();t.join()
