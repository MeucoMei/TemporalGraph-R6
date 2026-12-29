"""P7 synthetic checks. No data files, labels or learned models are loaded.

Run with python -B enumerate.py. scipy/HiGHS is used with distinct formulations:
a column for every feasible permutation versus assignment marginals.
Only enumerate.json beside this script is written.
"""
from collections import Counter
from functools import lru_cache
from itertools import permutations
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json

import sys

import numpy as np
import scipy
from scipy.optimize import linear_sum_assignment, linprog

EPS = 0.10
TOL = 1e-8
COUNTS = Counter()
MAX = Counter()
RNG = np.random.default_rng(701229)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def discrepancy(name, delta):
    value = float(np.max(np.abs(delta), initial=0.0))
    check(np.isfinite(value) and value < TOL, (name, value))
    MAX[name] = max(MAX[name], value)


def lp(c, le, rhs, eq, total, kind):
    COUNTS[kind] += 1
    ans = linprog(c, A_ub=le, b_ub=rhs, A_eq=eq, b_eq=total,
                  bounds=(0.0, None), method="highs-ds",
                  options={"primal_feasibility_tolerance": 1e-9,
                           "dual_feasibility_tolerance": 1e-9})
    check(ans.success, (kind, ans.message))
    return ans


@lru_cache(maxsize=None)
def all_columns(slots):
    # rows = possible outputs, entries = reciprocal ORIGINAL slot of each candidate
    n = len(slots)
    orders = np.asarray(list(permutations(range(n))), dtype=np.int64)
    e = np.empty_like(orders, dtype=float)
    e[np.arange(len(orders))[:, None], orders] = 1 / np.asarray(slots, float)
    return e


def protected_order(p, u):
    return [int(i) for i in np.argsort(-p, kind="stable") if u[i]]


def permutation_lp(slots, p, u):
    """Independent construction of each permutation's individual/prefix change."""
    e = all_columns(slots)
    b = e[0]
    idx = sorted(np.flatnonzero(u), key=lambda i: (-p[i], i))
    gains = e - b
    le = -np.column_stack((gains, np.cumsum(gains[:, idx], axis=1))).T
    rhs = np.r_[np.full(len(slots), EPS), np.zeros(len(idx))]
    ans = lp(-(e @ p), le, rhs, np.ones((1, len(e))), [1], "permutation_LPs")
    support = ans.x > TOL
    tight = ans.ineqlin.residual <= TOL
    independent = np.linalg.matrix_rank(np.vstack((np.ones(len(e)), le[tight])))
    check(support.sum() <= independent, "BFS support")
    COUNTS["all_permutation_columns_with_multiplicity"] += len(e)
    MAX["largest_permutation_BFS_support"] = max(MAX["largest_permutation_BFS_support"],
                                                int(support.sum()))
    return -ans.fun, ans.x @ e


def constraints(b, p, u, mode):
    n = len(b)
    g = np.eye(n)
    rhs = b - EPS
    idx = protected_order(p, u)
    if idx and mode != "individual":
        group = np.cumsum(np.eye(n)[idx], axis=0)
        if mode == "total":
            group = group[-1:]
        g = np.vstack((g, group))
        rhs = np.r_[rhs, group @ b]
    return g, rhs


def assignment_lp(slots, p, u, mode="prefix", decompose=True):
    """Y[i,k] is the probability of giving candidate i active slot k."""
    b = 1 / np.asarray(slots, float)
    n = len(b)
    g, rhs = constraints(b, p, u, mode)
    le = -np.kron(g, b)
    eq = np.vstack((np.kron(np.eye(n), np.ones(n)),
                    np.tile(np.eye(n), (1, n))[:-1]))
    ans = lp(-np.outer(p, b).ravel(), le, -rhs, eq, np.ones(2*n-1),
             "assignment_" + mode + "_LPs")
    y = ans.x.reshape(n, n)
    x = y @ b
    mu = -ans.ineqlin.marginals
    adjusted = p + mu @ g
    certified = np.maximum(mu, 0.0)
    upper = np.sort(p + certified @ g)[::-1] @ b - certified @ rhs
    discrepancy("sorting_dual_gap", upper - x @ p)
    discrepancy("dual_nonnegativity_violation", np.minimum(mu, 0.0))
    discrepancy("assignment_margins", np.r_[y.sum(0)-1, y.sum(1)-1])
    discrepancy("assignment_constraint_violation", np.minimum(g @ x - rhs, 0.0))
    discrepancy("objective_below_baseline", min(0., p @ (x - b)))
    if decompose:
        decompose_check(y, b, p, g, rhs, adjusted)
    return float(p @ x), x


