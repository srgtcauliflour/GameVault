import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from vault import Vault,canonical,H
from auth import sign_inventory,key
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from participation import observe
class ParticipationTests(unittest.TestCase):
    def test_duplicate_identity_and_verified_chunk(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);v=Vault(root/'local');peer=Vault(root/'remote');p=root/'demo.rom';p.write_bytes(b'demo')
            r=peer.add(p,dict(title='Demo',platform='Test',region='World',revision='1'),'authorized');v.accept(r)
            fp=H(key(peer).public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
            def fetch(url,path,limit):
                if path.startswith('/api/signed-inventory?nonce='):return canonical(sign_inventory(peer,path.split('=',1)[1]))
                return peer.get(path.split('/')[-1])
            with patch('participation.fetch',side_effect=fetch):
                s=observe(v,{'https://a.example':fp,'https://b.example':fp},budget=1,replicas=1)
            self.assertEqual(s['active'],1);self.assertEqual(s['verified_at_target'],1);self.assertFalse(s['eligible_evidence'])
    def test_empty_and_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);self.assertEqual(observe(v,{})['active'],0)
            self.assertRaises(ValueError,observe,v,{'http://example.com':'a'*64})
