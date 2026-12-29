# P7 post hoc reachability theorem

This is a structural result derived after registration. It adds no scientific endpoint and changes no forecasting or selection rule. The question is what is feasible under the protections, independently of the objective that selected the deployed assignment.

## Setting

Fix an active list of size n, with one candidate per active slot. The slots have original ranks s_1 < ... < s_n. Assume s_i = i for i <= K. Later ranks may have gaps. Let d_i = 1/s_i, D_j = sum of d_1,...,d_j and D_0 = 0. Candidate i starts in slot i, with baseline exposure b_i = d_i. The argument only needs strictly decreasing positive discounts. Candidates outside this active list stay fixed. Such candidates cannot enter the first K positions.

Write U for the protected candidates, V for the others and a = |U|. Let S_j consist of the first j members of U in a fixed proxy order, resolved using the prespecified tie key. For a vector z let z(S) denote its sum on S. Consider all lotteries on permutations of the active slots with expected exposures x satisfying

    x(S_j) >= b(S_j) for j = 1,...,a
    x_i >= b_i - epsilon for every candidate i.

An event of interest is at least one V member in the first K slots. A second event fixes a particular active v in V and asks whether v is in the first K slots. These events refer to occupancy, not necessarily a change from baseline. If the first K initially contain no V, occupancy requires entry. We evaluate the two events separately. Having a common upper bound for every member does not permit treating the sum of their hit probabilities as the probability of at least one hit.

## Sharp bound

If V is empty the first event is impossible and there is no designated member. Otherwise put

    B = min( {1} union { [D_j - b(S_j)] / [d_K - d_{j+1}] : K <= j <= a } ).

Since a <= n-1 every denominator is positive. With no such j the minimum is 1. Each numerator is nonnegative.

1. Under the prefix constraints alone, the largest feasible probability of either event is B. This holds separately for every designated v.
2. With any positive individual budget the largest feasible probability of either event is positive exactly when B > 0. When V is nonempty, it is forced to zero exactly when some S_j with j >= K coincides with the reference first j active candidates.
3. With individual budget epsilon >= d_K - d_n the largest feasible probability of either event is exactly B. This includes K = 10 and epsilon = 1/10. The sufficient condition is not necessary in general.

In the P7 application the active set includes all ten reference leaders. If there are fewer than ten candidates, every candidate is already in the top ten and occupancy is immediate. Discarding the inactive candidates from an ordered protected prefix discards only zero changes in exposure.

### Upper bound

On every output the exposure of S_j is at most D_j. On an output containing a V candidate in the first K with j >= K, the most favorable placement for S_j omits position K and uses the other positions among the best j+1. Its total is at most D_j - d_K + d_{j+1}. Taking expectations and imposing the prefix requirement gives the claimed bound for the union event. It therefore holds for any specified V candidate. If D_j = b(S_j), the strict slot order forces S_j to occupy precisely the first j slots on every positive-probability output.

The last prefix j=a gives a group-only upper bound if a >= K. Its numerator equals baseline V exposure minus the sum of the smallest |V| discounts. The denominator is d_K - d_{a+1}, at least d_K - d_{K+1}. In particular when all U precede all V and a >= K, no permutation of positive probability can mix the groups. For unrestricted active sets an earlier prefix can forbid entry even with positive group slack. The registered union is a special case below.

### Attainment without the individual constraints

Place all U first in proxy order and all V last, with the designated v first among V. If a < K this already attains B = 1. Otherwise, with probability B, move v to slot K and shift the intervening U members back by one active slot. With probability 1-B use the initial sorted arrangement. Before insertion each S_j receives D_j. After insertion prefixes with j < K are unchanged and each larger prefix loses exactly d_K - d_{j+1}. The lottery passes every prefix by the formula for B. Both events have probability B.

For a positive budget and n > 1, mix this lottery with the baseline, giving the lottery mass min(1,epsilon/(d_1-d_n)). Every individual loss is within budget and each prefix remains feasible. Thus B > 0 gives strictly positive attainability. The converse follows from the upper bound. The case n = 1 is immediate. Strictly decreasing discounts give D_j = b(S_j) precisely for the set of the best j baseline slots. This proves the zero criterion.

### Attainment with individual protection when the reference first K are all U

