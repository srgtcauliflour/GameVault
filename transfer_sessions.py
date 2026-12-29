"""Local durable transfer sessions; caller must authenticate peer identity."""
import secrets,time
from vault import valid_hash
from manifests import segments
from version_policy import state
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS transfer_sessions(token TEXT PRIMARY KEY, peer TEXT NOT NULL, record TEXT NOT NULL, started INTEGER NOT NULL, status TEXT NOT NULL)')
def begin(v,peer,record,policy,local_version,peer_version,now=None):
    now=int(time.time()) if now is None else now
    if not valid_hash(peer) or not valid_hash(record):raise ValueError('identity')
    if any(state(policy,x,now) not in ('current','grace') for x in (local_version,peer_version)):raise ValueError('update required')
    token=secrets.token_hex(32)
    with v.conn() as c:
        init(c);c.execute('BEGIN IMMEDIATE')
        if not c.execute('SELECT 1 FROM records WHERE id=?',(record,)).fetchone():raise ValueError('unknown record')
        c.execute("UPDATE transfer_sessions SET status='suspended' WHERE status='active' AND started<?",(now-8*86400,))
        c.execute("DELETE FROM transfer_sessions WHERE status!='active' AND started<?",(now-30*86400,))
        if c.execute("SELECT COUNT(*) FROM transfer_sessions WHERE status='active' AND peer=?",(peer,)).fetchone()[0]>=32:raise ValueError('peer session capacity')
        if c.execute("SELECT COUNT(*) FROM transfer_sessions WHERE status='active'").fetchone()[0]>=128:raise ValueError('session capacity')
        c.execute('INSERT INTO transfer_sessions VALUES (?,?,?,?,?)',(token,peer,record,now,'active'))
    return token
def authorize(v,token,peer,record,policy,local_version,peer_version,now=None):
    now=int(time.time()) if now is None else now
    with v.conn() as c:
        init(c);c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT peer,record,started,status FROM transfer_sessions WHERE token=?',(token,)).fetchone()
        if row is None or row[:2]!=(peer,record) or row[3]!='active':return False
        if now-row[2]>8*86400:
            c.execute("UPDATE transfer_sessions SET status='suspended' WHERE token=?",(token,));return False
        allowed=all(state(policy,x,now,row[2]) in ('current','grace','draining') for x in (local_version,peer_version))
        if not allowed:c.execute("UPDATE transfer_sessions SET status='suspended' WHERE token=?",(token,))
    return allowed
def close(v,token,peer):
    with v.conn() as c:
        init(c)
        return c.execute("UPDATE transfer_sessions SET status='closed' WHERE token=? AND peer=? AND status!='closed'",(token,peer)).rowcount==1
def checkpoint(v,record):
    """Recompute progress from verified local chunks, never trust saved counters."""
    held=missing=0;count=0;missing_count=0
    for h,size in segments(record):
        try:
            if len(v.get(h))!=size:raise ValueError('size')
            held+=size;count+=1
        except (OSError,ValueError):missing+=size;missing_count+=1
    return dict(verified_bytes=held,missing_bytes=missing,verified_segments=count,missing_segments=missing_count,complete=missing_count==0)
