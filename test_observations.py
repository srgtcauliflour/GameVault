import tempfile,time,unittest
from pathlib import Path
from vault import Vault,H
from auth import key
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from observations import sign,verify,remember,history
class ObservationTests(unittest.TestCase):
    def test_signed_history(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(Path(d)/'a');w=Vault(Path(d)/'b');now=int(time.time())
            fp=H(key(v).public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
            r=dict(started=now,time=now,active=10,segments=1,replicas=5,verified_at_target=0,ledger='a'*64,eligible_evidence=False)
            e=sign(v,r)
            self.assertRaises(ValueError,verify,e,[])
            remember(w,e,[fp]);remember(w,e,[fp]);self.assertEqual(len(history(w)),1)
            altered=sign(v,dict(r,active=11))
            self.assertRaises(ValueError,remember,w,altered,[fp])
            e['report']['active']=1000
            self.assertRaises(ValueError,verify,e,[fp])
