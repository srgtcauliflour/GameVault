import tempfile,unittest,json
from pathlib import Path
from vault import Vault
from archive_stage import stage
class ArchiveStageTests(unittest.TestCase):
    def test_stage_reuse_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();v=Vault(root/'node');p=root/'demo.rom';p.write_bytes(b'abc')
            r=v.add(p,dict(title='Demo',platform='Test',region='World',revision='1'),'authorized')
            a=stage(v,root/'archive');self.assertTrue(a['ready']);self.assertEqual(a['verified_segments'],1)
            b=stage(v,root/'archive');self.assertEqual(sum(x['reused'] for x in b['partitions']),1)
            other=Vault(root/'other');other.accept(r)
            c=stage(other,root/'missing');self.assertFalse(c['ready']);self.assertEqual(c['missing'],r['file']['chunks'])
            self.assertFalse(json.loads((root/'missing'/'archive-set.json').read_text())['ready'])
            self.assertRaises(ValueError,stage,v,v.root/'archive')
