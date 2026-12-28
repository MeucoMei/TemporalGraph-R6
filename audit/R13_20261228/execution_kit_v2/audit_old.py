#!/usr/bin/env python3
"""R6–R9 exact frozen index audit, no model, candidate or score access."""
import argparse, time
from pathlib import Path
import numpy as np
from r13_common import R6,check,sha,need,newdir,save

def indexes(s,d,t,n):
    k=np.r_[s,d]; nt=np.r_[d,s]; tt=np.r_[t,t]; e=np.tile(np.arange(1,len(s)+1,dtype=np.int64),2)
    off=np.r_[0,np.cumsum(np.bincount(k,minlength=n))]
    old=np.argsort(k,kind='stable');new=np.lexsort((tt,k))
    return off,k,nt,tt,e,old,new

def audit(s,d,t,split):
    need(s.ndim==d.ndim==t.ndim==1 and len(s)==len(d)==len(t)==len(split),'Misaligned arrays')
    need(np.issubdtype(s.dtype,np.integer) and np.issubdtype(d.dtype,np.integer),'Noninteger ID')
    need(np.all(np.isfinite(t)) and np.all(np.diff(t)>=0) and np.min(s)>0 and np.min(d)>0,'Invalid chronology or padding')
    n=int(max(s.max(),d.max()))+1
    off,k,nt,tt,e,old,new=indexes(s,d,t,n)
    keys=k[old]; times=tt[old];bad=np.unique(keys[1:][(keys[1:]==keys[:-1])&(times[1:]<times[:-1])])
    # Exact old/fixed incidence order equality implies all query outputs identical,
    # not only queries sampled during the run. Include edges and node IDs explicitly.
    equal=bool(np.array_equal(old,new));same_arrays=all(np.array_equal(z[old],z[new]) for z in (nt,tt,e))
    need(equal==same_arrays or same_arrays,'Inconsistent equality test')
    overlap=np.intersect1d(np.unique(s),np.unique(d));changed=np.unique(keys[old!=new]);counterexample=None
    # If affected, give a real query witness if one exists at an incidence time.
    for node in bad:
        lo,hi=off[node:node+2];a=old[lo:hi];b=new[lo:hi]
        for qt in np.unique(tt[b]):
            ia=int(np.searchsorted(tt[a],qt,'left'));ib=int(np.searchsorted(tt[b],qt,'left'))
            ao=a[max(0,ia-10):ia];bo=b[max(0,ib-10):ib]
            if not np.array_equal(e[ao],e[bo]) or not np.array_equal(nt[ao],nt[bo]):
                counterexample={'node_id':int(node),'query_time':float(qt),'old_returned':int(len(ao)),'fixed_returned':int(len(bo)),'old_same_or_future':int((tt[ao]>=qt).sum())};break
        if counterexample:break
    return {'events':len(t),'source_nodes':int(np.unique(s).size),'target_nodes':int(np.unique(d).size),'role_overlap':int(overlap.size),'old_unsorted_nodes':int(bad.size),'changed_nodes':int(changed.size),'incidences':int(2*len(t)),'all_incidence_order_equal':equal,'all_index_arrays_equal':same_arrays,'counterexample':counterexample,'status':'NO_EFFECT_FOR_ALL_QUERIES' if same_arrays else 'INDEX_DIFF_REVIEW_REQUIRED'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--r6-root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=newdir(a.out,[a.r6_root]);results={};start=time.perf_counter()
    for ds,x in R6.items():
        path=a.r6_root/'protocol/r6_candidates'/ds/'all_positive_events.npz';begin=time.perf_counter()
        try:
            h=check(path,x['event_sha'])
            with np.load(path,allow_pickle=False) as z:s,d,t,sp=[z[k].copy() for k in ('src','dst','timestamp','split')]
            need(len(t)==x['events'] and np.array_equal(sp,np.repeat(np.arange(3),x['split'])),'Frozen event split differs')
            cuts=np.cumsum(x['split'])[:-1];need(all(t[i-1]<t[i] for i in cuts),'Split crosses timestamp')
            result=audit(s,d,t,sp);check(path,h);result['sha256']=h
        except Exception as ex: result={'status':'BLOCKED_OR_INVALID','error':str(ex)}
        result['seconds']=time.perf_counter()-begin;results[ds]=result;save(out/(ds+'.json'),result);print(ds,result,flush=True)
    ok=all(v['status']=='NO_EFFECT_FOR_ALL_QUERIES' for v in results.values());save(out/'joint.json',{'status':'PASS_BOTH_EXACT' if ok else 'NOT_ALL_CLEARED','datasets':results,'seconds':time.perf_counter()-start,'scores_read':False,'models_loaded':False,'inputs_written':False});return 0 if ok else 2
if __name__=='__main__':raise SystemExit(main())
