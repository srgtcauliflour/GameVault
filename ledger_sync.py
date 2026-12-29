"""Bounded append-order ledger pages and durable per-peer checkpoints."""
import json
from vault import canonical,valid_hash
MAX_BYTES=8*1024*1024
MAX_ROWS=128
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS ledger_sequence(seq INTEGER PRIMARY KEY AUTOINCREMENT,id TEXT UNIQUE NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS ledger_sync_state(peer TEXT PRIMARY KEY,epoch TEXT NOT NULL,cursor INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS ledger_epoch(slot INTEGER PRIMARY KEY,epoch TEXT NOT NULL)')
    import secrets
    if not c.execute('SELECT 1 FROM ledger_epoch WHERE slot=1').fetchone():
        c.execute('INSERT INTO ledger_epoch VALUES (1,?)',(secrets.token_hex(32),))
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='ledger_sequence_insert'").fetchone():
        c.execute('INSERT OR IGNORE INTO ledger_sequence(id) SELECT id FROM records WHERE id NOT IN (SELECT id FROM ledger_sequence) ORDER BY rowid')
        c.execute('CREATE TRIGGER ledger_sequence_insert AFTER INSERT ON records BEGIN INSERT INTO ledger_sequence(id) VALUES(new.id); END')
def page(v,after=0,epoch=''):
    if type(after) is not int or not 0<=after<=2**63-1 or (epoch and not valid_hash(epoch)):raise ValueError('cursor')
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');init(c)
        current=c.execute('SELECT epoch FROM ledger_epoch WHERE slot=1').fetchone()[0]
        if epoch!=current:after=0
        rows=[];used=512
        for seq,body in c.execute('SELECT s.seq,r.body FROM ledger_sequence s JOIN records r ON r.id=s.id WHERE s.seq>? ORDER BY s.seq LIMIT ?',(after,MAX_ROWS+1)):
            r=json.loads(body);n=len(canonical([seq,r]))+1
            if n+512>MAX_BYTES:raise ValueError('record exceeds page budget')
            if len(rows)==MAX_ROWS or used+n>MAX_BYTES:return dict(epoch=current,rows=rows,more=True)
            rows.append([seq,r]);used+=n
        return dict(epoch=current,rows=rows,more=False)
def pull(v,url,identity,fetch,budget=4):
    if type(budget) is not int or not 1<=budget<=32:raise ValueError('budget')
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');init(c)
        state=c.execute('SELECT epoch,cursor FROM ledger_sync_state WHERE peer=?',(identity,)).fetchone()
    epoch,cursor=state or ('',0);accepted=0
    for _ in range(budget):
        p=json.loads(fetch(url,'/api/ledger-page?after='+str(cursor)+'&epoch='+epoch,MAX_BYTES))
        if not isinstance(p,dict) or set(p)!={'epoch','rows','more'} or not valid_hash(p['epoch']) or type(p['more']) is not bool or not isinstance(p['rows'],list) or len(p['rows'])>MAX_ROWS:raise ValueError('ledger page')
        if p['epoch']!=epoch:epoch=p['epoch'];cursor=0
        for item in p['rows']:
            if not isinstance(item,list) or len(item)!=2:raise ValueError('ledger row')
            seq,r=item
            if type(seq) is not int or not cursor<seq<=2**63-1:raise ValueError('ledger order')
            v.accept(r);cursor=seq;accepted+=1
            with v.conn() as c:c.execute('INSERT OR REPLACE INTO ledger_sync_state VALUES (?,?,?)',(identity,epoch,cursor))
        if not p['more']:return accepted
        if not p['rows']:raise ValueError('empty continuation')
    return accepted
