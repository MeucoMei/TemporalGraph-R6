"""Run RP-NS follow-up on the original R6 server; never edit the R6 engine.
Set PYTHONPATH to the original R6 scripts and scripts/diagnostics directories.
"""
import argparse,hashlib,json,sys,time,csv
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
from rpns_sampler import RPNSSampler, ARMS, calibrate

OLD_LOCKS={'Wikipedia':'2d7817608f8c9578097f1f75e1c79241c3e09460a0f19260326b35dcb788f542','LastFM':'69975c8ba13090619672e708c7ae4f2b2bb1e1168a3c2df5e944df3787b67606'}
OLD_RANKS={
'Wikipedia':{'static_degree':['f43e2059cc37e077a4731d7299d1b02ccf7aa4ea134bbd710b72acbe62f8036e','5e927de7362b73b312f71655ec1c7bb262857ed161bbb1bc499bf868fb6dc059','3e19efee276c916dd6b05e976af24ca366fa074d0e35898b08e266cb9e0ee947'],'fixed_50pct':['3f282396004bf073da4981a5e5baeb558c3676580b60ff960891a362f628cd40','431cc068200d9449f6737a0711dbc791895b4961831b6753992cd6f9dfc3e338','7c7dc0a4e014106676bfbbf7e7b92f0f7bc681731b57a7ed43a1b0761a7301d7']},
'LastFM':{'static_degree':['8be872057f2047b2aa96eafc2c42c4759f49c5d79956a845b97310a664b17fbf','0acdce63694b2c25a4637c0bb2961220fcb014bac1343ae160a11fd43b5ac7c2','97344aeed8a2661fa936366ee039d24d39f916b3dccc1588cb6a77534c15d4e9'],'fixed_50pct':['54e92da3c21f6426d438b938480109bb87ad78867386350495eb11e61b2d625d','d5dbcc79fa59372f4eb4da5be0f3f816762cc6c65691c12be4c881301c91f04b','5aec9b1b8f041ffef8c9b64a670b85ecfb5f498396f37e391b7ada3837427a29']}}
SOURCE_HASHES={'r6_wiki_control_train.py':'46636ae6cc3fe6eae5b23517bd152440d6df5caee29740b1f6215641dedd6be5','r6_wiki_control_samplers.py':'1d62d11c00e6df99d7037eee35a38e511911d58d8c59787220ae6e0c615641e2','r6_wiki_control_contract.py':'4e642d759e0fc122f29fbe751a8ce8ccdd37d4293cb0a12ef9caef0591606430','verify_r6_candidates.py':'9499747f6064b5a1c40d6488d596f8e52be5feb269a3f2022fa1346380aead45','r6_tgn_reference_SHA256.txt':'5fc904e1a71687045b44b2b7028ce96b5b271f87346b63535653b940efc9544a'}
CANDIDATE_PINS={'Wikipedia':{'validation':'70ae9e8bb1e0c9dcd3ae77100383b1998f2c862b15ef4dbd54928453e6b424c7','test':'640ee5983a58545ae33ce48185f42ede76cc8ef93e1b5863f2fa586390ec52e8'},'LastFM':{'validation':'196a0076709289cacd2238109d4348463b61ac64aa319d126daca916bd16cf96','test':'833880f701867a5cc14926203075f3c97deb250c1a20d571e8657c8fc9c6d192'}}
COUNTS={'Wikipedia':(110232,1345,1632,881848),'LastFM':(905172,19648,18000,7241368)}
SEEDS=(0,1,2)

def require(x,msg):
    if not x:raise ValueError(msg)
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def save(p,obj):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n',encoding='utf-8');tmp.replace(p)
def utc():return datetime.now(timezone.utc).isoformat()
def local_code():return {name:sha(Path(__file__).with_name(name)) for name in ('rpns_sampler.py','compare_rpns.py','README_CN.md')}

def load_engine(a):
    import r6_wiki_control_train as eng
    import r6_wiki_control_contract as con
    import r6_wiki_control_samplers as sam
    src=Path(eng.__file__).parent
    for name,h in SOURCE_HASHES.items():require(sha(src/name)==h,f'Frozen engine changed: {name}; use exact server source, do not normalize silently')
    if a.dataset=='LastFM':
        import r6_lastfm_control as last
        require(sha(Path(last.__file__))=='6e6024f2c3b2ed922f5aac073569b51ee9d3ef54885d55ce1d46e1edd27f8a1d','LastFM adapter changed')
        data=last.LastFM(a.root)
    else:data=con.Wikipedia(a.root)
    for split,h in CANDIDATE_PINS[a.dataset].items():require(sha(data.candidates/(split+'_candidates.npz'))==h,'Candidate hash mismatch')
    require(data.train_end==COUNTS[a.dataset][0],'Train count mismatch')
    return eng,con,sam,data

