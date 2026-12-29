"""Post-evaluation technical inspection. No new predictions, performance tests or model selection."""
from stats import *
def splits():
 start=now();tic=time.perf_counter();lh=locked()
 rows=[]
 for s in active_sites:
  for p in pools:
   for k in methods:
    model=gb.Booster(model_file=str(P/(s+'_'+p+'_'+k+'.txt')))
    gain=model.feature_importance(importance_type='split')
    b=gain[131:] if k in ['T','S'] else []
    cols=['unanswered','direct','people','first_age','last_age','wait']
    rows.append(dict(site=s,pool=p,model=k,trees=model.num_trees(),total=int(sum(gain)),G=int(sum(gain[:83])),extra_B=int(sum(gain[83:127])),R=int(sum(gain[127:131])) if k in ['R','T','S'] else '',only_W=int(gain[-1]) if k=='W' else '',state_sum=int(sum(b)) if len(b) else '',**{a:int(b[i]) if len(b) else '' for i,a in enumerate(cols)}))
 table('split_counts',rows)
 save(R/'splits.json',dict(start=start,end=now(),seconds=time.perf_counter()-tic,lock=lh,code=hashf(R/'splits.py'),table=hashf(R/'split_counts.csv'),kind='post-hoc technical use check'))
if __name__=='__main__':splits()
