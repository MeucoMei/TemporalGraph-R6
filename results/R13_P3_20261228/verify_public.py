"""Independent aggregate and receipt verification. Python 3.10+, standard library only."""
import json,csv,hashlib,math,statistics as st
from pathlib import Path as P
root=P(__file__).resolve().parent
out=root/'public';log=root/'log'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def match(x,y):assert math.isclose(float(x),float(y),abs_tol=1e-10,rel_tol=0),(x,y)
def adjusted(vals):
    res=[None]*len(vals);peak=0
    for k,i in enumerate(sorted(range(len(vals)),key=vals.__getitem__)):
        peak=max(peak,min(1,(len(vals)-k)*vals[i]));res[i]=peak
    return res
def check():
    protocol=sha(root/'src/protocol.md')
    assert protocol=='05f5c81b0af3ad8f7be5545a74c3e98ae926b67b920a48599d71485fcba3e564'
    assert protocol in (log/'registration').read_text()
    assert '5a1a2223e9eb4607349ee5bd4b22353ac8b112cb' in (log/'registration').read_text()
    for g,ds in [('old',['sx-askubuntu','sx-superuser']),('new',['bitcoin-alpha'])]:
        folder=out/g
        a=read(folder/'audit.json')
        assert a['status']=='ANALYSIS_COMPLETE' and a['protocol']==protocol
        assert a['script']==sha(root/'src'/('paired3.py' if g=='old' else 'paired_ext.py'))
        assert a['independent_max_error']<1e-10
        for f,h in a['results'].items():assert sha(folder/f)==h,f
        lock=out/('lock-'+g+'.json')
        assert a['validation_lock']==sha(lock)
        l=read(lock);assert l['protocol']==protocol and l['fits']==32 and set(l['entries'])==set(ds) and not l['selection_uses_test']
        for path,h in l['code'].items():assert sha(root/'src'/path)==h
        for d in ds:
            path=out/('fits-'+d+'.json')
            assert sha(path)==l['entries'][d]
            fit=read(path);assert fit['original_validation_ranks_exact']==3 and fit['reverse_strict_sweep_exact'] and not fit['test_mounted']
            assert fit['code']==l['code'] and fit['protocol']==protocol and fit['timing']['gpu_devices']==0
            assert len(fit['rows'])==(32 if g=='new' else 16)
            assert len(set(z['file'] for z in fit['rows']))==len(fit['rows']) and all(r['converged'] for r in fit['rows'])
            p=out/('test-'+d+'.json')
            assert sha(p)==a['sites'][d]['scores']
            t=read(p)
            assert t['lock']==sha(lock) and t['protocol']==protocol and t['runtime']['gpu_devices']==0
            assert t['metrics']==sha(out/('metrics-'+d+'.csv')) and t['test_queries']==a['sites'][d]['queries']
            assert t['reverse_exact'] and t['reverse_positive']==a['sites'][d]['reverse']
            if g=='old':
                assert len(t['parent_max_rr_error'])==11 and set(t['parent_max_rr_error'].values())=={0}
                assert fit['legacy_lock']=='4b7c8e9906f2f1f0432ec864d501bd38baa28e6bce6a375118a514ec59d6bd08'
            else:
                assert [x['seed'] for x in t['exports'] if x['validation_exact']]==[0,1,2]
            met=rows(out/('metrics-'+d+'.csv'))
            assert len(met)==74
            avg=[r for r in rows(folder/'summary.csv') if r['dataset']==d]
            assert len(avg)==38
            for r in avg:
                items=[z for z in met if all(z[k]==r[k] for k in ('stage','arm','pool'))]
                assert len(items)==(3 if r['independent_fits']=='3' else 1)
                for k in ['mrr','hits1','hits3','hits10','auc','nll']:
                    vals=[float(z[k]) for z in items]
                    match(st.mean(vals),r[k])
                    if len(items)>1:match(st.stdev(vals),r[k+'_sd'])
            def mean(stage,pool,k):
                return next(float(r['mrr']) for r in avg if (r['stage'],r['pool'],r['arm'])==(stage,pool,k))
            def delta(stage,pool,pair,scale=1.0):
                if stage=='late_minus_early':return delta('late',pool,pair)-delta('early',pool,pair)
                if pair=='attenuation':return delta(stage,pool,'DR-H_DR')-delta(stage,pool,'DRV-H_DRV')
                x,y=pair.split('-')
                return mean(stage,pool,x)-scale*mean(stage,pool,y)
            for z in read(folder/'screen.json'):
                if z['dataset']==d:
                    match(z['raw'],delta('early',z['pool'],z['pair']))
                    match(z['theta'],delta('early',z['pool'],z['pair'],.98 if z['pool']=='ordinary' else 1.))
            strata=rows(folder/'strata.csv');blocks=rows(folder/'blocks.csv')
            sens=[z for z in rows(folder/'sensitivity.csv') if z['dataset']==d]
            assert len(sens)==42
            for z in sens:
                def same(r):return all(z[k]==r[k] for k in ['dataset','stage','pool','pair'])
                match(z['raw'],delta(z['stage'],z['pool'],z['pair']))
                match(z['raw'],st.mean(json.loads(z['seeds'])))
                match(z['raw'],st.mean(json.loads(z['omit_seed'])))
                A=list(filter(same,strata));B=list(filter(same,blocks))
                assert len(A)==2 and len(B)==12 and sum(int(r['count']) for r in A)==sum(int(r['count']) for r in B)==t['test_queries']
                match(z['raw'],sum(float(r['weighted_contribution']) for r in A))
                match(z['raw'],sum(int(r['count'])*float(r['block_mean']) for r in B if r['count'])/t['test_queries'] if all(int(r['count']) for r in B) else sum(int(r['count'])*float(r['block_mean']) for r in B if int(r['count']))/t['test_queries'])
                for r in B:
                    count=int(r['count'])
                    if r['omit_block']:match(float(r['omit_block'])*(t['test_queries']-count)/t['test_queries']+count*float(r['block_mean'] or 0)/t['test_queries'],z['raw'])
                if z['sim_lower']:match(.5*(float(z['sim_lower'])+float(z['sim_upper'])),z['raw'])
        z=read(folder/'screen.json')
        assert len(z)==a['endpoints']==8*len(ds)
        for x,h,hc in zip(z,adjusted([r['p_source'] for r in z]),adjusted([r['p_centered'] for r in z])):
            match(x['p_holm'],h);match(x['centered_holm'],hc);match(x['theta'],st.mean(x['seed_effects']))
            assert x['passed']==(h<.05 and min(x['seed_effects']+[x['source_ci'][0],x['cross_ci'][0]])>0 and x['theta']>=(.005 if x['pool']=='difficult' else 0.))
        assert a['passed']==sum(r['passed'] for r in z) and a['family_met']==all(r['passed'] for r in z)
        print(g,'lock, 32 fits, metrics, strata, omissions, decisions and Holm verified',a['passed'],'/',a['endpoints'])
    inp=read(out/'input.json')
    assert inp['raw']=='3a178611b9c2f39c9a0dc75936f28557317f1733319b49da4838232b3757cd76' and inp['independent_scale_exact'] and not inp['test_scores']
    assert read(out/'pilot.json')['pilot']['batches']==20
    for j in range(3):
        f=out/f'external-training{j}.json';r=read(f);h=read(out/f'external-seed{j}.json')
        assert sha(f)==h['fit'] and h['validation_exact'] and not h['test_mounted'] and h['runtime']['gpu_devices']==0
        assert h['info']['input']==sha(out/'input.json') and h['info']['seed']==j and h['info']['protocol']==protocol
        assert h['checkpoint']==r['checkpoint_sha256'] and h['ranks']==r['validation_rank_sha256']
        b=max(r['epochs'],key=lambda z:(*z['selection_mrr'][::-1],-z['epoch']))
        assert len(r['epochs'])==h['epochs']==h['calibrated_epochs']==min(50,b['epoch']+6)
        assert b['epoch']==r['best_epoch']==h['best_epoch']
        assert all(z['positive_count']==inp['split_counts'][0] and z['loss_negative_slots']==8*(z['positive_count']-z['zero_risk_positives']) for z in r['epochs'])
        print('external seed',j,'epochs',h['epochs'],'best zero-based',h['best_epoch'],'full validation exact')
    print('PASS. Aggregate checks only. Private resampling inputs, ranks, weights and per-account data are not part of this release.')
if __name__=='__main__':check()
