import unittest,json
from discovery import Registry,MAGIC
class DiscoveryTests(unittest.TestCase):
    def test_expiry_and_validation(self):
        now=[0];r=Registry('a'*32,ttl=90,clock=lambda:now[0])
        def packet(i,p):return json.dumps(dict(protocol=MAGIC,id=i,port=p)).encode()
        self.assertFalse(r.ingest(packet('a'*32,8080),'192.168.1.2'))
        self.assertFalse(r.ingest(packet('b'*32,0),'192.168.1.2'))
        self.assertFalse(r.ingest(b'[]','192.168.1.2'))
        self.assertTrue(r.ingest(packet('b'*32,8080),'192.168.1.2'))
        self.assertEqual(r.urls(),['http://192.168.1.2:8080'])
        now[0]=89;self.assertTrue(r.ingest(packet('b'*32,8081),'192.168.1.2'))
        now[0]=90;self.assertEqual(r.urls(),['http://192.168.1.2:8081'])
        now[0]=179;self.assertEqual(r.urls(),[])
