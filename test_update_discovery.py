import io,json,unittest
from unittest.mock import patch
from urllib.request import Request
from update_discovery import discover,target
from update_artifacts import ReleaseRedirect
class DiscoveryTests(unittest.TestCase):
    def test_platform_and_release_url(self):
        with patch('update_discovery.platform.system',return_value='Darwin'),patch('update_discovery.platform.machine',return_value='arm64'):
            self.assertEqual(target(),'macos-arm64')
            with patch('update_discovery.urllib.request.build_opener') as opener,patch('update_discovery.verify',return_value={'artifacts':{'macos-arm64':{'size':1}}}):
                opener.return_value.open.return_value=io.BytesIO(b'{}')
                _,a=discover({'version':'0.29e.4'},set())
                self.assertEqual(a,{'size':1})
                opener.return_value.open.assert_called_once_with('https://github.com/srgtcauliflour/GameVault/releases/download/v0.29e.4/update-manifest.json',timeout=20)
    def test_redirect_restrictions(self):
        h=ReleaseRedirect();r=Request('https://github.com/srgtcauliflour/GameVault/releases/download/v1/a')
        for u in ('http://release-assets.githubusercontent.com/a','https://evil.example/a','https://release-assets.githubusercontent.com.evil.example/a'):
            with self.assertRaises(ValueError):h.redirect_request(r,None,302,'',{},u)
        self.assertIsNotNone(h.redirect_request(r,None,302,'',{},'https://release-assets.githubusercontent.com/a'))
