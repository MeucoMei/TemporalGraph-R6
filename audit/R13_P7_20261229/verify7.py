"""Read-only verification of the public P7 package. Python 3.9+, standard library.

Run python -B verify7.py in any directory. This checks public bytes, receipt
links and aggregate arithmetic. It cannot replay private data or establish that
the publication channel or the original registration is authentic.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
SITES = {"mathoverflow": (7154, 6943), "higgs_reply": (372, 326)}
METHODS = "base full brm globalmix pop recent path tree plain bprr individual total noRec hybrid".split()
METRICS = ("mrr", "hits1", "hits3", "hits10")
SHA = re.compile(r"[0-9a-f]{64}")
MANIFEST = "SHA256SUMS.txt"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def same(a, b, label, tol=1e-12):
    check(abs(float(a) - float(b)) <= tol, "arithmetic mismatch: " + label)


def public(name):
    parts = name.split("/")
    check(all(k not in ("", ".", "..") and k.lower() != "private" for k in parts)
          and ":" not in name and "\\" not in name, "invalid relative path")
    p = ROOT
    for component in parts:
        p = p / component
        check(not p.is_symlink() and ROOT in p.resolve().parents, "non-local path")
    check(p.is_file(), "missing " + name)
    return p


def sha(name):
    return hashlib.sha256(public(name).read_bytes()).hexdigest()


def read(name):
    return json.loads(public(name).read_text(encoding="utf-8-sig"))


def table(name, *index):
    with public(name).open(encoding="utf-8-sig", newline="") as f:
        out = {}
        for row in csv.DictReader(f):
            key = tuple(row[k] for k in index)
            check(key not in out, "duplicate key in " + name)
            out[key] = row
    return out


def bind(pairs):
    for name, h in pairs.items():
        check(sha(name) == h, "SHA-256 mismatch: " + name)


def manifest():
    if not (ROOT / MANIFEST).exists():
        print("SKIP SHA256SUMS.txt is not yet present")
        return
    seen = set()
    for line in public(MANIFEST).read_text(encoding="utf-8-sig").splitlines():
        m = re.fullmatch(r"([0-9a-fA-F]{64})  (.+)", line)
        check(m, "malformed manifest line")
        h, name = m.groups()
        if name.startswith("./"):
            name = name[2:]
        check(name not in seen and name != MANIFEST, "duplicate or self-referential entry")
        bind({name: h.lower()})
        seen.add(name)
    # A clean download should contain exactly the listed public artifacts.
    files = {x.relative_to(ROOT).as_posix() for x in ROOT.rglob("*")
             if x.is_file() and "__pycache__" not in x.parts and x != ROOT / MANIFEST}
    check(seen == files and "verify7.py" in seen, "incomplete manifest or extra files")
    print("PASS manifest", len(seen))


def receipts():
    lock, gate, stats, recheck = map(read, ("lock.json","gate7.json","stats.json","recheck7.json"))
    lock_hash = sha("lock.json")
    check(lock_hash == "0d105c2be342ab8d8b48bc106b4561278bfda0f7b32e304732614a6dae4be046",
          "wrong P7 lock")
    check(lock["binding"]["registration"] == "b43e6c334cec5a037db8bd438b65ba9d890264ee",
          "registration mismatch")
    bind(lock["binding"]["sha256"])
    check(gate["status"] == "PASS" and gate["lock_sha256"] == lock_hash, "gate")
    check(stats["gate"] == sha("gate7.json") and stats["code"] == sha("stat7.py"), "stats bindings")
    check(gate["end"] <= stats["start"] <= stats["end"] <= recheck["start"], "chronology")
    check((stats["draws"], stats["batch"], stats["seeds"]) == (5000, 32, [27071, 27072]),
          "replicate settings")
    bind(stats["files"])
    synthetic = read("check_bidir.json")
    bind(synthetic["sha256"])
    check(synthetic["status"] == "PASS" and synthetic["assignment_checks"] == 264
          and synthetic["permutation_checks"] == 144, "synthetic checks")
    check(recheck["status"] == "PASS" and recheck["script_sha256"] == sha("recheck7.py")
          and (recheck["rng"], recheck["batch"], recheck["draws_per_site"], recheck["ddof"])
          == ("PCG64", 32, 5000, 1), "recheck settings")
    for k, rows, width in (("metrics", 84, 5), ("contrasts", 24, 16)):
        r = recheck[k]
        check(recheck["inputs_sha256"][k+".csv"] == stats["files"][k+".csv"], "CSV linkage")
        check((r["rows"], r["comparisons"], r["mismatches"]) == (rows, rows*width, 0)
              and not r["mismatches_by_column"] and len(r["max_abs_error"]) == width, "recheck counts")
        for field, err in r["max_abs_error"].items():
            check(0 <= err <= (0 if field in ("p","p_holm","pass","n") else 1e-12), "recheck error")
    structure = read("sources/multilayer.json")
    totals, tests = {}, {}
    for i, (s, (n, u)) in enumerate(SITES.items()):
        fit, test = read(s+"_fit.json"), read(s+"_test.json")
        tests[s] = test
        check(fit["start"] <= fit["end"] < lock["time"] < test["start"] <= test["end"]
              <= gate["start"] <= gate["end"] and test["lock"] == lock_hash, "seal order")
        check(fit["softmax"]["converged"] and fit["rounds"] == 32, "fit")
        bind(fit["code"])
        for key, h in fit["models"].items():
            check(lock["binding"]["private"][key] == h and SHA.fullmatch(h), "model digest link")
        for j, record in enumerate((fit, test), 1):
            check(record["site"] == s and record["phase"] == ("dev" if j == 1 else "test"),
                  "site or phase")
            for field in ("warm_first_role_unique", "warm_senders", "lists", "no_reverse_queries",
                          "no_reverse_senders", "candidate_min", "candidate_max", "slots", "list_slots"):
                check(record[field] == structure[s][field][j], "structure " + field)
            check(record["events"] == structure[s]["n_events"][j] and
                  record["previous_cut"] == structure[s]["cut_seconds"][j-1], "time cuts")
            check(record["queries"] == record["warm_first_role_unique"] >= 300
                  and record["senders"] == record["warm_senders"] >= 100
                  and record["no_reverse_queries"] >= 300 and record["no_reverse_senders"] >= 100,
                  "coverage")
            check(all(SHA.fullmatch(record[k]) for k in ("list_sha256","query_sha256")), "identity digest")
        check(gate["results"][s] == test["rows_sha256"] == stats["sites"][s]["input"]
              == recheck["inputs_sha256"][s+".npz"] and SHA.fullmatch(test["rows_sha256"]), "metric input")
        counts = stats["sites"][s]["counts"]
        r = recheck["sites"][s]
        check((r["seed"], r["n"], r["U"], r["V"]) == (stats["seeds"][i], n, u, n-u), "recheck n")
        check(counts["all"][:2] == [test["queries"],test["senders"]]
              and counts["U"][:2] == [test["no_reverse_queries"],test["no_reverse_senders"]]
              and r["occupied_blocks"] == counts["all"][3] and r["U_occupied_blocks"] == counts["U"][3],
              "source and block coverage")
        for group, size in (("all",n), ("U",u), ("V",n-u)):
            totals[s, group] = size
            m, a, b, c = counts[group]
            check(m == size and 0 < a <= size and 0 < b <= size and 1 < c <= 20, "denominators")
        a = test["audit"]
        for name in ("bprr", "individual", "total", "noRec"):
            check(a[name+"_active"]["max"] <= 20 and a[name+"_active"]["min"] >= 10, "active size")
            check(a[name+"_max_loss"]["max"] <= .1+1e-7 and a[name+"_abs_gap"]["max"] <= 1e-7
                  and a[name+"_residual"]["max"] <= 1e-7, "LP audit")
            if name != "individual":
                check(a[name+"_total_change"]["min"] >= -1e-7, "subgroup total")
            if name in ("bprr", "noRec"):
                check(a[name+"_prefix_violation"]["max"] <= 1e-7, "prefix")
    print("PASS lock, public source hashes, gates, both samples and 804-value recheck receipt")
    return totals, tests, stats, recheck["recomputed"]


def aggregates(totals):
    metrics = table("metrics.csv", "site","group","method")
    changes = table("changes.csv", "site","group","ref")
    check(len(metrics) == 84 and len(changes) == 78, "method coverage")
    for (s,g), n in totals.items():
        for method in METHODS:
            r = metrics[s,g,method]
            vals = [float(r[k]) for k in METRICS]
            check(int(r["n"]) == n and all(-1e-7 <= x <= 1+1e-7 for x in vals)
                  and vals[1] <= vals[2]+1e-7 and vals[2] <= vals[3]+1e-7, "metric range")
            if g == "all":
                for k in METRICS:
                    pooled = sum(float(metrics[s,z,method][k])*totals[s,z] for z in ("U","V"))/n
                    same(pooled, r[k], "U/V metric split")
            if method != "bprr":
                d = changes[s,g,method]
                check(int(d["n"]) == n == sum(int(d[k]) for k in ("up","same","down")), "sign counts")
                same(float(d["positive"]) + float(d["negative"]), d["change"], "gain/loss")
                same(float(metrics[s,g,"bprr"]["mrr"]) - float(r["mrr"]), d["change"], "MRR difference")
    return metrics, changes


def contrasts(stats, rc, totals, changes):
    rows = table("contrasts.csv","site","family","group","left","right")
    pairs = [("primary","U","base"), ("primary","U","brm"), ("primary","all","base")]
    pairs += [("secondary","U",k) for k in "tree plain individual total noRec hybrid".split()]
    pairs += [("secondary","all",k) for k in ("brm","tree","noRec")]
    check(set(rows) == {(s,f,g,"bprr",b) for s in SITES for f,g,b in pairs}, "24 registered contrasts")
    for (s, f, g, _, b), r in rows.items():
        check(int(r["n"]) == totals[s,g], "endpoint n")
        same(r["estimate"], changes[s,g,b]["change"], "paired estimate")
        check(all(math.isfinite(float(r[k])) for k in ("lo","hi","sd","p","p_holm","critical",
              "lower","upper","source_equal","destination_equal","time_equal","delete_min","delete_max")),
              "finite endpoint")
        check(float(r["lo"]) <= float(r["hi"]) and float(r["delete_min"]) <= float(r["delete_max"])
              and float(r["sd"]) >= 0, "interval order")
        p = float(r["p"])
        check(1/5001 <= p <= 1 and p == round(p*5001)/5001, "replicate p lattice")
    for fam, size in (("primary",6), ("secondary",18)):
        group = sorted((r for r in rows.values() if r["family"] == fam), key=lambda row:float(row["p"]))
        adj, passed = 0., 0
        crit = stats[fam]["critical"]
        same(crit, rc[fam]["critical"], "simultaneous cutoff")
        for i, r in enumerate(group):
            adj = min(1., max(adj, (size-i)*float(r["p"])))
            check(adj == float(r["p_holm"]) and float(r["critical"]) == crit, "Holm or cutoff")
            est, width = float(r["estimate"]), float(r["sd"]) * crit
            same(est-width, r["lower"], "simultaneous lower")
            same(est+width, r["upper"], "simultaneous upper")
            ok = int(est-width > 0 and adj < .05)
            check(ok == int(r["pass"]), "endpoint criterion")
            passed += ok
        check(len(group) == size == stats[fam]["total"] == rc[fam]["total"] and
              passed == stats[fam]["passed"] == rc[fam]["passed"], "family totals")
    rec = sum(int(rows[s,"secondary","U","bprr","noRec"]["pass"]) for s in SITES)
    support = stats["primary"]["passed"] == 6
    check(stats["decision"] == ("SUPPORTED" if support else "NOT_CONFIRMED")
          and rc["all_primary_pass"] == support and rec == stats["rec_features_U_passed"]
          == rc["U_noRec_passed"] and stats["independent_reciprocity_gain"] == (support and rec == 2),
          "scientific decision")
    print("PASS 84 metric rows, 78 changes, 24 simultaneous intervals and Holm criteria")
    print("Scientific outcome:", stats["decision"], "primary", stats["primary"]["passed"],
          "/6 secondary", stats["secondary"]["passed"], "/18")


def posthoc(totals, tests, metrics, changes):
    diag = read("diagnosis.json")
    check(diag["source"] == sha("diagnosis.py") and diag["results"] == read("gate7.json")["results"],
          "diagnostic links")
    bind(diag["outputs"])
    comp = table("components.csv","site","comparison","group")
    hits = table("hit_account.csv","site","group","K","source")
    check(len(comp) == 16 and len(hits) == 48, "accounting table sizes")
    for s in SITES:
        for g in ("U","V"):
            n = totals[s,g]
            for ref in ("base","brm","tree","noRec"):
                a, b = comp[s,ref,g], changes[s,g,ref]
                check(int(a["n"]) == n, "component n")
                same(a["overall"], changes[s,"all",ref]["change"], "overall")
                for dest, source in (("positive","positive"),("negative","negative"),("contribution","change")):
                    same(a[dest], float(b[source])*n/totals[s,"all"], "component")
            for k in ("1","3","10"):
                cells = [hits[s,g,k,z] for z in ("neither","tree_only","base_only","both")]
                sizes = [int(x["n"]) for x in cells]
                check(sum(sizes) == n and min(sizes) >= 0, "K partition")
                for i, m in enumerate(("tree","base"), 1):
                    same((sizes[i]+sizes[3])/n, metrics[s,g,m]["hits"+k], "deterministic hit mass")
                for name in ("bprr","brm","individual","total","noRec","hybrid"):
                    same(sum(float(a[name]) for a in cells)/n, metrics[s,g,name]["hits"+k], "expected hit mass")
    r = read("barrier2.json")
    check(r["script"] == sha("barrier2.py") and r["lock"] == sha("lock.json") and r["status"] == "PASS",
          "post hoc barrier binding")
    for s in SITES:
        x, t = r["sites"][s], tests[s]
        check(x["identity"] is True and x["list_sha256"] == t["list_sha256"]
              and x["sealed_metrics"] == t["rows_sha256"] and x["n"] == totals[s,"all"], "barrier sample")
        for g in ("U","V"):
            check(x[g+"_queries"] == totals[s,g] and 0 <= x[g+"_target_inactive"]
                  <= int(hits[s,g,"10","neither"]["n"]), "inactive bound")
        cell = hits[s,"V","10","tree_only"]
        forced = x["V_tree_only_forced_zero"]
        free = x["V_tree_only_not_forced_by_this_test"]
        check(0 <= forced <= x["ordered_separation"] <= x["mixed_active_queries"] <= x["n"]
              and 0 <= free and forced+free == x["V_tree_only_top10"] == int(cell["n"]), "barrier counts")
        same(x["V_tree_only_expectation"], cell["bprr"], "tree-only V hit mass")
        cap = x["V_tree_only_sum_ceiling"]
        check(0 <= cap <= free+1e-7 and all(-1e-7 <= float(cell[k]) <= cap+int(cell["n"])*1e-7
              for k in ("bprr", "total")), "barrier bound")
    y=read("reach.json")
    check(y["script"]==sha("reach.py") and y["lock"]==sha("lock.json") and y["status"]=="PASS","post hoc ceiling")
    for site,z in y["sites"].items():
        v=r["sites"][site]
        for k in ("n","identity","list_sha256","sealed_metrics","V_tree_only_top10","V_tree_only_forced_zero","V_tree_only_expectation","U_target_inactive","V_target_inactive"):
            check(z[k]==v[k],"reach receipt mismatch "+k)
        check(z["V_tree_only_reachable"]+z["V_tree_only_forced_zero"]==z["V_tree_only_top10"] and
              z["only_prefix"]==0 and z["saturated_prefix"]==v["ordered_separation"] and
              z["V_tree_only_group_only_forced_zero"]==z["V_tree_only_forced_zero"] and
              z["V_tree_only_sum_ceiling"]<=v["V_tree_only_sum_ceiling"]+1e-8,"ceiling counts")
    for key in ("lp/reach_check","lp/enumerate"):
        v=read(key+".json")
        check(v["status"]=="PASS" and v["script_sha256"]==sha(key+".py"),key)
    print("PASS decomposition, hit accounting and post hoc barrier receipts")


if __name__ == "__main__":
    manifest()
    sizes, tests, stats, recheck = receipts()
    metrics, changes = aggregates(sizes)
    contrasts(stats, recheck, sizes, changes)
    posthoc(sizes, tests, metrics, changes)
    print("PASS public-only audit. Private hashes checked by receipt linkage only.")
