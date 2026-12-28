import unittest,tempfile
from pathlib import Path
from identification import identify,fingerprint_blocks
from verified_fingerprints import verify
from vault import Vault
from unittest.mock import patch
class StreamingTests(unittest.TestCase):
    def test_split_headers(self):
        data=bytearray(65536);data[0x8001:0x8006]=b'CD001'
        expected=fingerprint_blocks([data])
        self.assertEqual(fingerprint_blocks(data[i:i+137] for i in range(0,len(data),137)),expected)
        self.assertIn('ISO 9660 disc image',expected['format_candidates'])
    def test_no_restore(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);v=Vault(p/'vault');src=p/'rom';src.write_bytes(b'example'*200000)
            r=v.add(src,dict(title='Demo',platform='Test',region='Unknown',revision='Unknown'),'authorized')
            with patch.object(v,'restore',side_effect=AssertionError('must not restore')):
                self.assertEqual(verify(v,r),identify(src))
