# P7 mathematical review and synthetic verification

This note uses synthetic inputs only. No model, empirical outcome, choice of threshold or dataset enters the checks. The optimization guarantees below are conditional on the candidate list, its scores, the two orders and a preassigned outcome-independent tie key. They concern expected reciprocal rank under a lottery of whole lists.

## 1. Feasibility, interpretation and sharpness

Let A contain the union of the first ten candidates in the reference order and the first ten by proxy. If fewer than ten exist take the full list. Sort A by reference position. Write m for its size, k_1 < ... < k_m for its original positions, d_j = 1/k_j, b_i = d_i, and p_i for the fixed proxy weight of candidate i. In particular the discounts can skip positions. Everyone outside A remains at their reference position. Let u_1,...,u_q be the members of the protected subset U in A, ordered by decreasing proxy, breaking ties by the fixed key. Put S_h = {u_1,...,u_h} and write v(S) for the sum of coordinates in S.

Use a nonnegative doubly stochastic assignment Y, with row i a candidate, column j a slot, and x = Yd. Optimize p'x subject to

    x_i >= b_i - 1/10                  for each active candidate
    x(S_h) >= b(S_h)                    for h = 1,...,q.

The assignment is feasible because the identity qualifies. Every lottery of permutations induces a feasible doubly stochastic matrix if its expected exposures pass both tests. Conversely, every doubly stochastic matrix is a mixture of permutation matrices. A direct construction takes a perfect matching in its positive support, subtracts the smallest matched weight, and repeats on the remaining matrix. The positive support admits a perfect matching by Hall's condition because the row and column sums are all equal. Each step eliminates at least one positive entry. This gives an implementable lottery. Constraints are in expectation. A single draw can breach a floor. Sorting x would implement a different policy.

The active formulation is exact for these fixed slots. Outside A all exposure changes are zero. Deleting such terms from any global protected prefix gives an active prefix and every active prefix occurs in this way. The same reduction applies to the objective difference and all individual floors. The value is optimal only within the declared active-set restriction.

For a single target whose distribution is independent of the policy draw conditional on the inputs, the sharp worst-case expected loss is max_i(b_i - x_i), with zero change for fixed candidates. A point mass on a maximizer attains the bound. The budget guarantees an upper bound of 0.10. Equality is not required. Only candidates at original ranks 1 through 9 can make this bound active. Negative lower bounds are harmless.

Write z_i = x_i - b_i. For any weights w_1 >= ... >= w_q >= 0 and w_{q+1} = 0,

    sum_h w_h z_{u_h} = sum_h (w_h - w_{h+1}) z(S_h).

Therefore the prefix constraints are necessary and sufficient for nonnegative change under *every* such weight vector. Necessity follows by taking each prefix indicator. A distribution supported on U and monotone in that order is one application. For a distribution with mass elsewhere, this protects only the U contribution. If the U restriction is monotone and the mass outside U is t, the total expected loss is at most 0.10 t. Ties in p use a specified refinement, so prefix protection covers the larger cone for that refinement, including all weights that are constant within ties.

The optimum cannot lose in the learned proxy objective because the reference is feasible. This does not imply empirical MRR improvement, pointwise no loss, other cutoff improvements, or gains for a target distribution merely consistent with the full proxy order. The last distinction follows because only the protected prefixes are constrained.

## 2. A certificate and a sparse implementation

Stack all protections as Gx >= h. For any vector of nonnegative multipliers mu define a = p + G' mu. For fixed slots let a_down denote a in decreasing order. The following is a global upper bound calculable by one sort.

    p'x <= a'x - mu'h <= a_down'd - mu'h.

Finite-dimensional LP duality gives equality at optimal multipliers. In particular a_i is the proxy plus an individual multiplier and all protected-prefix multipliers containing i. At optimality every permutation receiving positive mass must sort these adjusted weights in decreasing order, with freedom only at ties. This follows from complementary slackness and the rearrangement inequality. For an approximate numerical certificate clip tiny negative multipliers to zero before evaluating the bound, and report primal infeasibility separately. No enumeration is needed for this test.

Let t be the number of tight protective rows at an optimum, counting both kinds. In the permutation probability LP, a basic feasible solution has at most 1+t positive entries. More precisely the columns restricted to normalization and tight constraints must be independent. Otherwise a small signed perturbation would retain all constraints in both directions. All exposures sum to a constant, hence the rank of those rows including normalization is at most m. This yields at most min(m,1+t) supported lists. A basic optimum exists by compactness.

