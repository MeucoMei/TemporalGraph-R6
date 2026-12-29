from probe import *
from scipy.special import logsumexp
metric_names=['logp','mrr','hit1','hit3','hit10']
def binding():
 files=['protocol.md','inputs.json','erratum.md','selftest.py','archive.py','features.py','acquire.py','tests.json','probe.py','score.py','stats.py','check.py']
 models={}
 for s in sites:
  files.extend([s+'_archive.json',s+'_fit.json'])
  receipt=read(R/(s+'_fit.json'))
  assert receipt['code']==source(s) and receipt['site']==s and receipt['params']==params
  assert set(receipt['models'])=={s+'_'+m+'.txt' for m in methods}
  models.update(receipt['models'])
 assert len(models)==14
 for f,h in models.items():assert hashf(P/f)==h
 return dict(registration='88fa592ad1f83f7e201ccdd942304336cff69ec8',correction='e98e38cac5f2ac2a457a3d0f82a4b0fe8751e324',source=hashes(files),models=models)
def locked():
 l=read(R/'lock.json');assert l['binding']==binding()
 return hashf(R/'lock.json')
def metric(y):
 above=(y>y[:,:1]).sum(1);ties=(y==y[:,:1]).sum(1)
 h=np.r_[0,np.cumsum(1/np.arange(1,21))]
 return np.column_stack([y[:,0]-logsumexp(y,axis=1),(h[above+ties]-h[above])/ties]+[np.clip((k-above)/ties,0.,1.) for k in (1,3,10)])
def score(s):
 start=now();tic=time.perf_counter();lh=locked();file=P/(s+'_out.npz')
 assert not file.exists() and not (R/(s+'_score.json')).exists()
 (meta,cand,data,pl),rec=sample(s,'score')
 assert rec['fit_prefix']==read(R/(s+'_fit.json'))['sample']['fit_prefix']
 assert meta[:,2].min()>=dt(9) and meta[:,2].max()<dt(13)
 scores=[]
 for m in methods:
  bst=gb.Booster(model_file=str(P/(s+'_'+m+'.txt')))
  sc=bst.predict(design(data,pl,m),raw_score=True,num_threads=1).reshape(-1,20)
  scores.append(sc)
 y=np.stack([metric(sc) for sc in scores]);assert np.isfinite(y).all() and locked()==lh
 counts={}
 for k,(a,b) in dict(**blocks,quote=(82,83),drift=(73,74),N_recent=(67,69),same_parent=(78,79),same_thread=(65,66)).items():
  x=data[:,:,a:b];ev=(np.ptp(x,axis=1)>0).any(1);nz=(x!=0).any(2)
  counts[k]=dict(variation=int(ev.sum()),sources=len(set(meta[ev,0])),true_nonzero=int(nz[:,0].sum()),control_nonzero=int(nz[:,1:].sum()),nonzero_sets=int(nz.any(1).sum()))
 np.savez(file,meta=meta,candidates=cand,scores=scores,metrics=y,features=data[:,:,65:])
 save(R/(s+'_score.json'),dict(site=s,start=start,end=now(),seconds=time.perf_counter()-tic,lock=lh,sample=rec,file=hashf(file),support=counts,sources=len(set(meta[:,0])),targets=len(set(meta[:,1]))))
 print(s,len(meta),now(),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='lock':save(R/'lock.json',dict(binding=binding(),time=now()))
 else:score(sys.argv[1])
