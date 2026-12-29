"""Multi-layer structure only. Run with the original five SNAP activity archives."""
from pathlib import Path
from collections import defaultdict
from itertools import groupby
import gzip, hashlib, json, datetime

def load(n):
    b=Path(n).read_bytes()
    data=gzip.decompress(b)
    files[n]=dict(url='https://snap.stanford.edu/data/'+n,sha=hashlib.sha256(b).hexdigest(),
                  member_sha=hashlib.sha256(data).hexdigest(),rows=len(data.splitlines()))
    return data.splitlines()

def scan(layers,base):
    sets={}
    details={}
    events=[]
    for k,rows in layers.items():
        sets[k]={i for row in rows for i in row[:2]}
        a=[(t,u,v,k) for u,v,t in rows if t>0 and u!=v]
        events.extend(a)
        details[k]=dict(rows=len(rows),raw_nodes=len(sets[k]),time_nonpositive=sum(t<=0 for u,v,t in rows),
                        loops=sum(u==v and t>0 for u,v,t in rows),clean=len(a),
                        first=min(a)[0],last=max(a)[0])
    for k in details:details[k]['shared_ids']={z:len(sets[k]&ids) for z,ids in sets.items()}
    events.sort(key=lambda e:e[0])
    timeline=[t for t,u,v,k in events if k==base]
    cuts=[timeline[(len(timeline)*i)//100] for i in (70,85)]
    n=[0]*3; lists=[0]*3; keep=[0]*3; novel=[0]*3;old=[0]*3;full=[0]*3
    senders=[set() for _ in range(3)]; fresh=[set() for _ in range(3)]
    cand=[[] for _ in range(3)];unmarked=[[] for _ in range(3)]
    A=defaultdict(set);B=defaultdict(set);direct=defaultdict(set)
    active=set()
    for now,g in groupby(events,lambda r:r[0]):
        batch=list(g)
        k=int(now>cuts[0])+int(now>cuts[1])
        target=[(u,v) for t,u,v,l in batch if l==base]
        n[k]+=len(target)
        sources=set()
        for u,v in set(target):
            if u not in direct or v not in active or v in direct[u]:continue
            old[k]+=1
            if v in A[u]:continue
            keep[k]+=1
            count=len(active)-int(u in active)-len(A[u]&active)
            strange=count-len((B[u]-A[u])&active)
            assert count>0 and strange>=0
            cand[k].append(count);unmarked[k].append(strange)
            senders[k].add(u)
            if u not in sources:
                sources.add(u);full[k]+=count
            if v not in B[u]:
                novel[k]+=1
                fresh[k].add(u)
        lists[k]+=len(sources)
        for t,u,v,l in batch:
            A[u].add(v);B[v].add(u)
            if l==base:direct[u].add(v);active.add(v)
    return dict(primary=base,layers=details,raw_union_nodes=len(set.union(*sets.values())),cut_seconds=cuts,n_events=n,
                original_queries=old,excluded_history=[x-y for x,y in zip(old,keep)],warm_first_role_unique=keep,
                warm_senders=list(map(len,senders)),lists=lists,no_reverse_queries=novel,no_reverse_senders=list(map(len,fresh)),
                candidate_min=list(map(min,cand)),candidate_max=list(map(max,cand)),slots=list(map(sum,cand)),list_slots=full,
                no_reverse_candidate_min=list(map(min,unmarked)),no_reverse_candidate_max=list(map(max,unmarked)),
                no_reverse_slots=list(map(sum,unmarked)),at_least_one_reverse_candidate=[sum(i>j for i,j in zip(a,b)) for a,b in zip(cand,unmarked)])

files={}
math={layer:[tuple(map(int,row.split())) for row in load('sx-mathoverflow-'+layer+'.txt.gz')] for layer in ('a2q','c2q','c2a')}
report=dict(mathoverflow=scan(math,'a2q'))
del math
higgs=defaultdict(list)
for row in load('higgs-activity_time.txt.gz'):
    u,v,t,k=row.split();higgs[k.decode()].append((int(u),int(v),int(t)))
report['higgs_reply']=scan(higgs,'RE')
report['files']=files
print(json.dumps(report,indent=2))
Path('multilayer.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')

