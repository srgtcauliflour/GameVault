"""Deterministic catalogue projection over immutable v1 ledger records."""
from vault import digest,valid_hash
import unicodedata

def normal(value):
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())

def project(records):
    families={};contents={};releases={}
    for r in sorted(records,key=lambda r:r['id']):
        g=r['game'];f=r['file'];h=f['sha256']
        if not valid_hash(h):raise ValueError('invalid content hash')
        family=digest([normal(g['platform']),normal(g['title'])])
        release=digest([family,normal(g['region']),normal(g['revision']),h])
        c=contents.setdefault(h,dict(sha256=h,size=f['size'],manifests=[],release_ids=[]))
        manifest=dict(size=f['size'],chunks=f['chunks'])
        if r.get('version',1)==2:manifest.update(algorithm=f['algorithm'],lengths=f['lengths'])
        if manifest not in c['manifests']:c['manifests'].append(manifest)
        if release not in c['release_ids']:c['release_ids'].append(release)
        fam=families.setdefault(family,dict(id=family,title=g['title'],platform=g['platform'],release_ids=[]))
        if release not in fam['release_ids']:fam['release_ids'].append(release)
        item=releases.setdefault(release,dict(id=release,family_id=family,game=g,sha256=h,record_ids=[],rights_claims=[],verification='unverified'))
        item['record_ids'].append(r['id'])
        if r['rights'] not in item['rights_claims']:item['rights_claims'].append(r['rights'])
    for c in contents.values():
        c['manifest_conflict']=len({m['size'] for m in c['manifests']})>1 or any(a!=b and a.get('algorithm','fixed-v1')==b.get('algorithm','fixed-v1') for a in c['manifests'] for b in c['manifests'])
    return dict(families=families,releases=releases,contents=contents)
