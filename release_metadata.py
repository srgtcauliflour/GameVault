"""Versioned release metadata claims, separate from immutable v1 game records."""
from vault import digest,valid_hash
KINDS={'official','rom-hack','fan-translation','randomized','prototype','homebrew','other'}
STANDARDS={'PAL','NTSC-U','NTSC-J','NTSC','not-applicable','unknown'}
def validate(body):
    fields={'version','release_id','parent_release_id','kind','video_standard','languages','creator','release_version'}
    if not isinstance(body,dict) or set(body)!=fields or type(body['version']) is not int or body['version']!=1:raise ValueError('metadata fields/version')
    if not valid_hash(body['release_id']):raise ValueError('release id')
    parent=body['parent_release_id']
    if parent is not None and (not valid_hash(parent) or parent==body['release_id']):raise ValueError('parent')
    if body['kind'] not in KINDS or body['video_standard'] not in STANDARDS:raise ValueError('classification')
    langs=body['languages']
    if not isinstance(langs,list) or len(langs)>64 or not all(isinstance(x,str) and 0<len(x)<=32 for x in langs) or langs!=sorted(set(langs)):raise ValueError('languages')
    for k in ('creator','release_version'):
        if not isinstance(body[k],str) or len(body[k])>256:raise ValueError(k)
    return dict(body,id=digest(body))
def resolve(catalogue,claims):
    """Conservative local projection: conflicting claims never silently win."""
    releases=catalogue['releases'];grouped={};unresolved=[]
    for claim in claims:
        body={k:v for k,v in claim.items() if k!='id'}
        c=validate(body)
        if c!=claim:raise ValueError('claim hash')
        rid=c['release_id'];parent=c['parent_release_id']
        if rid not in releases or (parent is not None and parent not in releases):
            unresolved.append(c['id']);continue
        grouped.setdefault(rid,{})[c['id']]=c
    selected={rid:next(iter(items.values())) for rid,items in grouped.items() if len(items)==1}
    conflicts=sorted(rid for rid,items in grouped.items() if len(items)>1)
    cycles=set();roots={}
    for rid in releases:
        seen=[];current=rid
        while current in selected and selected[current]['parent_release_id'] is not None:
            if current in seen:
                cycles.update(seen[seen.index(current):]);current=None;break
            seen.append(current);current=selected[current]['parent_release_id']
        roots[rid]=current
    return dict(claims=selected,conflicts=conflicts,cycles=sorted(cycles),unresolved=sorted(set(unresolved)),root_release_ids=roots)

def remember(v,body):
    import json
    from vault import canonical
    claim=validate(body)
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS release_claims(id TEXT PRIMARY KEY, body TEXT NOT NULL)')
        c.execute('INSERT OR IGNORE INTO release_claims VALUES (?,?)',(claim['id'],canonical(claim).decode()))
    return claim

def entries(v):
    import json
    with v.conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS release_claims(id TEXT PRIMARY KEY, body TEXT NOT NULL)')
        return [json.loads(row[0]) for row in c.execute('SELECT body FROM release_claims ORDER BY id')]

if __name__=='__main__':
    import argparse,json
    from pathlib import Path
    from vault import Vault
    from catalogue import project
    p=argparse.ArgumentParser();p.add_argument('--root',default='data')
    p.add_argument('--import-claim',type=Path);a=p.parse_args();v=Vault(a.root)
    if a.import_claim:
        with a.import_claim.open('rb') as f:raw=f.read(16385)
        if len(raw)>16384:p.error('claim too large')
        print(json.dumps(remember(v,json.loads(raw)),indent=2))
    else:print(json.dumps(resolve(project(v.records()),entries(v)),indent=2))
