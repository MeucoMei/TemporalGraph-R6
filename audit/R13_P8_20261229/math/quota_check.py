"""Post hoc mathematical checks on synthetic orders only, with exact fractions.

Run with python -B quota_check.py. The only output file is quota_check.json.
This script is independent of scoring, fitting, and any experimental datasets.
"""
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations, permutations
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import scipy
from scipy.optimize import linprog

SEED = 180729
TOL = 1e-8
counts, errors = Counter(), Counter()
examples = {}
rng = np.random.default_rng(SEED)
ZERO = Q(0)


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def small(key, x):
    e = abs(float(x))
    require(np.isfinite(e) and e < TOL, (key, e))
    errors[key] = max(errors[key], e)


def csum(values):
    a = [ZERO]
    for v in values:
        a.append(a[-1]+v)
    return a


def capacity(d, k, a, r):
    # Mixture of best remaining U slots at the two neighboring counts.
    m = int(r)
    t = r - m

    def fixed(h):
        slots = list(d[:k-h]) + list(d[k:a+h])
        require(len(slots)==a, "expected a remaining positions")
        return csum(slots)

    low = fixed(m)
    if t==0:
        return low
    return [(1-t)*x+t*y for x,y in zip(low,fixed(m+1))]


def exact(slots, k, order, q):
    n, a = len(slots), len(order)
    r = sum(q, ZERO)
    require(0 <= r <= k and all(0 <= t <= 1 for t in q), "quota domain")
    require(len(q)==n-a and len(set(order))==a and set(range(k))<=set(order), "groups")
    require(tuple(sorted(set(slots)))==slots and slots[:k]==tuple(range(1,k+1)), "slots")
    d = [Q(1,s) for s in slots]
    e = d[k-1]
    b = [d[i] for i in order]
    floor = [max(ZERO,x-e) for x in b]
    baseline = csum(b)
    f = capacity(d,k,a,r)
    H, worst = [], []
    for j in range(a+1):
        outside = csum(sorted(floor[j:], reverse=True))
        values = [f[j+t]-cost for t,cost in enumerate(outside)]
        H.append(min(values))
        worst.append(values.index(H[-1]))
    if H[0]<0:
        return None, dict(capacity=f, witness_j=0, witness_extra=worst[0])
    prices = [ZERO]+[(baseline[j]-H[j])/j for j in range(1,a+1)]
    tau = max(prices)
    w = prices.index(tau)
    naive = max([ZERO]+[(baseline[j]-f[j])/j for j in range(1,a+1)])
    # H[j] = floor of S_j plus the monotonized residual capacity of S_j.
    y = [H[i+1]-H[i] for i in range(a)]
    require(H[0]==0 and H[a]==f[a], "fixed total")
    require(all(y[i]>=floor[i] for i in range(a)), "individual feasibility")
    require(all(v<=c for v,c in zip(csum(sorted(y, reverse=True)),f)), "majorization")
    require(all(v>=value-j*tau for j,(v,value) in enumerate(zip(csum(y),baseline))),
            "protected prefixes")
    if r<=1:
        single = max([ZERO]+[(r*(e-d[j])-(sum(d[:j])-baseline[j]))/j
                             for j in range(k,a+1)]) if q else ZERO
        require(tau==naive==single, "one-entry formula")
        counts["one_entry_exact"] += 1
        tail_ends = max([j+1 for j,i in enumerate(order) if i>=k], default=0)
        if q and tail_ends+len(q)<=k:
            E = sum(d[:a])-sum(b)
            require(tau==max(ZERO,(r*(e-d[a])-E)/a), "two-top-K one-entry simplification")
            counts["one_entry_compatible_union_exact"] += 1
    return tau, dict(capacity=f, naive=naive, witness_j=w, witness_extra=worst[w], U_exposure=y)


def solve(objective, eq, eq_rhs, le, rhs, tag):
    res = linprog(objective, A_eq=eq, b_eq=eq_rhs, A_ub=le, b_ub=rhs,
                  bounds=(0.,None), method="highs-ds",
                  options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9})
    counts[tag+"_LPs"] += 1
    if res.status==2:
        counts[tag+"_infeasible"] += 1
        return None
    require(res.success, (tag,res.message))
    small("equality_residual", np.max(np.abs(res.eqlin.residual)))
    small("inequality_shortfall", -res.ineqlin.residual.min(initial=0.))
    small("variable_negativity", -res.x.min(initial=0.))
    return float(res.fun)


@lru_cache(maxsize=64)
def support(slots):
    order = np.array(list(permutations(range(len(slots)))),dtype=int)
    rank = np.argsort(order, axis=1)
    return rank, (1. / np.array(slots))[rank]


