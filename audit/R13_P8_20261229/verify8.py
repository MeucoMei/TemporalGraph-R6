"""Read-only verification of the public P8 package. Python 3.9+, standard library.

Run python -B verify8.py in any directory. This checks public bytes, receipt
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
SITES = {"facebook": (3248, 2255), "greek": (2104, 1696)}
METHODS = "base full brm globalmix pop recent path tree plain rich hybrid bprr adapt narrow sameSize strict fixed one noRec individual".split()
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
    check(seen == files and "verify8.py" in seen, "incomplete manifest or extra files")
    print("PASS manifest", len(seen))


def synthetic(structure):
    p = read("preflight.json")
    check(p["status"] == "PASS" and p["features"]["max_error"] < 1e-12
          and p["features"]["candidates"] > 0 and p["forecasts"]["adapt_multi"] > 0,
          "feature and forecast preflight")
    bind(p["sha256"])
    for s in SITES:
        check(p[s]["events"] == structure[s]["window_events"] == 100000 and
              p[s]["sha"] == structure[s]["sha"] and p[s]["member"] == structure[s]["member_sha"],
              "preflight input binding")
    q = read("math/quota_check.json")
    counts = q["counts"]
    check(q["status"] == "PASS" and q["script_sha256"] == sha("math/quota_check.py")
          and q["primal_dual_tolerance"] == 1e-9 and q["check_tolerance"] == 1e-8
          and max(q["max_abs_errors"].values()) < 1e-8, "rational quota check")
    check(counts["cases"] == counts["feasible"]+counts["infeasible"]
          == counts["systematic_quota_checks"] == counts["assignment_LPs"]
          and counts["permutation_LPs"] > 0 and counts["strict_compensation"] > 0
          and counts["infeasible"] > 0, "quota coverage")
    a = read("math/policy_checks.json")
    check(a["status"] == "PASS" and a["implementation"] == sha("allocate.py")
          and a["decomposition"] == sha("bidir.py") and a["audit_script"] == sha("math/policy_checks.py")
          and a["registration"] == sha("protocol.md") and a["tolerance"] == 1e-7
          and max(a["maximum_errors"].values()) <= 1e-7, "policy check")
    c = a["counts"]
    check(c["inputs"] == c["default_calls_checked_against_distribution"] > 0
          and c["oracle_utility_LPs"] == 5*c["inputs"] and
          all(c[k] > 0 for k in ("positive_adaptive_prices","new_entry_calls_2",
              "protected_mixed_head_calls","all_V_calls","all_U_calls",
              "gapped_active_calls","tied_proxy_calls")), "policy coverage")
    print("PASS preflight and both synthetic audits")


def receipts():
    lock, gate, stats, recheck = map(read, ("lock.json","gate8.json","stats.json","recheck8.json"))
    binding = lock["binding"]
    lock_hash = sha("lock.json")
    check(binding["registration"] == "a9e1a9187f29c60a428de3cbe40dfdc89232fb24", "registration")
    names = ("protocol.md sources/structure8.json history.py fit.py merge.py bidir.py allocate.py "
             "math/policy_checks.py math/policy_checks.json math/quota_check.py math/quota_check.json preflight.py "
             "preflight.json lock8.py test8.py stat8.py gate8.py recheck8.py").split()
    check(set(binding["sha256"]) == set(names+[s+"_fit.json" for s in SITES]), "locked file set")
    check(binding["sha256"]["protocol.md"] == "42698e4895558cb1dbbbf7271cb3ece7098e7e4707848dddd88819aed7f4d9e5"
          and binding["sha256"]["sources/structure8.json"] ==
          "93e2d98bedaacb21f7675530651a0a8be25c55cb9a26cd46236ba1554d96ef06", "protocol or input")
    bind(binding["sha256"])
    structure = read("sources/structure8.json")
    synthetic(structure)
    check(gate["status"] == "PASS" and gate["lock_sha256"] == lock_hash, "gate")
    check(stats["gate"] == sha("gate8.json") and stats["code"] == sha("stat8.py"), "stat bindings")
    check(gate["end"] <= stats["start"] <= stats["end"] <= recheck["start"], "chronology")
    check((stats["draws"], stats["batch"], stats["seeds"]) == (5000, 32, [28081,28082]),
          "replicate settings")
    check(set(stats["files"]) == {"metrics.csv","contrasts.csv","changes.csv","coverage.csv"},
          "statistics file set")
    bind(stats["files"])
    check(recheck["status"] == "PASS" and recheck["script_sha256"] == sha("recheck8.py")
          and (recheck["rng"], recheck["batch"], recheck["draws_per_site"], recheck["ddof"])
          == ("PCG64", 32, 5000, 1), "recheck settings")
    for k, rows, width in (("metrics", 120, 5), ("contrasts", 40, 16)):
        r = recheck[k]
        check(recheck["inputs_sha256"][k+".csv"] == stats["files"][k+".csv"], "CSV linkage")
        check((r["rows"], r["comparisons"], r["mismatches"]) == (rows, rows*width, 0)
              and not r["mismatches_by_column"] and len(r["max_abs_error"]) == width, "recheck counts")
        for field, err in r["max_abs_error"].items():
            check(0 <= err <= (0 if field in ("p","p_holm","pass","n") else 1e-12), "recheck error")
    check(len(binding["private"]) == 8, "model links")
    totals = {}
    for i,(s,(n,u)) in enumerate(SITES.items()):
        fit, test = read(s+"_fit.json"), read(s+"_test.json")
        check(fit["start"] <= fit["end"] < lock["time"] < test["start"] <= test["end"]
              <= gate["start"] <= gate["end"] and test["lock"] == lock_hash, "seal order")
        check(fit["softmax"]["converged"] and fit["rounds"] == 32 and len(fit["features"]) == 19,
              "model fit")
        tree = fit["tree_parameters"]
        check(tree["objective"] == "lambdarank" and tree["seed"] == 1308 and tree["num_threads"] == 2
              and tree["learning_rate"] == .1 and tree["num_leaves"] == 15
              and tree["min_data_in_leaf"] == 20 and tree["deterministic"] and tree["force_col_wise"],
              "tree configuration")
        bind(fit["code"])
        check(set(fit["models"]) == {s+".npy",s+"_tree.txt",s+"_plain.txt",s+"_rich.txt"},
              "model names")
        for key, h in fit["models"].items():
            check(binding["private"][key] == h and SHA.fullmatch(h), "model digest link")
        for j, record in enumerate((fit,test),1):
            check(record["site"] == s and record["phase"] == ("dev" if j == 1 else "test"),
                  "site or phase")
            for field in ("warm_first_role_unique", "warm_senders", "lists", "no_reverse_queries",
                          "no_reverse_senders", "candidate_min", "candidate_max", "slots", "list_slots"):
                check(record[field] == structure[s][field][j], "structure " + field)
            check(record["events"] == structure[s]["n_events"][j] and
                  record["previous_cut"] == structure[s]["cut_seconds"][j-1], "time cuts")
            check(record["queries"] == record["warm_first_role_unique"] == record["lists"]
                  and record["senders"] == record["warm_senders"] >= 100
                  and record["no_reverse_queries"] >= 300 and record["no_reverse_senders"] >= 100
                  and record["queries"]-record["no_reverse_queries"] == structure[s]["reverse_queries"][j]
                  >= 300 and structure[s]["reverse_senders"][j] >= 100, "coverage")
            check(all(SHA.fullmatch(record[k]) for k in ("list_sha256","query_sha256")), "identity digest")
        check(gate["results"][s] == test["rows_sha256"] == stats["sites"][s]["input"]
              == recheck["inputs_sha256"][s+".npz"] and SHA.fullmatch(test["rows_sha256"]), "metric input")
        counts = stats["sites"][s]["counts"]
        r = recheck["sites"][s]
        check((r["seed"], r["n"], r["U"], r["V"]) == (stats["seeds"][i], n, u, n-u), "recheck n")
        check(counts["all"][:2] == [test["queries"],test["senders"]]
              and counts["U"][:2] == [test["no_reverse_queries"],test["no_reverse_senders"]]
              and counts["V"][1] == structure[s]["reverse_senders"][2], "source and block coverage")
        for group, size in (("all",n), ("U",u), ("V",n-u)):
            totals[s,group] = size
            m, a, b, c = counts[group]
            field = (group+"_" if group != "all" else "")+"occupied_blocks"
            check(m == size and 100 <= a <= size and 0 < b <= size and 1 < c <= 20
                  and r[field] == c, "denominators")
        audit = test["audit"]
        for method in "bprr adapt narrow sameSize strict fixed one noRec individual".split():
            a = lambda k: audit[method+"_"+k]
            maximum = 20 if method in ("bprr","narrow") else 26
            check(a("active")["max"] <= maximum and a("active")["min"] >= 10, "active size")
            check(a("max_loss")["max"] <= .1+1e-7 and a("abs_gap")["max"] <= 1e-7
                  and a("residual")["max"] <= 1e-7, "LP audit")
            if method == "bprr":
                check(a("prefix_violation")["max"] <= 1e-7, "BPRR prefix")
            else:
                check(a("request_gap")["max"] <= 1e-7 and a("tau")["min"] >= 0
                      and a("tau")["max"] <= .1+1e-7, "quota or budget")
                check(0 <= a("multi")["sum"] <= a("trigger")["sum"] <= a("allU")["sum"] <= n
                      and 0 <= a("blocked")["sum"] <= a("trigger")["sum"], "quota counts")
    print("PASS lock, public source hashes, gate, denominators and 1240-value recheck receipt")
    return totals, stats, recheck["recomputed"]


def aggregates(totals):
    metrics = table("metrics.csv", "site","group","method")
    changes = table("changes.csv", "site","group","ref")
    check(len(metrics) == 120 and len(changes) == 114, "method coverage")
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
            if method != "adapt":
                d = changes[s,g,method]
                check(int(d["n"]) == n == sum(int(d[k]) for k in ("up","same","down")), "sign counts")
                same(float(d["positive"]) + float(d["negative"]), d["change"], "gain/loss")
                same(float(metrics[s,g,"adapt"]["mrr"]) - float(r["mrr"]), d["change"], "MRR difference")
    return metrics, changes


def coverage(totals, metrics):
    cover = table("coverage.csv","site","group")
    check(set(cover) == set(totals), "coverage panels")
    fields = ("cover7","cover8","coverMatch")
    for (s,g), n in totals.items():
        row = cover[s,g]
        check(n == int(row["n"]), "coverage denominator")
        both, rich, tree = (int(row[k]) for k in ("both_extensions","only_rich","only_tree"))
        a, b, c = [round(n*float(row[k])) for k in fields]
        for key,count in zip(fields,(a,b,c)):
            same(count/n,row[key],"integer coverage")
        check(min(a,both,rich,tree) >= 0 and b-a == both+rich and c-a == both+tree
              and a+both+rich+tree <= n, "coverage partition")
        if g == "V":
            check(both+rich+tree == 0, "only U may be added")
        if g == "all":
            for key in fields:
                same(row[key],sum(float(cover[s,h][key])*totals[s,h] for h in ("U","V"))/n,"pooled cover")
            for key in ("both_extensions","only_rich","only_tree"):
                check(row[key] == cover[s,"U"][key], "pooled extensions")
        for method in ("base","tree","bprr","narrow"):
            check(float(metrics[s,g,method]["hits10"]) <= a/n+1e-7, "core exposure bound")
        for method in ("adapt","strict","fixed","one","individual"):
            check(float(metrics[s,g,method]["hits10"]) <= b/n+1e-7, "rich exposure bound")
        check(float(metrics[s,g,"sameSize"]["hits10"]) <= c/n+1e-7, "tree exposure bound")
    return cover


def contrasts(stats, rc, totals, changes, metrics, cover):
    rows = table("contrasts.csv","site","family","metric","group","left","right")
    specs = [("primary","mrr","all","adapt","base")]
    specs += [("primary","mrr","U","adapt",k) for k in ("base","brm","bprr")]
    specs += [("primary","hits10",k,"adapt","bprr") for k in ("U","V")]
    specs += [("secondary","mrr","U","adapt",k) for k in
              "tree rich narrow sameSize strict fixed one noRec individual".split()]
    specs += [("secondary","mrr","all","adapt",k) for k in ("bprr","rich")]
    specs += [("secondary","mrr","V","adapt","bprr")]
    specs += [("secondary","coverage","U","cover8",k) for k in ("cover7","coverMatch")]
    check(set(rows) == {(s,*spec) for s in SITES for spec in specs}, "40 registered contrasts")
    for (s,f,metric,g,a,b),r in rows.items():
        check(int(r["n"]) == totals[s,g], "endpoint n")
        if metric == "coverage":
            diff = float(cover[s,g][a])-float(cover[s,g][b])
        else:
            diff = float(metrics[s,g,a][metric])-float(metrics[s,g,b][metric])
            if metric == "mrr":
                same(r["estimate"], changes[s,g,b]["change"], "paired MRR")
        same(r["estimate"], diff, "paired estimate")
        check(all(math.isfinite(float(r[k])) for k in ("lo","hi","sd","p","p_holm","critical",
              "lower","upper","source_equal","destination_equal","time_equal","delete_min","delete_max")),
              "finite endpoint")
        check(float(r["lo"]) <= float(r["hi"]) and float(r["delete_min"]) <= float(r["delete_max"])
              and float(r["sd"]) >= 0, "interval order")
        p = float(r["p"])
        check(1/5001 <= p <= 1 and p == round(p*5001)/5001, "replicate p lattice")
    for fam, size in (("primary",12), ("secondary",28)):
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
    support = stats["primary"]["passed"] == 12
    check(stats["decision"] == ("SUPPORTED" if support else "NOT_CONFIRMED")
          and rc["all_primary_pass"] == support, "scientific decision")
    for right, key, outcome in (
            (("noRec",), "rec_features_U_passed", "independent_reciprocity_gain"),
            (("coverMatch",), "equal_coverage_U_passed", "expansion_selection_gain"),
            (("fixed","strict"), "adaptive_U_passed", "adaptive_prediction_gain")):
        n = sum(int(r["pass"]) for r in rows.values() if r["group"] == "U"
                and r["family"] == "secondary" and r["right"] in right)
        check(n == stats[key] and stats[outcome] == (support and n == 2*len(right)), outcome)
    print("PASS 120 metric, 114 change, 6 coverage and 40 contrast rows, simultaneous intervals and Holm")
    print("Scientific outcome:", stats["decision"], "primary", stats["primary"]["passed"],
          "/12 secondary", stats["secondary"]["passed"], "/28")


if __name__ == "__main__":
    manifest()
    sizes, stats, recheck = receipts()
    metrics, changes = aggregates(sizes)
    cover = coverage(sizes, metrics)
    contrasts(stats, recheck, sizes, changes, metrics, cover)
    for k in ("balance8","account8"):
        rec=read(k+".json")
        check(rec["status"]=="PASS" and rec["start"]>read("recheck8.json")["end"],"descriptive timing")
        check(rec.get("script",rec.get("sha256"))==sha(k+".py"),"post-test code")
        if k=="account8":
            check(rec["inputs"]==read("gate8.json")["results"],"descriptive link")
            bind(rec["files"])
        else:
            for site,d in rec["sites"].items():
                check(d["input"]==read("gate8.json")["results"][site],"post-test hash")
                for metric,a in d["balance"].items():
                    check(abs(sum(a["parts"].values())-a["total"])<1e-9,"partition")
                    item=next(row for row in csv.DictReader(public("contrasts.csv").open(encoding="utf8")) if row["site"]==site and row["group"]=="U" and row["metric"]==metric and row["right"]=="bprr")
                    check(abs(a["total"]/a["denominator"]-float(item["estimate"]))<1e-12,"active-set decomposition")
    print("PASS descriptive partitions and bindings")
    print("PASS public-only audit. Private hashes checked by receipt linkage only.")
