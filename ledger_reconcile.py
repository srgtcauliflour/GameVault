"""Bounded prefix-tree reconciliation over immutable record identifiers."""
import hashlib,json,re
from vault import canonical,valid_hash
HEX='0123456789abcdef'
def bounds(prefix):
    if not isinstance(prefix,str) or not re.fullmatch('[0-9a-f]{0,64}',prefix):raise ValueError('prefix')
    return prefix.ljust(64,'0'),prefix.ljust(64,'f')
def summary(v,prefix=''):
    lo,hi=bounds(prefix)
    h=hashlib.sha256(b'GameVault/record-set/v1\x00');count=0
    with v.conn() as c:
        for (rid,) in c.execute('SELECT id FROM records WHERE id BETWEEN ? AND ? ORDER BY id',(lo,hi)):
            h.update(bytes.fromhex(rid));count+=1
    return dict(prefix=prefix,count=count,digest=h.hexdigest())
def records(v,prefix):
    lo,hi=bounds(prefix)
    with v.conn() as c:
        rows=c.execute('SELECT body FROM records WHERE id BETWEEN ? AND ? ORDER BY id LIMIT 65',(lo,hi)).fetchall()
    if len(rows)>64:raise ValueError('split prefix')
    result=[];size=2
    for (body,) in rows:
        record=json.loads(body);size+=len(canonical(record))+1
        if size>8*1024*1024:raise ValueError('record response too large')
        result.append(record)
    return result
def compare(v,url,fetch,prefix='',budget=32,frontier=None):
    """Return differing prefixes; caller retains frontier for subsequent rounds."""
    if type(budget) is not int or not 1<=budget<=128:raise ValueError('budget')
    bounds(prefix);frontier=[prefix] if frontier is None else list(frontier);different=[];checked=0
    if len(frontier)>4096:raise ValueError('frontier limit')
    for p in frontier:bounds(p)
    while frontier and checked<budget:
        p=frontier.pop(0);local=summary(v,p)
        remote=json.loads(fetch(url,'/api/ledger-summary?prefix='+p,4096));checked+=1
        if not isinstance(remote,dict) or set(remote)!={'prefix','count','digest'} or remote['prefix']!=p or type(remote['count']) is not int or not 0<=remote['count']<=2**63-1 or not valid_hash(remote['digest']):raise ValueError('summary')
        if remote==local:continue
        if remote['count']<=64 or len(p)==64:different.append(p)
        else:frontier.extend(p+x for x in HEX)
        if len(frontier)>4096:raise ValueError('frontier limit')
    return dict(different=different,frontier=frontier,checked=checked)
def recover(v,url,fetch,prefixes):
    """Import valid records only; unresolved parents can be retried later."""
    if len(prefixes)>128:raise ValueError('prefix budget')
    pending={}
    for prefix in prefixes:
        bounds(prefix)
        rows=json.loads(fetch(url,'/api/ledger-prefix?prefix='+prefix,8*1024*1024))
        if not isinstance(rows,list) or len(rows)>64:raise ValueError('prefix records')
        for r in rows:
            if not isinstance(r,dict) or not valid_hash(r.get('id')) or not r['id'].startswith(prefix):raise ValueError('prefix record')
            pending[r['id']]=r
    accepted=0
    while pending:
        progress=False
        for rid,r in list(pending.items()):
            try:v.accept(r)
            except (ValueError,TypeError,KeyError,AttributeError):continue
            del pending[rid];accepted+=1;progress=True
        if not progress:break
    return dict(accepted=accepted,unresolved=sorted(pending))
