"""Bounded round-robin pull of independently signed claims."""
import json
from collections import deque
from peer import fetch
from community_claims import accept,verify
from vault import valid_hash
PAGE_BYTES=512*1024
class ClaimSync:
    def __init__(self):
        self.cursors={};self.queue=deque()
    def cycle(self,v,peers,budget=4):
        if type(budget) is not int or not 0<=budget<=32:raise ValueError('claim budget')
        peers=set(peers)
        self.queue=deque(p for p in self.queue if p in peers)
        self.cursors={p:c for p,c in self.cursors.items() if p in peers}
        self.queue.extend(sorted(peers-set(self.queue)))
        result=dict(pages=0,added=0,duplicates=0,rejected=0,errors=0)
        for _ in range(min(budget,len(self.queue))):
            url=self.queue.popleft();self.queue.append(url)
            after=self.cursors.get(url,'')
            try:
                data=json.loads(fetch(url,'/api/community-claims?after='+after,PAGE_BYTES))
                if not isinstance(data,dict) or set(data)!={'claims','next'} or not isinstance(data['claims'],list) or len(data['claims'])>100:raise ValueError('claim page')
                cursor=data['next']
                if cursor is not None and (not valid_hash(cursor) or cursor<=after or len(data['claims'])!=100):raise ValueError('claim cursor')
                ids=[]
                for claim in data['claims']:
                    try:
                        cid=verify(claim)
                        if cid<=after or (ids and cid<=ids[-1]):raise ValueError('claim order')
                        ids.append(cid)
                        if accept(v,claim):result['added']+=1
                        else:result['duplicates']+=1
                    except (ValueError,TypeError,KeyError,UnicodeError):result['rejected']+=1
                if cursor is not None and (not ids or cursor!=ids[-1]):raise ValueError('cursor mismatch')
                # Restart after end so new claims sorting before the cursor are not lost.
                self.cursors[url]=cursor or ''
                result['pages']+=1
            except (OSError,ValueError,TypeError,KeyError,UnicodeError):
                self.cursors[url]='';result['errors']+=1
        return result
