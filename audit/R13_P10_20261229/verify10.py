"""Read-only verification of the public P10 package. Python 3.9+, standard library.

Run python -B verify10.py in any directory. This checks public bytes, receipt
links and aggregate arithmetic. It cannot replay private data or establish that
the publication channel or the original registration is authentic.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
SITES = {"w3c": (3366,2983),"enron": (10342,9259)}
METHODS = "base full plain tree rich pool recent pop adapt fixed net plus B C D best raw unguarded narrow proxy direct".split()
METRICS = ("mrr", "hits1", "hits3", "hits10")
SHA = re.compile(r"[0-9a-f]{64}")
MANIFEST = "SHA256SUMS.txt"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def same(a, b, label, tol=1e-12):
    check(abs(float(a) - float(b)) <= tol, "arithmetic mismatch: " + label)


def public(name):
    parts = name.split("/")
    check(all(k not in ("", ".", "..") and k.lower() != "private" for k in parts)
          and ":" not in name and "\\" not in name, "invalid relative path")
    p = ROOT
    for component in parts:
        p = p / component
        check(not p.is_symlink() and ROOT in p.resolve().parents, "non-local path")
    check(p.is_file(), "missing " + name)
    return p


def sha(name):
    return hashlib.sha256(public(name).read_bytes()).hexdigest()


def read(name):
    return json.loads(public(name).read_text(encoding="utf-8-sig"))


def table(name, *index):
    with public(name).open(encoding="utf-8-sig", newline="") as f:
        out = {}
        for row in csv.DictReader(f):
            key = tuple(row[k] for k in index)
            check(key not in out, "duplicate key in " + name)
            out[key] = row
    return out


def bind(pairs):
    for name, h in pairs.items():
        check(sha(name) == h, "SHA-256 mismatch: " + name)


def manifest():
    if not (ROOT / MANIFEST).exists():
        print("SKIP SHA256SUMS.txt is not yet present")
        return
    seen = set()
    for line in public(MANIFEST).read_text(encoding="utf-8-sig").splitlines():
        m = re.fullmatch(r"([0-9a-fA-F]{64})  (.+)", line)
        check(m, "malformed manifest line")
        h, name = m.groups()
        if name.startswith("./"):
            name = name[2:]
        check(name not in seen and name != MANIFEST, "duplicate or self-referential entry")
        bind({name: h.lower()})
        seen.add(name)
    # A clean download should contain exactly the listed public artifacts.
    files = {x.relative_to(ROOT).as_posix() for x in ROOT.rglob("*")
             if x.is_file() and "__pycache__" not in x.parts and x != ROOT / MANIFEST}
    check(seen == files and "verify10.py" in seen, "incomplete manifest or extra files")
    print("PASS manifest", len(seen))


def main():
    if not __debug__: raise RuntimeError("use normal Python")
    manifest()
    lock=read('lock.json');b=lock['binding']
    assert b['registration']=='7e1cc1e1489d405bd6205a920436ad4a8a11c168'
    bind(b['sha256']);assert len(b['private'])==18
    assert sha('protocol.md')=='05ba68bd6a03f2a836ef60840f6f8425252bef7878233e6ad99459582bbf6985'
    assert sha('lock.json')=='0f0ce75901560bda47224f55e58123351bce27ebf3e665051339204facd843e2'
    gate=read('gate10.json');s=read('stats.json');rc=read('recheck10.json')
    assert gate['status']==rc['status']==read('preflight.json')['status']=='PASS'
    assert gate['lock_sha256']==sha('lock.json') and s['gate']==sha('gate10.json')
    assert s['code']==sha('stat10.py') and rc['script_sha256']==sha('recheck10.py')
    assert s['draws']==rc['draws_per_site']==5000 and s['seeds']==[29101,29102]
    bind(s['files']);analysis=read('analysis.json');bind(analysis['hashes'])
    assert analysis['gate']==sha('gate10.json') and analysis['script']==sha('analyze10.py')
    for k in ('metrics','contrasts'):
        assert not rc[k]['mismatches'] and rc['inputs_sha256'][k+'.csv']==sha(k+'.csv')
    met=table('metrics.csv','site','group','method');cv=table('coverage.csv','site','group')
    acc=table('balance.csv','site','group','method');sw=table('switches.csv','site','method','proposal')
    ctr=table('contrasts.csv','site','family','group','left','right','metric')
    assert (len(met),len(cv),len(acc),len(sw),len(ctr))==(126,6,60,36,72)
    for site,(n,u) in SITES.items():
        t=read(site+'_test.json');f=read(site+'_fit.json');r=read(site+'_develop.json')
        for name,h in f['models'].items():assert b['private'][name]==h
        assert b['private'][site+'_ridge.npz']==r['model']
        for key in ['learn','cal']:
            sub=read(site+'_'+key+'.json')
            assert sub['sha256']==b['private'][sub['out']]
        assert t['queries']==n and t['lock']==sha('lock.json') and gate['sites'][site]['receipt_sha256']==sha(site+'_test.json')
        assert gate['results'][site]==t['sha256']==s['sites'][site]['input']==rc['inputs_sha256'][site+'.npz']
        assert t['start']>lock['time']>r['end'] and gate['start']>t['end']
        for group,count in [('all',n),('U',u),('V',n-u)]:
            for k in METHODS:
                a=met[site,group,k];assert int(a['n'])==count
                for z in METRICS:
                    if group!='all':continue
                    same(count*float(a[z])/n,(u*float(met[site,'U',k][z])+(n-u)*float(met[site,'V',k][z]))/n,z)
            a=acc[site,group,'direct']
            m=lambda k,e:float(met[site,group,k][e])
            same(m('direct','mrr')-m('rich','mrr'),(float(a['gain'])-float(a['loss']))/count,'gain')
            assert int(a['reached'])==int(a['missed_opportunity'])+int(a['admitted'])
            same(m('direct','hits10')-m('rich','hits10'),(int(a['admitted'])-int(a['displaced']))/count,'hits accounting')
            same(float(cv[site,group]['wide'])-m('rich','hits10'),int(a['reached'])/count,'opportunity')
        for k in ('direct','narrow','proxy'):
            for v in ('proposals','activated'):
                assert sum(int(sw[site,k,j][v]) for j in ('identity','A','B','C','D'))==int(sw[site,k,'all'][v])
            assert int(sw[site,k,'all']['proposals'])==n
    fix=read('correction.json');passed_fix=read('correction_pass.json')
    assert fix['correction_sha256']==sha('fix_endpoints.py') and fix['lock']==sha('lock.json')
    assert fix['gate']==sha('gate10.json') and passed_fix['correction']==sha('correction.json')
    assert passed_fix['corrected_stats']==sha('stats.json') and passed_fix['site_bindings_preserved']
    assert passed_fix['original_primary_preserved']==12 and len(fix['original_files'])==6
    bind({'repairs/01/'+k:h for k,h in fix['original_files'].items()})
    for k in ['metrics.csv','coverage.csv','changes.csv']:assert sha(k)==fix['original_files'][k]
    failed=read('repairs/01/recheck10.json')
    assert failed['reason']=='CSV identities' and failed['status']=='FAIL' and failed['script_sha256']==sha('recheck10.py')
    order=['site','family','metric','group','left','right']
    orig=table('repairs/01/contrasts.csv',*order);now=table('contrasts.csv',*order)
    expected={(site,*c) for site in SITES for c in fix['per_site']}
    assert len(expected)==72 and set(now)==expected and all(k[-1]!=k[-2] for k in now)
    missing={(site,'secondary','mrr',g,'direct','net') for site in SITES for g in ('all','U')}
    assert expected-set(orig)==missing and set(orig)-expected=={k[:-1]+('direct',) for k in missing}
    assert len(orig)==72 and all(orig[k]==now[k] for k in now if k[1]=='primary')
    print('PASS failed receipt, registered comparisons, four corrected labels and primary invariance')
    size_ok=True
    for family,total in [('primary',12),('secondary',60)]:
        rows=sorted([v for k,v in ctr.items() if k[1]==family],key=lambda v:float(v['p']))
        assert len(rows)==total
        holm=0.;passed=0
        for i,r in enumerate(rows):
            v=lambda key:float(r[key])
            site,group,metric=[r[key] for key in ('site','group','metric')]
            value=lambda k:float(cv[site,group][k] if metric=='coverage' else met[site,group,k][metric])
            same(value(r['left'])-value(r['right']),v('estimate'),'effect')
            same(s[family]['critical'],v('critical'),'critical')
            same(v('estimate')-v('sd')*v('critical'),v('lower'),'lower')
            same(v('estimate')+v('sd')*v('critical'),v('upper'),'upper')
            holm=min(1.,max(holm,(total-i)*v('p')))
            same(holm,v('p_holm'),'Holm')
            assert int(r['pass'])==int(v('lower')>0 and holm<.05)
            passed+=int(r['pass'])
            if family=='primary' and group=='U':size_ok&=v('estimate')>=(.005 if metric=='mrr' else .01)
        assert passed==s[family]['passed']==rc['recomputed'][family]['passed']
    assert s['size_thresholds']==size_ok and (s['decision']=='SUPPORTED')==(s['primary']['passed']==12 and size_ok)
    print("PASS 18 private bindings by digest, 126 rows, 72 contrasts, opportunity identity and decision",s['decision'])
if __name__=='__main__':main()
