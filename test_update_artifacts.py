import io,tempfile,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from vault import canonical
from update_artifacts import DOMAIN,verify,stage
class ArtifactTests(unittest.TestCase):
    def test_signed_staging_and_rejection(self):
        data=b'example update';policy=dict(epoch=2,version='1.0.0')
        b=dict(**policy,artifacts={'linux-x86_64':dict(url='https://github.com/srgtcauliflour/GameVault/releases/download/v1.0.0/package',sha256=hashlib.sha256(data).hexdigest(),size=len(data))})
        keys=[Ed25519PrivateKey.generate() for _ in range(2)]
        def envelope():
            return dict(body=b,signatures={k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex():k.sign(DOMAIN+canonical(b)).hex() for k in keys})
        e=envelope();trusted=set(e['signatures'])
        self.assertEqual(verify(e,policy,trusted),b)
        with self.assertRaises(ValueError):verify(e,dict(epoch=3,version='1.0.0'),trusted)
        with self.assertRaises(ValueError):verify(e,policy,{next(iter(trusted))})
        with tempfile.TemporaryDirectory() as d:
            with patch('update_artifacts.urllib.request.build_opener') as opener:
                opener.return_value.open.return_value=io.BytesIO(b'bad')
                with self.assertRaises(ValueError):stage(e,policy,trusted,'linux-x86_64',d)
                self.assertEqual(list(Path(d).iterdir()),[])
                opener.return_value.open.return_value=io.BytesIO(data)
                p=stage(e,policy,trusted,'linux-x86_64',d)
                self.assertEqual(p.read_bytes(),data)
                opener.reset_mock()
                self.assertEqual(stage(e,policy,trusted,'linux-x86_64',d),p)
                opener.assert_not_called()
                p.write_bytes(b'corrupt')
                opener.return_value.open.return_value=io.BytesIO(data)
                self.assertEqual(stage(e,policy,trusted,'linux-x86_64',d).read_bytes(),data)
        b['artifacts']['linux-x86_64']['url']='http://example.invalid/package'
        with self.assertRaises(ValueError):verify(envelope(),policy,trusted)
