"""Structure only. Run in the source directory with the three SNAP .gz files."""
import collections, gzip, hashlib, json
from pathlib import Path
from datetime import datetime, timezone
from itertools import groupby

def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

def source(name):
    b=Path(name).read_bytes()
    raw=gzip.decompress(b)
    meta=dict(url='https://snap.stanford.edu/data/'+name,sha=hashlib.sha256(b).hexdigest(),
              member_sha=hashlib.sha256(raw).hexdigest(),rows=len(raw.splitlines()))
    return meta,raw.splitlines()

def scan(meta, a):
    n0=len(a)
    a=[x for x in a if x[2]>0]
    invalid=n0-len(a)
    n1=len(a)
    a=sorted((x for x in a if x[0]!=x[1]),key=lambda x:x[2])
    n=len(a)
    cuts=[a[(n*q)//100][2] for q in (70,85)]
    counts=[0]*3
    nquery=[0]*3
    senders=[set() for _ in counts]
    direct=[0]*3
    directsrc=[set() for _ in counts]
    bounds=[[] for _ in counts]
    rec=set()
    edges=collections.defaultdict(set)
    lists=[0]*3
    for t,g in groupby(a,key=lambda a:a[2]):
        k=int(t>cuts[0])+int(t>cuts[1])
        batch=list(g)
        counts[k]+=len(batch)
        pairs={(u,v) for u,v,_ in batch}
        us=set()
        for u,v in pairs:
            if u in edges and v in rec and v not in edges[u]:
                nquery[k]+=1
                senders[k].add(u)
                us.add(u)
                if u not in edges.get(v, ()):
                    direct[k]+=1
                    directsrc[k].add(u)
                bounds[k].append(len(rec)-len(edges[u])-int(u in rec))
        lists[k]+=len(us)
        for u,v in pairs:
            edges[u].add(v)
            rec.add(v)
    meta.update(retained_layer=n0,invalid_timestamp=invalid,loops=n1-n,clean=n,
                clean_nodes=len(set(edges)|rec),times=len(set(x[2] for x in a)),
                min=utc(a[0][2]),max=utc(a[-1][2]),cut_seconds=cuts,
                n_events=counts,warm_first_role_unique=nquery,warm_senders=list(map(len,senders)),lists=lists,
                no_reverse_queries=direct,no_reverse_senders=list(map(len,directsrc)),
                candidate_min=list(map(min,bounds)),candidate_max=list(map(max,bounds)),
                slots=list(map(sum,bounds)))
    return meta

R={}
meta,lines=source('soc-sign-bitcoinotc.csv.gz')
R['bitcoinotc']=dict(**meta,decision="Excluded for prior use before structural analysis")
meta,lines=source('sx-mathoverflow-a2q.txt.gz')
assert meta['rows']==107581
R['mathoverflow']=scan(meta,[tuple(map(int,x.split())) for x in lines])
meta,lines=source('higgs-activity_time.txt.gz')
events=[x.split() for x in lines]
meta['layers']={k.decode():v for k,v in collections.Counter(e[3] for e in events).items()}
assert set(meta['layers'])=={'MT','RT','RE'}
R['higgs_reply']=scan(meta,[(int(u),int(v),int(t)) for u,v,t,s in events if s==b'RE'])
print(json.dumps(R,indent=2))
Path('structure.json').write_text(json.dumps(R,indent=2)+'\n',encoding='utf8')