def validate_existing(a):
    require(a.old_lock and a.old_runs,'Provide original locked run and lock paths')
    require(sha(a.old_lock)==OLD_LOCKS[a.dataset],'Original lock changed')
    old=read(a.old_lock)
    for arm in OLD_RANKS[a.dataset]:
        for seed in SEEDS:
            p=a.old_runs/arm/f'seed{seed}';r=read(p/'test_receipt.json');expect=OLD_RANKS[a.dataset][arm][seed]
            require(r['status']=='FORMAL_TEST_COMPLETE' and r['method']==arm and r['seed']==seed and r['validation_lock_sha256']==OLD_LOCKS[a.dataset] and r['checkpoint_sha256']==old['methods'][arm][str(seed)]['checkpoint_sha256'] and r['ranks_sha256']==expect and sha(p/'test_ranks.npz')==expect,'Old rank binding mismatch')
    return old

def identity(a,eng,contract):return {'dataset':a.dataset,'method':a.method,'seed':a.seed,'backbone':'d55bbe678acabb9fc3879c408fd1f2e15919667c','config':eng.CONFIG,'contract_sha256':sha(contract),'frozen_engine':SOURCE_HASHES,'adapter':local_code()}

def fit_rows(a,eng,root,contract):
    result={}
    for m in ARMS:
        result[m]={}
        for s in SEEDS:
            p=root/m/f'seed{s}';r=read(p/'fit_receipt.json');info=r['identity'];ep=r['epochs']
            require(r['status']=='FIT_AND_VALIDATION_COMPLETE' and info['dataset']==a.dataset and info['method']==m and info['seed']==s and info['config']==eng.CONFIG and info['contract_sha256']==sha(contract) and info['adapter']==local_code() and info['frozen_engine']==SOURCE_HASHES,'Fit identity mismatch')
            require(0<=r['best_epoch']<len(ep)<=50,'Bad epoch count')
            for i,e in enumerate(ep):
                require(e['epoch']==i and e['positive_count']==COUNTS[a.dataset][0] and e['loss_negative_slots']==COUNTS[a.dataset][3],'Training budget mismatch')
            require(sha(p/'best.pt')==r['checkpoint_sha256'] and sha(p/'validation_ranks.npz')==r['validation_rank_sha256'],'Fit artifact mismatch')
            result[m][str(s)]={'checkpoint_sha256':r['checkpoint_sha256'],'validation_rank_sha256':r['validation_rank_sha256'],'fit_receipt_sha256':sha(p/'fit_receipt.json'),'epochs':len(ep)}
    return result

def verify_rank(p,ids,sources,expected):
    require(sha(p)==expected,'Ranks SHA mismatch')
    with np.load(p,allow_pickle=False) as f:
        require(np.array_equal(f['event_index'],ids) and np.array_equal(f['src'],sources),'Unpaired queries')
        x=f['ranks'].astype(np.float64)
    require(x.shape==(len(ids),2) and np.isfinite(x).all() and np.all((x>=1)&(x<=101)),'Bad ranks')
    return 1/x

def bootstrap(delta,sources,B=5000):
    # delta shape seeds x queries. Crossed resampling is sensitivity only, n=3.
    _,c=np.unique(sources,return_inverse=True);counts=np.bincount(c);sums=np.stack([np.bincount(c,weights=x) for x in delta]);rng=np.random.default_rng(123);r=[];z=[]
    effect=float(delta.mean());seed_effect=delta.mean(axis=1)
    for _ in range(B):
        i=rng.integers(len(counts),size=len(counts));den=counts[i].sum();r.append(sums[:,i].sum()/len(delta)/den)
        j=rng.integers(len(delta),size=len(delta));z.append(sums[j][:,i].sum()/len(delta)/den)
    r=np.asarray(r);t=4.30265273*seed_effect.std(ddof=1)/np.sqrt(3)
    return {'effect':effect,'source_ci':np.quantile(r,[.025,.975]).tolist(),'crossed_ci':np.quantile(z,[.025,.975]).tolist(),'seed_effects':seed_effect.tolist(),'seed_t_ci':[effect-t,effect+t],'positive_seeds':int((seed_effect>0).sum()),'p_source':float((1+np.count_nonzero(np.abs(r-effect)>=abs(effect)))/(B+1)),'queries':int(delta.shape[1]),'source_clusters':len(counts)}

