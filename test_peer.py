import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from vault import Vault, canonical
from peer import reconcile
class PeerTests(unittest.TestCase):
    def test_multi_source_repair(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            a,b,c = [Vault(root/x) for x in 'abc']
            for node, name in [(a,'A'),(b,'B')]:
                p = root/(name+'.rom'); p.write_bytes(name.encode())
                node.add(p, dict(title=name,platform='Demo',region='World',revision='1'),'authorized')
            def fetch(peer,path,limit):
                node = {'a':a,'b':b}[peer]
                return canonical(node.records()) if path == '/api/records' else node.get(path.split('/')[-1])
            with patch('peer.fetch',side_effect=fetch):
                self.assertEqual(reconcile(c,['a','b'])['missing'],[])
                self.assertEqual(len(c.records()),2)
                h=c.records()[0]['file']['chunks'][0]
                (c.chunks/h).write_bytes(b'bad')
                self.assertEqual(reconcile(c,['a','b'])['missing'],[])
                c.get(h)
