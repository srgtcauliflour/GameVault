"""Project signed community claims without changing immutable metadata."""
import json
from community_claims import init,verify
from catalogue import normal
from verified_fingerprints import cached
def project_claims(v,records):
    identities={(r['file']['sha256'],r['file']['size']) for r in records}
    result={}
    with v.conn() as c:
        init(c)
        for h,size in sorted(identities):
            rows=c.execute('SELECT id,body FROM community_claims WHERE hash=? AND size=? ORDER BY id',(h,size)).fetchall()
            groups={};invalid=0
            for cid,raw in rows:
                try:
                    claim=json.loads(raw)
                    if verify(claim)!=cid:raise ValueError('claim id')
                    b=claim['body']
                    if (b['sha256'],b['size'])!=(h,size):raise ValueError('claim identity')
                except (ValueError,TypeError,KeyError,UnicodeError):
                    invalid+=1;continue
                k=(normal(b['title']),normal(b['platform']))
                group=groups.setdefault(k,dict(title=b['title'],platform=b['platform'],signers=set(),claim_ids=[]))
                group['signers'].add(b['public_key']);group['claim_ids'].append(cid)
            candidates=[]
            for k,g in sorted(groups.items()):
                candidates.append(dict(title=g['title'],platform=g['platform'],signer_count=len(g['signers']),signers=sorted(g['signers'])[:100],claim_ids=g['claim_ids'][:100],attribution_truncated=len(g['claim_ids'])>100))
            result.setdefault(h,{})[str(size)]=dict(candidates=candidates[:100],candidate_count=len(candidates),truncated=len(candidates)>100,metadata_disagreement=len(candidates)>1,invalid_claims=invalid,binary_fingerprint_verified=cached(v,h,size) is not None,authenticity='unverified',selected=None)
    return result
