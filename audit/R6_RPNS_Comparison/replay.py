"""Read-only replay of R6 static/dynamic samplers, no model training.
Source sampler blob e81f063856e1fc5e2ff81e1ff381c5ee125fa800:
https://github.com/MeucoMei/TemporalGraph-R6/blob/main/scripts/r6_wiki_control_samplers.py
"""
import argparse, hashlib, json, zipfile, time
from pathlib import Path
import numpy as np
import pandas as pd
EXPECTED_CSV='291b44d59abe3d28c744ba6ae74d246699dc5fee334028d8140a28a13103eecf'
PAIRED_EPOCHS={0:[0,10,21],1:[0,9,19],2:[0,7,14]}
def activity(now,day,month):
    day_rate=day/np.minimum(np.maximum(now,1.),86400.)*86400.
    month_rate=month/np.minimum(np.maximum(now,1.),2592000.)*86400.
    return np.stack((np.log1p(day_rate),np.log1p(month_rate),np.log((day_rate+.05)/(month_rate+.05))),axis=-1)
def prepare(raw,out):
    rows=[]
    with zipfile.ZipFile(raw) as z,z.open('wikipedia.csv') as f:
        assert f.readline().startswith(b'user_id,item_id,timestamp,state_label')
        for line in f:
            a,b,t,label,_=line.split(b',',4);rows.append((int(a),int(b),float(t),float(label)))
    a=np.asarray(rows);u=np.unique(a[:,0]);v=np.unique(a[:,1]);assert (len(a),len(u),len(v))==(157474,8227,1000) and np.all(np.diff(a[:,2])>=0)
    s=np.searchsorted(u,a[:,0])+1;d=np.searchsorted(v,a[:,1])+1+len(u);t=a[:,2]
    frame=pd.DataFrame({'u':s,'i':d,'ts':t,'label':a[:,3],'idx':np.arange(1,len(a)+1)})
    encoded=frame.to_csv(index=True).encode();h=hashlib.sha256(encoded).hexdigest();hc=hashlib.sha256(encoded.replace(b'\n',b'\r\n')).hexdigest()
    print('CSV hashes',h,hc,'expected',EXPECTED_CSV,flush=True)
    assert EXPECTED_CSV in (h,hc),'Input CSV byte mismatch'
    ends=np.searchsorted(t,np.quantile(t,[.7,.85]),side='right');assert ends.tolist()==[110232,133853]
    return s,d,t,int(ends[0]),int(ends[1]),h,hc

def prepare_history(s,d,t,n):
    catalog=np.unique(d[:n]);allids=np.unique(d);assert np.array_equal(allids,np.arange(allids.min(),allids.max()+1))
    N=len(allids);d0=d-allids.min();total=np.zeros(N,np.int32);day=total.copy();month=total.copy()
    starts=np.r_[0,1+np.flatnonzero(t[1:]!=t[:-1]),len(t)];gr=np.searchsorted(starts[1:],np.arange(len(t)),side='right')
    end=np.searchsorted(t,604800.,side='left');ds=np.searchsorted(t,518400.,side='left')
    whole=np.bincount(d[:end],minlength=int(d.max())+1);short=np.bincount(d[ds:end],minlength=len(whole));scale=np.maximum(.1,activity(604800.,short[whole>0],whole[whole>0]).std(axis=0))
    G=int(np.searchsorted(starts,n));assert starts[G]==n
    counts=np.empty((G,3,N),np.int32);trend=np.empty(len(t));source_seen=set();pair_seen=set();first=np.zeros(len(t),bool);day_head=month_head=head=0
    for g,(i,j) in enumerate(zip(starts[:-1],starts[1:])):
        now=t[i];added=d0[head:i];np.add.at(total,added,1);np.add.at(day,added,1);np.add.at(month,added,1)
        dh=int(np.searchsorted(t,now-86400.,side='left'));mh=int(np.searchsorted(t,now-2592000.,side='left'))
        np.add.at(day,d0[day_head:dh],-1);np.add.at(month,d0[month_head:mh],-1);head,day_head,month_head=i,dh,mh
        p=d0[i:j];trend[i:j]=activity(now,day[p],month[p])[:,2]
        for k in range(i,j):first[k]=(int(s[k]),int(d[k])) not in pair_seen and int(s[k]) in source_seen and total[d0[k]]>0
        for k in range(i,j):source_seen.add(int(s[k]));pair_seen.add((int(s[k]),int(d[k])))
        if g<G:counts[g,0]=total;counts[g,1]=day;counts[g,2]=month
    return catalog,allids,d0,starts,gr,counts,trend,first,scale

