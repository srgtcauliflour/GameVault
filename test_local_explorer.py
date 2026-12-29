import tempfile,unittest,json
from urllib.request import urlopen
from urllib.error import HTTPError
from vault import Vault
from local_explorer import LocalExplorer
class LocalExplorerTests(unittest.TestCase):
    def test_offline_catalogue(self):
        with tempfile.TemporaryDirectory() as d:
            e=LocalExplorer(Vault(d))
            try:
                with urlopen(e.url+'api/explorer-mode',timeout=5) as r:self.assertTrue(json.load(r)['catalogue_only'])
                with urlopen(e.url+'api/catalogue/search',timeout=5) as r:self.assertEqual(json.load(r)['total'],0)
                for path in ('api/records','api/health','download/'+'a'*64,'chunks/'+'a'*64):
                    with self.assertRaises(HTTPError) as cm:urlopen(e.url+path,timeout=5)
                    self.assertEqual(cm.exception.code,404)
            finally:e.close()