Here a >= K and every V member has baseline rank below K. Fix v in V. In the preceding insertion lottery keep all V slots and probabilities unchanged. We will choose a different internal order of U to respect each individual floor. For V, any active slot already has discount at least d_n >= d_K - epsilon >= b_i - epsilon. For U set l_i = max(0,b_i-epsilon).

Let F(j) be the expected sum of the best j slots left for U after placing the V members. Thus

    F(j) = D_j                                  if 0 <= j < K,
    F(j) = D_j - B (d_K - d_{j+1})              if K <= j <= a.

F is nondecreasing with nonincreasing increments because in each of the two situations the remaining slots have decreasing discounts. Its prefix values satisfy F(j) >= b(S_j). In addition F(j) >= D_j - epsilon since d_K - d_{j+1} <= d_K - d_n.

Use the same distribution of U orders in either situation, independently of the insertion. Assign the members in that order to the remaining slots, from best to worst. The resulting attainable U exposure vectors contain the convex hull of permutations of the vector with entries F(j)-F(j-1). This hull consists of all vectors y with

    y(U) = F(a),    y(T) <= F(|T|) for every subset T of U.

To see sufficiency, take any linear functional and sort its coefficients in decreasing order. Its value on y is a constant times the total plus a nonnegative combination of prefix sums. Those sums are bounded by F and a sorted permutation of the increments attains all these upper bounds. No linear functional separates y from the convex hull, proving membership.

It remains to find a point of this hull meeting all the lower bounds. For any subset S of U define

    H(S) = min over T containing S of [ F(|T|) - l(T) ].

We claim H(S_j) >= b(S_j) - l(S_j), including the empty prefix. For every T containing S_j with l(T minus S_j) = 0, this follows from F(|T|) >= F(j) >= b(S_j). If an added member has positive floor, its floor is its baseline minus epsilon. All other added floors are at most their baselines. Hence

    b(S_j) + l(T minus S_j) <= b(T) - epsilon <= D_|T| - epsilon <= F(|T|).

This proves the claim. In particular H(empty) = 0 because the empty T is allowed. H is nondecreasing because larger S means fewer choices of T. It is submodular because F(|T|)-l(T) is submodular by decreasing increments of F, and the union and intersection of minimizing supersets remain eligible supersets of the respective union and intersection.

For u_j, the j-th protected member in proxy order, define

    y_{u_j} = l_{u_j} + H(S_j) - H(S_{j-1}).

These exposures meet the floors by monotonicity and meet all prefix bounds by telescoping. Their total is l(U) + H(U) = F(a). For an arbitrary subset T, summing the selected increments of H along the full proxy order gives at most H(T) by submodularity. Indeed deleting preceding elements outside T can only increase each retained marginal increment. Consequently y(T) <= l(T)+H(T) <= F(|T|). This gives the required point of the hull and therefore an implementable random internal U order. The placement probability of v remains B. As the reference first K slots were all U, both event probabilities are B.

### When the reference first K already contain V

The union event has probability one under the baseline and the upper bound forces B = 1. A designated v already in those slots needs no change. Otherwise let v occupy slot r > K. If slot K contains a different V, exchange that member with v. Its loss is d_K - d_r <= epsilon. If slot K contains a U member, pick a V member in some slot h < K. Always put v at K. With probability

    alpha = (d_K - d_r)/(d_h - d_r)

place that U member at h and the former h occupant at r. With the remaining probability put the U member at r and leave the former h occupant in place. The U member retains expected discount d_K. Every other U member is unchanged. The former h occupant loses only d_K - d_r in expectation, within budget. Thus v occupies the first K with certainty. This supplementary case is algebraic. The sufficient-budget equality check in the accompanying code is explicitly scoped to lists whose first K were all U.

## Exact reduction for the registered union of two top-K lists

The preceding statements allowed arbitrary active sets and arbitrary U orders. The actual rule imposes a useful extra restriction. The active candidates are exactly the union of two top-K lists, and the protected order is the restriction of the second list's complete proxy order. Assume the reference top K are all U and the active V set is nonempty. Every active V must then be in the proxy top K. Every active U initially below the top K must also be in the proxy top K. Hence all these latter U candidates occur among the first K-1 protected candidates in proxy order. In particular the last U in that order belongs to the original top K.

For j >= K the next U, if any, has baseline discount at least d_K. Consequently the numerators D_j - b(S_j) are nonincreasing for j >= K and the denominators d_K - d_{j+1} are increasing. The full-group prefix attains the minimum. Equivalently put

    E = b(V) - (D_n - D_a),
    B = min(1, E / (d_K - d_{a+1})).

