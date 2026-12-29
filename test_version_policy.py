import unittest
from version_policy import state,advance,verify,DOMAIN
from vault import canonical
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
class VersionTests(unittest.TestCase):
    def test_policy(self):
        b=dict(epoch=2,version='1.0.1',published=10,deadline=20,drain_until=30)
        keys=[Ed25519PrivateKey.generate() for _ in range(2)]
        sigs={k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex():k.sign(DOMAIN+canonical(b)).hex() for k in keys}
        self.assertEqual(verify(dict(body=b,signatures=sigs),set(sigs)),b)
        self.assertEqual(state(b,'1.0.0',19),'grace')
        self.assertEqual(state(b,'1.0.0',20,19),'draining')
        self.assertEqual(state(b,'1.0.0',20,20),'update-required')
        self.assertEqual(state(b,'1.0.0',30,19),'update-required')
        self.assertEqual(state(b,'1.0.1',30),'current')
        with self.assertRaises(ValueError):advance(b,dict(b,epoch=1))
        with self.assertRaises(ValueError):verify(dict(body=dict(b,deadline=21),signatures=sigs),set(sigs))
