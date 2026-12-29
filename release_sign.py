"""Offline release manifest signing. Private seeds are supplied via environment, never committed."""
import argparse,os,json
from pathlib import Path
from vault import canonical
from update_artifacts import DOMAIN
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
def sign(envelope,seed):
    k=Ed25519PrivateKey.from_private_bytes(bytes.fromhex(seed))
    pub=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex()
    envelope['signatures'][pub]=k.sign(DOMAIN+canonical(envelope['body'])).hex()
    return envelope
def main():
    p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('output');a=p.parse_args()
    seed=os.environ.get('GAMEVAULT_RELEASE_SIGNING_KEY')
    if not seed:raise SystemExit('GAMEVAULT_RELEASE_SIGNING_KEY required')
    e=json.loads(Path(a.manifest).read_text(encoding='utf-8'))
    Path(a.output).write_bytes(canonical(sign(e,seed)))
if __name__=='__main__':main()