def holm(rows):
    adj=0.
    for i,x in enumerate(sorted(rows,key=lambda a:a['p_source'])):
        adj=min(1.,max(adj,(len(rows)-i)*x['p_source']));x['p_holm']=adj

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['contract','pilot','fit','lock','score','analyze','combine']);p.add_argument('--dataset',choices=list(COUNTS));p.add_argument('--root',type=Path);p.add_argument('--backbone',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--method',choices=ARMS);p.add_argument('--seed',type=int,choices=SEEDS);p.add_argument('--device',default='cuda:0');p.add_argument('--old-runs',type=Path);p.add_argument('--old-lock',type=Path);a=p.parse_args()
    if a.action=='combine':
        rows=sum([read(a.out/d/'statistics.json')['contrasts'] for d in COUNTS],[]);require(len(rows)==12,'Missing comparisons');holm(rows)
        for r in rows:r['robust_support']=bool(r['positive_seeds']==3 and r['source_ci'][0]>0 and r['crossed_ci'][0]>0 and r['p_holm']<.05)
        hard=[r for r in rows if r['endpoint']=='difficult'];margin=[r for r in rows if r['endpoint']=='ordinary_margin_2pct'];save(a.out/'combined.json',{'status':'COMPLETE','holm_family':12,'all_hard_supported':all(r['robust_support'] for r in hard),'all_ordinary_margins_supported':all(r['robust_support'] for r in margin),'contrasts':rows});return
    require(a.dataset and a.root and a.backbone,'Dataset, data root and backbone required');eng,con,sam,data=load_engine(a);root=a.out/a.dataset;root.mkdir(exist_ok=True,parents=True);contract=root/'contract.json';lock=root/'validation_lock.json'
    if a.action=='contract':
        require(not contract.exists(),'Contract already frozen');eng.reference(a.backbone)
        q,_=data.candidates_for('validation');require(len(q)==COUNTS[a.dataset][1],'Validation size mismatch');save(contract,{'dataset':a.dataset,'frozen_engine':SOURCE_HASHES,'adapter':local_code(),'candidate_hashes':CANDIDATE_PINS[a.dataset],'created_utc':utc(),'calibration':calibrate(data),'config':eng.CONFIG,'old_lock_sha256':OLD_LOCKS[a.dataset]});return
    c=read(contract);require(c['dataset']==a.dataset and c['adapter']==local_code() and c['config']==eng.CONFIG and c['frozen_engine']==SOURCE_HASHES and c['calibration']['test_scores_read'] is False,'Contract changed')
    if a.action=='lock':
        require(not lock.exists(),'New lock exists');save(lock,{'status':'RPNS_VALIDATION_LOCK','selection_uses_test':False,'created_utc':utc(),'dataset':a.dataset,'contract_sha256':sha(contract),'old_lock_sha256':OLD_LOCKS[a.dataset],'methods':fit_rows(a,eng,root,contract)});return
    if a.action=='analyze':
        validate_existing(a);l=read(lock);require(l['methods']==fit_rows(a,eng,root,contract),'Lock changed')
        ids,_=data.candidates_for('test');sources=data.src[ids];require(len(ids)==COUNTS[a.dataset][2],'Test count mismatch');rr={};metrics=[]
        for m in ('static_degree','fixed_50pct')+ARMS:
            for s in SEEDS:
                if m in ARMS:
                    folder=root/m/f'seed{s}';receipt=read(folder/'test_receipt.json');require(receipt['status']=='FORMAL_TEST_COMPLETE' and receipt['method']==m and receipt['seed']==s and receipt['validation_lock_sha256']==sha(lock) and receipt['checkpoint_sha256']==l['methods'][m][str(s)]['checkpoint_sha256'],'New scoring receipt mismatch');expected=receipt['ranks_sha256']
                else:folder=a.old_runs/m/f'seed{s}';expected=OLD_RANKS[a.dataset][m][s]
                rr[m,s]=verify_rank(folder/'test_ranks.npz',ids,sources,expected);rank=1/rr[m,s]
                for j,name in enumerate(('ordinary','difficult')):metrics.append({'dataset':a.dataset,'method':m,'seed':s,'candidate':name,'mrr':float(rr[m,s][:,j].mean()),'hits1':float((rank[:,j]<=1).mean()),'hits3':float((rank[:,j]<=3).mean()),'hits10':float((rank[:,j]<=10).mean())})
        contrasts=[]
        for m in ARMS:
            for name,j,scale in [('ordinary',0,1.),('difficult',1,1.),('ordinary_margin_2pct',0,.98)]:
                delta=np.stack([rr['fixed_50pct',s][:,j]-scale*rr[m,s][:,j] for s in SEEDS]);contrasts.append({'dataset':a.dataset,'contrast':'TAM - '+m,'endpoint':name,**bootstrap(delta,sources)})
        save(root/'statistics.json',{'status':'COMPLETE','metrics':metrics,'contrasts':contrasts,'multiplicity':'Apply combined Holm across 12 comparisons; no selection of favorable groups'});return
    import torch
    require(torch.cuda.is_available(),'CUDA unavailable; cannot run formal training or scoring');require(a.method and a.seed is not None,'Select method and seed');path=root/a.method/f'seed{a.seed}'
    if a.action in ('fit','pilot'):
        require(not lock.exists(),'Locked already');path=path if a.action=='fit' else root/'pilot'/a.method/f'seed{a.seed}';require(not (path/'fit_receipt.json').exists() and (a.action!='pilot' or not path.exists()),'Existing receipt/pilot')
        if a.action=='fit':
            pilot=read(root/'pilot'/a.method/'seed0'/'pilot.json');require(pilot['status']=='PILOT_ONLY' and pilot['identity']['contract_sha256']==sha(contract),'Pilot missing or stale')
    else:
        # No new test score until BOTH dataset validation locks have been created.
        for d in COUNTS:
            l=read(a.out/d/'validation_lock.json');require(l['status']=='RPNS_VALIDATION_LOCK' and l['dataset']==d and l['selection_uses_test'] is False,'Missing lock')
        l=read(lock);require(l['methods']==fit_rows(a,eng,root,contract) and l['contract_sha256']==sha(contract),'Changed lock');require(not (path/'test_receipt.json').exists(),'Test already sealed')
    eng.seed_all(a.seed);g=sam.StrictNeighbors(data);TGN=eng.reference(a.backbone);dev=torch.device(a.device);model=TGN(g,data.node,data.edge,dev,n_layers=1,n_heads=2,dropout=.1,use_memory=True,message_function='identity',memory_dimension=data.node.shape[1],n_neighbors=eng.CONFIG['neighbors']).to(dev)
    if a.action in ('pilot','fit'):
        info=identity(a,eng,contract);info['environment']={'torch':str(torch.__version__),'numpy':np.__version__,'cuda':torch.version.cuda,'gpu':torch.cuda.get_device_name(dev)};path.mkdir(exist_ok=True,parents=True)
        # Only the sampler injected at runtime; original code/weights remain untouched.
        eng.Samplers=lambda data,seed,epoch,method,max_epochs:RPNSSampler(data,seed,epoch,method,max_epochs,c['calibration']['selected_decay'])
        result=eng.train(model,g,data,path,a.method,a.seed,info,20 if a.action=='pilot' else None)
        if a.action=='pilot':
            q,_,_,seconds=eng.eval_range(model,g,data,'validation',False);save(path/'pilot.json',{**result,'identity':info,'validation_queries':len(q),'validation_seconds':seconds})
        return
    best=torch.load(path/'best.pt',map_location=dev,weights_only=True);require(best['identity']==read(path/'fit_receipt.json')['identity'],'Checkpoint changed');model.load_state_dict(best['model']);model.memory.restore_memory(best['train_end_memory']);eng.eval_range(model,g,data,'validation',False);ids,ranks,auc,seconds=eng.eval_range(model,g,data,'test',False);require(len(ids)==COUNTS[a.dataset][2],'Test query count mismatch')
    tmp=path/'test_ranks.part';final=path/'test_ranks.npz'
    with tmp.open('wb') as stream:np.savez_compressed(stream,event_index=ids,src=data.src[ids],ranks=ranks,auc=auc)
    tmp.replace(final);save(path/'test_receipt.json',{'status':'FORMAL_TEST_COMPLETE','method':a.method,'seed':a.seed,'queries':len(ids),'validation_lock_sha256':sha(lock),'checkpoint_sha256':sha(path/'best.pt'),'ranks_sha256':sha(final),'test_seconds':seconds})
if __name__=='__main__':main()

