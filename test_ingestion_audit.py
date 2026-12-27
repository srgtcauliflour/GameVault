import tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from vault import Vault,H
from ingestion_audit import inspect
class IngestionAudit(unittest.TestCase):
    def test_concurrent_and_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault');src=p/'source';src.write_bytes(b'abc'*100000)
            game=dict(title='Demo',platform='Test',region='USA',revision='1')
            with ThreadPoolExecutor(max_workers=2) as pool:
                results=list(pool.map(lambda _:v.add(src,game,'authorized'),range(2)))
            self.assertEqual(results[0],results[1]);self.assertEqual(len(v.records()),1)
            h=H(b'orphan');v.put(h,b'orphan');(v.root/'ingest-interrupted').mkdir()
            report=inspect(v);self.assertEqual(report['unreferenced'],[h])
            self.assertEqual(report['interrupted_staging'],['ingest-interrupted'])
            self.assertEqual(v.get(h),b'orphan')
