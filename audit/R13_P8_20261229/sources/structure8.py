"""Public P8 structure audit. Run in a folder containing the original archives."""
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


def data(site, capped=True):
    if site == "facebook":
        url = "https://nrvis.com/download/data/misc/facebook-wosn-wall.zip"
        archive = Path(url.split("/")[-1])
        member = "facebook-wosn-wall.edges"
        with zipfile.ZipFile(archive) as z:
            raw = z.read(member)
        sep = b","
    else:
        key = "wiki_talk_" + {"galician":"gl", "esperanto":"eo", "slovak":"sk", "greek":"el", "catalan":"ca"}[site]
        url = "https://konect.unamur.be/files/download.tsv."+key+".tar.bz2"
        archive = Path(url.split("/")[-1])
        member = key + "/out." + key
        with tarfile.open(archive, "r:bz2") as z:
            raw = z.extractfile(member).read()
        sep = None
    rows = invalid = loops = 0
    nodes, keep = set(), []
    for line in raw.splitlines():
        if not line or line.startswith(b"%"):
            continue
        u,v,w,t = map(int,line.split(sep))
        if w != 1 or min(u,v) <= 0:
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
    payload = {name:scan(name) for name in ["facebook","greek"]}
    import sys
    if "--all" in sys.argv:
        screens = {name:scan(name,False) for name in ["galician","esperanto","slovak","greek","catalan"]}
        for site in ("slovak","catalan"):
            screens[site+"_capped"]=scan(site)
        Path("additional_screen8.json").write_bytes((json.dumps(screens,indent=2)+"\n").encode("utf-8"))
    print(json.dumps(payload,indent=2))
    Path("structure8.json").write_bytes((json.dumps(payload,indent=2)+"\n").encode("utf-8"))

