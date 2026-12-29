"""P10 paired analysis following the P9 statistic. Gate both archives first."""
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

import numpy as np


root = Path(__file__).resolve().parent
priv = root.parent / "private"
sites = ("w3c","enron")
methods = "base full plain tree rich pool recent pop adapt fixed net plus B C D best raw unguarded narrow proxy direct".split()
pairs = [["primary","mrr","all","direct","rich"],["primary","mrr","U","direct","rich"],["primary","hits10","U","direct","rich"],["primary","mrr","all","direct","plus"],["primary","mrr","U","direct","plus"],["primary","hits10","U","direct","plus"],["secondary","mrr","all","direct","raw"],["secondary","mrr","U","direct","raw"],["secondary","mrr","all","direct","unguarded"],["secondary","mrr","U","direct","unguarded"],["secondary","mrr","all","direct","narrow"],["secondary","mrr","U","direct","narrow"],["secondary","mrr","all","direct","proxy"],["secondary","mrr","U","direct","proxy"],["secondary","mrr","all","direct","best"],["secondary","mrr","U","direct","best"],["secondary","mrr","all","direct","B"],["secondary","mrr","U","direct","B"],["secondary","mrr","all","direct","C"],["secondary","mrr","U","direct","C"],["secondary","mrr","all","direct","D"],["secondary","mrr","U","direct","D"],["secondary","mrr","all","direct","direct"],["secondary","mrr","U","direct","direct"],["secondary","mrr","all","direct","adapt"],["secondary","mrr","U","direct","adapt"],["secondary","mrr","all","direct","fixed"],["secondary","mrr","U","direct","fixed"],["secondary","mrr","all","direct","tree"],["secondary","mrr","U","direct","tree"],["secondary","mrr","all","direct","pool"],["secondary","mrr","U","direct","pool"],["secondary","mrr","V","direct","rich"],["secondary","hits10","V","direct","rich"],["secondary","coverage","U","wide","restricted"],["secondary","coverage","U","wide","reference"]]

def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def filehash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(name, a):
    with (root / name).open("x", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(a[0]))
        w.writeheader()
        w.writerows(a)


def contribution(z, sel, metric, left, right):
    if metric == "coverage":
        return z[left][sel].astype(np.float64) - z[right][sel].astype(np.float64)
    j = {"mrr":0, "hits10":3}[metric]
    return np.subtract(z[left][sel,j], z[right][sel,j], dtype=np.float64)


def site_analysis(site, seed, z, receipt, metrics, signs, cover, rows, zz):
    u, v, t, U = (z[k] for k in ("u", "v", "t", "U"))
    size = len(t)
    check(all(x.shape == (size,) and x.dtype.kind in "iu" for x in (t,u,v)), "query shape")
    check((t > 0).all() and (t[1:] >= t[:-1]).all() and (u != v).all(), "event order")
    for key in ("U","reference","restricted","wide","prior"):
        check(z[key].shape == (size,) and z[key].dtype.kind == "b", "flag: " + key)
    block = 20*(t-t.min()) // (t.max()-t.min()+1)
    ix = [np.unique(g, return_inverse=True)[1].reshape(-1) for g in (u,v,block)]
    rng = np.random.Generator(np.random.PCG64(seed))
    panels = []
    for name, sel in (("all", np.ones(size, dtype=bool)), ("U", U), ("V", ~U)):
        n = int(sel.sum())
        receipt["counts"][name] = [n, *[len(np.unique(i[sel])) for i in ix]]
        check(n >= 300 and receipt["counts"][name][1] >= 100, "panel admission")
        for k in methods:
            a = z[k][sel]
            check(a.shape == (n,4) and np.isfinite(a).all() and a.min() >= -1e-7
                  and a.max() <= 1+1e-7 and (np.diff(a[:,1:], axis=1) >= -1e-7).all(),
                  "invalid metric: " + k)
            d,h,g,j = a.mean(axis=0, dtype=np.float64)
            metrics.append(dict(site=site, group=name, method=k, n=n, mrr=d, hits1=h, hits3=g, hits10=j))
            if k != "direct":
                delta = contribution(z,sel,"mrr","direct",k)
                signs.append(dict(site=site, group=name, ref=k, n=n,
                                  up=int(np.sum(delta > 1e-8)), down=int(np.sum(delta < -1e-8)),
                                  same=int(np.sum(abs(delta) <= 1e-8)), positive=np.maximum(delta,0).mean(),
                                  negative=np.minimum(delta,0).mean(), change=delta.mean(),
                                  worst=delta.min(), best=delta.max()))
        row=dict(site=site,group=name,n=n)
        for k in ('reference','restricted','wide','prior'):
            row[k]=z[k][sel].mean()
        for k in ('rich','plus','B','C','D','direct','narrow'):
            row[k]=z[k][sel,3].mean()
        row['outside_prior']=int((sel&z['wide']&~z['prior']).sum())
        row['rescued']=int((sel&~z['prior']&(z['direct'][:,3]==1)).sum())
        cover.append(row)
        specs = [p for p in pairs if p[2] == name]
        D = np.stack([contribution(z,sel,m,a,b) for _,m,_,a,b in specs], axis=1)
        panels.append((sel,specs,D,np.empty((5000,len(specs)))))
    # Same source, destination and block draws for all panels on this site.
    for start in range(0,5000,32):
        b = min(5000-start,32)
        w = np.ones((b,size))
        for i in ix:
            w *= rng.exponential(size=(b,int(i.max())+1))[:,i]
        for sel, specs, D, draws in panels:
            q = w[:,sel]
            draws[start:start+b] = (q @ D) / q.sum(axis=1,keepdims=True)
    for sel, specs, D, draws in panels:
        n = len(D)
        check(np.isfinite(draws).all(), "bootstrap")
        for j, (fam, metric, group, left, right) in enumerate(specs):
            x = D[:,j]
            o, bs = x.mean(), draws[:,j]
            if np.ptp(x) == 0.:
                o = x[0]
                bs.fill(o)
                sd = 0.
            else:
                sd = bs.std(ddof=1)
            dev = np.abs(bs-o)
            check(sd > 0 or dev.max() == 0, "degenerate contrast")
            zz.append(dev/sd if sd > 0 else np.zeros_like(dev))
            p = (1+int((dev >= abs(o)).sum())) / 5001
            lo,hi = np.quantile(bs,[.025,.975], method="linear")
            eq = []
            for i in ix:
                vals = i[sel]
                counts = np.bincount(vals)
                non = counts > 0
                agg = np.bincount(vals,weights=x)
                eq.append((agg[non]/counts[non]).mean())
            # The last factor is the time block defined on the full site.
            check(non.sum() >= 2, "time deletion undefined")
            de = (x.sum()-agg[non])/(n-counts[non])
            rows.append(dict(site=site, family=fam, metric=metric, group=group, left=left,
                             right=right, n=n, estimate=o, lo=lo, hi=hi, sd=sd, p=p, p_holm=None,
                             critical=None, lower=None, upper=None, source_equal=eq[0],
                             destination_equal=eq[1], time_equal=eq[2],
                             delete_min=de.min(), delete_max=de.max()))


