# A price threshold for improving a quota-feasible ranking

This is the analytical interpretation of the [registered policy](../protocol.md). The policy and convex-hull guarantee preceded training. The slope, dual and sharp misspecification results below are deductions written after registration. They introduce no new evaluation endpoint.

## Information and the estimand

Condition on the observed history, sender and event time and on an eligible first directed link. The log supplies a single recipient with unknown law \(p\) on the eligible roster. We evaluate a random permutation independently of that recipient given these inputs. There is no claim that showing it would leave human behaviour invariant. Write \(d\) for the active reciprocal slot ranks and \(e\) for their top-ten indicator. For a doubly stochastic assignment \(Y\), \(x=Yd\), \(l=Ye\). Inactive positions stay fixed. Write \(A\) for the P8 allocation, \(g=x-x_A\), \(h=l-l_A\), extending both changes by zero to inactive candidates. The conditional expected RR change is exactly

\[
 p^\top g=\sum_{g_i>0}p_i g_i-\sum_{g_i<0}p_i|g_i|.
\]

Ignoring the second term rewards displacement without pricing who was displaced. The analogous expressions for unfamiliar targets use \(u\odot g,u\odot h\), where \(u_i=1\) denotes no recorded bilateral history. They measure contributions per eligible event. Conditional-on-unfamiliar changes divide by \(p^\top u>0\). The unknown \(p\) is replaced by three full-roster softmax vectors, from the 19-feature ranker, 13-feature ranker and full linear score. They are hypotheses, with no coverage or calibration guarantee.

## Admissible policies and robust improvement

Keep the P8 slot set, personal loss limit \(0.10\), marginal top-ten requests and nested unfamiliar sets \(S_j\) fixed. Start with its minimum allowance \(t_0\), equal to zero in its mixed-head retention branch. For a given assignment use the smallest compatible allowance

\[
 t(Y)=\max\left\{t_0,\max_j [b(S_j)-x(S_j)]/j\right\}
\]
where \(b\) is the original RR vector and the empty inner maximum is ignored. Require \(t(Y)\le .10\). For each proxy \(p_s\) require both \(p_s^\top(u\odot g)\ge0\) and \(p_s^\top(u\odot h)\ge0\). Let \(V(Y)=\min_s p_s^\top g\) and \(D(Y)=t(Y)-t_0\). P9 maximizes \(V(Y)-\lambda D(Y)\) for \(\lambda=.10\). Thus .10 as the price is a value judgement, independent in meaning of the .10 individual bound. This optimizes the allocation conditional on the baseline requests. It does not choose them or solve for the true recipient distribution.

**Claim 1.** The problem is a finite linear program. Its optimum is at least zero. For every mixture of the proxies, the returned ranking improves or preserves conditional mean RR after the charge and both unfamiliar contributions (exact arithmetic).

*Proof.* Use one scalar \(z\le p_s^\top g\) per common lower envelope (one variable, one inequality per scenario), a scalar \(t\) for the maximum of the prefix deficits and a doubly stochastic matrix. All constraints are linear. The anchor is feasible at zero gain and zero additional cost. The matrix is a distribution over permutations by Birkhoff's theorem. Mixtures preserve every inequality by linearity. If the optimum is at most the registered numerical tie threshold \(10^{-9}\), the policy uses the anchor. This loses at most that threshold before solver error. The claim is in expectation over the recipient law and the ranking lottery. It is neither individual non-loss on every realized permutation nor a lower confidence bound.

## Why the minimum-price anchor matters

Let \(B=.10-t_0\) and \(F(r)\) be the maximum of \(V(Y)\) under all constraints above with \(D(Y)\le r\), for \(0\le r\le B\).

**Claim 2.** \(F(0)=0\). Consequently a strictly positive certified improvement requires **strictly more** allowance than the minimum. For \(B>0\) the break-even unit price is
\[
 \lambda_c=F'_+(0)=\max_{0<r\le B}\frac{F(r)}r .
\]
A positive objective exists exactly for \(\lambda<\lambda_c\). At partial spending, the left and right slopes of \(F\) bracket the price.

*Proof.* On the original budget, P8 maximizes expected reciprocal score under the rich ranker's exponential weights over the same assignments with the same floors. Full-list normalization is a positive scaling, and inactive terms cancel. That score is one of the P9 scenarios. Its gain is at most zero at the minimum, even before the extra guards. The anchor realizes zero. Mixing feasible assignments preserves the guards, mixes budget upper bounds, and gives at least the mixture of their lower gains. Thus \(F\) is nondecreasing and concave. Projection of the bounded LP onto the budget and lower-gain coordinates gives a piecewise-linear frontier. Since it starts at zero, \(F(r)/r\) is nonincreasing and is constant on the first linear piece. Maximizing \(F(r)-\lambda r\) gives the claim including the tie case. If \(B=0\) only the anchor value is possible. For prices \(\lambda_2>\lambda_1\), adding the two optimality inequalities shows \((\lambda_2-\lambda_1)(D_1-D_2)\ge0\). This conclusion need not hold for the observed RR of a single recipient.

For an independent certificate, take nonnegative multipliers for the inequalities \(Gv\ge b'\) in the minimization form, \(v=(\mathrm{vec}Y,t-t_0,z)\). For any such multipliers \(\eta\), the lower bound is \(b'^\top\eta\) plus the minimum of the residual cost \(c-G^\top\eta\) over a permutation and two bounded scalars. The former is a linear assignment and the latter choose their appropriate endpoints. The code compares this bound to the returned feasible objective. This is a check on the optimizer, not on probability accuracy.

## What if the three models agree and are wrong?

**Claim 3.** Put \(\delta=\inf_{q\in\mathrm{conv}\{p_s\}}\|p-q\|_1/2\). For any fixed decision,
\[
 p^\top g-\lambda D\ge V(Y)-\lambda D-\delta\,(\max_i g_i-\min_i g_i).
\]
For each protected contribution replace \(g\) by its masked change and drop the charge. This gives a sufficient sign test if an independent bound on \(\delta\) exists. None was assumed in the experiment.

*Proof.* For a nearest mixture \(q\), the positive and negative parts of \(p-q\) each have mass \(\delta\). Moving that mass from the largest to the smallest coordinate gives the bound, with equality when such a transfer is possible. For a new event the distance is unknown. For example let two candidates exchange positions 1 and 2 with probability .10. Their changes are \((-.05,.05)\). If all proxies assign probabilities \((.2,.8)\), the predicted improvement is .03, but the law \((.9,.1)\) gives −.04, a gap of .07 equal to .70 times .10. Both candidates may be unfamiliar, their ten-membership is unchanged, and individual losses are below .10. This illustrates the bound on a fixed comparison, not a fitted P8 optimum.

**Impossibility.** With no restriction on the true recipient law, nonnegative improvement for every law requires every coordinate of \(g\) to be nonnegative by considering point masses. Since the sum of the discounts is fixed, all changes must then vanish. A decision rule cannot promise both universal protection and a strict RR gain without assumptions. The theorem identifies exactly which inferential step remains empirical.
