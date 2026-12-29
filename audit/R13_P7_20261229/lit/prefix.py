"""Additional retrieval on ordinal preferences and temporal networking."""
from pathlib import Path
import sys,retrieve
retrieve.TERMS=[
'stochastic dominance ordinal preferences random assignment',
'stochastic dominance fair ranking utility constraints',
'prefix constraints group fair ranking exposure',
'robust ordinal utility preference ranking recommendation',
'monotone discrete probabilities uniform distributions mixture',
'fair ranking position exposure minimum guarantees',
'link prediction reciprocity dynamic directed networks',
'temporal network first links novel interactions prediction',
'cumulative gain information retrieval metric dominance rankings',
'ordinal preferences fair allocations stochastic dominance utilities']
if __name__=='__main__':retrieve.run(Path(sys.argv[1]))
