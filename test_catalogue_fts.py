import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from vault import Vault
from catalogue_index import search,rebuild
from catalogue_search import search as baseline
class TrigramTests(unittest.TestCase):
    def test_literal_queries_and_rebuild(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault')
            for i,title in enumerate(['Pokémon LeafGreen','Alpha "Beta"','Alpha OR Beta','Straße','100%_Game']):
                src=p/str(i);src.write_bytes(bytes([i+1]))
                v.add(src,dict(title=title,platform='Test',region='USA',revision='0'),'authorized')
            for q in ('leaf','MON','"Beta"','OR Beta','strasse','%_G','a','missing',''):
                self.assertEqual(search(v,q=q),baseline(v.records(),q=q))
            rebuild(v)
            self.assertEqual(search(v,q='leaf'),baseline(v.records(),q='leaf'))
            with patch('catalogue_index.fts_ready',return_value=False):
                self.assertEqual(search(v,q='leaf'),baseline(v.records(),q='leaf'))
