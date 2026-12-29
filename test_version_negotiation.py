import tempfile,unittest,hashlib
from pathlib import Path
from vault import Vault,canonical
from auth import challenge
from version_negotiation import announce,check,remember,stored
from version_policy import DOMAIN
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
class NegotiationTests(unittest.TestCase):
    def test_persistence_and_challenge(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(Path(d)/'v')
            keys=[Ed25519PrivateKey.generate() for _ in range(2)]
            def envelope(epoch):
                b=dict(epoch=epoch,version='1.0.0',published=10,deadline=20,drain_until=30)
                return dict(body=b,signatures={k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex():k.sign(DOMAIN+canonical(b)).hex() for k in keys})
            e=envelope(2);trusted=set(e['signatures'])
            remember(v,e,trusted)
            self.assertEqual(stored(Vault(v.root)),e)
            with self.assertRaises(ValueError):remember(v,envelope(1),trusted)
            nonce=challenge();p=announce(v,nonce)
            fp=hashlib.sha256(bytes.fromhex(p['body']['public_key'])).hexdigest()
            self.assertEqual(check(p,nonce,fp)['policy'],e)
            with self.assertRaises(ValueError):check(p,challenge(),fp)
            with self.assertRaises(ValueError):check(p,nonce,'0'*64)
            p['body']['version']='9.9.9'
            with self.assertRaises(ValueError):check(p,nonce,fp)

    def test_admission(self):
        from unittest.mock import patch
        from version_negotiation import admission,VERSION
        with tempfile.TemporaryDirectory() as d:
            v=Vault(Path(d)/'v')
            keys=[Ed25519PrivateKey.generate() for _ in range(2)]
            b=dict(epoch=1,version=VERSION,published=10,deadline=20,drain_until=30)
            e=dict(body=b,signatures={k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex():k.sign(DOMAIN+canonical(b)).hex() for k in keys})
            trusted=set(e['signatures'])
            with patch('version_negotiation.observe',side_effect=lambda *a:{'old':{'version':'0.29e.1'},'new':{'version':VERSION},'bad':{'status':'unavailable-or-invalid'}}):
                self.assertEqual(admission(v,[],{},trusted,15)[0],[])
                remember(v,e,trusted)
                self.assertEqual(admission(v,[],{},trusted,15)[0],['old','new'])
                self.assertEqual(admission(v,[],{},trusted,20)[0],['new'])