A direct assignment version of the same claim holds when the returned Y is a vertex of the constrained assignment polytope. Let F be the smallest face of the doubly stochastic polytope containing Y and let V be its direction space. Its directions preserve the row and column sums, and vanish on the zero entries of Y. If dim V exceeded the rank of Z -> G_tight Z d on V, a nonzero direction preserving the tight protections could be taken in both signs, contradicting extremality. The rank is at most min(t,m-1) because the exposure changes sum to zero. Each maximal-step matching subtraction and renormalization, unless at the last matching, moves to a proper subface. Thus at most 1 + dim V <= min(m,1+t) terms suffice even for this direct decomposition. A nonvertex output has no such automatic guarantee. One can decompose it then solve for basic optimal mixture weights on the resulting support, preserving feasibility and optimal value. This last step need not preserve every exposure of a nonunique optimum. If exact exposure preservation is required, linear dependence elimination on the exposure columns plus normalization gives at most m terms.

## 3. Why the group total alone fails

Use four candidates in reference order 1234, U = {1,4}, p = (6,10,1,3)/20. In U, candidate 1 precedes 4. A lottery with 5/6 on 1243 and 1/6 on 2143 gives

    b = (1,    1/2,  1/3, 1/4)
    x = (11/12,7/12, 1/4, 1/3).

The total x(U) equals b(U), every individual loss is at most 1/12, but the first U prefix loses 1/12. This is optimal with the total constraint. Add a multiplier 1/5 on the total and zero elsewhere. The adjusted weights are (1/2,1/2,1/20,7/20). Both outputs sort them and the total is tight. Under full prefixes x_1 >= 1 forces candidate 1 to stay first. The best remaining order is 243 and is feasible. The total-only optimum exceeds the prefix optimum by exactly 1/60. Thus even strict proxy scores do not rescue the relaxation. A single violation suffices to reject that substitution.

### A sufficient condition for equality of optimal values

Suppose U is a contiguous block of the active reference order with a outsiders ahead of it. The cases q = 0 or q = 1 are immediate. The following argument also works for decreasing discounts with gaps. Hold fixed the outsider exposures y of a total-only feasible solution. Write D_j for the sum of the j largest slot discounts, D_0 = 0. Write Y_j for the sum of the j largest outsider exposures and N = m-q. By the majorization characterization of the convex hull of a permutation orbit, a group vector v fits these outsiders precisely when its total is D_m - Y_N and for every S in U,

    v(S) <= g(|S|),    g(s) = min_{0<=j<=N} (D_{s+j} - Y_j).

Indeed every subset of all candidates splits this way. The worst outside subset for a given cardinality j is the top j. The majorization characterization follows also by sorting arbitrary linear objectives, expanding them into prefix sums plus a constant total, then using convex separation. Feasibility of y gives g(0) = 0 and g(q) = D_m - Y_N. The function g is nondecreasing and discretely concave by taking the lower envelope of the concave linearly interpolated functions D_{s+j} - Y_j.

For j <= a, Y_j <= D_j implies D_{s+j}-Y_j >= D_{s+a}-D_a. For j > a, the group-total floor gives Y_N <= D_m - (D_{a+q}-D_a). The bottom N-j outsiders have exposure at least D_m-D_{q+j} by majorization, so

    D_{s+j} - Y_j >= (D_{a+q}-D_a) - (D_{q+j}-D_{s+j}) >= D_{a+s}-D_a.

Therefore g(s) >= D_{a+s}-D_a, the largest reference exposure sum of any s group members.

To incorporate the individual floors set l_i=b_i-1/10 on U. The shifted variables t=v-l must be nonnegative. Define F(S)=g(|S|)-l(S) and H(S)=min_{T containing S} F(T). F is submodular by concavity. H is submodular by taking the union and intersection of minimizing supersets. It is also nondecreasing, normalized, and H(S) >= |S|/10 since F(T) >= |T|/10. For nonnegative t, replacing upper bounds F by H is exact, and the required shifted total is H(U). Set t_{u_h}=H(S_h)-H(S_{h-1}). This is feasible because diminishing increments bound the sum over any subset by its H value. It attains every ordered prefix upper bound, hence maximizes the proxy for these outsiders by summation by parts. Also v(S_h) >= b(S_h) for all h. This proves equality of optimal values. If the proxy is strictly decreasing within U, every total-only optimum satisfies those prefixes because all proper prefix increments carry strictly positive objective weights.

