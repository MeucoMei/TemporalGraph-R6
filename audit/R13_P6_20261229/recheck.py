"""Independent numerical audit of frozen P6 aggregates. Run python rel/recheck.py.

Reads two sealed query-metric archives, not models or raw events. Imports no
project code. Only an aggregate receipt is written. An agreeing reproduction
of the analysis is distinct from a positive scientific decision.
"""
import csv
import datetime
import hashlib
import json
import math
import platform
from pathlib import Path
import time

import numpy as np


HERE = Path(__file__).resolve().parent
INPUT = HERE.parent / "private"
SITES = {"digg": (26061, 9005), "slashdot": (26062, 11397)}
METHODS = "base full det globalmix brm pop recent reverse path lgbm xbase xfull xbrm".split()
PAIRS = {"primary": ["brm/base", "brm/globalmix"],
         "secondary": ["brm/full", "brm/det", "brm/pop", "brm/recent",
                       "brm/reverse", "brm/path", "brm/lgbm", "xbrm/xbase", "xbrm/xfull"]}
NREP = 5000
ATOL = 1e-12  # numerical comparison only, never added to a decision threshold
PINS = {
    "lock.json": "85172fe9376b0a6542316bdb11e1b33ee02b652128377c6cb0a6310bf4cca854",
    "gate.json": "1be7cc68ee4562855e494c4c01f6d6806446dc5e55d3efe050489e00d3d5de45",
    "statistics_receipt.json": "29a6b78b719ab35379799cec296809ecdd887b87fe7a06a41f54828ae9bfe13f",
}


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def require(condition, label):
    if not condition:
        raise ValueError(label)


def verify(out):
    files = out["public_sha256"] = {}

    def bind(name, pin):
        files[name] = sha(HERE / name)
        require(files[name] == pin, "binding: " + name)

    for name, pin in PINS.items():
        bind(name, pin)
    gate, seal, receipt = (
        read("gate.json"), read("lock.json"), read("statistics_receipt.json"))
    require(gate["status"] == "PASS" and gate["lock_sha256"] == files["lock.json"]
            and gate["sites"] == list(SITES) and gate["end"] == receipt["begin"], "gate")
    for name, pin in seal["binding"]["sha256"].items():
        bind(name, pin)
    bind("validate.py", gate["integrity"])
    bind("stats.json", receipt["stats"])
    stats = read("stats.json")
    for name in ["metrics.csv", "contrasts.csv"]:
        bind(name, stats["outputs"][name])
    require(stats["script_sha256"] == files["statistics6.py"]
            and (stats["draws"], stats["batch"], stats["rng"], stats["ddof"]) ==
            (5000, 32, "PCG64", 1), "analysis settings")
    require(stats["quantiles"] == {"pointwise": [0.025, 0.975], "simultaneous": 0.95,
                                   "method": "linear"}, "quantile settings")
    for site in SITES:
        name = site + "_test.json"
        bind(name, gate["tests"][site])
        r = read(name)
        pin = sha(INPUT / (site + ".npz"))
        out["sites"][site] = {"input_sha256": pin}
        require(r["site"] == site and r["phase"] == "test" and r["lock"] == files["lock.json"]
                and pin == r["rows_sha256"] == stats["sites"][site]["input_sha256"]
                and read(site + "_fit.json")["end"] < seal["time"] < r["start"] < r["end"]
                <= gate["start"], "site binding: " + site)
    return stats


def interp(values, fraction):
    ordered = sorted(values)
    i, w = divmod((len(ordered) - 1) * fraction, 1)
    k = int(i)
    return float((1 - w) * ordered[k] + w * ordered[k+1])


def group_mean(values, codes):
    counts = np.bincount(codes)
    totals = np.bincount(codes, weights=values)
    return math.fsum(totals / counts) / len(counts)


