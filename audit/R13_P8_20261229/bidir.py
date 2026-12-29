"""Double-stochastic assignment on the union of the two top tens.

Indices are already in public tie-key order. No outcome or target argument.
solve returns analytic utilities. lottery and draw are deployment helpers.
"""
from functools import lru_cache

import numpy as np
from scipy.optimize import linear_sum_assignment, linprog


TOL = 1e-7
MOVE = 1e-8
BUDGET = .10
MODES = ("prefix", "total", "individual")


def _require(condition, label):
    if not condition:
        raise ValueError(label)


@lru_cache(maxsize=21)
def _equalities(k):
    ids = np.arange(k*k)
    eq = np.zeros((2*k, k*k))
    eq[ids // k, ids] = 1.
    eq[k + ids % k, ids] = 1.
    return eq


def _assignment(base_order, proxy, stranger, mode):
    order = np.asarray(base_order)
    score = np.asarray(proxy, dtype=np.float64)
    fresh = np.asarray(stranger)
    n = order.size
    _require(mode in MODES and n > 0, "invalid mode or length")
    _require(order.shape == score.shape == fresh.shape == (n,), "unaligned input")
    _require(order.dtype.kind in "ui" and fresh.dtype.kind == "b", "input types")
    _require(np.isfinite(score).all() and order.min() >= 0 and order.max() < n,
             "invalid index or score")
    rank = np.empty(n, dtype=np.int64)
    rank[order] = np.arange(n, dtype=np.int64)
    top = min(10, n)
    _require(np.array_equal(rank[order], np.arange(n)), "not a permutation")
    # Stable sort on indices, with scores descending, resolves all ties.
    q = np.argsort(-score, kind="stable")[:top]
    pos = np.r_[np.arange(top), np.sort(rank[q][rank[q] >= top])]
    ids = order[pos]
    k = len(ids)
    rr = 1. / (pos + 1)
    p = np.exp(score[ids] - score[ids].max())
    mark = fresh[ids]
    idx = np.flatnonzero(mark)
    idx = idx[np.lexsort((ids[idx], -score[ids[idx]]))]
    # All inactive terms cancel from every prefix and total. Repetitions
    # of identical zero-change constraints add nothing to the feasible set.
    C = np.cumsum(np.eye(k)[idx], axis=0)
    extra = C if mode == "prefix" else C[-1:] if mode == "total" else C[:0]
    G = np.vstack((np.eye(k), extra))
    b = G @ rr
    b[:k] -= BUDGET
    # Rows represent candidates in baseline order, columns represent slots.
    sol = linprog(-np.outer(p, rr).ravel(), A_ub=-np.kron(G, rr), b_ub=-b,
                  A_eq=_equalities(k), b_eq=np.ones(2*k), bounds=(0, None),
                  method="highs-ds", options={"primal_feasibility_tolerance": 1e-9,
                                              "dual_feasibility_tolerance": 1e-9})
    if not sol.success:
        raise ArithmeticError("HiGHS assignment: " + sol.message)
    Y = sol.x.reshape(k, k)
    x = Y @ rr
    change = x - rr
    # For Gx >= b and lambda >= 0, max (p+G'lambda)'x-lambda'b
    # over the assignment polytope is an upper bound by rearrangement.
    lam = np.maximum(0., -sol.ineqlin.marginals)
    upper = np.sort(p + G.T @ lam)[::-1] @ rr - lam @ b
    gap = float(upper - p @ x)
    residual = float(max(0., -Y.min(), Y.max()-1., abs(Y.sum(0)-1.).max(),
                         abs(Y.sum(1)-1.).max(), (b-G@x).max()))
    d = dict(active=k, n_strangers=len(idx), max_loss=float(max(0., -change.min())),
             prefix_violation=float(max(0., -(C @ change).min(initial=0.))),
             total_change=float(change[mark].sum()), utility_gain=float(p @ change),
             gap=gap, n_up=int(np.sum(change[mark] > MOVE)),
             n_down=int(np.sum(change[mark] < -MOVE)),
             opposite=int(np.any(change[mark] > MOVE) and np.any(change[~mark] < -MOVE)),
             residual=residual)
    if (not np.isfinite(list(d.values())).all() or residual > TOL or abs(gap) > TOL or
            d["max_loss"] > BUDGET + TOL or d["utility_gain"] < -TOL or
            (mode == "prefix" and d["prefix_violation"] > TOL) or
            (mode != "individual" and d["total_change"] < -TOL)):
        raise ArithmeticError("invalid assignment certificate " + repr(d))
    return rank, pos, ids, Y, d


def solve(base_order, proxy, stranger, mode="prefix"):
    """Return rows indexed by original ID with expected RR, Hits@1,3,10 and diagnostics.

    n_strangers counts active strangers. gap is the signed excess of the
    sorting bound over attained proxy utility, subject to numerical roundoff.
    """
    rank, pos, ids, Y, d = _assignment(base_order, proxy, stranger, mode)
    m = np.empty((len(rank), 4), dtype=np.float64)
    m[:, 0] = 1. / (rank + 1)
    for j, r in enumerate((1, 3, 10), 1):
        m[:, j] = rank < r
    m[ids] = Y @ m[ids]
    return m, d


def decompose(Y):
    """Birkhoff decomposition. Each output permutation maps slots to rows."""
    original = np.asarray(Y, dtype=np.float64)
    k = len(original)
    _require(k > 0 and original.shape == (k, k) and np.isfinite(original).all(),
             "invalid assignment")
    _require(original.min() >= -TOL and abs(original.sum(0)-1).max() <= TOL
             and abs(original.sum(1)-1).max() <= TOL, "not doubly stochastic")
    rest = original.copy()
    weights, permutations = [], []
    slots = np.arange(k)
    for _ in range(k*k):
        # A perfect matching in the positive support exists at each exact step.
        # The only allowable remainder is floating-point reconstruction error.
        if rest.max() <= 1e-14:
            break
        _, perm = linear_sum_assignment(rest.T <= 0.)
        weight = float(rest[perm, slots].min())
        if weight <= 0.:
            break
        weights.append(weight)
        permutations.append(perm)
        rest[perm, slots] -= weight
    mass = sum(weights)
    _require(abs(mass-1.) <= TOL, "unresolved Birkhoff mass")
    probs = np.asarray(weights) / mass
    rebuilt = np.zeros_like(original)
    for w, perm in zip(probs, permutations):
        rebuilt[perm, slots] += w
    _require(abs(rebuilt-original).max() <= TOL, "Birkhoff reconstruction")
    return probs, np.asarray(permutations)


def lottery(base_order, proxy, stranger, mode="prefix"):
    """Return active zero-based slots, weights and ID rows in slot order."""
    _, pos, ids, Y, _ = _assignment(base_order, proxy, stranger, mode)
    prob, permutations = decompose(Y)
    return pos, prob, ids[permutations]


def draw(base_order, proxy, stranger, rng, mode="prefix"):
    """Sample a complete ordering. Guarantees apply in expectation, not per draw."""
    slots, weights, assignments = lottery(base_order, proxy, stranger, mode)
    order = np.array(base_order, copy=True)
    order[slots] = assignments[rng.choice(len(weights), p=weights)]
    return order
