import datetime,hashlib,ssl,tempfile,threading,time,unittest,urllib.error
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa,ed25519
from cryptography.x509.oid import NameOID
from vault import Vault,canonical,server,CHUNK
from auth import key
from packed_vault import PackedVault
from version_negotiation import remember,VERSION
from version_policy import DOMAIN
from transfer_client import TransferClient
def fingerprint(v):
    return hashlib.sha256(key(v).public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)).hexdigest()
class TLSRecoveryTests(unittest.TestCase):
    def test_real_tls_restart(self):
        self.exercise(Vault,Vault)
    def test_loose_to_packed_tls(self):
        self.exercise(Vault,PackedVault)
    def test_packed_to_loose_tls(self):
        self.exercise(PackedVault,Vault)
    def exercise(self,source_type,target_type):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);source=source_type(p/'source');target=target_type(p/'target')
            src=p/'rom';src.write_bytes(b'a'*CHUNK+b'b'*CHUNK)
            r=source.add(src,dict(title='Demo',platform='Test',region='Unknown',revision='Unknown'),'authorized',content_defined=False)
            target.accept(r)
            now=int(time.time());body=dict(epoch=1,version=VERSION,published=now-10,deadline=now+100,drain_until=now+200)
            keys=[ed25519.Ed25519PrivateKey.generate() for _ in range(2)]
            e=dict(body=body,signatures={k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex():k.sign(DOMAIN+canonical(body)).hex() for k in keys})
            trusted=set(e['signatures']);remember(source,e,trusted)
            k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
            name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')])
            dt=datetime.datetime.now(datetime.timezone.utc)
            cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key()).serial_number(x509.random_serial_number()).not_valid_before(dt-datetime.timedelta(days=1)).not_valid_after(dt+datetime.timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]),critical=False).add_extension(x509.BasicConstraints(ca=True,path_length=None),critical=True).sign(k,hashes.SHA256())
            cp=p/'cert.pem';kp=p/'key.pem'
            cp.write_bytes(cert.public_bytes(serialization.Encoding.PEM));kp.write_bytes(k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cp,kp)
            trust=ssl.create_default_context(cafile=str(cp))
            a,b=r['file']['chunks']
            with server(source,'127.0.0.1',0,pins={'client':fingerprint(target)},release_keys=trusted,enforce_version=True) as s:
                s.socket=ctx.wrap_socket(s.socket,server_side=True)
                t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
                url='https://localhost:'+str(s.server_port)
                try:
                    with TransferClient(target,url,fingerprint(source),r['id'],trust) as c:
                        target.put(a,c.chunk(a,CHUNK))
                        with self.assertRaises(urllib.error.HTTPError):c.chunk('0'*64,CHUNK)
                    target=target_type(target.root)
                    from transfer_sessions import checkpoint
                    self.assertEqual(checkpoint(target,r)['missing_segments'],1)
                    with TransferClient(target,url,fingerprint(source),r['id'],trust) as c:target.put(b,c.chunk(b,CHUNK))
                    self.assertTrue(checkpoint(target,r)['complete'])
                    out=p/'restored';target.restore(r,out);self.assertEqual(out.read_bytes(),src.read_bytes())
                    with self.assertRaises(ValueError):
                        with TransferClient(target,url,'0'*64,r['id'],trust):pass
                finally:s.shutdown();t.join()
