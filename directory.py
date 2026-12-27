"""Signed peer advertisements, persistent candidates, explicit trust promotion."""
import argparse,json,time
from urllib.parse import urlsplit
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from vault import Vault,canonical,H
from auth import key
from peer import fetch
DOMAIN=b'GameVault/peer/v1\x00'
MAX=1024
TTL=3600

def endpoint(url):
    if not isinstance(url,str) or len(url)>512:raise ValueError('invalid endpoint')
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):raise ValueError('HTTPS origin required')
    if u.port is not None and not 1<=u.port<=65535:raise ValueError('invalid port')
    return url.rstrip('/')

def announce(v,url,now=None):
    now=int(time.time() if now is None else now);k=key(v)
    body=dict(url=endpoint(url),issued=now,expires=now+TTL,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex())
    return dict(body,signature=k.sign(DOMAIN+canonical(body)).hex())

def verify(ad,now=None):
    now=int(time.time() if now is None else now)
    if not isinstance(ad,dict) or set(ad)!={'url','issued','expires','public_key','signature'}:raise ValueError('invalid advertisement')
    endpoint(ad['url'])
    if type(ad['issued']) is not int or type(ad['expires']) is not int or not now- TTL<ad['issued']<=now+60 or not now<ad['expires']<=ad['issued']+TTL:raise ValueError('expired advertisement')
    pub=bytes.fromhex(ad['public_key']);body={k:v for k,v in ad.items() if k!='signature'}
    try:Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(ad['signature']),DOMAIN+canonical(body))
    except InvalidSignature as e:raise ValueError('invalid signature') from e
    return H(pub)

def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS peer_directory(fp TEXT PRIMARY KEY, issued INTEGER, expires INTEGER, body TEXT)')

def remember(v,ad):
    fp=verify(ad)
    with v.conn() as c:
        init(c);c.execute('DELETE FROM peer_directory WHERE expires<=?',(int(time.time()),))
        c.execute('INSERT INTO peer_directory VALUES (?,?,?,?) ON CONFLICT(fp) DO UPDATE SET issued=excluded.issued,expires=excluded.expires,body=excluded.body WHERE excluded.issued>peer_directory.issued',(fp,ad['issued'],ad['expires'],canonical(ad).decode()))
        c.execute('DELETE FROM peer_directory WHERE fp IN (SELECT fp FROM peer_directory ORDER BY issued DESC,fp LIMIT -1 OFFSET ?)',(MAX,))
    return fp

def entries(v):
    with v.conn() as c:
        init(c);rows=c.execute('SELECT body FROM peer_directory WHERE expires>? ORDER BY fp LIMIT ?',(int(time.time()),MAX)).fetchall()
    return [json.loads(r[0]) for r in rows]

def exchange(v,pins):
    from auth import challenge,verify_inventory
    errors=[];accepted=0
    for url,pin in sorted(pins.items()):
        try:
            endpoint(url);nonce=challenge()
            verify_inventory(json.loads(fetch(url,'/api/signed-inventory?nonce='+nonce,16*1024**2)),nonce,pin)
            ads=json.loads(fetch(url,'/api/peers',2*1024**2))
            if not isinstance(ads,list) or len(ads)>MAX:raise ValueError('invalid peer list')
            for ad in ads:
                try:remember(v,ad);accepted+=1
                except (ValueError,TypeError,KeyError,AttributeError):continue
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:errors.append(str(e))
    return dict(received=accepted,candidates=len(entries(v)),errors=errors)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--pins');a=p.parse_args();v=Vault(a.root)
    if a.pins:
        with open(a.pins) as fp:pins=json.load(fp)
        print(json.dumps(exchange(v,pins)))
    print(json.dumps([dict(fingerprint=verify(ad),url=ad['url'],expires=ad['expires']) for ad in entries(v)],indent=2))
