"""Targeted supplementary retrieval, run after retrieve.py with a separate destination."""
from pathlib import Path
import sys,retrieve
retrieve.TERMS=[
'fair exposure rankings expohedron Pareto',
'permutation polytope expected exposure ranking group utility',
'polymatroid greedy algorithm lower bounds',
'polymatroid box constraints greedy linear optimization',
'permutation polytope decomposition majorization algorithm efficient',
'submodular polyhedron integer bases laminar constraints',
'linear optimization polymatroid intersection additional constraint',
'fair utility maximization Lagrangian exposure reranking',
'fair ranking group utility Pareto frontier',
'ranking marginal probability fair individual group lower bounds',
'link prediction directed networks reciprocity recommendation',
'fair link prediction network history cold-start']
if __name__=='__main__':retrieve.run(Path(sys.argv[1]))
