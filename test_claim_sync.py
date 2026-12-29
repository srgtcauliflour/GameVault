import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from vault import Vault
from community_claims import sign,accept,page
from claim_sync import ClaimSync
class SyncTests(unittest.TestCase):
    def test_pull_and_wrap(self):
        with tempfile.TemporaryDirectory() as d:
            a=Vault(Path(d)/'a');b=Vault(Path(d)/'b')
            claim=sign(a,'a'*64,7,'Demo','Test');accept(a,claim)
            sync=ClaimSync()
            def fetch(url,path,limit):
                return json.dumps(page(a,path.split('after=')[1])).encode()
            with patch('claim_sync.fetch',side_effect=fetch) as f:
                self.assertEqual(sync.cycle(b,['http://peer'],0)['pages'],0)
                self.assertEqual(f.call_count,0)
                self.assertEqual(sync.cycle(b,['http://peer'])['added'],1)
                self.assertEqual(sync.cycle(b,['http://peer'])['duplicates'],1)
                accept(a,sign(a,'b'*64,8,'Other','Test'))
                self.assertEqual(sync.cycle(b,['http://peer'])['added'],1)
            with patch('claim_sync.fetch',return_value=b'{"claims":[],"next":"bad"}'):
                self.assertEqual(sync.cycle(b,['http://peer'])['errors'],1)
