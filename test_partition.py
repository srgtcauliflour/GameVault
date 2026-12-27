import tempfile,unittest,json
from pathlib import Path
from vault import Vault
from partition import partition,coverage
from mirror import recover
from unittest.mock import patch
class PartitionTests(unittest.TestCase):
    def test_partition_and_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);v=Vault(root/'node');p=root/'demo';p.write_bytes(b'abc')
            r=v.add(p,dict(title='Demo',platform='Homebrew',region='World',revision='1'),'authorized')
            h=r['file']['chunks'][0];dest=root/'mirror'
            a=partition(v,dest,h[:2]);self.assertEqual(a['written'],1)
            b=partition(v,dest,h[:2]);self.assertEqual(b['reused'],1)
            proof=json.loads((dest/'signed-manifest.json').read_bytes())
            self.assertTrue(coverage(v,[(proof,a['fingerprint'])])['catalogue_complete'])
            other=Vault(root/'other')
            with patch('mirror.fetch',lambda url,path,limit:(dest/path.lstrip('/')).read_bytes()):
                result=recover(other,{'https://example.org':a['fingerprint']},import_records=True)
            self.assertEqual(result['recovered'],[h])
            with self.assertRaises(ValueError):partition(v,dest,h[:2],2)