def permutation_lp(slots, k, order, v, q):
    # One variable per complete output plus tau. No support restriction.
    rank, exposure = support(slots)
    loss = exposure[0]-exposure
    rows = loss.T.tolist()
    rhs = [1/k]*len(slots)
    for i,quota in zip(v,q):
        rows.append(-(rank[:,i]<k).astype(float))
        rhs.append(-float(quota))
    for j in range(1,len(order)+1):
        rows.append(loss[:,order[:j]].mean(axis=1))
        rhs.append(0.)
    le = np.column_stack((rows, np.r_[np.zeros(len(slots)+len(v)), -np.ones(len(order))]))
    objective = np.r_[np.zeros(len(rank)),1.]
    counts["columns_with_multiplicity"] += len(rank)
    return solve(objective, np.array([1.-objective]), [1.], le, rhs, "permutation")


@lru_cache(maxsize=32)
def eq_matrix(n):
    eq = np.vstack((np.kron(np.eye(n),np.ones(n)),np.tile(np.eye(n),(1,n))[:-1]))
    return np.column_stack((eq,np.zeros(2*n-1)))


def assignment_lp(slots, k, order, V, q):
    # A separate LP on marginal assignments and tau. No assumed occupancy count.
    n = len(slots)
    d = 1. / np.asarray(slots)
    rr = np.kron(np.eye(n),d)
    hit = np.kron(np.eye(n),np.arange(n)<k)
    pref = np.cumsum(rr[list(order)],axis=0)
    rows = np.vstack((rr,hit[list(V)],pref))
    slack = np.r_[np.zeros(n+len(V)),np.arange(1,len(order)+1)]
    rhs = np.r_[d-d[k-1],np.array(q,float),np.cumsum(d[list(order)])]
    return solve(np.r_[np.zeros(n*n),1.],eq_matrix(n),np.ones(2*n-1),
                 -np.column_stack((rows,slack)),-rhs,"assignment")


def quota_marginals(q):
    # Exact integration over a common random shift on the unit circle.
    r = sum(q, ZERO)
    cum = csum(q)
    cuts = sorted({ZERO,Q(1),*(j%1 for j in cum)})
    marg = [ZERO]*len(q)
    more = ZERO
    for left,right in zip(cuts,cuts[1:]):
        shift = (left+right)/2
        chosen = [i for i in range(len(q)) if any(
            cum[i] <= shift+j < cum[i+1] for j in range(int(r)+1))]
        require(len(chosen) in {int(r),int(r)+1},"two-count support")
        for i in chosen:
            marg[i] += right-left
        if len(chosen)>int(r):
            more += right-left
    require(marg==list(q) and more==r-int(r),"systematic sample")
    counts["systematic_quota_checks"] += 1


def check(slots, k, order, q, label=None):
    n = len(slots)
    v = tuple(i for i in range(n) if i not in order)
    quota_marginals(q)
    tau, info = exact(slots,k,order,q)
    possible_union = max([i+1 for i,u in enumerate(order) if u>=k],default=0)+len(v)<=k
    counts["cases"] += 1
    counts["two_top_K_compatible"] += int(possible_union)
    counts["gapped_cases"] += int(slots[-1]>n)
    counts["K_"+str(k)] += 1
    counts["n_"+str(n)] += 1
    counts["multi_positive"] += int(sum(x>0 for x in q)>=2)
    counts["total_above_one"] += int(sum(q)>1)
    counts["total_fractional"] += int(sum(q)%1!=0)
    counts["feasible"] += int(tau is not None)
    counts["infeasible"] += int(tau is None)
    counts["zero_price"] += int(tau==0)
    counts["strict_compensation"] += int(tau is not None and tau>info["naive"])
    va = assignment_lp(slots,k,order,v,q)
    require((va is None)==(tau is None), ("assignment feasibility",slots,k,order,q))
    if va is not None:
        small("assignment_vs_exact",va-float(tau))
    if n<=6:
        vp = permutation_lp(slots,k,order,v,q)
        require((vp is None)==(tau is None), ("permutation feasibility",slots,k,order,q))
        if vp is not None:
            small("permutation_vs_exact",vp-float(tau))
            small("assignment_vs_permutation",va-vp)
    if label:
        examples[label] = dict(slots=slots, K=k, protected_proxy_order_one_based=[i+1 for i in order],
            V_one_based=[i+1 for i in v], quotas=list(map(str,q)), two_top_K_compatible=possible_union,
            exact_tau=None if tau is None else str(tau), assignment_tau=va,
            details={key:(list(map(str,z)) if isinstance(z,list) else str(z)) for key,z in info.items()})
    return tau


