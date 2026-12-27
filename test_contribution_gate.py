import json,tempfile,threading,unittest
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from vault import Vault,server
from policy import MIN_STORAGE

class GateTests(unittest.TestCase):
    def test_gate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'demo';p.write_bytes(b'abc')
            v=Vault(Path(d)/'node',MIN_STORAGE)
            r=v.add(p,dict(title='Demo',platform='Homebrew',region='World',revision='1'),'authorized')
            h=r['file']['chunks'][0]
            (v.chunks/h).unlink()
            with server(v,'127.0.0.1',0,contribution_gate=True) as s:
                t=threading.Thread(target=s.serve_forever);t.start()
                try:
                    base='http://127.0.0.1:'+str(s.server_address[1])
                    with urlopen(base+'/api/contribution',timeout=5) as f:self.assertFalse(json.load(f)['eligible'])
                    with self.assertRaises(HTTPError) as e:urlopen(base+'/download/'+r['id'],timeout=5)
                    self.assertEqual(e.exception.code,403);e.exception.close()
                    v.put(h,b'abc')
                    with urlopen(base+'/api/contribution',timeout=5) as f:self.assertTrue(json.load(f)['eligible'])
                    with urlopen(base+'/download/'+r['id'],timeout=5) as f:self.assertEqual(f.read(),b'abc')
                finally:s.shutdown();t.join()
