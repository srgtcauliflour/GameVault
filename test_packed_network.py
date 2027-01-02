import tempfile,threading,unittest,hashlib
from pathlib import Path
from vault import Vault,server
from packed_vault import PackedVault
from network import cycle
from policy import local_contribution,MIN_STORAGE
from auth import challenge
from inventory_exchange import advertise,verify_meta

class PackedNetworkTests(unittest.TestCase):
    def test_mixed_replication(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=Vault(root/'loose',MIN_STORAGE);b=PackedVault(root/'packed',MIN_STORAGE)
            src=root/'game';src.write_bytes(b'abc'*1000)
            game=dict(title='Demo',platform='Test',region='World',revision='1')
            record=a.add(src,game,'authorized')
            for source,target in ((a,b),(b,Vault(root/'third',MIN_STORAGE))):
                s=server(source,'127.0.0.1',0)
                t=threading.Thread(target=s.serve_forever);t.start()
                try:
                    result=cycle(target,['http://127.0.0.1:%d'%s.server_port],replicas=2,populate=True)
                    self.assertFalse(result['failed'],result)
                    target.restore(record,root/'restored')
                    self.assertEqual((root/'restored').read_bytes(),src.read_bytes())
                    self.assertTrue(local_contribution(target)['eligible'])
                finally:s.shutdown();s.server_close();t.join()
            nonce=challenge();proof=advertise(b,nonce)
            pin=hashlib.sha256(bytes.fromhex(proof['public_key'])).hexdigest()
            meta=verify_meta(proof,nonce,pin)
            self.assertEqual(meta['free'],b.inventory()['free'])
            self.assertGreater(meta['tip'],0)
