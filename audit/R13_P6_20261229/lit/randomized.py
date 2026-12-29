"""Supplementary queries on stochastic policies. Use a new directory."""
from pathlib import Path
import sys,retrieve
retrieve.TERMS=[
 'stochastic ranking individual exposure lower bound utility maximizing doubly stochastic ranking fairness',
 'random rankings group fairness ex ante ex post prefix constraints order preserving interleaving',
 'randomized rankings fair division Pareto optimal exposure utility expohedron',
 'interleaving ranking utility fairness optimal merge two ranked lists group',
 'randomized reranking fractional knapsack ranking causal exposure constraint reciprocal rank',
 'monotone coupling shared threshold order polytope randomized rounding ranking',
 'preserving individual item ranking under constraints bound rank dropping reranking',
 'safe baseline counterfactual learning to rank policy optimization exposure loss']
retrieve.run(Path(sys.argv[1]))
