import tempfile,random,unittest,threading
from pathlib import Path
from vault import Vault,server,digest
from manifests import segments
from repair import manifest_sizes,audit
from downloads import reconstruct
from network import cycle
from archive import stage,verify
class Integration(unittest.TestCase):
    def test_mixed_network_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=Vault(p/'a');b=Vault(p/'b')
            data=random.Random(29).randbytes(2*1024*1024);src=p/'source';src.write_bytes(data)
            game=dict(title='Synthetic',platform='Test',region='USA',revision='1')
            old=a.add(src,game,'authorized',False)
            src.write_bytes(b'insert'+data);game=dict(game,revision='2')
            new=a.add(src,game,'authorized',True)
            self.assertEqual((old['version'],new['version']),(1,2))
            self.assertEqual(sum(n for h,n in segments(new)),len(data)+6)
            s=server(a,'127.0.0.1',0);t=threading.Thread(target=s.serve_forever);t.start()
            try:
                result=cycle(b,['http://127.0.0.1:'+str(s.server_port)],2)
                self.assertFalse(result['errors']);self.assertFalse(result['failed'])
                self.assertEqual(manifest_sizes(a),manifest_sizes(b))
                self.assertFalse(audit(b)['absent'])
                for r,expected in ((old,data),(new,b'insert'+data)):
                    b.restore(r,p/'restored');self.assertEqual((p/'restored').read_bytes(),expected)
                    with reconstruct(b,r) as f:self.assertEqual(f.read(),expected)
                stage(b,p/'archive');self.assertTrue(verify(p/'archive')['complete'])
                h=segments(new)[0][0];(b.chunks/h).write_bytes(b'bad')
                cycle(b,['http://127.0.0.1:'+str(s.server_port)],2)
                self.assertFalse(audit(b)['corrupt'])
            finally:s.shutdown();t.join();s.server_close()
            invalid=dict(new,file=dict(new['file'],lengths=[1]*len(new['file']['chunks'])))
            invalid['id']=digest({k:v for k,v in invalid.items() if k!='id'})
            with self.assertRaises(ValueError):b.accept(invalid)
