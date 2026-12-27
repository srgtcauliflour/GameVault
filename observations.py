"""Signed, portable local observations. Signatures authenticate authors, not claims."""
import argparse,json,time
from vault import Vault,canonical,H,valid_hash
from auth import key
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
DOMAIN=b'GameVault/observation/v1\x00'
MAX=8192
RETENTION=35*86400
def sign(v,report):
    k=key(v);body=dict(version=1,public_key=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),report=report)
    return dict(body,signature=k.sign(DOMAIN+canonical(body)).hex())
def verify(envelope,trusted,now=None):
    now=int(time.time() if now is None else now)
    if not isinstance(envelope,dict) or set(envelope)!={'version','public_key','report','signature'} or envelope['version']!=1 or len(canonical(envelope))>MAX:raise ValueError('invalid envelope')
    pub=bytes.fromhex(envelope['public_key']);fp=H(pub)
    if fp not in trusted:raise ValueError('untrusted observer')
    body={k:v for k,v in envelope.items() if k!='signature'}
    try:Ed25519PublicKey.from_public_bytes(pub).verify(bytes.fromhex(envelope['signature']),DOMAIN+canonical(body))
    except InvalidSignature as e:raise ValueError('invalid signature') from e
    r=envelope['report']
    if not isinstance(r,dict) or not valid_hash(r.get('ledger')):raise ValueError('invalid report')
    for k in ('started','time','active','segments','replicas','verified_at_target'):
        if type(r.get(k)) is not int or r[k]<0:raise ValueError('invalid report field')
    if not now-RETENTION<=r['started']<=r['time']<=now+60 or r['verified_at_target']>r['segments'] or r['replicas']<1:raise ValueError('invalid report bounds')
    if r.get('eligible_evidence') is not False:raise ValueError('local evidence only')
    return fp,r
def remember(v,envelope,trusted,now=None):
    now=int(time.time() if now is None else now);fp,r=verify(envelope,trusted,now)
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS observations(fp TEXT, stamp INTEGER, body TEXT, PRIMARY KEY(fp,stamp))')
        c.execute('DELETE FROM observations WHERE stamp<?',(now-RETENTION,))
        old=c.execute('SELECT body FROM observations WHERE fp=? AND stamp=?',(fp,r['time'])).fetchone()
        body=canonical(envelope).decode()
        if old and old[0]!=body:raise ValueError('conflicting observation')
        c.execute('INSERT OR IGNORE INTO observations VALUES (?,?,?)',(fp,r['time'],body))
        c.execute('DELETE FROM observations WHERE rowid IN (SELECT rowid FROM observations ORDER BY stamp DESC,fp LIMIT -1 OFFSET 20000)')
    return fp
def history(v,limit=100):
    if not 1<=limit<=1000:raise ValueError('limit')
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS observations(fp TEXT, stamp INTEGER, body TEXT, PRIMARY KEY(fp,stamp))')
        return [json.loads(r[0]) for r in c.execute('SELECT body FROM observations WHERE stamp>=? ORDER BY stamp DESC,fp LIMIT ?',(int(time.time())-RETENTION,limit))]
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',default='data');p.add_argument('--trusted',required=True,help='JSON list of trusted observer fingerprints');p.add_argument('--import-report');p.add_argument('--pins');a=p.parse_args()
    v=Vault(a.root)
    with open(a.trusted) as fp:trusted=json.load(fp)
    if not isinstance(trusted,list) or not all(map(valid_hash,trusted)):p.error('invalid trusted observers')
    if a.pins:
        from participation import observe
        with open(a.pins) as fp:pins=json.load(fp)
        envelope=sign(v,observe(v,pins));remember(v,envelope,trusted)
    if a.import_report:
        with open(a.import_report) as fp:envelope=json.load(fp)
        remember(v,envelope,trusted)
    print(json.dumps(history(v),indent=2))
