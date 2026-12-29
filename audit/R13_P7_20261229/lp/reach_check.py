"""P7 post hoc synthetic falsification checks. No project inputs or outcome files.

Run python -B reach_check.py to write reach_check.json next to this script.
For active slots s_1<...<s_n with s_i=i for i<=K, put d_i=1/s_i.
U denotes protected candidates, in proxy order. Others form V. Baseline
candidate i occupies slot i, and S_j is the first j of U. Let a = |U|.
When V is nonempty put

  B = min(1, min_{K<=j<=a} (sum_{i<=j} d_i - b(S_j))/(d_K-d_{j+1})).

An empty minimum is ignored. With V empty define B=0. A top-K V excludes
at least one of S_j from the best j slots whenever j>=K. Even in the best
case this costs S_j at least d_K-d_{j+1} from its maximum. Thus B bounds
the probability of *any* V in the top K and that of each specified V.
Without individual floors this is attained: put U in proxy order, V last,
with the designated V first in V. With probability B insert that V at K
instead (when a<K it is already in the top K). Mixing this feasible lottery
with the baseline by min(1,epsilon/(d_1-d_n)) proves positive attainability
under every positive budget iff B>0. The statement concerns feasible
probability, not the probability under an objective-optimal assignment.

Stronger case checked here: under all floors with epsilon >= d_K-d_n,
B is still attainable for every specified V when the reference top K is
all U. In particular this includes K=10 and epsilon=1/10. Let F(j) be
the expected sum of the best j remaining U slots under that insertion
lottery. F(j)=D(j)-B(d_K-d_{j+1}) for j>=K and D(j) otherwise, where
D is the original slot prefix sum. F dominates the baseline sums of all
protected prefixes by construction. Both sorted lists of remaining slots
have decreasing discounts, so F has decreasing successive increments.
Give U a random internal order independent of insertion. The attainable
exposure vectors of U include every point in the convex hull of permutations
of these increments. Equivalently the total is F(a) and every subset S
has exposure at most F(|S|), by majorization. Let l=(b-epsilon)_+ on U.
For a prefix S_j and T containing S_j, b(S_j)+l(T minus S_j)<=F(|T|):
if all added floors vanish use monotonicity of F. Otherwise subtract at
least epsilon from b(T), enough for the maximal insertion loss. Therefore

  H(S)=min_{T containing S} [ F(|T|)-l(T) ]

is nonnegative with H(empty)=0. It is monotone and submodular by taking
unions and intersections of minimizing supersets. Adding to each l_i the
successive increment of H along the U order gives total F(a) and meets
every prefix floor. For arbitrary subsets, diminishing returns bound the
sum of these increments by H(S), so all subset upper bounds hold too.
The V floors are automatic since no reference V was in the top K. This
proves the strengthening without assuming that the first sorted U lottery
already obeys every floor. For smaller budgets equality need not hold.
"""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, permutations
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, block_diag, hstack, vstack

SEED = 170729
TOL = 1e-8
EPS = F(1, 10)
counts = Counter()
errors = Counter()
examples = {}
rng = np.random.default_rng(SEED)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def small(key, val):
    v = abs(float(val))
    require(np.isfinite(v) and v <= TOL, (key, v))
    errors[key] = max(errors[key], v)


def solve_lp(objective, eq, target, rows, bounds, formulation):
    result = linprog(-objective, A_ub=-rows, b_ub=-bounds, A_eq=eq,
                     b_eq=target, bounds=(0., None), method="highs-ds",
                     options={"primal_feasibility_tolerance": 1e-9,
                              "dual_feasibility_tolerance": 1e-9})
    require(result.success, result.message)
    counts[formulation + "_LPs"] += 1
    small("equality_residual", np.abs(result.eqlin.residual).max())
    small("inequality_shortfall", -result.ineqlin.residual.min(initial=0.))
    small("variable_negativity", -result.x.min(initial=0.))
    small("objective_outside_unit_interval", max(0., result.fun, -result.fun-1.))
    return float(-result.fun)


@lru_cache(maxsize=64)
def support(slots):
    # Every permutation appears once. Rows list candidates from best to worst.
    order = np.array(list(permutations(range(len(slots)))), dtype=int)
    inverse = order.argsort(axis=1)
    exposure = (1. / np.asarray(slots))[inverse]
    return inverse, exposure


