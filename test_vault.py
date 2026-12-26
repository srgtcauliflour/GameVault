import tempfile,unittest
from pathlib import Path
from vault import Vault
class VaultTests(unittest.TestCase):
 def test_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'file';p.write_bytes(b'abc');v=Vault(Path(d)/'a')
   g=dict(title='A',platform='Demo',region='World',revision='1')
   r=v.add(p,g,'authorized');self.assertEqual(r,v.add(p,g,'authorized'))
   v.restore(r,Path(d)/'out');self.assertEqual((Path(d)/'out').read_bytes(),b'abc')
   self.assertEqual(v.export(Path(d)/'mirror'),[])
   h=r['file']['chunks'][0];(v.chunks/h).write_bytes(b'bad')
   with self.assertRaises(ValueError):v.get(h)
 def test_quota(self):
  with tempfile.TemporaryDirectory() as d:
   from vault import H
   with self.assertRaises(ValueError):Vault(d,1).put(H(b'ab'),b'ab')
 def test_branches(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=[Vault(Path(d)/x) for x in 'ab'];p=Path(d)/'file';p.write_bytes(b'a');g=dict(title='A',platform='Demo',region='World',revision='1');r=a.add(p,g,'authorized');g=dict(g,title='B');s=b.add(p,g,'authorized');a.accept(s);b.accept(r);self.assertEqual(a.heads(),b.heads());self.assertEqual(len(a.heads()),2)
