"""Public P9 structure audit. Run in a folder containing the original archives."""
import hashlib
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


def news():
    import duckdb
    urls=[f'https://huggingface.co/datasets/ODD2026/hacker-news/resolve/dfa03a70725d2643da6f7a9c7f7462d7548a0bad/data/{year}/{year}-{m:02}.parquet' for year in (2006,2007,2008) for m in range(1,13) if 200610<=100*year+m<=200805]
    parts={url:sha(Path(url.split('/')[-1]).read_bytes()) for url in urls}
    db=duckdb.connect(config={'threads':2,'enable_external_access':True})
    db.execute("set timezone='UTC'")
    ds=db.read_parquet([u.split('/')[-1] for u in urls])
    items=db.execute('select id, "by", cast(epoch("time") as bigint), parent, type from ds order by id').fetchall()
    authors={i:(u,t) for i,u,t,_,_ in items}
    assert len(items)==len(authors)
    edges=[];ids={};excluded=defaultdict(int)
    for item,u,t,p,k in items:
        if k!=2:continue
        v,tp=authors.get(p,('',0))
        if not (u and v):excluded['missing']+=1;continue
        if tp>=t:excluded['order']+=1;continue
        if u==v:excluded['loop']+=1;continue
        edges.append((ids.setdefault(u,len(ids)+1),ids.setdefault(v,len(ids)+1),t))
    edges.sort(key=lambda a:a[2])
    stop=edges[99999][2]
    keep=[x for x in edges if x[2]<=stop]
    raw=(''.join('%d %d 1 %d\n'%row for row in keep)).encode('ascii')
    meta=dict(url='local/hn.edges',sha=sha(raw),member='reply_to_parent',member_sha=sha(raw),parts=parts,duckdb=duckdb.__version__,rows=len(keep),clean=len(keep),items=len(items),filtered=excluded,usable=len(edges),raw_nodes=len(ids),window_events=len(keep),window_last=stop,window_nodes=len({v for row in keep for v in row[:2]}),times=len({e[2] for e in keep}),first=stamp(keep[0][2]),last=stamp(stop))
    with Path('hn.edges').open('xb') as f:f.write(raw)
    return meta,keep

def data(site, capped=True):
    if site=='hn':return news()
    key={'lkml':'lkml-reply','epinions':'epinions'}[site]
    url='https://konect.unamur.be/files/download.tsv.'+key+'.tar.bz2'
    archive=Path(url.split('/')[-1])
    member=key+'/out.'+key
    with tarfile.open(archive,'r:bz2') as z:raw=z.extractfile(member).read()
    sep=None
    rows = invalid = loops = 0
    nodes, keep = set(), []
    for line in raw.splitlines():
        if not line or line.startswith(b"%"):
            continue
        u,v,w,t = map(int,line.split(sep))
        if (w != 1 if site=="lkml" else abs(w)!=1) or min(u,v) <= 0:
            raise ValueError("invalid event")
        nodes.update((u,v))
        rows += 1
        if t <= 0:
            invalid += 1
        elif u == v:
            loops += 1
        else:
            keep.append((u,v,t))
    keep.sort(key=lambda e:e[2])
    clean = len(keep)
    if capped and len(keep) > 100000:
        stop = keep[99999][2]
        keep = [e for e in keep if e[2] <= stop]
    meta = dict(url=url,sha=sha(archive.read_bytes()),member=member,member_sha=sha(raw),
                rows=rows,raw_nodes=len(nodes),invalid_timestamp=invalid,loops=loops,clean=clean,
                window_events=len(keep),window_last=keep[-1][2],
                window_nodes=len({v for row in keep for v in row[:2]}),times=len({e[2] for e in keep}),
                first=stamp(keep[0][2]),last=stamp(keep[-1][2]))
    return meta, keep


def scan(site, capped=True):
    info, events = data(site, capped)
    cuts = [events[(len(events)*q)//100][2] for q in (70,85)]
    out, incoming, active = defaultdict(set), defaultdict(set), set()
    vals = [defaultdict(int) for _ in range(3)]
    sources = [set() for _ in vals]
    unknown = [set() for _ in vals]
    marked = [set() for _ in vals]
    for t,group in itertools.groupby(events, key=lambda e:e[2]):
        k = int(t>cuts[0]) + int(t>cuts[1])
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
        info[col] = [d[col] for d in vals]
    return info


if __name__ == "__main__":
    payload={name:scan(name) for name in ['lkml','hn']}
    print(json.dumps(payload,indent=2))
    Path('structure9.json').write_bytes((json.dumps(payload,indent=2)+chr(10)).encode())