def all_permutations(slots, k, U, V, designated, budget):
    rank, exposure = support(slots)
    nperm = len(rank)
    hit = (rank[:, V] < k).any(axis=1) if designated is None else rank[:, designated] < k
    delta = exposure - exposure[0]
    rows = np.cumsum(delta[:, U], axis=1).T
    rhs = np.zeros(len(U))
    if budget is not None:
        rows = np.vstack((rows, delta.T))
        rhs = np.r_[rhs, np.full(len(slots), -float(budget))]
    counts["permutation_columns_with_multiplicity"] += nperm
    return solve_lp(hit.astype(float), np.ones((1, nperm)), np.ones(1), rows, rhs,
                    "permutation_any" if designated is None else "permutation_specific")


def assignment_constraints(slots, U, budget):
    n = len(slots)
    discounts = 1. / np.array(slots)
    incidence = np.zeros((len(U), n))
    for j in range(len(U)):
        incidence[j, list(U[:j+1])] = 1.
    rhs = incidence @ discounts
    if budget is not None:
        incidence = np.vstack((incidence, np.eye(n)))
        rhs = np.r_[rhs, discounts - float(budget)]
    return csr_matrix(np.kron(incidence, discounts)), rhs


@lru_cache(maxsize=16)
def assignment_eq(n):
    # Candidate rows, slot columns. Drop the last redundant column equation.
    return csr_matrix(np.vstack((np.kron(np.eye(n), np.ones(n)), np.tile(np.eye(n), (1,n))[:-1])))


def specific_assignment(slots, k, U, designated, budget):
    n = len(slots)
    objective = np.zeros((n, n))
    objective[designated, :k] = 1.
    rows, rhs = assignment_constraints(slots, U, budget)
    return solve_lp(objective.ravel(), assignment_eq(n), np.ones(2*n-1),
                    rows, rhs, "assignment_specific")


@lru_cache(maxsize=64)
def any_structure(n, k, protected_set):
    # A single assignment's expected count of top-K V is NOT an event probability.
    # Disaggregate by first V slot in [0,K), or K for no V. In each block row and
    # column sums equal the block mass. The forbidden zero pattern defines a face
    # of a rescaled Birkhoff polytope, so the formulation is exact.
    fresh = np.isin(np.arange(n), protected_set)
    eq = assignment_eq(n)
    objectives, blocks, kept = [], [], []
    for j in range(k+1):
        allow = np.ones((n, n), bool)
        allow[~fresh, :j] = False
        if j < k:
            allow[fresh, j] = False
        idx = np.flatnonzero(allow.ravel())
        kept.append(idx)
        blocks.append(hstack((eq[:, idx], -np.ones((2*n-1,1)))))
        objectives.append(np.r_[np.zeros(len(idx)), float(j < k)])
    mass = np.zeros(sum(map(len, objectives)))
    mass[np.cumsum(list(map(len, objectives)))-1] = 1.
    matrix = vstack((block_diag(blocks), csr_matrix(mass)), format="csr")
    return matrix, np.concatenate(objectives), kept


def any_assignment(slots, k, U, budget):
    eq, objective, kept = any_structure(len(slots), k, tuple(sorted(U)))
    rows, rhs = assignment_constraints(slots, U, budget)
    all_rows = hstack([hstack((rows[:, idx], csr_matrix((len(rhs),1)))) for idx in kept],
                      format="csr")
    return solve_lp(objective, eq, np.r_[np.zeros(eq.shape[0]-1),1.], all_rows, rhs,
                    "assignment_any_first_V_blocks")


def analytic(slots, k, U, V):
    d = [F(1, s) for s in slots]
    above = [(sum(d[:j])-sum(d[i] for i in U[:j])) / (d[k-1]-d[j])
             for j in range(k, len(U)+1)] if V else []
    B = min([F(1), *above]) if V else F(0)
    blocked_at = [j for j in range(k, len(U)+1) if set(U[:j]) == set(range(j))]
    require((B == 0) == (not V or bool(blocked_at)), "exact zero criterion")
    require(F(0) <= B <= F(1), "bound range")
    return B, blocked_at, d


