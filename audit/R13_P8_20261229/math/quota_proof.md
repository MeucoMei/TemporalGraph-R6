# Simultaneous top-K quotas with individual and protected-prefix floors

This note treats a fixed set of slots and a fixed, outcome-independent proxy order. It gives an exact feasibility boundary. It does not infer that maximizing a different score will attain any quota, and it makes no claims about empirical outcomes or priority over previous work.

## Statement

Index n active candidates from 1 in their reference order. They occupy distinct original slots with ranks s_1 < ... < s_n and discounts d_i = 1/s_i. Assume s_i = i through K. The remaining slots may have gaps. Set D_j = sum of the first j discounts, D_0 = 0, and b_i = d_i. Only these active candidates may exchange their slots. Let U be the protected candidates, including the first K in the reference. Let a = |U| and V be the complement, of size c. Fix an order u_1,...,u_a of U and let S_j comprise its first j members. The order need not agree with the reference. Write z(T) for a sum of coordinates on a set T.

A policy draws a full permutation. Candidate i has expected discount x_i and marginal probability p_i of occupying a top-K slot. The requirements are

    x_i >= b_i - epsilon                    for every i, epsilon = d_K
    x(S_j) >= b(S_j) - j tau                for j = 1,...,a
    p_i >= q_i                              for i in V.

Each q_i lies in [0,1], with zero for unspecified candidates. Set r = sum q_i <= K, m = floor(r), theta = r-m. These are marginal quotas. They impose no lower bound on the probability that all designated members appear together. No single output is required to meet the expected discount floors. All V have b_i < d_K, hence their individual floors are automatic. The distinction is essential to the reduction to total mass r.

For each integer h from 0 through min(K,c), define

    F_h(j) = D_j                         if 0 <= j <= K-h
           = D_{K-h} + D_{j+h} - D_K    if K-h < j <= a.
    F(j)   = (1-theta) F_m(j) + theta F_{m+1}(j).

Omit the second term when theta=0. Set l_i = max(0,b_i-epsilon) for i in U. For a subset W of U let L_t(W) be the sum of its t largest l values, including L_0(W) = 0. Define

    A_j = min_{0 <= t <= a-j} [ F(j+t) - L_t(U minus S_j) ],    j = 0,...,a.

If A_0 < 0, no finite tau can satisfy the requirements. Otherwise A_0 = 0, and the least nonnegative relaxation is

    tau* = max(0, max_{1 <= j <= a} [ b(S_j) - A_j ] / j ).

All quota vectors with the same r have the same minimum relaxation under these assumptions. Individual probabilities still depend on the vector. An optimal construction gives every member of V exactly its requested probability, not merely a lower bound. The values A_j are simultaneously attainable maximal exposures of the ordered prefixes. In particular y_{u_j} = A_j - A_{j-1} is one feasible expected exposure vector for U at tau*.

## Why these inequalities are necessary

On an output with h members of V in the first K, the largest possible sum for any j members of U is F_h(j). Put the h entrants in slots K-h+1 through K, put the remaining c-h members of V at the very bottom, and assign the j members of U to the highest available slots. This maximizes the contribution of every ordered U prefix if U are placed in the prescribed order.

For fixed j, F_h(j) is nonincreasing and discretely concave in h. Its step loss F_h(j)-F_{h+1}(j) is zero for h < K-j and equals d_{K-h}-d_{j+h+1} thereafter. These losses are nonnegative and nondecreasing. Extend linearly between integers. The number N of top-K V members satisfies E[N] >= r by the marginal quotas. By concavity and monotonicity,

    x(T) <= E[F_N(|T|)] <= F(|T|)           for every T contained in U.

For every superset T of S_j, the members of T outside S_j require at least l(T minus S_j). Thus x(S_j) <= F(|T|)-l(T minus S_j). Minimizing first over supersets of size j+t and then over t gives A_j. This includes the empty prefix, which must have exposure zero. The necessity of the stated price follows by comparison with the relaxed prefix floors.

## Attainment

### Jointly choosing the entrants

Place consecutive half-open intervals of lengths q_i, in any fixed order of V, on [0,r). Draw one uniform shift Z in [0,1) and include the member whose interval contains Z+k for every nonnegative integer k with Z+k < r. A length at most one precludes duplicate inclusion. Each member has probability exactly q_i, by projecting its interval modulo one. N is m or m+1, with the latter occurring with probability theta. This does not require independent admission decisions. In fact independent decisions need not obtain the sharp capacity.

Place the chosen V members in the lowest N slots of the top K and the others in the last c-N slots. Break ties in placement using a fixed order. The discounts of the remaining slots in decreasing order have expected vector

    f_j = F(j)-F(j-1),    j=1,...,a.

Each realized vector is decreasing, so f is decreasing. Use an independent random internal ordering of U in the remaining slots. By varying its distribution one can realize the full convex hull of permutations of f. This hull consists precisely of the vectors y with y(U)=F(a) and y(T)<=F(|T|) for every T contained in U. For a direct proof, sort the coordinates of any linear objective. The objective is a constant times the total plus a nonnegative sum of ordered prefix totals. Those totals are bounded by F and the sorted permutation of f attains all bounds. Therefore a vector obeying the inequalities cannot be linearly separated from the convex hull.

### Simultaneously filling all protected prefixes

Assume A_0 = 0. Define on subsets of U

    R(T) = F(|T|)-l(T),           H(S) = min_{T containing S} R(T).

R is submodular because F has nonincreasing increments and l is additive. H is nondecreasing since a larger argument admits fewer supersets. It is submodular as well. The union and intersection of minimizing supersets are admissible for the union and intersection of the original sets, so the inequality for R implies the inequality for H. We have H(empty)=0, H(U)=F(a)-l(U) and H(S_j)=A_j-l(S_j).