def replay(seed,epoch,s,d,t,n,history,threshold):
    catalog,allids,d0,starts,gr,counts,trend,first,scale=history
    rng=np.random.default_rng(np.random.SeedSequence([seed,epoch,11]));pool_mat=np.full((n,128),-1,np.int16);lengths=np.zeros(n,np.int16)
    for g,(i,j) in enumerate(zip(starts[:-1],starts[1:])):
        if i>=n:break
        visible=catalog[counts[g,0,catalog-allids.min()]>0];curr={}
        for u,v in zip(s[i:j],d[i:j]):curr.setdefault(int(u),set()).add(int(v))
        allowed_cache={}
        for k in range(i,j):
            u=int(s[k]);
            if u not in allowed_cache:allowed_cache[u]=visible[~np.isin(visible,tuple(curr[u]))]
            allow=allowed_cache[u];L=min(128,len(allow));lengths[k]=L
            if L:
                pool=rng.choice(allow,L,replace=False)-allids.min();pool_mat[k,:L]=pool
                if L<8:rng.choice(pool,8-L,replace=True)
    valid=np.flatnonzero(lengths>=8);n4=len(valid);parts=[]
    # exact stable sorting on pool positions, shared first four random negatives
    for start in range(0,n4,2048):
        ix=valid[start:start+2048];p=pool_mat[ix].astype(np.int32);ok=p>=0;p=np.maximum(p,0);g=gr[ix];target=d0[ix];now=t[ix,None]
        total=counts[g[:,None],0,p];totv=counts[g,0,target][:,None]
        sd=np.abs(np.log1p(total)-np.log1p(totv));sd[~ok]=np.inf
        act=activity(now,counts[g[:,None],1,p],counts[g[:,None],2,p]);tar=activity(now,counts[g,1,target][:,None],counts[g,2,target][:,None]);dd=np.linalg.norm((act-tar)/scale,axis=-1);dd[~ok]=np.inf
        st=np.argsort(sd[:,4:],axis=1,kind='stable')[:,:4]+4;dy=np.argsort(dd[:,4:],axis=1,kind='stable')[:,:4]+4
        ir=np.arange(len(ix))[:,None];overlap=(st[:,:,None]==dy[:,None,:]).any(axis=2).sum(axis=1)
        parts.append(np.column_stack([ix,overlap,dd[ir,st].mean(1),dd[ir,dy].mean(1),sd[ir,st].mean(1),sd[ir,dy].mean(1)]))
    a=np.concatenate(parts);idx=a[:,0].astype(int);tr=np.abs(trend[idx]);rows=[]
    for scope,sm in [('all_train',np.ones(len(idx),bool)),('first_seen_train',first[idx])]:
        for group,gm in [('all',np.ones(len(idx),bool)),('low_abs_trend',tr<=threshold[0]),('mid_abs_trend',(tr>threshold[0])&(tr<=threshold[1])),('high_abs_trend',tr>threshold[1])]:
            x=a[sm&gm];o=x[:,1];size=len(o)
            if not size:continue
            rows.append(dict(seed=seed,epoch=epoch,query_scope=scope,trend_group=group,n=size,matched_intersection=o.mean(),matched_overlap_fraction=o.mean()/4,matched_jaccard=np.mean(o/(8-o)),all8_jaccard=np.mean((4+o)/(12-o)),changed_query_fraction=(o<4).mean(),disjoint_matched_fraction=(o==0).mean(),static_activity_distance=x[:,2].mean(),dynamic_activity_distance=x[:,3].mean(),static_count_distance=x[:,4].mean(),dynamic_count_distance=x[:,5].mean(),**{f'overlap_{j}_fraction':float((o==j).mean()) for j in range(5)}))
    return rows,dict(seed=seed,epoch=epoch,n_train=n,zero_pool=int((lengths==0).sum()),small_pool=int(((lengths>0)&(lengths<8)).sum()),matched_queries=n4,proposal_count=int(lengths.sum()),negative_slots=int((lengths>0).sum()*8))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--raw',type=Path,default=Path('/mnt/data/wikipedia.zip'));p.add_argument('--out',type=Path,required=True);p.add_argument('--epochs',choices=['first','selected'],default='first');a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    s,d,t,n,v,h,hc=prepare(a.raw,a.out);hist=prepare_history(s,d,t,n);trend,first,scale=hist[-3:];threshold=np.quantile(np.abs(trend[:n][first[:n]]),[1/3,2/3]);test_idx=np.flatnonzero(first & (np.arange(len(t))>=v));val_idx=np.flatnonzero(first & (np.arange(len(t))>=n)&(np.arange(len(t))<v));print('eligible',len(val_idx),len(test_idx),'thresholds',threshold,'scale',scale,flush=True);assert (len(val_idx),len(test_idx))==(1345,1632)
    pd.DataFrame({'event_index':test_idx,'src':s[test_idx],'dst':d[test_idx],'timestamp':t[test_idx],'activity_log_trend':trend[test_idx],'abs_activity_log_trend':np.abs(trend[test_idx]),'trend_group':np.where(np.abs(trend[test_idx])<=threshold[0],'low_abs_trend',np.where(np.abs(trend[test_idx])<=threshold[1],'mid_abs_trend','high_abs_trend'))}).to_csv(a.out/'test_activity_groups.csv',index=False)
    rows=[];counters=[]
    for seed in range(3):
        for ep in ([0] if a.epochs=='first' else PAIRED_EPOCHS[seed]):
            start=time.monotonic();r,c=replay(seed,ep,s,d,t,n,hist,threshold);rows.extend(r);counters.append(c);print('completed',seed,ep,round(time.monotonic()-start,1),c,flush=True);pd.DataFrame(rows).to_csv(a.out/'candidate_overlap.csv',index=False);pd.DataFrame(counters).to_csv(a.out/'replay_counters.csv',index=False)
    meta={'source_sampler_blob':'e81f063856e1fc5e2ff81e1ff381c5ee125fa800','processed_csv_sha256_lf':h,'processed_csv_sha256_crlf':hc,'expected_processed_csv_sha256':EXPECTED_CSV,'split_counts':[n,v-n,len(t)-v],'numpy':np.__version__,'seed_epoch_pairs':[[x['seed'],x['epoch']] for x in counters],'trend_cutoffs_train_only':threshold.tolist(),'scale':scale.tolist(),'val_first_seen':len(val_idx),'test_first_seen':len(test_idx),'test_rank_files_available':False,'note':'Replayed candidates; not a readout of logged draws. Confirm original NumPy version and actual rank files on original host. No retraining.'}
    (a.out/'replay_audit.json').write_text(json.dumps(meta,indent=2))
if __name__=='__main__':main()