With ties, a total-only optimum can still violate prefixes. For two equally scored, both protected candidates, the 4/5 reference plus 1/5 swapped lottery has optimal total and loses 0.10 at the first prefix. The reference has equal objective and satisfies all prefixes. In tied cases use explicit prefixes or exact refinement on the optimum face. The contiguous-block result is a sufficient condition, not a general license to drop constraints.

## 4. Bidirectional movement, strict gain, and counterexamples

Take reference 123, U = {1,3} and p = (2,7,11)/20. The protected order is 3 then 1. Give lists 123, 132 and 321 probabilities 1/4, 3/5 and 3/20. Then

    x = (9/10, 2/5, 8/15),    x-b = (-1/10,-1/10,1/5).

Candidate 3 passes the previously marked candidate 2, and the two protected candidates can exchange order. Both movements are unavailable to a one-way promotion rule that preserves each queue. Both protected-prefix changes are positive and the gain in proxy RR is 13/200. This is globally optimal since the two lowest proxy weights each surrender the maximum allowed amount to the largest. Removing individual floors allows output 321, with nonnegative protected prefixes but individual loss 2/3. Thus both kinds of protection matter.

For a concrete restricted comparison, the only marked candidate is 2 and a full additive bonus sends it ahead of 1. Under BRM this crossing has probability 1/5 and the proxy gain is 1/40. The new lottery gains an additional 1/25. This is an example of strict improvement for this fixed proxy. It lies outside the assumption of the BRM simultaneous-optimality theorem because p is not decreasing in the bonus order. In general a BRM lottery can violate the protected prefixes or move a candidate outside the active set, so there is no unconditional dominance claim. In this example the BRM lottery violates the U total. Even if the older policy is restricted to satisfy the new protections, its best permitted action here is the reference.

A true recipient always equal to 1 loses 1/10 under the new lottery. This is compatible with every guarantee because it violates the protected proxy ordering. A stronger example uses reference 1234, U = {2,3}, and p = (35,34,1,30)/100. Take 5/6 on 1243 and 1/6 on 2143. Both outputs sort the adjusted scores obtained by adding 1/100 to both U members. The group total is tight and the first U prefix gains 1/12. The lottery is optimal with proxy gain 7/300, yet the top proxy candidate loses 1/12. A point mass on that candidate is nonincreasing in the full proxy order. An arbitrarily small positive mixture with p makes the true ordering strict while retaining a loss.

Another example concerns policy-dependent outcomes. In two hypothetical worlds, under display 123 the target has distribution p above and expected RR 11/24. In the first world the target stays distributed as p under any display. In the second it always selects the last position whenever the display changes. The observed reference distribution is identical. The new lottery gains 13/200 in the first world and loses 3/32 in the second. Hence the fixed-target guarantee does not identify a causal intervention effect.

## 5. Synthetic checks and reproducibility

Run python -B enumerate.py beside this file. Its only output file is enumerate.json. There are 1,948 paired checks through length six, each using all permutations of its slots as columns in one LP and assignment variables in an independently constructed LP. They cover all strict proxy orders crossed with every U subset through length four. For lengths five and six they cover every strict order and every U mask, without claiming their Cartesian product. Extra cases include tied and continuous proxies and gapped slots. The latter are kernel checks. A further 32 synthetic lists use actual top-ten unions up to 20 active candidates, without factorial enumeration. Both formulations use the same numerical LP solver. These are checks of constructions, not independent solver replications or statistical evidence.

The run matched objectives to within 5.22e-15 over 843,168 permutation columns counted with multiplicity. The total relaxation achieved a strictly larger value in 38 paired cases at tolerance 1e-8. All 936 contiguous cases agreed in value within 4.12e-14. Numerical checks also include assignment margins, prefix and individual feasibility, dual sorting, decompositions, sparse restricted basic solutions, and exact rational witnesses. The JSON contains the numerical maxima, versions and script digest. Counts describe this synthetic suite only.
