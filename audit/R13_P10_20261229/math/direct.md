# What candidate access and calibration can guarantee

This note gives deductions for the [registered policy](../protocol.md). They were written after registration. They add no test endpoints. The goal is prediction of archived contacts given a sender, time, and the occurrence of an eligible event. Logged recipient labels permit full-information comparisons for every permutation of the same roster. This does not identify changes in human behaviour if a system actually displays the permutations.

## A direct target conditional on pre-event information

Write \(H\) for past information including the sender and time. Let \(Y\) be the single recipient of a randomly selected eligible edge. One sender-second can supply several edges, all with the same prediction. Let \(r_a(i)\) be the rank of \(i\) under action \(a\), and \(r_0\) the strong reference. Define \(d_a(i)=1/r_a(i)-1/r_0(i)\), \(e_a(i)=1[r_a(i)\le10]-1[r_0(i)\le10]\), and \(u(i)\) by absence of prior contact in either direction. The three targets are

\[
Z_a=(d_a(Y),u(Y)d_a(Y),u(Y)e_a(Y)).
\]

Conditional squared loss has minimizer \(\mu_a(H)=E[Z_a\mid H]\), since its excess over the conditional variance is \(\|f_a-\mu_a\|^2\). With a compressed feature vector the population target becomes the conditional mean given that representation. Ridge regularization, sampling error and drift further separate our estimate from the ideal. Components two and three are contributions per event. Dividing by the positive conditional probability of an unfamiliar recipient converts them to conditional effects on that group. The test means within U use U denominators directly.

A predicted contact probability is unnecessary. Direct relative-effectiveness prediction has important precedent in [ReEff](https://ciir-publications.cs.umass.edu/pub/web/getpdf.php?id=971). We estimate the paired gain vector on past labels, evaluate the preselected alternative, and separately require positive estimates for overall RR and a weighted unfamiliar contribution. These are observable paired prediction losses, not causal effects.

## Top-ten opportunity and its conversion

Let \(T_0\) be the original top ten and \(T_*\) the union of it and all four full alternatives. The selected policy uses one complete list, with head \(T_\pi\). On an unfamiliar edge define

\[
A=1[Y\in T_*\setminus T_0],\quad
M=1[Y\in T_*\setminus (T_0\cup T_\pi)],\quad
L=1[Y\in T_0\setminus T_\pi].
\]

Then each logged edge satisfies

\[
\Delta {\rm Hit}_{10}=A-M-L.
\]

This follows by splitting into the disjoint cases of an initially included recipient, a newly reachable recipient and an unreachable recipient. If \(a=E[A\mid U]>0\) and \(c=1-E[M\mid U]/a\), the change is exactly \(ac-E[L\mid U]\). A desired gain \(\eta\) requires and suffices that \(c\ge(\eta+E[L\mid U])/a\). If \(a=0\) no strictly positive gain is possible. For a given displacement cost, the bound \(\eta\le a-E[L\mid U]\) is tight at perfect conversion. Attainment can require knowing the answer. These identities use the same populations as the registered hit comparisons. A wide union contains the original top ten by construction. The narrow actions can also expose some candidates absent from the wide union because they sort on restricted slots. We compute both unions, without assuming nesting of these two.

## Selection, shrinkage and abstention

Let \(J\) be the winner chosen among nonidentity proposals by the raw scalar score \(s=g+0.5u+0.05h\). For a calibration cell \(J=j\) and residual vectors \(z_i-\hat z_i\), the offset \(b_j=\sum_i(z_i-\hat z_i)/(n_j+100)\) uniquely minimizes the residual sum of squares plus \(100\|b_j\|^2\). In-sample conditional mean residual after correction equals \(100/(n_j+100)\) times its original value for nonempty cells. Empty cells use zero correction. No such reduction follows on future events. Even unbiased estimates before selection need not be unbiased conditional on winning. For two equally good actions with independent symmetric errors taking values \(+a,-a\) at equal probability, the maximum error has mean \(a/2\).

After correcting only the winning estimate, admission requires a positive overall gain and a positive combined unfamiliar contribution, hence positive total score. Keeping the reference yields zero. This solves the constrained binary choice conditional on the nominated action. A rejected winner can coexist with a useful runner-up. No exhaustive optimality over all rankings, or even over all corrected proposals, follows.

## Two-sided error bounds

Suppose for one history the corrected winner has coordinatewise errors at most \(\epsilon_g,\epsilon_u,\epsilon_h\) relative to the true conditional gains. Then an accepted proposal has overall conditional gain at least \(\hat g-\epsilon_g\) and weighted unfamiliar gain at least \(0.5\hat u+0.05\hat h-0.5\epsilon_u-0.05\epsilon_h\). A rejected proposal changes neither. Multiplying the bounds by the acceptance indicator and averaging gives population lower bounds **if** the errors hold for the selected decisions. Each endpoint is sharp for the corresponding box of possible mean vectors subject to feasibility. The two positive estimates alone supply no guarantee that both unfamiliar metrics improve separately.

If every alternative's raw scalar estimate has absolute error at most \(e\), the best attainable scalar mean among nonidentity proposals exceeds the nominee's true mean by at most \(2e\), by applying the upper error bound to the best and the lower bound to the winner. This result precedes the gate. It provides no bound for the loss from rejection. The experiment supplies no distribution-free error radius. The contribution of calibration is measured on the untouched later segment by signed error, MAE, RMSE and an explicit uncalibrated control. Dependence among senders, recipients and time is represented in paired inference, without a claim of exact finite-sample coverage or invariance to drift.
