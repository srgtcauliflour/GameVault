import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from vault import Vault,H
from transfer_client import TransferClient
class ClientTests(unittest.TestCase):
    def test_verified_chunk_and_close(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(Path(d)/'v')
            c=TransferClient(v,'https://example.invalid','a'*64,'b'*64)
            with patch('transfer_client.fetch',return_value=b'{}'),patch('transfer_client.check'),patch.object(c,'request',side_effect=[b'{"token":"'+b'c'*64+b'"}',b'abc',b'bad',b'{}']) as request:
                with c:
                    self.assertEqual(c.chunk(H(b'abc'),3),b'abc')
                    with self.assertRaises(ValueError):c.chunk(H(b'abc'),3)
                self.assertEqual(request.call_args_list[-1].args,('close',))
            with self.assertRaises(ValueError):TransferClient(v,'http://example.invalid','a'*64,'b'*64)
