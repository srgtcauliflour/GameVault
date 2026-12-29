"""Bounded catalogue responses; projection currently remains in memory."""
from catalogue import project,normal
def search(records,q='',platform='',region='',revision='',sort='title',page=1,limit=24):
    if type(page) is not int or page<1 or type(limit) is not int or not 1<=limit<=100:raise ValueError('pagination')
    if sort not in ('title','size'):raise ValueError('sort')
    if any(not isinstance(x,str) or len(x)>256 for x in (q,platform,region,revision)):raise ValueError('filter')
    cat=project(records);fs=cat['families'];rs=cat['releases'];cs=cat['contents']
    matches=[]
    for f in fs.values():
        if platform and normal(f['platform'])!=normal(platform):continue
        ids=[]
        for rid in f['release_ids']:
            r=rs[rid];g=r['game']
            if normal(q) not in normal(' '.join(g.values())):continue
            if region and normal(region)!=normal(g['region']):continue
            if revision and normal(revision)!=normal(g['revision']):continue
            ids.append(rid)
        if ids:matches.append(dict(f,release_ids=ids))
    matches.sort(key=lambda f:((min(cs[rs[i]['sha256']]['size'] for i in f['release_ids']) if sort=='size' else normal(f['title'])),f['id']))
    total=len(matches);pages=max(1,(total+limit-1)//limit);page=min(page,pages)
    selected=matches[(page-1)*limit:page*limit]
    releases={i:rs[i] for f in selected for i in f['release_ids']}
    contents={r['sha256']:cs[r['sha256']] for r in releases.values()}
    # Do not send segment arrays or unrelated release IDs to catalogue clients.
    contents={h:{k:c[k] for k in ('sha256','size','manifest_conflict')} for h,c in contents.items()}
    return dict(families={f['id']:f for f in selected},releases=releases,contents=contents,page=page,pages=pages,total=total,matching_releases=sum(len(f['release_ids']) for f in matches),stats=dict(families=len(fs),contents=len(cs),platforms=sorted({f['platform'] for f in fs.values()})))