def decisions(rows, zz, report):
    for fam,num in (("primary",12),("secondary",60)):
        ids = sorted((i for i,x in enumerate(rows) if x["family"] == fam),
                     key=lambda i:rows[i]["p"])
        check(len(ids) == num, "family size")
        crit = float(np.quantile(np.max([zz[i] for i in ids],axis=0), .95, method="linear"))
        adj = 0.
        for step,i in enumerate(ids):
            z = rows[i]
            adj = min(1., max(adj, z["p"]*(num-step)))
            lo = z["estimate"]-crit*z["sd"]
            z.update(p_holm=adj, critical=crit, lower=lo, upper=z["estimate"]+crit*z["sd"])
            z["pass"] = int(lo > 0 and adj < .05)
        report[fam] = dict(critical=crit, passed=sum(rows[i]["pass"] for i in ids), total=num)

    main=[r for r in rows if r['family']=='primary']
    gain=all(z['estimate']>=(.005 if z['metric']=='mrr' else .01) for z in main if z['group']=='U')
    ok=report['primary']['passed']==12 and gain
    report.update(decision='SUPPORTED' if ok else 'NOT_CONFIRMED',size_thresholds=bool(gain),
        vs_rich=sum(z['pass'] for z in main if z['right']=='rich'),
        ablation_supported={k:bool(ok and sum(r['pass'] for r in rows if r['right']==k)==4) for k in ('raw','unguarded','narrow','proxy')})
def run():
    tic = time.perf_counter()
    manifest = root / "gate10.json"
    pinhash = filehash(manifest)
    pin = json.loads(manifest.read_text(encoding="utf-8"))
    check(pin["status"] == "PASS" and pin["lock_sha256"] == filehash(root/"lock.json"),
          "invalid validation gate")
    report = dict(start=stamp(), gate=pinhash, code=filehash(Path(__file__)), draws=5000,
                  batch=32, seeds=[29101,29102], sites={})
    metrics, rows, signs, cover, zz = [], [], [], [], []
    tables = {"metrics.csv":metrics, "contrasts.csv":rows, "changes.csv":signs, "coverage.csv":cover}
    check(not any((root/f).exists() for f in (*tables,"stats.json")), "aggregate already exists")
    for site,seed in zip(sites, report["seeds"]):
        path = priv / (site+".npz")
        h = filehash(path)
        check(h == pin["results"][site], "input hash: " + site)
        with np.load(path,allow_pickle=False) as archive:
            z = {k:archive[k] for k in archive.files}
        receipt = report["sites"][site] = dict(input=h,counts={})
        site_analysis(site, seed, z, receipt, metrics, signs, cover, rows, zz)
        check(filehash(path) == h, "input changed")
    check((len(metrics), len(rows), len(signs), len(cover)) == (126,72,120,6), "aggregate row counts")
    decisions(rows,zz,report)
    check(filehash(manifest) == pinhash and pin["lock_sha256"] == filehash(root/"lock.json"),
          "validation gate changed")
    for name,data in tables.items():
        save(name,data)
    report.update(end=stamp(), seconds=time.perf_counter()-tic, files={f:filehash(root/f) for f in tables})
    with (root/"stats.json").open("x",encoding="utf-8",newline="\n") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    print(report["decision"], report["primary"], report["secondary"], flush=True)
