import tempfile,unittest,copy
from pathlib import Path
from unittest.mock import patch
from vault import Vault
from community_claims import sign,accept,page
class ClaimsTests(unittest.TestCase):
    def test_exchange(self):
        with tempfile.TemporaryDirectory() as d:
            a=Vault(Path(d)/'a');b=Vault(Path(d)/'b')
            claim=sign(a,'a'*64,7,'Demo','Test')
            self.assertTrue(accept(a,claim))
            self.assertTrue(accept(b,page(a)['claims'][0]))
            self.assertFalse(accept(b,claim))
            bad=copy.deepcopy(claim);bad['body']['title']='Tampered'
            with self.assertRaises(ValueError):accept(b,bad)
            with patch('community_claims.MAX_CLAIMS',1):
                with self.assertRaises(ValueError):accept(b,sign(a,'b'*64,8,'Other','Test'))
            self.assertEqual(page(b)['claims'],[claim])
