"""Registered paired stability analysis. Requires NumPy. No row-level output.

Run with the Digg archive, Slashdot archive and output directory in that order.
Input columns per rule are reciprocal rank and Hits at 1, 3 and 10.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np


SITES = (("digg", 26061), ("slashdot", 26062))
METHODS = ("base", "full", "det", "globalmix", "brm", "pop", "recent",
           "reverse", "path", "lgbm", "xbase", "xfull", "xbrm")
ENDPOINTS = ([("primary", "brm", r) for r in ("base", "globalmix")]
             + [("secondary", "brm", r) for r in
                ("full", "det", "pop", "recent", "reverse", "path", "lgbm")]
             + [("secondary", "xbrm", r) for r in ("xbase", "xfull")])
DRAWS = 5000
BATCH = 32


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(f):
    h = hashlib.sha256()
    with f.open("rb") as fh:
        for data in iter(lambda: fh.read(1 << 20), b""):
            h.update(data)
    return h.hexdigest()


def holm(p):
    order = np.argsort(p, kind="stable")
    adjusted = np.empty_like(p, dtype="f8")
    scaled = p[order] * np.arange(len(p), 0, -1)
    adjusted[order] = np.minimum(1., np.maximum.accumulate(scaled))
    return adjusted


def paired(path, site, seed):
    pin = digest(path)
    with np.load(path, allow_pickle=False) as f:
        ids = [f[k] for k in ("u", "v", "t")]
        n = ids[0].size
        check(n > 1 and all(x.shape == (n,) and x.dtype.kind in "iu" for x in ids),
              "Source, destination and timestamp need aligned integer vectors.")
        t = ids[2].astype(np.int64)
        span = int(t.max()) - int(t.min()) + 1
        check(span < np.iinfo(np.int64).max // 20, "Timestamp range invalid.")
        block = 20 * (t - t.min()) // span
        groups = [np.unique(g, return_inverse=True)[1].reshape(-1)
                  for g in (ids[0], ids[1], block)]
        sizes = [np.bincount(ix) for ix in groups]
        check(len(sizes[2]) >= 2, "At least two time blocks required for deletions.")
        scores, metrics = {}, []
        for name in METHODS:
            a = np.asarray(f[name], dtype=np.float64)
            check(a.shape == (n, 4) and np.isfinite(a).all() and
                  ((a >= -1e-12) & (a <= 1+1e-12)).all(), "Invalid metrics for " + name)
            # Expected Hits under randomized policies may be fractional.
            check((np.diff(a[:, 1:], axis=1) >= -1e-12).all(), "Invalid Hits for " + name)
            if name not in ("brm","globalmix","xbrm"):
                check(np.isin(a[:,1:],(0.,1.)).all(), "Deterministic Hits not binary")
            scores[name] = a[:, 0].copy()
            m, h1, h3, h10 = a.mean(axis=0)
            metrics.append(dict(site=site, method=name, n=n, mrr=m, hits1=h1,
                                hits3=h3, hits10=h10))
    check(digest(path) == pin, "Archive changed during analysis.")
    x = np.column_stack([scores[a] - scores[b] for _, a, b in ENDPOINTS])
    point = x.mean(axis=0)
    equal = [np.mean(x * (n / (len(k) * k[ix]))[:, None], axis=0)
             for ix, k in zip(groups, sizes)]
    parts = np.column_stack([np.bincount(groups[2], weights=c) for c in x.T])
    delete = (x.sum(axis=0) - parts) / (n - sizes[2])[:, None]
    rng = np.random.Generator(np.random.PCG64(seed))
    bootstrap = np.empty((DRAWS, x.shape[1]))
    for start in range(0, DRAWS, BATCH):
        b = min(BATCH, DRAWS - start)
        w = np.ones((b, n), dtype="f8")
        for ix, k in zip(groups, sizes):
            w *= rng.exponential(size=(b, len(k)))[:, ix]
        bootstrap[start:start+b] = (w @ x) / w.sum(axis=1, keepdims=True)
    check(np.isfinite(bootstrap).all(), "Non-finite draw.")
    # Constant paired differences are invariant to every positive weighting.
    flat = (np.ptp(x, axis=0) == 0)
    point[flat] = x[0, flat]
    bootstrap[:, flat] = point[flat]
    sd = bootstrap.std(axis=0, ddof=1)
    sd[flat] = 0.
    absdev = abs(bootstrap - point)
    check((absdev[:, sd == 0] == 0).all(), "Degenerate nonconstant endpoint.")
    z = np.divide(absdev, sd, out=np.zeros_like(absdev), where=(sd > 0))
    p = (1 + (absdev >= abs(point)).sum(axis=0)) / (DRAWS + 1)
    lo, hi = np.quantile(bootstrap, [.025, .975], axis=0, method="linear")
    rows = []
    for i, (label, a, b) in enumerate(ENDPOINTS):
        rows.append(dict(site=site, family=label, left=a, right=b, n=n,
                         estimate=point[i], lo=lo[i], hi=hi[i], sd=sd[i], p=p[i],
                         source_equal=equal[0][i], destination_equal=equal[1][i],
                         time_equal=equal[2][i], delete_min=delete[:, i].min(),
                         delete_max=delete[:, i].max()))
    info = dict(n=n, seed=seed, sources=len(sizes[0]), destinations=len(sizes[1]),
                nonempty_blocks=len(sizes[2]), min_block=int(sizes[2].min()),
                max_block=int(sizes[2].max()), input_sha256=pin,
                zero_sd=int((sd == 0).sum()))
    return rows, metrics, z, info


def save_csv(path, values, fields):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields.split())
        writer.writeheader()
        writer.writerows(values)


def main(digg, slashdot, out):
    root = Path(out)
    root.mkdir(parents=True, exist_ok=True)
    check(not any((root / name).exists() for name in
                  ("contrasts.csv", "metrics.csv", "stats.json")), "Outputs exist.")
    rows, metrics, zlist = [], [], []
    meta = dict(draws=DRAWS, batch=BATCH, rng="PCG64", ddof=1, sites={},
                weights="Source x destination x time. Independent Exp(1) by observed group.",
                quantiles=dict(pointwise=[.025, .975], simultaneous=.95, method="linear"),
                tail="(1 + count(abs(replicate - estimate) >= abs(estimate))) / 5001",
                blocks="20 equal-duration bins, occupied labels in ascending order",
                critical={}, numpy=np.__version__, script_sha256=digest(Path(__file__)))
    for (site, seed), path in zip(SITES, [digg, slashdot]):
        r, m, z, info = paired(Path(path), site, seed)
        rows.extend(r)
        metrics.extend(m)
        zlist.append(z)
        meta["sites"][site] = info
    allz = np.column_stack(zlist)
    for label, size in (("primary", 4), ("secondary", 18)):
        ix = [i for i, r in enumerate(rows) if r["family"] == label]
        check(len(ix) == size, "Family mismatch.")
        crit = float(np.quantile(np.max(allz[:, ix], axis=1), .95, method="linear"))
        meta["critical"][label] = crit
        corrected = holm(np.array([rows[i]["p"] for i in ix]))
        for i, p in zip(ix, corrected):
            r = rows[i]
            w = crit * r["sd"]
            r.update(p_holm=p, critical=crit, lower=r["estimate"]-w, upper=r["estimate"]+w)
            r["pass"] = int(r["lower"] > 0 and p < .05)
        meta[label + "_passed"] = sum(rows[i]["pass"] for i in ix)
        meta[label + "_total"] = size
    meta["all_primary_pass"] = meta["primary_passed"] == 4
    meta["decision"] = "SUPPORTED" if meta["all_primary_pass"] else "NOT_CONFIRMED"
    save_csv(root / "contrasts.csv", rows, "site family left right n estimate lo hi sd p p_holm critical lower upper source_equal destination_equal time_equal delete_min delete_max pass")
    save_csv(root / "metrics.csv", metrics, "site method n mrr hits1 hits3 hits10")
    meta["outputs"] = {name:digest(root/name) for name in ("contrasts.csv", "metrics.csv")}
    with (root / "stats.json").open("x", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    check(len(sys.argv) == 4, "Usage: python statistics6.py digg.npz slashdot.npz output_dir")
    main(*sys.argv[1:])