def quotas(m,k):
    # Diverse valid vectors. No dependence on computed values.
    v = [Q(int(x),8) for x in rng.integers(0,9,size=m)]
    total = sum(v,ZERO)
    return [x*(Q(k)/total if total>k else 1) for x in v]


def suite():
    # All small K, masks consistent with top-K all U, and internal proxy orders.
    for n in range(1,5):
        for k in range(1,n+1):
            for extras in range(n-k+1):
                for tail in combinations(range(k,n),extras):
                    for u in permutations((*range(k),*tail)):
                        m = n-len(u)
                        for q in ([ZERO]*m, [Q(min(m,k),max(1,m))]*m, quotas(m,k)) if m else ([],):
                            check(tuple(range(1,n+1)),k,u,q)
    for n in (5,6):
        for k in range(1,n):
            for extras in range(n-k+1):
                for tail in combinations(range(k,n),extras):
                    base = (*range(k),*tail)
                    m = n-len(base)
                    for u in (base,tuple(reversed(base)),tuple(map(int,rng.permutation(base)))):
                        check(tuple(range(1,n+1)),k,u,quotas(m,k))
                        last = tuple(sorted(map(int,rng.choice(np.arange(k+1,32),n-k,replace=False))))
                        check(tuple(range(1,k+1))+last,k,u,[Q(min(m,k),max(1,m))]*m)
    order = (1,2,0)
    slots = (1,2,3,4,5,6)
    z = check(slots,3,order,[Q(1),Q(1),Q(3,7)],"proper_subset_compensation")
    require(z==Q(109,420), "witness exact price")
    z2 = check(slots,3,order,[Q(17,21)]*3,"same_mass_different_marginals")
    require(z==z2, "same aggregate demand")
    require(check(slots,3,order,[Q(1)]*3,"individual_infeasibility") is None, "all three")
    check((1,2,3,9,14),2,(0,2,1),[Q(1,3),Q(1,2)],"noncontiguous_tail")
    check((1,2,3),1,(0,2),[Q(1,2)],"one_hit_proper_prefix")
    # Genuine two-top-ten unions. No permutation enumeration at these sizes.
    for n in (12,15,20):
        k = 10
        for qtotal in (Q(1,2),Q(1),Q(3,2),Q(3),Q(7),Q(15,2),Q(8),Q(10)):
            if qtotal>n-k:
                continue
            u = tuple(range(k))
            q = [qtotal/(n-k)]*(n-k)
            check(tuple(range(1,n+1)),k,u,q,"K10_"+str(n)+"_"+str(qtotal))
            gap = tuple(sorted(map(int,rng.choice(np.arange(11,202),n-k,replace=False))))
            check(tuple(range(1,k+1))+gap,k,tuple(map(int,rng.permutation(k))),q)
    check(tuple(range(1,11))+(13,15,19),10,(11,*range(10)),[Q(1,4),Q(1,2)],
          "K10_one_hit_true_union")
    k10 = check(tuple(range(1,19)),10,(*range(1,10),0),[Q(31,32)]*8,
                "K10_strict_compensation")
    require(k10==Q(55487,600600),"K10 floor compensation")
    require(counts["strict_compensation"]>0 and counts["infeasible"]>0,"boundary coverage")


if __name__=="__main__":
    suite()
    out = dict(status="PASS", scope="Synthetic fixed-list checks only. No empirical data or score replay.",
        seed=SEED, bit_generator=type(rng.bit_generator).__name__, python=sys.version.split()[0],
        numpy=np.__version__,scipy=scipy.__version__,solver="scipy.optimize.linprog highs-ds",
        primal_dual_tolerance=1e-9,check_tolerance=TOL,epsilon="1/K",
        coverage=["n=1..4 all K, all U containing the initial first K, all protected orders, selected quotas.",
                  "n=5,6 all nontrivial K, every eligible subset, three orders per subset, selected quotas.",
                  "Every case through n=6 uses all n! permutations in addition to an assignment LP.",
                  "Larger K=10 cases use the assignment LP, with original position gaps allowed.",
                  "The exact rational formula and two LPs are independent constructions. Both LPs use HiGHS."],
        counts=dict(counts),max_abs_errors=dict(errors),examples=examples,
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with Path(__file__).with_suffix(".json").open("w",encoding="utf8",newline="\n") as f:
        json.dump(out,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")
    print(json.dumps(dict(counts=counts, errors=errors),indent=2))
