import tempfile,unittest
from pathlib import Path
from vault import Vault
from catalogue_index import search,rebuild
from catalogue_search import search as baseline
class IndexTests(unittest.TestCase):
    def test_persistence_and_rebuild(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault')
            for i,(title,region) in enumerate([('Alpha','USA'),('alpha','Japan'),('Beta','USA')]):
                src=p/str(i);src.write_bytes(bytes([i+1]))
                v.add(src,dict(title=title,platform='Test',region=region,revision='0'),'authorized')
            for kwargs in ({},{'region':'Japan'},{'limit':1,'page':2},{'q':'ALPHA'},{'sort':'size'}):
                self.assertEqual(search(v,**kwargs),baseline(v.records(),**kwargs))
            v=Vault(p/'vault')
            self.assertEqual(search(v)['total'],2)
            with v.conn() as c:c.execute('DELETE FROM catalogue_idx')
            self.assertEqual(search(v)['total'],2)
            rebuild(v)
            self.assertEqual(search(v),baseline(v.records()))
