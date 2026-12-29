import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch,MagicMock
from vault import Vault,CHUNK
from downloads import reconstruct
from transfer_client import SegmentPool
class RecoveryTests(unittest.TestCase):
    def test_interrupted_reconstruction_reuses_verified_chunk(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);source=Vault(p/'source');target=Vault(p/'target')
            data=b'a'*CHUNK+b'b'*CHUNK;src=p/'rom';src.write_bytes(data)
            r=source.add(src,dict(title='Demo',platform='Test',region='Unknown',revision='Unknown'),'authorized',content_defined=False)
            target.accept(r);a,b=r['file']['chunks'];url='https://example.invalid'
            inventory=dict(id='remote',free=0,held={a:CHUNK,b:CHUNK})
            with patch('downloads.fetch',return_value=b'{}'),patch('downloads.verify_inventory',return_value=('pin',inventory)),patch('transfer_client.TransferClient') as cls:
                client=cls.return_value.__enter__.return_value
                client.chunk.side_effect=[source.get(a),OSError('interrupted')]
                with self.assertRaises(ValueError):reconstruct(target,r,{url:'a'*64},authenticated=True)
                self.assertEqual(target.get(a),source.get(a))
                target=Vault(target.root)
                client.chunk.reset_mock();client.chunk.side_effect=[source.get(b)]
                with reconstruct(target,r,{url:'a'*64},authenticated=True) as stream:self.assertEqual(stream.read(),data)
                client.chunk.assert_called_once_with(b,CHUNK)
    def test_pool_eviction(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'v');hs=[]
            for i in range(3):
                src=p/str(i);src.write_bytes(bytes([i]))
                r=v.add(src,dict(title=str(i),platform='Test',region='Unknown',revision='Unknown'),'authorized')
                hs.append(r['file']['chunks'][0])
            with patch('transfer_client.TransferClient') as cls:
                clients=[MagicMock() for _ in hs]
                for c in clients:c.__enter__.return_value=c
                cls.side_effect=clients
                pool=SegmentPool(v,{'url':'a'*64},max_sessions=2)
                try:
                    for h in hs:pool.get('url',h,1)
                    self.assertEqual(len(pool.clients),2)
                    clients[0].__exit__.assert_called_once()
                finally:pool.close()
                self.assertEqual(len(pool.clients),0)
