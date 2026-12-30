"""Rebuildable local index, maintained transactionally with immutable records."""
import json,sqlite3
from catalogue import normal
from vault import digest
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_idx(id TEXT PRIMARY KEY,family TEXT,release TEXT,title TEXT,platform TEXT,region TEXT,revision TEXT,search TEXT,sha TEXT,size INTEGER,manifest TEXT,algorithm TEXT,game TEXT,rights TEXT)')
    for name,cols in [('family','family,release,id'),('platform','platform,family'),('sha','sha,algorithm,manifest'),('region','region,revision,family'),('title','title,family')]:
        c.execute('CREATE INDEX IF NOT EXISTS catalogue_idx_'+name+' ON catalogue_idx('+cols+')')
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_index_state(slot INTEGER PRIMARY KEY, ready INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS catalogue_stats_cache(slot INTEGER PRIMARY KEY, body TEXT NOT NULL)')
    c.execute("CREATE TRIGGER IF NOT EXISTS catalogue_stats_insert AFTER INSERT ON catalogue_idx BEGIN DELETE FROM catalogue_stats_cache; END")
    c.execute("CREATE TRIGGER IF NOT EXISTS catalogue_stats_delete AFTER DELETE ON catalogue_idx BEGIN DELETE FROM catalogue_stats_cache; DELETE FROM catalogue_index_state; END")
    c.execute("CREATE TRIGGER IF NOT EXISTS catalogue_records_insert AFTER INSERT ON records BEGIN DELETE FROM catalogue_index_state; END")
def fts_ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalogue_fts'").fetchone())
def prepare_fts(c):
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalogue_fts'").fetchone():return True
    try:
        c.execute("CREATE VIRTUAL TABLE catalogue_fts USING fts5(search, content='catalogue_idx', content_rowid='rowid', tokenize='trigram case_sensitive 1')")
    except sqlite3.OperationalError as e:
        if any(x in str(e).lower() for x in ('no such module','no such tokenizer','error in tokenizer constructor')):return False
        raise
    c.execute("INSERT INTO catalogue_fts(catalogue_fts) VALUES ('rebuild')")
    c.execute("CREATE TRIGGER catalogue_fts_insert AFTER INSERT ON catalogue_idx BEGIN INSERT INTO catalogue_fts(rowid,search) VALUES(new.rowid,new.search); END")
    c.execute("CREATE TRIGGER catalogue_fts_delete AFTER DELETE ON catalogue_idx BEGIN INSERT INTO catalogue_fts(catalogue_fts,rowid,search) VALUES('delete',old.rowid,old.search); END")
    return True
def insert(c,r):
    g=r['game'];f=r['file'];family=digest([normal(g['platform']),normal(g['title'])])
    release=digest([family,normal(g['region']),normal(g['revision']),f['sha256']])
    c.execute('INSERT OR IGNORE INTO catalogue_idx VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(r['id'],family,release,normal(g['title']),normal(g['platform']),normal(g['region']),normal(g['revision']),normal(' '.join(g.values())),f['sha256'],f['size'],digest(f),f.get('algorithm','fixed-v1'),json.dumps(g),r['rights']))
def sync(c):
    init(c)
    if c.execute('SELECT ready FROM catalogue_index_state WHERE slot=1').fetchone():return
    for (body,) in c.execute('SELECT body FROM records WHERE id NOT IN (SELECT id FROM catalogue_idx)'):
        insert(c,json.loads(body))
    c.execute('INSERT OR REPLACE INTO catalogue_index_state VALUES (1,1)')
def rebuild(v):
    with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');init(c);c.execute('DELETE FROM catalogue_idx');sync(c)
def search(v,q='',platform='',region='',revision='',sort='title',page=1,limit=24):
    if type(page) is not int or page<1 or type(limit) is not int or not 1<=limit<=100:raise ValueError('pagination')
    if sort not in ('title','size'):raise ValueError('sort')
    if any(not isinstance(x,str) or len(x)>256 for x in (q,platform,region,revision)):raise ValueError('filter')
    where=['1=1'];args=[]
    if normal(q):where.append('instr(search,?)>0');args.append(normal(q))
    for k,x in [('platform',platform),('region',region),('revision',revision)]:
        if x:where.append(k+'=?');args.append(normal(x))
    clause=' AND '.join(where)
    # Warm queries avoid taking a reserved write lock.
    with v.conn() as c:
        ready=c.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN ('catalogue_index_state','catalogue_stats_cache')").fetchone()[0]==2
        if ready:ready=bool(c.execute('SELECT 1 FROM catalogue_index_state WHERE slot=1').fetchone() and c.execute('SELECT 1 FROM catalogue_stats_cache WHERE slot=1').fetchone())
    if ready and len(normal(q))>=3:
        with v.conn() as c:ready=fts_ready(c) or bool(c.execute('SELECT 1 FROM catalogue_index_state WHERE slot=2').fetchone())
    if not ready:
      with v.conn() as c:
        c.execute('BEGIN IMMEDIATE');sync(c)
        if not prepare_fts(c):c.execute('INSERT OR REPLACE INTO catalogue_index_state VALUES (2,0)')
        cached=c.execute('SELECT body FROM catalogue_stats_cache WHERE slot=1').fetchone()
        if not cached:
            nf,nc=c.execute('SELECT count(DISTINCT family),count(DISTINCT sha) FROM catalogue_idx').fetchone()
            platforms=sorted({json.loads(x[0])['platform'] for x in c.execute('SELECT DISTINCT game FROM catalogue_idx')})
            c.execute('INSERT OR REPLACE INTO catalogue_stats_cache VALUES (1,?)',(json.dumps(dict(families=nf,contents=nc,platforms=platforms)),))
    with v.conn() as c:
        c.execute('BEGIN')
        term=normal(q)
        if len(term)>=3 and '\x00' not in term and fts_ready(c):
            # Quoted phrase prevents FTS operators from changing literal search semantics.
            clause+=' AND rowid IN (SELECT rowid FROM catalogue_fts WHERE catalogue_fts MATCH ?)'
            args.append('"'+term.replace('"','""')+'"')
        total,matching=c.execute('SELECT count(DISTINCT family),count(DISTINCT release) FROM catalogue_idx WHERE '+clause,args).fetchone()
        pages=max(1,(total+limit-1)//limit);page=min(page,pages)
        order='min(size)' if sort=='size' else 'min(title)'
        ids=[x[0] for x in c.execute('SELECT family FROM catalogue_idx WHERE '+clause+' GROUP BY family ORDER BY '+order+',family LIMIT ? OFFSET ?',args+[limit,(page-1)*limit])]
        families={};releases={};contents={}
        for fid in ids:
            display=json.loads(c.execute('SELECT game FROM catalogue_idx WHERE family=? ORDER BY id LIMIT 1',(fid,)).fetchone()[0])
            for rid,rel,sha,size,game,rights in c.execute('SELECT id,release,sha,size,game,rights FROM catalogue_idx WHERE family=? AND '+clause+' ORDER BY id',[fid]+args):
                g=json.loads(game);f=families.setdefault(fid,dict(id=fid,title=display['title'],platform=display['platform'],release_ids=[]))
                if rel not in f['release_ids']:f['release_ids'].append(rel)
                r=releases.setdefault(rel,dict(id=rel,family_id=fid,game=g,sha256=sha,record_ids=[],rights_claims=[],verification='unverified'))
                r['record_ids'].append(rid)
                if rights not in r['rights_claims']:r['rights_claims'].append(rights)
                if sha not in contents:
                    conflict=c.execute('SELECT count(DISTINCT size)>1 FROM catalogue_idx WHERE sha=?',(sha,)).fetchone()[0] or c.execute('SELECT 1 FROM catalogue_idx WHERE sha=? GROUP BY algorithm HAVING count(DISTINCT manifest)>1 LIMIT 1',(sha,)).fetchone() is not None
                    contents[sha]=dict(sha256=sha,size=size,manifest_conflict=bool(conflict))
        cached=c.execute('SELECT body FROM catalogue_stats_cache WHERE slot=1').fetchone()
        if cached:stats=json.loads(cached[0])
        else:
            nf,nc=c.execute('SELECT count(DISTINCT family),count(DISTINCT sha) FROM catalogue_idx').fetchone()
            platforms=sorted({json.loads(x[0])['platform'] for x in c.execute('SELECT game FROM catalogue_idx GROUP BY platform')})
            stats=dict(families=nf,contents=nc,platforms=platforms)
            # Concurrent ledger acceptance may invalidate the cache; compute for this snapshot only.
        return dict(families=families,releases=releases,contents=contents,page=page,pages=pages,total=total,matching_releases=matching,stats=stats)
