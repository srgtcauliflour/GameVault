import tempfile,unittest
from vault import Vault,H
from placement import identity,inventory,plan
class PlacementTests(unittest.TestCase):
    def test_identity_and_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d,10);h=H(b'abc');v.put(h,b'abc')
            self.assertEqual(identity(v),identity(Vault(d)))
            self.assertEqual(inventory(v)['free'],7)
            self.assertEqual(inventory(v)['held'],{h:3})
            (v.chunks/h).write_bytes(b'bad')
            self.assertEqual(inventory(v)['held'],{})
    def test_capacity_and_repair(self):
        h=H(b'abc')
        nodes=[dict(id='a',free=0,held={h:3}),dict(id='b',free=3,held={}),dict(id='c',free=2,held={})]
        p=plan({h:3},nodes,2)
        self.assertEqual(p['assignments']['b'],[h])
        self.assertEqual(p['deficits'],{})
        self.assertEqual(p,plan({h:3},list(reversed(nodes)),2))
        self.assertEqual(plan({h:3},nodes[:1],2)['deficits'],{h:1})
