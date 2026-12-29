"""Public P10 structure audit. Run in a folder containing the original archives."""
import hashlib,io
import itertools
import json
import tarfile
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def sha(b):
    return hashlib.sha256(b).hexdigest()


def stamp(sec):
    return datetime.fromtimestamp(sec, timezone.utc).isoformat()


def data(site,capped=True):
    if site=='enron':
        url='https://konect.unamur.be/files/download.tsv.enron-rm.tar.bz2'
        p=Path(url.split('/')[-1])
        member='enron-rm/out.enron-rm'
        with tarfile.open(p,'r:bz2') as z:raw=z.extractfile(member).read()
    else:
        key,name={'w3c':('w3c_email','w3c_email'),'mentions':('truth_social','mentions')}[site]
        url='https://networks.skewed.de/net/'+key+'/files/'+name+'.csv.zip'
        p=Path(url.split('/')[-1])
        member='edges.csv'
        with zipfile.ZipFile(p) as z:raw=z.read(member)
    return build(site,raw,p,url,member)

def build(site,raw,p,url,member):
    keep=[];rows=loops=invalid=previous=0
    for line in io.BytesIO(raw):
        if line.startswith((b'%',b'#')):continue
        if site=='enron':
            u,v,w,t=map(int,line.split())
            assert w==1
        else:
            a=line.split(b',')
            u,v,t=int(a[0]),int(a[1]),int(a[3 if site=='mentions' else 2])
        rows+=1
        if t<=0:invalid+=1
        elif u==v:loops+=1
        elif site=='w3c' and not 788918400<=t<1104537600:invalid+=1
        else:
            if site=='enron':
                assert t>=previous; previous=t
            if len(keep)<300000 or site!='enron' or t<=keep[-1][2]:keep.append((u,v,t))
    keep.sort(key=lambda e:e[2])
    end=keep[min(len(keep),300000)-1][2]
    keep=[r for r in keep if r[2]<=end]
    return dict(url=url,sha=sha(p.read_bytes()),member=member,member_sha=sha(raw),rows=rows,loops=loops,invalid_timestamp=invalid,
         window_events=len(keep),window_last=end,first=stamp(keep[0][2]),last=stamp(end),times=len({e[2] for e in keep})),keep
def scan(site, capped=True):
    info, events = data(site, capped)
    cuts = [events[(len(events)*q)//100][2] for q in (10,35,55,70)]
    out, incoming, active = defaultdict(set), defaultdict(set), set()
    vals = [defaultdict(int) for _ in range(5)]
    sources = [set() for _ in vals]
    unknown = [set() for _ in vals]
    marked = [set() for _ in vals]
    for t,group in itertools.groupby(events, key=lambda e:e[2]):
        k = sum(t>c for c in cuts)
        q = vals[k]
        batch = list(group)
        q["n_events"] += len(batch)
        pairs = {(u,v) for u,v,_ in batch}
        senders = set()
        for u,v in pairs:
            if u not in out or v not in active or v in out[u]:
                continue
            c = len(active)-len(out[u])-int(u in active)
            h = len((incoming.get(u,set()) - out[u]) & active)
            q["warm_first_role_unique"] += 1
            sources[k].add(u)
            if u not in senders:
                q["lists"] += 1
                senders.add(u)
                q["list_slots"] += c
            q["slots"] += c
            q["no_reverse_slots"] += c-h
            q["at_least_one_reverse_candidate"] += int(h>0)
            q["candidate_min"] = min(c,q.get("candidate_min",c))
            q["candidate_max"] = max(c,q["candidate_max"])
            if v in incoming.get(u, ()):
                q["reverse_queries"] += 1
                marked[k].add(u)
            else:
                q["no_reverse_queries"] += 1
                unknown[k].add(u)
        for u,v in pairs:
            out[u].add(v)
            incoming[v].add(u)
            active.add(v)
    info.update(cut_seconds=cuts,warm_senders=list(map(len,sources)),
                no_reverse_senders=list(map(len,unknown)),reverse_senders=list(map(len,marked)))
    for col in sorted(set.union(*[set(d) for d in vals])):
        info[col] = [d.get(col,0) for d in vals]
    return info



if __name__=='__main__':
    result={}
    for s in ['w3c','enron']:
        result[s]=a=scan(s)
        print(s,[(k,a[k]) for k in ['window_events','times','first','last','no_reverse_queries','reverse_queries','no_reverse_senders','reverse_senders','candidate_min','slots']])
    Path('structure10.json').write_bytes((json.dumps(result,indent=2)+chr(10)).encode())
