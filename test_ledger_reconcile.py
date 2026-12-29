import tempfile,unittest
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from vault import Vault,canonical
from ledger_reconcile import summary,records,compare,recover
class ReconcileTests(unittest.TestCase):
    def test_missing_record_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=Vault(p/'a');b=Vault(p/'b')
            f=p/'game';f.write_bytes(b'abc')
            a.add(f,dict(title='Game',platform='Test',region='USA',revision='0'),'authorized')
            def fetch(url,path,limit):
                u=urlsplit(path);prefix=parse_qs(u.query).get('prefix',[''])[0]
                return canonical(summary(a,prefix) if u.path.endswith('summary') else records(a,prefix))
            result=compare(b,'http://test',fetch)
            self.assertEqual(result['different'],[''])
            self.assertEqual(recover(b,'http://test',fetch,result['different'])['unresolved'],[])
            self.assertEqual(summary(a),summary(b))
            self.assertEqual(compare(b,'http://test',fetch)['different'],[])
