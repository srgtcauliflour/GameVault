import tempfile,unittest
from pathlib import Path
from vault import Vault
from community_claims import sign,accept
from community_catalogue import project_claims
from verified_fingerprints import verify
class CatalogueClaimsTests(unittest.TestCase):
    def test_conflicts_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault');other=Vault(p/'other')
            src=p/'rom';src.write_bytes(b'example')
            r=v.add(src,dict(title='Original',platform='Test',region='Unknown',revision='Unknown'),'authorized')
            h=r['file']['sha256']
            for node,title,platform,size in [(v,'Demo','Test',7),(other,'demo','test',7),(v,'Alternative','Other',7),(other,'Wrong size','Test',8)]:
                accept(v,sign(node,h,size,title,platform))
            result=project_claims(v,v.records())[h]['7']
            self.assertEqual(result['candidate_count'],2)
            self.assertTrue(result['metadata_disagreement'])
            self.assertEqual(sorted(c['signer_count'] for c in result['candidates']),[1,2])
            self.assertIsNone(result['selected'])
            self.assertFalse(result['binary_fingerprint_verified'])
            verify(v,r)
            self.assertTrue(project_claims(v,v.records())[h]['7']['binary_fingerprint_verified'])
            self.assertEqual(v.records()[0]['game']['title'],'Original')
