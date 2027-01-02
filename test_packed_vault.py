import tempfile,unittest,threading,urllib.request
from pathlib import Path
from vault import Vault,H,server
from packed_vault import PackedVault

class PackedVaultTests(unittest.TestCase):
    def test_ingest_restore_and_http(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);v=PackedVault(root/'node')
            src=root/'game';src.write_bytes(b'abc'*1000)
            game=dict(title='Demo',platform='Test',region='World',revision='1')
            record=v.add(src,game,'authorized')
            self.assertEqual(v.add(src,game,'authorized'),record)
            v=PackedVault(root/'node')
            v.restore(record,root/'restored')
            self.assertEqual((root/'restored').read_bytes(),src.read_bytes())
            inv=v.inventory()
            self.assertEqual(sum(inv['held'].values()),3000)
            self.assertGreater(inv['physical'],3000)
            self.assertEqual(inv['free'],v.quota-inv['physical'])
            s=server(v,'127.0.0.1',0)
            t=threading.Thread(target=s.serve_forever);t.start()
            try:
                h=record['file']['chunks'][0]
                with urllib.request.urlopen('http://127.0.0.1:%d/chunks/%s'%(s.server_port,h),timeout=5) as f:
                    self.assertEqual(f.read(),src.read_bytes())
            finally:s.shutdown();s.server_close();t.join()
    def test_reject_loose_root(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);v.put(H(b'abc'),b'abc')
            with self.assertRaises(ValueError):PackedVault(d)
    def test_quota_rejects_framing_overhead(self):
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d,3)
            with self.assertRaises(ValueError):v.put(H(b'abc'),b'abc')
            self.assertEqual(v.inventory()['held'],{})

    def test_mode_and_journal(self):
        from chunk_inventory import refresh,page
        from placement import inventory
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d);h=H(b'abc');v.put(h,b'abc')
            with self.assertRaises(ValueError):Vault(d)
            self.assertEqual(inventory(v)['held'],{h:3})
            self.assertEqual(refresh(v)['held'],{h:3})
            self.assertEqual(page(v)['rows'][0][1:],[h,3])
            from packed_store import HEADER
            with v.backend.store.path(0).open('r+b') as f:
                f.seek(HEADER.size);f.write(b'bad')
            self.assertEqual(refresh(v)['held'],{})
            self.assertEqual(page(v)['rows'][-1][1:],[h,0])
    def test_batch_rejected_before_publication(self):
        from packed_store import HEADER
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);v=PackedVault(root/'node',1024**2+HEADER.size)
            src=root/'game';src.write_bytes(b'a'*(1024**2)+b'b')
            game=dict(title='Demo',platform='Test',region='World',revision='1')
            with self.assertRaises(ValueError):v.add(src,game,'authorized',False)
            self.assertEqual(v.inventory()['physical'],0)
            self.assertEqual(v.records(),[])

    def test_optional_inventory_cache(self):
        from unittest.mock import patch
        from packed_store import HEADER
        with tempfile.TemporaryDirectory() as d:
            v=PackedVault(d);h=H(b'abc');v.put(h,b'abc')
            self.assertEqual(v.inventory(60)['held'],{h:3})
            with patch.object(v.backend.store,'read_indexed',wraps=v.backend.store.read_indexed) as read:
                self.assertEqual(v.inventory(60)['held'],{h:3})
                read.assert_not_called()
                self.assertEqual(v.inventory()['held'],{h:3})
                self.assertEqual(read.call_count,1)
            with v.backend.store.path(0).open('r+b') as f:
                f.seek(HEADER.size);f.write(b'bad')
            self.assertEqual(v.inventory(60)['held'],{})
