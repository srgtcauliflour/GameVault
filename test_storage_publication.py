import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from vault import Vault,H
class PublicationTests(unittest.TestCase):
    def test_failed_replace_cleans_temp(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(Path(d)/'vault')
            with patch('vault.os.replace',side_effect=OSError('simulated failure')):
                with self.assertRaises(OSError):v.put(H(b'new'),b'new')
            self.assertEqual(list(v.chunks.iterdir()),[])
    def test_quota_preserves_existing(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(Path(d)/'vault',quota=3)
            v.put(H(b'old'),b'old')
            with self.assertRaises(ValueError):v.put(H(b'new'),b'new')
            self.assertEqual(v.get(H(b'old')),b'old')