def decompose_check(y, b, p, g, rhs, adjusted):
    """Decompose, then reoptimize weights over only this support to get a BFS."""
    residual = y.copy()
    n = len(p)
    exposure, weights, rebuilt = [], [], np.zeros_like(y)
    while np.max(residual) > 1e-10:
        row, slot = linear_sum_assignment((residual <= 1e-12).astype(float))
        step = float(residual[row, slot].min())
        check(step > 1e-12, "no perfect matching")
        residual[row, slot] -= step
        rebuilt[row, slot] += step
        weights.append(step)
        exposure.append(b[slot])
        check(len(weights) <= (n-1)**2 + 1, "Birkhoff support")
    e = np.asarray(exposure)
    tight_original = np.abs(g @ (y @ b) - rhs) <= TOL
    check(len(weights) <= min(len(b), 1+int(tight_original.sum())), "assignment vertex support")
    discrepancy("Birkhoff_rebuild", rebuilt-y)
    discrepancy("Birkhoff_expected_exposure", np.asarray(weights) @ e - y @ b)
    discrepancy("support_adjusted_score_gap", e @ adjusted - np.sort(adjusted)[::-1] @ b)
    le = -g @ e.T
    ans = lp(-(e @ p), le, -rhs, np.ones((1, len(e))), [1], "support_reduction_LPs")
    discrepancy("support_reduction_objective_gap", -ans.fun - p @ (y @ b))
    tight = ans.ineqlin.residual <= TOL
    bound = np.linalg.matrix_rank(np.vstack((np.ones(len(e)), le[tight])))
    k = int((ans.x > TOL).sum())
    check(k <= min(n, bound), "restricted BFS support")
    MAX["largest_Birkhoff_support"] = max(MAX["largest_Birkhoff_support"], len(e))
    MAX["largest_reduced_support"] = max(MAX["largest_reduced_support"], k)
    COUNTS["Birkhoff_decompositions"] += 1


def compare(slots, raw, mask):
    n = len(slots)
    p = np.asarray(raw, dtype=float)
    p /= p.sum()
    u = np.array([(mask >> i) & 1 for i in range(n)], dtype=bool)
    b = 1 / np.asarray(slots, float)
    vp, xp = permutation_lp(slots, p, u)
    va, xa = assignment_lp(slots, p, u)
    discrepancy("assignment_vs_all_permutations", va - vp)
    idx = protected_order(p, u)
    for x in [xp, xa]:
        discrepancy("individual_floor_shortfall", np.minimum(x-b+EPS, 0.0))
        discrepancy("U_prefix_shortfall", np.minimum(np.cumsum((x-b)[idx]), 0.0))
        discrepancy("conservation", x.sum()-b.sum())
        if idx:
            coeff = np.arange(len(idx), 0, -1, dtype=float)**2
            discrepancy("monotone_weight_shortfall", min(0., coeff @ (x-b)[idx]))
    vt, xt = assignment_lp(slots, p, u, mode="total", decompose=False)
    discrepancy("total_relaxation_below_prefix", min(0., vt-va))
    contiguous = not idx or (max(idx) - min(idx) + 1 == len(idx))
    if contiguous:
        COUNTS["contiguous_U_including_empty"] += 1
        discrepancy("contiguous_U_value_gap", vt-va)
        if len(np.unique(p[idx])) == len(idx):
            COUNTS["strict_U_contiguous_including_empty"] += 1
            discrepancy("strict_contiguous_U_prefix_shortfall",
                        np.minimum(np.cumsum((xt-b)[idx]), 0.0))
    if vt-va > TOL:
        COUNTS["strict_value_loss_if_prefix_required"] += 1
    if va-vp > TOL or vp-va > TOL:
        raise AssertionError((slots, raw, mask))
    COUNTS[f"length_{n}_comparisons"] += 1
    COUNTS["paired_cases"] += 1


def coverage():
    # For n<=4: every strict proxy order crossed with every protected subset.
    # n=5,6: every strict proxy order at least once, plus every protected subset
    # crossed with fixed order patterns, ties, a fresh proxy and gapped slots.
    for n in range(1, 7):
        slots = tuple(range(1, n+1))
        for order in permutations(slots):
            masks = range(1 << n) if n <= 4 else [int(RNG.integers(1 << n))]
            for mask in masks:
                compare(slots, order, mask)
        for mask in range(1 << n):
            if n >= 5:
                compare(slots, slots, mask)
                compare(slots, slots[::-1], mask)
                compare(slots, slots[::2] + slots[1::2], mask)
            compare(slots, 1 + np.arange(n) % 2, mask)
            compare(slots, RNG.uniform(0.01, 1.0, n), mask)
            # Unit tests of the generalized slot kernel, not a top-10 union.
            compare((1, 2, 4, 9, 13, 31)[:n], RNG.uniform(0.01, 1.0, n), mask)


def large_unions():
    # Explicitly use a real top-10 union construction on synthetic lists.
    for n in (11, 14, 21, 32):
        for k in range(8):
            p = RNG.random(n) if k else np.arange(1, n+1, dtype=float)
            p /= p.sum()
            u = RNG.random(n) < .55
            a = np.union1d(np.arange(10), np.argsort(-p, kind="stable")[:10])
            b = 1 / np.arange(1, n+1)
            _, xa = assignment_lp(tuple(a+1), p[a], u[a])
            x = b.copy()
            x[a] = xa
            delta = x-b
            idx = protected_order(p, u)
            discrepancy("extended_prefix_shortfall", np.minimum(np.cumsum(delta[idx]), 0.0))
            discrepancy("extended_individual_shortfall", np.minimum(delta+EPS, 0.0))
            discrepancy("extended_total_change", delta.sum())
            MAX["largest_active_union"] = max(MAX["largest_active_union"], len(a))
            COUNTS["larger_synthetic_union_cases"] += 1