Set y_{u_j}=l_{u_j}+H(S_j)-H(S_{j-1}). Every increment is nonnegative, so the individual floors hold. Telescoping gives y(S_j)=A_j and y(U)=F(a). For any subset T, the sum of its selected H increments is at most H(T) by diminishing returns. Indeed dropping earlier elements outside T can only increase each retained increment. Thus

    y(T) <= l(T)+H(T) <= l(T)+R(T) = F(|T|).

The convex hull argument supplies an independent distribution of internal U orders realizing y. Assigning slots by that order completes the lottery. For numerical construction, a doubly stochastic matrix P with Pf=y can be obtained by a feasibility LP and decomposed into permutation matrices. Sampling that permutation independently of Z preserves the aggregate argument. This proves the formula, including the claim of simultaneous attainment.

The value can be computed after sorting in quadratic time in a by maintaining the remaining ordered floor list and scanning each prefix's extensions. For a fixed allowed tau, each pair (j,t) instead asks whether

    F(j+t) >= b(S_j) - j tau + L_t(U minus S_j).

Including j=0 exactly checks the individual budgets. The left side is a nonincreasing piecewise-linear function of r. The smallest of the resulting upper limits gives maximum total marginal demand over [0,min(K,c)]. The minimum price as a function of r is convex and nondecreasing on its feasible domain since it is a maximum of convex functions. Its extension by positive infinity outside that domain preserves convexity.

## Single-entry mass and the previous reachability obstruction

When c>0 and r<=1, the capacity is D_j for j<K and D_j-r(d_K-d_{j+1}) for j>=K. Individual floors never increase the minimum relaxation in this case. For an extension of a prefix by extra members with zero floors, F cannot decrease. If an added member has a positive floor then at least epsilon is subtracted from the combined baseline sum when replacing the added baselines by floors. Hence

    b(S_j)+l(T minus S_j) <= D_|T| - epsilon <= F(|T|).

This handles the empty prefix too. It follows that

    tau* = max(0, max_{K <= j <= a}
                    [r(d_K-d_{j+1}) - (D_j-b(S_j))] / j ).

At tau=0 this gives the original zero-relaxation bound for a designated entrant. Here the same criterion works for any vector with total at most one. If c=0 then all quotas vanish and the reference is feasible at tau=0.

A further simplification holds when the active set is exactly the union of the reference and proxy top K and the protected order is the restriction of that same proxy order. Every active candidate initially below K must be among the proxy top K. With at least one V, the last protected candidate in proxy order is therefore an original top-K candidate. Each proper prefix with j>=K is missing at least that member, so b(S_j) <= D_j-d_K+d_{j+1}. Only j=a can require relaxation for r<=1. Writing E = D_a-b(U), the price reduces to

    tau* = max(0, r(d_K-d_{a+1})-E) / a.

This simplification need not hold for an arbitrary active set or r>1.

## Exact counterexamples and scope

* Let K=3 and the six slots be consecutive. U are candidates 1,2,3 in proxy order (2,3,1). Set V quotas to (1,1,3/7). The capacity sequence at j=1,2,3 is (19/28,127/140,153/140). The individual floors for candidates 1,2,3 are (2/3,1/6,0). Using only the prefix capacities gives 311/1260. But the first protected member is candidate 2 and must leave at least 2/3 to candidate 1 within the two-member capacity. Thus A_1=127/140-2/3 and tau*=109/420. The full correction is necessary even at epsilon=d_K. Replacing the quotas by (17/21,17/21,17/21) gives the same value.
* In the same setting three quotas of one force F(1)=1/4, below candidate 1's floor 2/3. No relaxation of the prefix constraints suffices.
* At K=10, take 18 consecutive slots, U order (2,3,...,10,1), and eight V quotas of 31/32 each. Ignoring the outside floors gives 9720731/122522400. The exact price is 55487/600600. The fifth prefix must reserve the first candidate's floor 9/10. This order can arise from a genuine union of two top-ten lists.
* For K=1, U order (1,3) among three consecutive slots and q_2=1/2, the first prefix needs a relaxation of 1/4. The full group alone would require only 1/12. This illustrates why arbitrary active sets must retain the proper prefixes even at small mass. This list is not a union of two top-one lists.

The formula concerns additive expected losses in reciprocal rank. It assumes all top K originally belong to U, fixed protected order, and automatic V floors. Different constraints on the V members, quotas on joint events, draw-by-draw protection, or an additional objective-optimality constraint require separate treatment. This is a feasibility result. It does not claim that a proxy will identify correct recipients, that quotas should be set using outcomes, or that nonzero relaxation preserves the original zero-loss guarantee.

## Synthetic verification

Run python -B quota_check.py beside this file. The script uses exact fractions for the capacity, prices, exposure checks and common-shift inclusion probabilities. It checks the result by minimizing tau with a separate doubly stochastic assignment LP. Through length six it also uses an LP with one column per complete permutation and no restrictions on entrant counts. Both numerical LPs use the same HiGHS solver. The test grid covers selected quotas and orders, not a continuous domain.

All 867 synthetic instances passed, including 799 feasible and 68 infeasible configurations. The 835 cases through n=6 used 297,519 permutation columns counted with multiplicity. A further 32 K=10 cases used assignment LPs. The largest difference among the two LPs and the exact formula was below 1.10e-15 on feasible cases. The JSON includes versions, seeds, boundary examples, feasibility counts and errors. No observations or trained models enter the checks.