def replicas(differences, groups, seed):
    # Consume a single flat stream per 32-replicate batch in the frozen
    # order: all source weights, then all target weights, then time.
    gen = np.random.Generator(np.random.PCG64(seed))
    ns, nv, nt = (int(k.max()) + 1 for k in groups)
    i, j, k = groups
    for start in range(0, NREP, 32):
        n = min(NREP - start, 32)
        raw = gen.standard_exponential(n * (ns + nv + nt))
        a, b, c = np.split(raw, [n * ns, n * (ns + nv)])
        products = (a.reshape(n, ns)[:, i] * b.reshape(n, nv)[:, j]) * c.reshape(n, nt)[:, k]
        # Row-wise normalization first. Reduce each query vector without GEMM.
        weights = np.ascontiguousarray(products)
        weights /= np.sum(weights, axis=1)[:, None]
        yield np.stack([np.sum(weights * d, axis=1) for d in differences])


def reconstruct(site, info, stats, metrics, results, deviations):
    seed, size = SITES[site]
    r = read(site + "_test.json")
    file = INPUT / (site + ".npz")
    with np.load(file, allow_pickle=False) as archive:
        require(set(archive.files) == set(METHODS + ["u", "v", "t"]), "column set")
        t, u, v = [archive[key] for key in ("t", "u", "v")]
        require(all(x.shape == (size,) and x.dtype.kind in "iu" for x in (t, u, v))
                and size == r["queries"] and np.all(u != v), "query shape")
        triples = list(zip(t.tolist(), u.tolist(), v.tolist()))
        require(triples == sorted(set(triples)) and t.min() >= r["first_time"]
                and t.max() <= r["last_time"], "query ordering")
        packed = np.asarray([(3, *row) for row in triples], dtype="<i8")
        info["query_sha256"] = hashlib.sha256(packed.tobytes()).hexdigest()
        require(info["query_sha256"] == r["query_sha256"], "query identity")
        rr = {}
        for name in METHODS:
            scores = archive[name]
            require(scores.shape == (size, 4) and np.isfinite(scores).all()
                    and scores.min() >= -1e-12 and scores.max() <= 1 + 1e-12
                    and (np.diff(scores[:, 1:], axis=1) >= -1e-12).all(), "score format")
            rr[name] = scores[:, 0].copy()
            metrics[site, name] = dict(n=size, **dict(zip(("mrr", "hits1", "hits3", "hits10"),
                                                         [math.fsum(x)/size for x in scores.T])))
    require(sha(file) == info["input_sha256"], "archive changed")
    start = int(min(t))
    width = int(max(t)) - start + 1
    blocks = np.array([20*(int(x) - start)//width for x in t])
    groups = [np.searchsorted(sorted(set(z)), z) for z in (u, v, blocks)]
    counts = np.bincount(groups[2])
    info.update(n=size, seed=seed, sources=len(set(u)), destinations=len(set(v)),
                nonempty_blocks=len(counts), min_block=int(min(counts)), max_block=int(max(counts)))
    require(info["sources"] == r["senders"] and len(counts) > 1, "group sizes")
    labels = [(site, fam, *p.split("/")) for fam in PAIRS for p in PAIRS[fam]]
    vectors = [rr[a]-rr[b] for _, _, a, b in labels]
    matrix = np.concatenate(list(replicas(vectors, groups, seed)), axis=1)
    require(matrix.shape == (11, NREP) and np.isfinite(matrix).all(), "replicates")
    info["zero_sd"] = 0
    for label, d, draws in zip(labels, vectors, matrix):
        theta = math.fsum(d) / size
        if np.all(d == d[0]):
            theta = float(d[0])
            draws.fill(theta)
            s = 0.0
            info["zero_sd"] += 1
        else:
            mu = math.fsum(draws) / NREP
            s = math.sqrt(math.fsum((draws - mu)**2) / (NREP - 1))
            require(s > 0, "zero variance nonconstant")
        delta = np.abs(draws - theta)
        deviations[label] = delta / s if s else np.zeros(NREP)
        tail = (1 + np.count_nonzero(delta >= abs(theta))) / (NREP + 1)
        omissions = [math.fsum(d[groups[2] != b])/(size-int(n)) for b, n in enumerate(counts)]
        results[label] = dict(n=size, estimate=theta, lo=interp(draws, .025), hi=interp(draws, .975),
                              p=tail, sd=s, source_equal=group_mean(d, groups[0]),
                              destination_equal=group_mean(d, groups[1]), time_equal=group_mean(d, groups[2]),
                              delete_min=min(omissions), delete_max=max(omissions))
    require(all(info[key] == value for key, value in stats["sites"][site].items()), "sample structure")


def summarize(out, results, deviations):
    for family in PAIRS:
        subset = [k for k in results if k[1] == family]
        cutoff = interp([max(row) for row in zip(*(deviations[k] for k in subset))], .95)
        p = [results[k]["p"] for k in subset]
        passed = 0
        for k in subset:
            r = results[k]
            adj = min(1., max(q * sum(a >= q for a in p) for q in p if q <= r["p"]))
            radius = cutoff * r["sd"]
            r.update(p_holm=adj, critical=cutoff, lower=r["estimate"]-radius, upper=r["estimate"]+radius)
            r["pass"] = int(adj < .05 and r["lower"] > 0)
            passed += r["pass"]
        out["families"][family] = dict(critical=cutoff, total=len(p), passed=passed)
    out["decision"] = "SUPPORTED" if out["families"]["primary"]["passed"] == 4 else "NOT_CONFIRMED"


def compare(out, label, recalc, original, exact=False):
    gap = abs(float(recalc) - float(original))
    bucket = label.split("/")[-1]
    maxima = out["max_abs_error"]
    maxima[bucket] = max(maxima.get(bucket, 0.), gap)
    out["comparisons"] += 1
    if gap > (0 if exact else ATOL) or not math.isfinite(gap):
        out["discrepancies"].append(dict(field=label, recomputed=recalc, original=str(original)))


def compare_table(out, name, identity, values):
    with (HERE / name).open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    require([tuple(row[k] for k in identity) for row in rows] == list(values), "endpoint labels " + name)
    for keys, row in zip(values, rows):
        require(set(row) == set(identity).union(values[keys]), "CSV columns")
        for field, val in values[keys].items():
            compare(out, "/".join((*keys, field)), val, row[field], field in ("n", "p", "p_holm", "pass"))


def audit(out):
    stats = verify(out)
    metrics, results, deviations = {}, {}, {}
    for site in SITES:
        reconstruct(site, out["sites"][site], stats, metrics, results, deviations)
    summarize(out, results, deviations)
    compare_table(out, "metrics.csv", ("site", "method"), metrics)
    compare_table(out, "contrasts.csv", ("site", "family", "left", "right"), results)
    out.update(metric_rows=len(metrics), contrast_rows=len(results))
    for fam, summary in out["families"].items():
        compare(out, fam + "/critical", summary["critical"], stats["critical"][fam])
        for field in ("passed", "total"):
            compare(out, fam + "/" + field, summary[field], stats[fam + "_" + field], True)
    require(stats["decision"] == out["decision"]
            and stats["all_primary_pass"] == (out["decision"] == "SUPPORTED"), "scientific decision")
    require(all(sha(HERE / file) == h for file, h in out["public_sha256"].items()), "public binding changed")
    require(not out["discrepancies"], "numerical discrepancy")


def main():
    target = HERE / "recheck.json"
    require(not target.exists(), "refusing to replace receipt")
    start = time.perf_counter()
    out = dict(start=utc(), script_sha256=sha(Path(__file__)), numpy=np.__version__,
               python=platform.python_version(), sites={}, families={}, draws_per_site=NREP, batch=32,
               rng="PCG64", comparisons=0, discrepancies=[], max_abs_error={}, atol=ATOL,
               exact_fields=["p", "p_holm", "pass", "n", "counts", "hashes", "decision"],
               scope="Sealed metric archives and public bindings only. No model, prediction or raw event replay.",
               design="Independent aggregate arithmetic, normalized product weights, sorted interpolation, threshold Holm.")
    try:
        audit(out)
        out["status"] = "PASS"
    except Exception as exc:
        out["status"] = "FAIL"
        out["reason"] = str(exc) if type(exc) is ValueError else type(exc).__name__
        raise
    finally:
        out.update(end=utc(), seconds=time.perf_counter() - start)
        with target.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=2, allow_nan=False)
            f.write("\n")
        print(out["status"], out["comparisons"], "scalar comparisons", len(out["discrepancies"]), "mismatches")


if __name__ == "__main__":
    main()
