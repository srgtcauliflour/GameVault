import tempfile,unittest,hashlib
from pathlib import Path
from identification import identify,match
class IdentificationTests(unittest.TestCase):
    def test_fingerprint_and_claims(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'sample';data=b'NES\x1a'+bytes(1024);p.write_bytes(data)
            f=identify(p)
            self.assertEqual(f['sha256'],hashlib.sha256(data).hexdigest())
            self.assertEqual(f['format_candidates'],['NES iNES'])
            self.assertEqual(match(f,[])['status'],'unknown')
            ref=dict(size=len(data),sha256=f['sha256'],title='Synthetic')
            self.assertEqual(match(f,[ref])['matches'][0]['strength'],'sha256')
            self.assertEqual(match(f,[dict(ref,crc32='00000000')])['status'],'unknown')
            self.assertEqual(match(f,[dict(size=len(data),crc32=f['crc32'])])['matches'][0]['strength'],'crc-only')
            self.assertEqual(match(f,[ref])['authenticity'],'unverified')