def explicit_mix(U, V, k, d, B, designated):
    line = list(U) + [designated] + [i for i in V if i != designated]
    insert = line.copy()
    if len(U) >= k:
        insert.remove(designated)
        insert.insert(k-1, designated)
    x = [(1-B)*d[line.index(i)] + B*d[insert.index(i)] for i in range(len(d))]
    require((1-B)*int(line.index(designated)<k) + B*int(insert.index(designated)<k) == B,
            "explicit attainment")
    require(all(sum(x[i]-d[i] for i in U[:j]) >= 0 for j in range(1,len(U)+1)),
            "exact witness prefix")
    if max(b-z for b,z in zip(d,x)) > EPS:
        counts["sorted_witness_needs_floor_check"] += 1
    counts["exact_rational_witnesses"] += 1


def record(label, slots, k, U, B, which, value):
    if label not in examples:
        examples[label] = dict(slots=slots, top_k=k, U_order_one_based=[int(i)+1 for i in U],
                               B=str(B), event="any" if which is None else int(which)+1,
                               optimum_with_fixed_floor=value)


def one(slots, k, U):
    n = len(slots)
    require(tuple(sorted(set(slots))) == slots and slots[:k] == tuple(range(1,k+1)), "slots")
    V = tuple(i for i in range(n) if i not in U)
    B, blocked_at, d = analytic(slots, k, U, V)
    empty_top = all(i >= k for i in V)
    counts["cases"] += 1
    counts["n_"+str(n)] += 1
    counts["K_"+str(k)] += 1
    counts["gapped_cases"] += int(slots[-1] > n)
    counts["full_permutation_cases"] += int(n<=6)
    counts["reference_top_K_all_U"] += int(empty_top)
    counts["nonempty_V_zero_cases"] += int(bool(V) and not B)
    counts["fractional_B_cases"] += int(0<B<1)
    # Can this list arise as a union of two actual top-K lists, the second
    # respecting the prescribed protected order? It must include all tail
    # candidates. The shortest U prefix containing all U tail members, plus
    # all V tail members, is a necessary and sufficient inclusion test.
    last_tail = max([j+1 for j,i in enumerate(U) if i>=k], default=0)
    tail_v = sum(i>=k for i in V)
    compatible = last_tail + tail_v <= k
    if compatible:
        q = max(last_tail,k-len(V))
        proxy = U[:q] + tuple(sorted(V, reverse=True))[:k-q]
        require(len(proxy)==k and set(range(k)).union(proxy)==set(range(n)), "actual union")
        counts["two_top_K_compatible"] += 1
        if k==10:
            counts["two_top10_compatible"] += 1
        if V and empty_top:
            E = sum(d[i] for i in V) - sum(d[len(U):])
            joint = min(F(1), E / (d[k-1]-d[len(U)]))
            require(joint==B, "last prefix sufficient for sharp entry bound")
            require((B==0)==(set(U)==set(range(len(U)))), "zero iff separation")
            counts["joint_exact_group_formula_cases"] += 1
            counts["joint_fractional_bounds"] += int(0<B<1)
    require(k!=10 or compatible, "K=10 union inadmissible")
    deep = bool(V) and B==0 and len(U) not in blocked_at
    counts["prefix_only_zero_cases"] += int(deep)
    if n==1:
        alpha = F(1)
    else:
        alpha = min(F(1), EPS/(d[0]-d[-1]))
    budgets = [None, EPS]
    if empty_top and V and EPS < d[k-1]-d[-1]:
        budgets.append(d[k-1]-d[-1])
    for which in (None, *V):
        if which is not None:
            explicit_mix(U, V, k, d, B, which)
        for budget in budgets:
            event = "any" if which is None else "specific"
            if which is None:
                value = any_assignment(slots, k, U, budget)
            else:
                value = specific_assignment(slots, k, U, which, budget)
            if n <= 6:
                reference = all_permutations(slots, k, U, V, which, budget)
                small(event+"_vs_permutation", value-reference)
            small(event+"_bound_excess", max(0.,value-float(B)))
            if budget is None:
                small(event+"_no_individual_tightness", value-float(B))
                counts["exact_without_floors_"+event] += 1
            elif budget >= d[k-1]-d[-1] and empty_top:
                small(event+"_sufficient_budget_tightness", value-float(B))
                counts["sufficient_budget_"+event] += 1
            if budget==EPS:
                small(event+"_mixed_lower_shortfall", max(0.,float(alpha*B)-value))
                require((value>TOL)==(B>0), ("zero criterion",slots,k,U,which,value,B))
                counts["positive_iff_B_positive_"+event] += 1
                if deep:
                    record("prefix_obstruction_beyond_total", slots, k, U, B, which, value)
                if B>0 and value < float(B)-TOL:
                    counts["fixed_budget_strict_gap_"+event] += 1
                    record("small_budget_strict_gap_"+event, slots, k, U, B, which, value)
                if k==10 and empty_top and V:
                    counts["top10_budget_tight_"+event] += 1
                    if 0<B<1:
                        record("fractional_top10_"+event, slots, k, U, B, which, value)


