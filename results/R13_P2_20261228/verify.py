"""Aggregate-only independent arithmetic audit. No private reads or model inference."""
from pathlib import Path as P
import csv,hashlib,json,statistics as st,sys,math
root=P(__file__).resolve().parent
pub=root/'results';audit=root/'audit';code=root/'analysis'
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def close(a,b,eps=1e-10):assert abs(float(a)-float(b))<eps,(a,b)
def write(p,records):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
def verify():
    lock=read(audit/'readout_lock.json')
    c=read(audit/'completion.json')
    assert sha(code/'protocol.md')==lock['registered_protocol']==c['protocol'] and lock['fits']==48
    assert sha(audit/'readout_lock.json')==c['lock'] and not lock['selection_uses_test']
    assert sha(audit/'preflight.json')==lock['preflight']
    assert sha(code/'fit.py')==lock['fit'] and sha(code/'core.py')==lock['core']
    assert c['legacy']['max_error']<1e-10 and c['legacy']['rows']==32
    for name,h in c['files'].items():assert sha(pub/name)==h,name
    scores={}
    for a in rows(code/'ref/r10.csv')+rows(code/'ref/r13.csv'):
        key=(a['dataset'],a['pool'],'original',a.get('arm',a.get('method')))
        scores.setdefault(key,[]).append(a)
    sites=list(lock['entries'])
    for site in sites:
        fn=audit/(site+'-fits.json')
        assert sha(fn)==lock['entries'][site] and not read(fn)['test_mounted']
        fits=read(fn)['rows']
        assert len(fits)==24 and all(f['converged'] for f in fits)
        a=read(audit/(site+'-receipt.json'))
        assert a['lock']==c['lock'] and a['status']=='PASS' and max(a['old_max_errors'].values())==0 and a['published_max_error']<1e-10
        for k,tag in [('matching','match'),('batches','batch'),('metrics','metrics')]:assert sha(pub/(site+'-'+tag+'.csv'))==a[k]
        rr=rows(pub/(site+'-metrics.csv'));assert len(rr)==50
        for r in rr:
            key=(site,r['pool'],r['stage'],r['arm'])
            scores.setdefault(key,[]).append(r)
        bb=rows(pub/(site+'-batch.csv'));x=a['diagnostics']
        assert sum(int(b['events']) for b in bb)==x['test_events']
        assert sum(int(b['queries']) for b in bb)==x['queries']
        assert all(b['end_exclusive']==z['start_idx'] for b,z in zip(bb,bb[1:]))
        assert len(bb)==x['batches']
    print('All 48 fits, two hashes of fit receipts, lock, restored ranks, batch sums and release linkage passed.')
    def vector(ds,p,s,a):
        key=(ds,p,s,a)
        rr=scores.get(key,scores[ds,p,'original',a] if (ds,p,'original',a) in scores else [])
        assert rr,(ds,p,s,a)
        v=[float(r['mrr']) for r in sorted(rr,key=lambda r:r['seed'])]
        if len(v)==1:v*=3
        assert len(v)==3
        return v
    means=[]
    for key,rs in scores.items():
        ds,p,s,a=key
        assert len(rs) in [1,3]
        out=dict(dataset=ds,pool=p,stage=s,arm=a)
        for k in ['mrr','hits1','hits3','hits10','auc','nll']:
            vv=[float(r[k]) for r in rs if r[k]]
            out[k]=st.mean(vv) if vv else None
        assert 0<=out['hits1']<=out['hits3']<=out['hits10']<=1 and 0<=out['auc']<=1 and 0<out['mrr']<=1 and out['hits1']<=out['mrr']+1e-9
        out['seed_sd']=st.stdev(float(r['mrr']) for r in rs) if len(rs)==3 and not a.startswith('H_') and a in ['A','T','D','B','BR','DR','dygformer'] else None
        means.append(out)
    def pair(ds,p,s,k):
        def b(name):
            x,y=name.split('-')
            return [u-v for u,v in zip(vector(ds,p,s,x),vector(ds,p,s,y))]
        if k in ('C','C_R'):
            part=['B-H_B','D-H_D'] if k=='C' else ['BR-H_BR','DR-H_DR']
            return [u-v for u,v in zip(*map(b,part))]
        return b(k)
    screen=read(pub/'screen.json');assert len(screen)==24
    h=0
    for i,r in enumerate(sorted(screen,key=lambda r:r['p_source'])):
        ds,p,k=[r[x] for x in ['dataset','pool','pair']]
        delta=pair(ds,p,'early',k)
        c0=vector(ds,p,'early',k.split('-')[1])
        vv=[x+(.02*y if p=='ordinary' else 0) for x,y in zip(delta,c0)]
        close(r['raw_mean'],st.mean(delta));close(st.mean(vv),r['theta'])
        for x,y in zip(vv,r['seed_effects']):close(x,y)
        h=min(1,max(h,(24-i)*r['p_source']));close(h,r['p_holm'])
        assert r['passed']==(min(vv)>0 and h<.05 and min(r['source_ci'][0],r['cross_ci'][0])>0 and st.mean(vv)>=(.005 if p=='difficult' else 0))
    assert sum(r['passed'] for r in screen)==c['p2']['met']
    print('New family arithmetic and Holm verified',c['p2']['met'],'/ 24')
    strata=rows(pub/'strata.csv');sensitivity=rows(pub/'sensitivity.csv');leave=rows(pub/'leave_block.csv')
    assert len(sensitivity)==132 and len(leave)==144 and len(strata)==244
    for r in sensitivity:
        ds,p,s,k=[r[y] for y in ['dataset','pool','stage','pair']]
        raw=pair(ds,p,s,k) if s!='late_minus_early' else [x-y for x,y in zip(pair(ds,p,'late',k),pair(ds,p,'early',k))]
        for x,y in zip(raw,json.loads(r['seed_raw'])):close(x,y)
        avg=st.mean(raw);close(avg,r['raw_mean'])
        for ci in ('source_ci','cross_ci','recipient_ci','time_ci'):
            lo,hi=json.loads(r[ci]);assert lo<=hi and math.isfinite(lo+hi)
        group=[x for x in strata if (x['dataset'],x['pool'],x['stage'])==(ds,p,s)]
        for key in set(x['stratum'] for x in group):
            data=[x for x in group if x['stratum']==key and int(x['queries'])]
            n=sum(int(x['queries']) for x in data)
            assert n==(45284 if ds==sites[0] else 77512)
            close(sum(int(x['queries'])*float(x[k]) for x in data)/n,avg)
        vs=[]
        for x in leave:
            if (x['dataset'],x['pool'],x['stage'])!=(ds,p,s):continue
            b=next(u for u in group if u['stratum']=='block' and u['group']==x['omit'])
            close((avg*n-int(x['excluded'])*float(b[k] or 0))/int(x['retained']),x[k])
            vs.append(float(x[k]))
        assert len(vs)==12
        close(min(vs),r['omit_min']);close(max(vs),r['omit_max'])
    saved=rows(pub/'means.csv')
    assert len(saved)==len(means)
    for v,z in zip(means,saved):
        for name,x in v.items():
            if type(x)==str:assert z[name]==x
            elif x is None:assert z[name]==''
            else:close(z[name],x)
    print('Checked 132 sensitivity rows, 244 strata including empty groups, 144 block omissions and',len(means),'mean rows.')
if __name__=='__main__':
    assert __debug__;verify()
