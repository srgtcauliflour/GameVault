import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from vault import Vault,canonical
from ledger_sync import page,pull
from urllib.parse import urlsplit,parse_qs
class LedgerSyncTests(unittest.TestCase):
    def test_resume_and_append(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=Vault(p/'a');b=Vault(p/'b')
            def add(i):
                f=p/str(i);f.write_bytes(bytes([i]))
                a.add(f,dict(title=str(i),platform='Test',region='USA',revision='0'),'authorized')
            def fetch(url,path,limit):
                q=parse_qs(urlsplit(path).query)
                return canonical(page(a,int(q['after'][0]),q.get('epoch',[''])[0]))
            add(1);add(2)
            with patch('ledger_sync.MAX_ROWS',1):
                self.assertEqual(pull(b,'http://test','peer',fetch,budget=1),1)
                b=Vault(p/'b')
                self.assertEqual(pull(b,'http://test','peer',fetch),1)
                self.assertEqual(pull(b,'http://test','peer',fetch),0)
                add(3)
                self.assertEqual(pull(b,'http://test','peer',fetch),1)
                self.assertEqual(a.records(),b.records())