def run():
    # All ordered U subsets and every cutoff for small n.
    for n in range(1,5):
        for q in range(n+1):
            for U in permutations(range(n), q):
                for k in range(1,n+1):
                    one(tuple(range(1,n+1)), k, U)
    # All masks of size n=5 and 6 with one seeded internal order per mask.
    # Include gapped slots and force additional reference-top-K-all-U cases.
    for n in [5,6]:
        for mask in range(1<<n):
            U = tuple(int(i) for i in rng.permutation(n) if mask & (1<<int(i)))
            k = int(rng.integers(1,n+1))
            one(tuple(range(1,n+1)), k, U)
        for k in range(1,n):
            for extra in (0,1,2):
                q = min(n-1,k+extra)
                gaps = tuple(sorted(int(t) for t in rng.choice(np.arange(k+1,38), n-k, replace=False)))
                more = rng.choice(np.arange(k,n),q-k,replace=False)
                U = tuple(int(i) for i in rng.permutation([*range(k), *more]))
                one(tuple(range(1,k+1))+gaps,k,U)
    # Original cutoff and budget on synthetic top-ten unions. The remaining
    # activity slots can be far from rank 11. No factorial enumeration here.
    for tail, U in [
        ((12,25), tuple(range(10))),
        ((13,15,19), (11,)+tuple(range(10))),
        ((12,41,90), (11,)+tuple(range(10))),
        ((19,28,55,61,72), (14,11,0,1,2,3,4,5,6,7,8,9)),
        ((14,20,23,37), (11,1,2,3,4,5,6,7,8,9,0)),
        ((12,13,16,25,29,31,47,66,80,119), (18,11,17,19,2,4,6,8,0,1,3,5,7,9)),
    ]:
        one(tuple(range(1,11))+tail,10,U)
    require(counts["prefix_only_zero_cases"]>0, "missing stronger obstruction")
    require(counts["fixed_budget_strict_gap_specific"]>0, "missing small budget gap")
    require("fractional_top10_specific" in examples, "missing intermediate top-10")
    result = dict(status="PASS",scope="Synthetic only. No data, models, outcomes or score replays.",
        coverage=["n=1..4: every ordered U subset and every K on contiguous slots.",
                  "n=5,6: all masks with seeded orders plus noncontiguous slot cases.",
                  "All n! permutations in every LP comparison through n=6.",
                  "Six additional K=10 top-ten unions use assignment LPs only.",
                  "General subsets include orders impossible for the actual union. Check compatibility separately.",
                  "For every case check any-V event and separately every designated V.",
                  "Same solver for independent formulations. Numerical checks do not replace proof."],
        seed=SEED, generator="numpy.default_rng PCG64", fixed_budget="1/10",
        extra_budget="d_K-d_n when greater than the fixed budget and top K all U",
        solver="scipy.optimize.linprog highs-ds", solver_tolerance=1e-9,
        check_tolerance=TOL, python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__,
        counts=dict(counts), maximum_abs_errors=dict(errors), examples=examples,
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    text = json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)
    with Path(__file__).with_suffix(".json").open("w", encoding="utf-8", newline="\n") as f:
        f.write(text+"\n")
    print(text)


if __name__=="__main__":
    run()