This is the sharp probability for the union event and separately for every specified active V under all protected prefixes and the individual budget epsilon >= d_K - d_n. With any positive budget, a zero ceiling is equivalent to E = 0, or exactly to all U preceding all V in the active reference order. Additional prefixes cannot further lower this particular ceiling in the registered regime. They can still alter feasible exposures, the optimal objective and the assignment chosen for prediction.

### Direct construction with at most three lists

Keep the first K slots fixed. Compact the remaining U in original order into slots K+1 through a. Place the selected v in slot a+1 and the remaining V after it. No protected member has lost exposure and U has gained E in total. Let h <= K be the reference slot of the proxy-last protected member. Write delta = d_K - d_{a+1}. Leave the compact list intact with probability 1-B. With the other probability B, insert v at K as follows.

* If h=K, move the old K occupant to a+1.
* If h<K, move the old K occupant to h and the old h occupant to a+1 with conditional probability delta/(d_h - d_{a+1}). Otherwise leave the old h occupant at h and move the old K occupant to a+1.

In the second case the old K occupant retains conditional expected exposure d_K. In both cases only the proxy-last U pays for entry, with expected cost B delta <= E and <= epsilon. Every proper U prefix retains all its gains. The full group absorbs the cost from its total gain E. Every V began below K and can lose at most d_K - d_n. The construction therefore meets all constraints and attains both event maxima. It also works at the smaller sufficient budget max(B delta, max_{i in V}(b_i-d_n)), since the former term bounds the sole U loss and the latter bounds every V loss.

## Examples and limits

* For general active sets, with slots 1,2,3, K=1 and protected order (1,3), the total protection alone allows positive entry but the first protected prefix forces probability zero.
* Also outside the two-top-K union, on the same slots with protected order (3,1), B=1/4. For epsilon=1/10, candidate 1 loses at least 1/2 whenever candidate 2 leads. The maximum probability is only 1/5. To attain it use probability 1/5 on 213, 3/5 on 132 and 1/5 on 123. Candidate 3 then gains 1/10, candidate 1 loses 1/10 and candidate 2 is unchanged. The example shows why a positive budget alone proves the zero criterion, not general tightness.
* For original slots (1,...,10,13,15,19) and protected order of active candidate indices (12,1,...,10), the tight probability is 4/13. The distinction between ordinal active indices and original ranks is essential.

The maximum is over feasible lotteries, not over the support of an already chosen optimizer. A proxy-optimal assignment need not maximize either event. For example, with K=2, reference 123, U={1} and strict proxy order 132, the active union is all three and candidate 2 has feasible probability one by retaining the baseline. With budget 1/2 the proxy optimizer outputs 132 and candidate 2 receives probability zero. The theorem does not guarantee that a single policy attains B for every specified V simultaneously. The designated construction certifies a possibility, not a target-informed prediction rule. The union-event probability can depend on the joint distribution of assignments even when their marginal matrix is held fixed. Expected Hits for a single candidate depends only on that matrix. The theorem gives no causal interpretation or new confirmatory test.

## Independent numerical checks

The accompanying reach_check.py creates only synthetic slot orders, subgroup assignments and proxy orders. It uses an all-permutation LP and a separately formulated assignment LP through n=6. The latter computes any-V probability via mutually exclusive blocks indexing the first V slot in the top K, plus one block for no V. Each block is a scaled doubly stochastic matrix with disallowed entries removed. Dividing by a positive block mass gives a matrix whose permutation decomposition respects those zeros. This construction handles the joint event rather than substituting the expected number of V hits. For one specified V a single assignment matrix suffices.

Of the 449 cases, 265 are compatible with the union of two top-K lists and 35 of these have the first K all U and nonempty active V. The group formula and zero characterization were checked using exact fractions for all 35, including the six K=10 examples. The other cases probe more general slot restrictions. The run covered 449 synthetic cases, 443 with full permutation comparisons and six additional top-ten unions with assignment checks only. It examined all 656 designated V cases in addition to the 449 union events. The maximum cross-formulation discrepancy was below 1.07e-14. The sufficient-budget check on reference-top-K-all-U cases covered 158 union and 169 individual event optimizations, including six and eighteen at the original K=10 and epsilon=1/10. Both formulations used the same solver. The JSON records versions, full counts, tolerances and examples. These checks address the theorem only.
