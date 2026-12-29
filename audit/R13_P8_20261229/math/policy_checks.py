"""P8 production policy audit on artificial arrays only, at the registered K=10.

Run python -B math/policy_checks.py from the source directory. A single JSON
receipt is saved next to this script. No test records, model files or score outputs are
read. Only the JSON receipt is written.

The oracle reconstructs demand from full-list order. It minimizes relaxation
directly over assignment variables, without the capacity formula. A second
LP maximizes proxy utility at that relaxation. A third checks that all returned
RR and Hits entries can be produced jointly by a feasible assignment. This
last check admits alternative optimal matrices under ties, not arbitrary arrays
of individually plausible metric values.
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, vstack

ROOT = Path(__file__).resolve().parent.parent
SEED = 810280
K = 10
EPS = 0.10
TOL = 1e-7
MODES = ("adapt", "strict", "individual", "one", "fixed")
errors, counts = Counter(), Counter()


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def tiny(tag, value, tolerance=TOL):
    worst = np.max(np.abs(value), initial=0.)
    require(np.isfinite(worst) and worst <= tolerance, (tag, worst, tolerance))
    errors[tag] = max(errors[tag], float(worst))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def requested(order, score, U, active, mode):
    ref = [int(i) for i in order[:K] if not U[i]]
    if mode in ("strict", "individual"):
        return {}
    if ref:
        return {i:1. for i in ref}
    full = sorted(range(len(score)), key=lambda i:(-score[i], i))
    eligible = [(i,(K+1-h)/11.) for h,i in enumerate(full[:K],1)
                if i in active and not U[i]]
    return dict(eligible[:1 if mode=="one" else 2])


def sparse_rows(rows, size):
    r,c,values = [],[],[]
    for ix,row in enumerate(rows):
        for j,x in row:
            if x:
                r.append(ix)
                c.append(j)
                values.append(x)
    return coo_matrix((values,(r,c)), shape=(len(rows),size)).tocsr()


def optimize(c, left, right, eq, target, bounds, tag):
    counts["oracle_"+tag+"_LPs"] += 1
    # Presolve and redundant-row reduction can select different bases across
    # HiGHS versions. Only optimal values and feasibility are compared.
    result = linprog(c, A_ub=left, b_ub=right, A_eq=eq, b_eq=target, bounds=bounds,
                     method="highs-ds", options={"primal_feasibility_tolerance":1e-9,
                                                 "dual_feasibility_tolerance":1e-9})
    require(result.success,(tag,result.message))
    tiny("oracle_equality_error", result.eqlin.residual)
    tiny("oracle_inequality_shortfall", np.minimum(0.,result.ineqlin.residual))
    return result


def audit(api, order, score, U, ids, mode):
    n = len(order)
    ranks = {int(v):r for r,v in enumerate(order,1)}
    slot = np.array([ranks[i] for i in ids])
    active = set(map(int,ids))
    require(np.all(np.diff(slot)>0) and set(order[:K])<=active, "slots")
    ref = np.array([[1./ranks[i],ranks[i]<=1,ranks[i]<=3,ranks[i]<=10]
                    for i in range(n)],dtype=float)
    req = requested(order,score,U,active,mode)
    u_order = sorted((i for i in active if U[i]),key=lambda i:(-score[i],i))
    n_u = len(u_order)
    h = len(ids)
    # Use slots as LP rows and sorted candidate keys as columns, including
    # a separate last variable for the relaxation. The original slot ranks
    # determine discounts and cutoffs, including non-contiguous positions.
    cand = sorted(active)
    by_id = {v:i for i,v in enumerate(cand)}
    idx = lambda j,i: h*j + by_id[i]
    size = h*h+1
    metric_by_slot = [(1./r, int(r<=1), int(r<=3), int(r<=10)) for r in slot]
    eq_rows = [[(idx(j,i),1.) for i in cand] for j in range(h)]
    eq_rows += [[(idx(j,i),1.) for j in range(h)] for i in cand[:-1]]
    eq = sparse_rows(eq_rows,size)
    target = np.ones(len(eq_rows))
    le_rows, rhs = [], []
    for i in cand:
        le_rows.append([(idx(j,i),-1./r) for j,r in enumerate(slot)])
        rhs.append(EPS-1./ranks[i])
    for i,margin in req.items():
        le_rows.append([(idx(j,i),-1.) for j,r in enumerate(slot) if r<=K])
        rhs.append(-margin)
    if mode!="individual":
        for count in range(1,n_u+1):
            prefix = u_order[:count]
            le_rows.append([(idx(j,i),-1./(count*r)) for i in prefix
                            for j,r in enumerate(slot)]+[(size-1,-1.)])
            rhs.append(-sum(1./ranks[i] for i in prefix)/count)
    left = sparse_rows(le_rows,size)
    if mode in ("adapt","one") and req and not any(not U[i] for i in order[:K]):
        # Do not use the analytic formula or production diagnostics in this LP.
        answer = optimize(np.r_[np.zeros(h*h),1.],left,rhs,eq,target,
                          (0.,None),"price")
        price = max(0.,float(answer.fun))
    else:
        price = EPS if mode=="fixed" else 0.
    bounds = [(0.,None)]*(size-1)+[(price,price)]
    weights = np.array([np.exp(score[i]-max(score[cand])) for i in cand])
    objective = np.array([w/r for r in slot for w in weights]+[0.])
    optimum = optimize(-objective,left,rhs,eq,target,bounds,"utility")
    head = bool(U[order[:K]].all())
    blocked = False
    if req and head:
        qrows = len(req)
        # Remove quotas. Force zero relaxation. Determine whether one specified
        # candidate can acquire any top-K mass without invoking a prefix formula.
        focus = next(iter(req))
        keep = list(range(h))+list(range(h+qrows,len(rhs)))
        cut = np.zeros(size)
        for t in range(K):
            cut[idx(t,focus)] = -1.
        free = optimize(cut,left[keep],np.array(rhs)[keep],eq,target,
                        [(0.,None)]*(size-1)+[(0.,0.)],"unrelaxed_entry")
        blocked = -free.fun<TOL
        counts["blocked_positive_requests"] += int(blocked)
    frozen = tuple(x.copy() for x in (order,score,U,ids))
    actual, diag, (slots, mass, lists) = api(order,score,U,ids,mode=mode,distribution=True)
    require(np.array_equal(slots+1,slot),"distribution original positions")
    require(np.all(mass>=0.) and abs(mass.sum()-1.)<TOL,"lottery probability")
    require(np.all(np.sort(lists,axis=1)==np.array(cand)),"invalid support")
    reformed = np.zeros_like(ref)
    for prob,line in zip(mass,lists):
        reformed[line] += prob * np.asarray(metric_by_slot)
    tiny("lottery_moment_error",reformed[ids]-actual[ids])
    counts["positive_support_lists"] += int((mass>0.).sum())
    require(diag["allU"]==int(head) and diag["trigger"]==int(bool(req) and head)
            and diag["multi"]==int(head and len(req)>1) and diag["blocked"]==int(blocked)
            and diag["active"]==h,"mechanism diagnostics")
    tiny("production_certificates",[diag["request_gap"],diag["residual"],diag["abs_gap"]])
    tiny("reported_loss_error",diag["max_loss"]-max(0.,(ref[:,0]-actual[:,0]).max()))
    if mode=="adapt":
        other, ds = api(order,score,U,ids)
        tiny("default_vs_distribution",other-actual)
        require(ds==diag,"diagnostics differ under deployment helper")
        counts["default_calls_checked_against_distribution"] += 1
    require(all(np.array_equal(x,y) for x,y in zip(frozen,(order,score,U,ids))),"input mutation")
    require(actual.shape==(n,4) and np.isfinite(actual).all(),"metric dimensions")
    tiny("tau_error",float(diag["tau"])-price)
    tiny("quota_count_error",float(diag["requests"])-len(req))
    tiny("quota_mass_error",float(diag["mass"])-sum(req.values()))
    tiny("objective_error",actual[cand,0] @ weights+optimum.fun)
    tiny("inactive_error",(actual-ref)[[i for i in range(n) if i not in active]])
    tiny("metric_mass_error",actual.sum(axis=0)-ref.sum(axis=0))
    tiny("individual_excess_loss",np.maximum(0.,ref[:,0]-actual[:,0]-EPS))
    tiny("quota_deficit",[max(0.,q-actual[i,3]) for i,q in req.items()])
    if mode!="individual" and u_order:
        change = np.cumsum((actual-ref)[u_order,0])
        tiny("prefix_deficit",np.minimum(0.,change+price*np.arange(1,n_u+1)))
    # All candidate metrics must arise from a single feasible lottery. Allow
    # tiny independent reconstruction error in each moment to handle roundoff.
    moment_rows = [[(idx(j,i), metric_by_slot[j][b]) for j in range(h)]
                   for i in cand for b in range(4)]
    moments = sparse_rows(moment_rows,size)
    observed = actual[cand].ravel()
    both = vstack((left,moments,-moments),format="csr")
    margin = 1e-8
    witness = optimize(np.zeros(size),both,np.r_[rhs,observed+margin,-observed+margin],
                       eq,target,bounds,"joint_metrics")
    tiny("joint_metric_reconstruction_error",moments@witness.x-observed)
    # Report a conservative bound even when the optimum is nonunique.
    counts["calls"] += 1
    counts["mode_"+mode] += 1
    if req and any(not U[i] for i in order[:K]):
        counts["protected_mixed_head_calls"] += 1
    elif req:
        counts["new_entry_calls_"+str(len(req))] += 1
    if price>1e-9 and mode in ("adapt","one"):
        counts["positive_adaptive_prices"] += 1
    counts["tied_proxy_calls"] += int(len(np.unique(score))<n)
    counts["gapped_active_calls"] += int(max(slot)>h)
    counts["inactive_calls"] += int(n>h)
    counts["all_U_calls"] += int(n_u==h)
    counts["all_V_calls"] += int(n_u==0)
    counts["max_active"] = max(counts["max_active"],h)


def synthetic():
    rng = np.random.default_rng(SEED)
    for n in (10,11,12,16,27,48):
        for group in ("all_U","all_V","mixed","zero","one","two","many","ties","hidden"):
            order = rng.permutation(n)
            score = rng.uniform(-1.5,1.5,n)
            U = np.ones(n,dtype=bool)
            tail = order[K:]
            if group=="all_V":
                U[:] = False
            elif group=="mixed":
                U[order[1:8:2]] = False
                U[tail[::3]] = False
            elif group=="zero":
                U[tail] = False
                score[tail] -= 5.
            elif group=="one":
                U[tail[:1]] = False
                score[tail[:1]] = 4.
            elif group in ("two","many","hidden"):
                cnt = 2 if group=="two" else min(7,len(tail))
                U[tail[:cnt]] = False
                score[tail[:cnt]] = np.arange(10.,10.-len(tail[:cnt]),-1.)
            elif group=="ties":
                score[:] = 0.
                U[tail[::2]] = False
            count = min(len(tail),16)
            chosen = set(tail[:count])
            if group=="hidden" and len(tail)>3:
                chosen.difference_update(tail[:2])
                chosen.add(tail[-1])
                if len(chosen)>16:
                    chosen.remove(tail[-2])
            ids = np.array([i for i in order if i in set(order[:K]) or i in chosen])
            yield group, order, score, U, ids
    # Production-like union of base and tree top tens, followed by the best
    # six previously absent U measured by the separate rich proxy.
    for run in range(36):
        n = int(rng.integers(18,120))
        order = rng.permutation(n)
        score = rng.normal(size=n)
        if run%4==0:
            score = np.round(score,1)
        U = rng.random(n)<.68
        if run%3:
            U[order[:K]] = True
        tree = rng.normal(size=n)
        active = set(order[:K])|set(np.argsort(-tree,kind="stable")[:K])
        rich = np.argsort(-score,kind="stable")
        extra = [i for i in rich if U[i] and i not in active][:6]
        active.update(extra)
        ids = np.array([i for i in order if i in active])
        yield "expanded_union",order,score,U,ids
    # Inactive rich leaders must count toward proxy positions. The only new
    # active V here has rank ten globally and would be rank one within A.
    order = np.arange(29)
    U = np.ones(29,dtype=bool)
    U[28] = False
    score = -np.arange(29,dtype=float)
    score[10:19] = 20.-np.arange(9)
    score[28] = 4.
    yield "position_ten",order,score,U,np.r_[order[:10],28]
    # Strong slack from a later active U, inducing a binding request with zero price.
    order = np.arange(80)
    U = np.ones(80,dtype=bool)
    U[10] = False
    score = -np.arange(80,dtype=float)
    score[79],score[10] = 50.,30.
    yield "tail_slack",order,score,U,np.r_[order[:11],79]


def main():
    sys.path.insert(0,str(ROOT))
    import allocate
    require(Path(allocate.__file__).resolve()==ROOT/"allocate.py","production location")
    for j,(label,order,score,U,ids) in enumerate(synthetic()):
        counts["inputs"] += 1
        for mode in MODES:
            try:
                audit(allocate.solve,order,score,U,ids,mode)
            except Exception as error:
                raise AssertionError(("synthetic input",j,label,mode,str(error))) from error
    for key in ("positive_adaptive_prices","new_entry_calls_2","protected_mixed_head_calls",
                "all_V_calls","all_U_calls","gapped_active_calls","tied_proxy_calls"):
        require(counts[key]>0,"missing coverage "+key)
    report = json.dumps(dict(status="PASS",seed=SEED,counts=dict(counts),maximum_errors=dict(errors),
          scope="Synthetic K=10 production audit. Direct price, optimal utility and joint moment LPs.",
          implementation=digest(ROOT/"allocate.py"),decomposition=digest(ROOT/"bidir.py"),audit_script=digest(Path(__file__)),
          registration=digest(ROOT/"protocol.md"),python=sys.version.split()[0],
          numpy=np.__version__,scipy=scipy.__version__,oracle="HiGHS dual simplex",
          tolerance=TOL, joint_moment_band=1e-8, same_solver_independent_formulations=True),
          indent=2,sort_keys=True,allow_nan=False)
    with Path(__file__).with_suffix(".json").open("w",encoding="utf-8",newline="\n") as f:
        f.write(report+"\n")
    print(report)


if __name__=="__main__":
    main()
