import tempfile,unittest
from pathlib import Path
from vault import Vault
from transfer_sessions import begin,authorize,checkpoint,close
class TransferSessionsTests(unittest.TestCase):
    def test_drain_and_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'v');src=p/'rom';src.write_bytes(b'example')
            r=v.add(src,dict(title='Demo',platform='Test',region='Unknown',revision='Unknown'),'authorized')
            policy=dict(epoch=1,version='1.0.0',published=10,deadline=20,drain_until=30)
            peer='a'*64;old='0.9.0';new='1.0.0'
            token=begin(v,peer,r['id'],policy,new,old,19)
            self.assertTrue(authorize(Vault(v.root),token,peer,r['id'],policy,new,old,20))
            self.assertFalse(authorize(v,token,'b'*64,r['id'],policy,new,old,20))
            with self.assertRaises(ValueError):begin(v,peer,r['id'],policy,new,old,20)
            self.assertFalse(authorize(v,token,peer,r['id'],policy,new,old,30))
            self.assertFalse(authorize(v,token,peer,r['id'],policy,new,new,31))
            self.assertTrue(checkpoint(v,r)['complete'])
            h=r['file']['chunks'][0];(v.chunks/h).write_bytes(b'corrupt')
            self.assertEqual(checkpoint(v,r)['missing_bytes'],7)
            v.put(h,b'example')
            self.assertTrue(checkpoint(v,r)['complete'])
            fresh=begin(v,peer,r['id'],policy,new,new,31)
            self.assertTrue(close(v,fresh,peer))
            self.assertFalse(authorize(v,fresh,peer,r['id'],policy,new,new,31))
