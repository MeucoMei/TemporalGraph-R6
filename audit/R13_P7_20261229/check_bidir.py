"""Synthetic-only Birkhoff, constraint, and independent optimum checks for bidir."""
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.optimize import linprog

import bidir


def verify(ok, label):
    if not ok:
        raise ArithmeticError(label)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def exhaustive_lp(order, p, stranger, mode):
    """Use a different LP whose variables are probabilities over every order."""
    n = len(order)
    rewards = 1. / np.arange(1, n+1)
    prior = rewards[np.argsort(order)]
    rr = rewards[np.argsort(np.array(list(itertools.permutations(range(n)))), axis=1)]
    groups = sorted(np.flatnonzero(stranger), key=lambda i: (-p[i], i))
    required = [groups[:i+1] for i in range(len(groups))]
    if mode == "total":
        required = required[-1:]
    elif mode == "individual":
        required = []
    rows = list((prior - rr).T)
    limits = [.1] * n
    for prefix in required:
        rows.append(prior[prefix].sum() - rr[:, prefix].sum(axis=1))
        limits.append(0.)
    c = np.exp(p-p.max())
    res = linprog(-((rr-prior) @ c), A_ub=np.array(rows), b_ub=np.array(limits),
                  A_eq=np.ones((1, len(rr))), b_eq=np.ones(1), method="highs-ipm",
                  options={"primal_feasibility_tolerance": 1e-9,
                           "dual_feasibility_tolerance": 1e-9})
    verify(res.success, "permutation LP")
    return -res.fun


def check_case(order, p, stranger, mode, rng):
    n = len(order)
    t = time.perf_counter()
    m, d = bidir.solve(order, p, stranger, mode)
    sec = time.perf_counter() - t
    rank = np.argsort(order) + 1
    prior = np.column_stack([1./rank, rank <= 1, rank <= 3, rank <= 10])
    proxy_order = np.lexsort((np.arange(n), -p))
    active = np.union1d(order[:10], proxy_order[:10])
    inactive = np.setdiff1d(np.arange(n), active)
    verify(np.array_equal(m[inactive], prior[inactive]), "inactive changed")
    verify(m.shape == (n, 4) and np.isfinite(m).all(), "shape")
    verify(abs(m.sum(0) - prior.sum(0)).max() <= 1e-7, "mass")
    verify(m.min() >= -1e-7 and m.max() <= 1+1e-7 and
           np.diff(m[:, 1:], axis=1).min() >= -1e-7, "metric boundary")
    dx = m[:, 0] - prior[:, 0]
    group = proxy_order[stranger[proxy_order]]
    prefix = np.cumsum(dx[group])
    loss = float(max(0., -dx.min()))
    violation = float(-prefix.min(initial=0.))
    total = float(dx[stranger].sum())
    utility = float(np.sum(np.exp(p - p.max()) * dx))
    verify(loss <= .1+1e-7 and utility >= -1e-7, "loss or improvement")
    verify(mode != "prefix" or violation <= 1e-7, "stranger prefix")
    verify(mode == "individual" or total >= -1e-7, "stranger total")
    expect = dict(active=len(active), n_strangers=int(stranger[active].sum()), max_loss=loss,
                  prefix_violation=violation, total_change=total, utility_gain=utility,
                  n_up=int((dx[stranger] > 1e-8).sum()), n_down=int((dx[stranger] < -1e-8).sum()),
                  opposite=int((dx[stranger] > 1e-8).any() and (dx[~stranger] < -1e-8).any()))
    verify(set(d) == set(expect) | {"gap", "residual"}, "diagnostic keys")
    verify(max(abs(d[k]-v) for k,v in expect.items()) < 1e-7, "diagnostic values")
    verify(abs(d["gap"]) <= 1e-7 and d["residual"] <= 1e-7, "certificate")
    slots, probs, assignments = bidir.lottery(order, p, stranger, mode)
    verify(np.array_equal(np.sort(order[slots]), active), "slots")
    verify((probs > 0).all() and abs(probs.sum()-1) < 1e-7, "lottery")
    rebuilt = np.zeros_like(m)
    for w, perm in zip(probs, assignments):
        verify(np.array_equal(np.sort(perm), active), "Birkhoff permutation")
        rebuilt[perm] += w * prior[order[slots]]
    err = float(abs(rebuilt[active] - m[active]).max())
    verify(err < 1e-7, "analytic versus lottery")
    sample = bidir.draw(order, p, stranger, rng, mode)
    verify(np.array_equal(np.sort(sample), np.arange(n)), "draw not a permutation")
    verify(np.array_equal(np.argsort(sample)[inactive]+1, rank[inactive]), "draw changed tail")
    delta = None
    if n <= 6:
        delta = abs(float(exhaustive_lp(order, p, stranger, mode)) - utility)
        verify(delta < 1e-7, "permutation mixture optimum")
    return d, sec, err, delta


def main():
    start = time.perf_counter()
    seed = 700102
    rng = np.random.default_rng(seed)
    sampler = np.random.default_rng(seed+1)
    here = Path(__file__).resolve().parent
    dest = here / "check_bidir.json"
    verify(not dest.exists(), "existing receipt")
    record = dict(scope="Synthetic inputs only. No model or observed data.",
                  utc=datetime.now(timezone.utc).isoformat(), seed=seed, draw_seed=seed+1,
                  python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                  sha256={k:digest(here/k) for k in ("bidir.py", "check_bidir.py")},
                  checks="Stable top-ten union, all-prefix, loss, gradient-free dual bound, lottery moments and draw support.",
                  reference="Every permutation as a column with HiGHS-IPM, n <= 6.",
                  tolerance=1e-7)
    cases, errors, ref, gaps, violations, costs = [], [], [], [], [], []
    counts = {name:0 for name in ("prefix", "individual", "total")}
    opposite = 0
    for n in (1,2,3,4,5,6,10,11,20,101,16000):
        for j in range(8):
            order = rng.permutation(n)
            s = rng.random(n) < [0., 1., .5, .3, .95, .99, .4, .6][j]
            p = rng.normal(size=n)
            if j == 0:
                p[:] = 0.
            elif j == 1:
                p = p.round(1)
            elif j == 2:
                p[order] = np.arange(n)
            elif j == 3:
                p[order] = -np.arange(n)
            elif j == 4:
                p *= 1e-6
            elif j == 5:
                p *= 30.
            gains = {}
            for mode in counts:
                d, sec, err, delta = check_case(order, p, s, mode, sampler)
                counts[mode] += 1
                gains[mode] = d["utility_gain"]
                opposite += int(mode == "prefix" and d["opposite"])
                errors.append(err)
                gaps.append(abs(d["gap"]))
                violations.append(d["residual"])
                if n == 16000:
                    costs.append(sec)
                if delta is not None:
                    ref.append(delta)
            verify(gains["prefix"] <= gains["total"]+1e-7 and
                   gains["total"] <= gains["individual"]+1e-7, "nesting")
            cases.append(n)
    verify(opposite > 0, "no opposite movement observed")
    record.update(status="PASS", inputs=len(cases), modes=counts, assignment_checks=sum(counts.values()),
                  lottery_checks=len(errors), max_lottery_error=max(errors),
                  permutation_checks=len(ref), max_optimum_difference=max(ref),
                  max_abs_dual_gap=max(gaps), max_residual=max(violations),
                  prefix_opposite_cases=opposite, n16000_timed_calls=len(costs),
                  n16000_median_solve_seconds=float(np.median(costs)),
                  elapsed_seconds=time.perf_counter()-start)
    with dest.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
