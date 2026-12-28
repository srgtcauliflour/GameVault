"""Local indexed reference claims; no authority or automatic metadata edits."""
import json
from vault import canonical,digest
from reference_dat import validate,HASHES,load
from identification import match
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS reference_entries(id TEXT PRIMARY KEY, body TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS reference_hashes(kind TEXT, hash TEXT, size INTEGER, entry_id TEXT, PRIMARY KEY(kind,hash,size,entry_id))')
def import_dat(v,path):
    entries=load(path)
    added=0
    with v.conn() as c:
        init(c)
        for e in entries:
            validate(e);key=digest(e)
            added+=c.execute('INSERT OR IGNORE INTO reference_entries VALUES (?,?)',(key,canonical(e).decode())).rowcount
            for k in HASHES:
                if k in e:c.execute('INSERT OR IGNORE INTO reference_hashes VALUES (?,?,?,?)',(k,e[k],e['size'],key))
    return dict(entries=len(entries),added=added)
def lookup(v,fingerprint):
    candidates={}
    with v.conn() as c:
        init(c)
        for k in HASHES:
            if k not in fingerprint:continue
            for key,body in c.execute('SELECT e.id,e.body FROM reference_hashes h JOIN reference_entries e ON e.id=h.entry_id WHERE h.kind=? AND h.hash=? AND h.size=?',(k,fingerprint[k],fingerprint['size'])):
                candidates[key]=json.loads(body)
    result=match(fingerprint,[candidates[k] for k in sorted(candidates)])
    titles=sorted({m['reference'].get('title','') for m in result['matches']} - {''})
    from release_hints import classify
    for m in result['matches']:m['hints']=classify(m['reference'].get('title',''))
    result.update(candidate_titles=titles,metadata_disagreement=len(titles)>1)
    return result

def catalogue_claims(v,records):
    """Only SHA-256 references can be linked without reconstructing the binary."""
    result={}
    for r in records:
        f=r['file'];h=f['sha256']
        if h in result:continue
        from verified_fingerprints import cached
        fingerprint=cached(v,h,f['size'])
        if fingerprint is not None:
            matched=lookup(v,fingerprint)
            result[h]=dict(claims=matched['matches'][:100],truncated=len(matched['matches'])>100,authenticity='unverified',binary_fingerprint_verified=True,metadata_disagreement=matched['metadata_disagreement'])
            continue
        with v.conn() as c:
            init(c)
            rows=c.execute('SELECT e.body FROM reference_hashes h JOIN reference_entries e ON e.id=h.entry_id WHERE h.kind=? AND h.hash=? AND h.size=? ORDER BY e.id LIMIT 101',('sha256',h,f['size'])).fetchall()
        from release_hints import classify
        claims=[json.loads(row[0]) for row in rows[:100]]
        result[h]=dict(claims=[dict(reference=e,hints=classify(e.get('title','')),strength='sha256-claim') for e in claims],truncated=len(rows)>100,authenticity='unverified')
    return result