def witness(probs, marked, lotteries, modes):
    # IDs and ranks in these exact rational examples are one-based.
    n = len(probs)
    b = [F(1, i+1) for i in range(n)]
    p = [F(i, sum(probs)) for i in probs]
    idx = sorted([i-1 for i in marked], key=lambda i: (-p[i], i))
    out = {"p": list(map(str, p)), "U_proxy_order": [i+1 for i in idx]}
    for mode, lottery in zip(modes, lotteries, strict=True):
        check(sum(w for w, _ in lottery) == 1, "mass")
        x = [sum(w * b[perm.index(i+1)] for w, perm in lottery) for i in range(n)]
        gain = sum(a*(s-t) for a, s, t in zip(p, x, b))
        risk = max(t-s for t, s in zip(b, x))
        pref = [sum(x[i]-b[i] for i in idx[:j]) for j in range(1, len(idx)+1)]
        if mode in ("prefix", "total", "individual"):
            val, _ = assignment_lp(tuple(range(1, n+1)), np.array(p, float),
                                   np.isin(np.arange(n), idx), mode)
            discrepancy("analytic_witness_vs_LP", val-float(sum(a*s for a, s in zip(p, x))))
            check(risk <= F(1, 10), "risk")
            if mode == "prefix":
                check(min(pref, default=0) >= 0, "prefix")
            if mode == "total":
                check(pref[-1] >= 0, "total")
        out[mode] = dict(lottery=[[str(w), perm] for w, perm in lottery],
                         x=list(map(str, x)), gain=str(gain), risk=str(risk),
                         U_prefix_changes=list(map(str, pref)))
    return out


def examples():
    bad = witness([6, 10, 1, 3], [1, 4],
                  [[(F(5, 6), [1, 2, 4, 3]), (F(1, 6), [2, 1, 4, 3])],
                   [(F(1), [1, 2, 4, 3])]], ["total", "prefix"])
    good = witness([2, 7, 11], [1, 3],
                   [[(F(1, 4), [1, 2, 3]), (F(3, 5), [1, 3, 2]), (F(3, 20), [3, 2, 1])],
                    [(F(4, 5), [1, 2, 3]), (F(1, 5), [2, 1, 3])],
                    [(F(1), [3, 2, 1])]], ["prefix", "BRM", "without_individual"])
    aligned = witness([35, 34, 1, 30], [2, 3],
                      [[(F(5, 6), [1, 2, 4, 3]), (F(1, 6), [2, 1, 4, 3])]],
                      ["prefix"])
    check(F(aligned["prefix"]["gain"]) == F(7, 300), "aligned")
    tied = witness([1, 1], [1, 2],
                   [[(F(4, 5), [1, 2]), (F(1, 5), [2, 1])],
                    [(F(1), [1, 2])]], ["total", "prefix"])
    check(F(bad["total"]["gain"]) - F(bad["prefix"]["gain"]) == F(1, 60), "gap")
    check(F(good["prefix"]["gain"]) - F(good["BRM"]["gain"]) == F(1, 25), "gain")
    check(F(good["without_individual"]["risk"]) > F(1, 10), "risk")
    baseline = sum(F(t, 20*i) for i, t in enumerate((2,7,11), start=1))
    counter = F(3,4)*(F(1,3)-baseline)
    check(counter == -F(3,32), "counterfactual")
    return {"group_total_insufficient": bad, "bidirectional": good,
            "ties_require_refinement": tied, "full_proxy_order_not_enough": aligned,
            "observationally_equivalent_response_models": {
                "baseline_expected_RR": str(baseline),
                "invariant_target_gain": good["prefix"]["gain"],
                "last_recipient_on_changed_display_gain": str(counter)}}


def main():
    witnesses = examples()
    coverage()
    large_unions()
    result = {"status": "PASS", "scope": "Synthetic checks only. No project or outcome data.",
              "epsilon": "1/10", "tolerance": TOL, "seed": 701229,
              "solver": "scipy.optimize.linprog highs-ds",
              "python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "counts": dict(COUNTS), "maximum": dict(MAX), "examples": witnesses,
              "coverage": ["All n! permutation columns in every comparison through n=6.",
                           "All strict proxy orders x all U masks through n=4.",
                           "For n=5,6 each strict order and each U mask covered, not Cartesian.",
                           "Additional tied, continuous and gapped-slot unit tests.",
                           "Larger synthetic top-10 unions use assignment and restricted-support LPs only."]}
    Path(__file__).with_suffix(".json").write_text(json.dumps(result, indent=2, sort_keys=True)
                                                   + "\n", encoding="utf-8")
    print(json.dumps({"counts": COUNTS, "maximum": MAX}, indent=2))


if __name__ == "__main__":
    main()
