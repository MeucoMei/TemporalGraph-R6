"""Independent P8 numerical audit. Run python -B rel/recheck8.py once.

Inputs are only private/{site}.npz and rel/{metrics,contrasts}.csv.
No project imports, raw events, training or scoring. Outputs aggregate checks.
"""
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import time

import numpy as np


HERE = Path(__file__).resolve().parent
ARCHIVES = HERE.parent / "private"
SITES = {"facebook": (28081, 3248, 2255), "greek": (28082, 2104, 1696)}
METHODS = "base full brm globalmix pop recent path tree plain rich hybrid bprr adapt narrow sameSize strict fixed one noRec individual".split()
FAMILIES = {
    "primary": [
        ("mrr","all","adapt","base"),
        ("mrr","U","adapt","base"), ("mrr","U","adapt","brm"), ("mrr","U","adapt","bprr"),
        ("hits10","U","adapt","bprr"), ("hits10","V","adapt","bprr"),
    ],
    "secondary": [
        ("mrr","U","adapt",m) for m in
        "tree rich narrow sameSize strict fixed one noRec individual".split()
    ] + [
        ("mrr","all","adapt","bprr"), ("mrr","all","adapt","rich"), ("mrr","V","adapt","bprr"),
        ("coverage","U","cover8","cover7"), ("coverage","U","cover8","coverMatch"),
    ],
}
DRAWS = 5000
ATOL = 1e-12   # arithmetic cross-check only, never used in hypothesis tests
EXACT = ("n", "pass", "p", "p_holm")


def demand(ok, label):
    if not ok:
        raise ValueError(label)


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def quantile(series, q):
    arr = sorted(series)
    k, part = divmod((len(arr)-1)*q, 1)
    k = int(k)
    return float((1-part)*arr[k] + part*arr[k+1])


def replications(diff, mask, codes, seed):
    """Use site-wide factor draws even when the endpoint selects a subgroup."""
    gen = np.random.Generator(np.random.PCG64(seed))
    size = [int(max(v))+1 for v in codes]
    for first in range(0, DRAWS, 32):
        count = min(32, DRAWS-first)
        flat = gen.standard_exponential(count * sum(size))
        draws = np.split(flat, count*np.cumsum(size)[:-1])
        terms = [d.reshape(count, m)[:, ix] for d, m, ix in zip(draws, size, codes)]
        w = np.ascontiguousarray(terms[0] * terms[1] * terms[2])
        rows = []
        for subset in ("all", "U", "V"):
            selected = np.ascontiguousarray(w[:, mask[subset]])
            selected /= selected.sum(axis=1)[:, None]
            rows.extend(np.sum(selected*values, axis=1) for key, values in diff.items()
                        if key[2] == subset)
        yield np.stack(rows, axis=0)


def equal_mean(diff, groups):
    size = np.bincount(groups)
    sums = np.bincount(groups, weights=diff)
    occupied = size > 0
    return math.fsum(sums[occupied] / size[occupied]) / int(occupied.sum())


def one_site(site, archive, metrics, endpoints, deviations):
    seed, n, count_u = SITES[site]
    demand(set(archive.keys()) == set(METHODS + ["t", "u", "v", "U", "cover7", "cover8", "coverMatch", "blocked", "tau"]), "archive columns")
    t, u, v, label = (archive[k] for k in ("t", "u", "v", "U"))
    demand(all(x.shape == (n,) and x.dtype.kind in "iu" for x in (t,u,v))
           and label.shape == (n,) and label.dtype.kind == "b", "query types")
    demand(int(label.sum()) == count_u and np.all(t > 0) and np.all(u != v), "query eligibility")
    demand(len(set(zip(t, u, v))) == n and np.all(t[1:] >= t[:-1]), "duplicate or unordered queries")
    demand(len(set(u[label])) >= 100 and count_u >= 300, "minimum U coverage")
    extras = {k:archive[k] for k in ("cover7","cover8","coverMatch","blocked","tau")}
    for key, x in extras.items():
        demand(x.shape == (n,) and (x.dtype.kind == ("f" if key == "tau" else "b"))
               and np.isfinite(x).all(), "extra input columns")
    first, last = int(min(t)), int(max(t))
    blocks = np.asarray([20*(int(x)-first)//(last-first+1) for x in t])
    codes = [np.searchsorted(sorted(set(z)), z) for z in (u, v, blocks)]
    mask = {"all": np.ones(n, dtype=bool), "U": label, "V": ~label}
    measures = {"mrr": {}, "hits10": {}, "coverage": {
        key:extras[key].astype(float) for key in ("cover7", "cover8", "coverMatch")
    }}
    for name in METHODS:
        a = np.asarray(archive[name], dtype=np.float64)
        demand(a.shape == (n, 4) and np.isfinite(a).all() and a.min() >= -1e-7
               and a.max() <= 1+1e-7 and np.all(np.diff(a[:,1:], axis=1) >= -1e-7),
               "bad metric matrix")
        measures["mrr"][name] = a[:, 0].copy()
        measures["hits10"][name] = a[:, 3].copy()
        for group, include in mask.items():
            values = a[include]
            mrr, h1, h3, h10 = [math.fsum(x)/len(x) for x in values.T]
            metrics[site, group, name] = dict(n=len(values), mrr=mrr, hits1=h1, hits3=h3, hits10=h10)
    diff = {}
    for group in ("all", "U", "V"):
        for family, comparisons in FAMILIES.items():
            for metric, panel, left, right in comparisons:
                if panel == group:
                    values = measures[metric]
                    key = site, family, group, left, right, metric
                    diff[key] = (values[left] - values[right])[mask[group]]
    matrix = np.concatenate(list(replications(diff, mask, codes, seed)), axis=1)
    demand(matrix.shape == (20, DRAWS) and np.isfinite(matrix).all(), "replicate layout")
    constants = 0
    for (key, d), samples in zip(diff.items(), matrix):
        est = math.fsum(d)/len(d)
        if np.all(d == d[0]):
            est = float(d[0])
            samples.fill(est)
            sd = 0.
            constants += 1
        else:
            mean = math.fsum(samples)/DRAWS
            sd = math.sqrt(math.fsum((samples - mean)**2)/(DRAWS-1))
            demand(sd > 0, "degenerate nonconstant contrast")
        delta = np.abs(samples - est)
        deviations[key] = delta/sd if sd else np.zeros(DRAWS)
        src, dst, block = (x[mask[key[2]]] for x in codes)
        demand(len(set(block)) > 1, "block deletion undefined")
        deleted = []
        for b in set(block):
            kept = d[block != b]
            deleted.append(math.fsum(kept)/len(kept))
        endpoints[key] = dict(n=len(d), estimate=est, sd=sd,
                              p=(1+np.count_nonzero(delta >= abs(est)))/(DRAWS+1),
                              lo=quantile(samples, .025), hi=quantile(samples, .975),
                              source_equal=equal_mean(d, src), destination_equal=equal_mean(d, dst),
                              time_equal=equal_mean(d, block), delete_min=min(deleted),
                              delete_max=max(deleted))
    return dict(seed=seed, n=n, U=count_u, V=n-count_u, occupied_blocks=len(set(blocks)),
                U_occupied_blocks=len(set(blocks[label])), V_occupied_blocks=len(set(blocks[~label])),
                constant_contrasts=constants)


def simultaneous(endpoints, deviations):
    counts = {}
    for family, total in (("primary", 12), ("secondary", 28)):
        keys = [k for k in endpoints if k[1] == family]
        demand(len(keys) == total, "family size")
        maxima = [max(row) for row in zip(*(deviations[k] for k in keys))]
        cutoff = quantile(maxima, .95)
        probs = [endpoints[k]["p"] for k in keys]
        passed = 0
        for key in keys:
            r = endpoints[key]
            # Closed form using each distinct threshold and its remaining count.
            adj = min(1., max(q*sum(p >= q for p in probs) for q in probs if q <= r["p"]))
            width = cutoff*r["sd"]
            r.update(p_holm=adj, critical=cutoff, lower=r["estimate"]-width, upper=r["estimate"]+width)
            r["pass"] = int(r["lower"] > 0 and adj < .05)
            passed += r["pass"]
        counts[family] = dict(total=total, passed=passed, critical=cutoff)
    counts["all_primary_pass"] = counts["primary"]["passed"] == 12
    return counts


def compare(csv_text, identity, calculated):
    records = list(csv.DictReader(io.StringIO(csv_text)))
    keys = [tuple(row[i] for i in identity) for row in records]
    demand(len(keys) == len(calculated) and set(keys) == set(calculated), "CSV identities")
    maxima = {}
    differences = {}
    checks = 0
    for key, row in zip(keys, records):
        expected = calculated[key]
        demand(set(row) == set(identity).union(expected), "CSV columns")
        for col, value in expected.items():
            observed = float(row[col])
            demand(math.isfinite(observed) and math.isfinite(value), "non-finite value")
            error = abs(value-observed)
            maxima[col] = max(maxima.get(col, 0.), error)
            checks += 1
            if error > (0 if col in EXACT else ATOL):
                differences[col] = differences.get(col, 0)+1
    return dict(rows=len(keys), comparisons=checks, max_abs_error=maxima,
                mismatches_by_column=differences, mismatches=sum(differences.values()))


def verify(out):
    metrics, endpoints, deviations = {}, {}, {}
    files = [ARCHIVES/(name+".npz") for name in SITES] + [HERE/"metrics.csv", HERE/"contrasts.csv"]
    content = {path.name:path.read_bytes() for path in files}
    out["inputs_sha256"] = {name:sha(blob) for name, blob in content.items()}
    out["sites"] = {}
    for site in SITES:
        with np.load(io.BytesIO(content[site+".npz"]), allow_pickle=False) as archive:
            out["sites"][site] = one_site(site, archive, metrics, endpoints, deviations)
    out["recomputed"] = simultaneous(endpoints, deviations)
    out["metrics"] = compare(content["metrics.csv"].decode("utf-8-sig"),
                             ("site","group","method"), metrics)
    out["contrasts"] = compare(content["contrasts.csv"].decode("utf-8-sig"),
                               ("site","family","group","left","right","metric"), endpoints)
    demand(all(sha(p.read_bytes()) == out["inputs_sha256"][p.name] for p in files), "input changed")
    demand(out["metrics"]["mismatches"] + out["contrasts"]["mismatches"] == 0,
           "aggregate mismatch")


def main():
    path = HERE / "recheck8.json"
    demand(not path.exists(), "receipt exists")
    start = time.perf_counter()
    out = dict(start=utc(), script_sha256=sha(Path(__file__).read_bytes()),
               numpy=np.__version__, python=platform.python_version(), draws_per_site=DRAWS,
               rng="PCG64", batch=32, ddof=1, absolute_tolerance=ATOL, exact_fields=EXACT,
               scope="Aggregate arithmetic and statistical criteria only. Technical admission is separate.",
               approach="Full-site product factors, within-subset normalization, explicit interpolation and threshold Holm.")
    try:
        verify(out)
        out["status"] = "PASS"
    except Exception as exc:
        out["status"] = "FAIL"
        out["reason"] = str(exc) if type(exc) is ValueError else type(exc).__name__
        raise
    finally:
        out.update(end=utc(), elapsed_seconds=time.perf_counter()-start)
        with path.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, allow_nan=False, indent=2)
            f.write("\n")
        print(out["status"], "aggregate reproduction")


if __name__ == "__main__":
    main()
