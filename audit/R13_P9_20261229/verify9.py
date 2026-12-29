"""Read-only verification of the public P9 package. Python 3.9+, standard library.

Run python -B verify9.py in any directory. This checks public bytes, receipt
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
SITES = {"lkml": (3841, 2490), "hn": (9684, 8039)}
METHODS = "base full brm globalmix pop recent path tree plain rich hybrid bprr adapt narrow sameSize strict fixed one noRec individual pool net free mean zero".split()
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
    check(seen == files and "verify9.py" in seen, "incomplete manifest or extra files")
    print("PASS manifest", len(seen))


def main():
    manifest()
    assert not __import__('sys').flags.optimize
    lock=read("lock.json")
    bind(lock["binding"]["sha256"])
    assert lock["binding"]["registration"]=="81370cac1277e4cc45c771ebf6e815d7eb8caf78"
    assert sha('protocol.md')=='3132eca0d0003a28fc055252c26eda74e88cd07a5da75fbf2f3d59977c72bfc3'
    assert sha('sources/structure9.json')=='d775468cec4ee1101a56a390163d25afb430b96b4aee76f7408f787dd248f0b0'
    a=read('math/check.json')
    assert a['status']==read('preflight.json')['status']=='PASS' and a['code']==sha('net.py') and a['test']==sha('math/check.py')
    check(a['max_difference']<1e-7,'alternate LP')
    gate=read("gate9.json")
    assert gate['status']=='PASS' and gate['lock_sha256']==sha('lock.json')
    stats=read("stats.json");rc=read("recheck9.json")
    assert stats['gate']==sha("gate9.json") and stats['code']==sha("stat9.py")
    bind(stats['files'])
    assert rc['status']=='PASS' and rc['script_sha256']==sha("recheck9.py")
    assert rc['metrics']['mismatches']==rc['contrasts']['mismatches']==0
    for k in ['metrics.csv','contrasts.csv']:assert sha(k)==rc['inputs_sha256'][k]
    metrics=table("metrics.csv","site","group","method")
    acc=table('balance.csv','site','group','decision')
    B=read('balance9.json');assert B['code']==sha('balance9.py') and B['aggregate']==sha('balance.csv')
    assert len(metrics)==150
    for site,(n,nu) in SITES.items():
        f=read(site+'_fit.json');t=read(site+'_test.json')
        assert t['queries']==t['lists']==B['blocks'][site]['total']==n and t['no_reverse_queries']==nu
        assert f['end']<lock['time']<t['start']<t['end']<gate['start']
        assert t['lock']==sha('lock.json')
        assert t['rows_sha256']==gate['results'][site]==stats['sites'][site]['input']==rc['inputs_sha256'][site+'.npz']
        if 'recovery' in t:
            fn=site+'_resume_'+str(t['preserved_queries']//100)+'.json'
            assert t['recovery']==sha(fn) and read(fn)['code']==sha('resume.py')
        for k,h in f['models'].items():assert lock['binding']['private'][k]==h
        for k in ('net','zero','mean','free'):
            for field in ('abs_gap','residual','max_loss','request_gap'):
                assert t['audit'][k+'_'+field]['max'] <= (0.1 if field=='max_loss' else 0)+1e-7
        for m in METHODS:
            for g,num in [('all',n),('U',nu),('V',n-nu)]:
                e=metrics[site,g,m];assert int(e['n'])==num
                assert -1e-7<=float(e['hits1'])<=float(e['hits3'])+1e-7<=float(e['hits10'])+2e-7<=1.000001
            for field in METRICS:
                mean=lambda g:float(metrics[site,g,m][field])
                same(mean('all'),(nu*mean('U')+(n-nu)*mean('V'))/n,'group decomposition')
        for g in ('all','U','V'):
            row=acc[site,g,'all']
            a,b=[metrics[site,g,k] for k in ('net','adapt')]
            for field,col in [('mrr','rr_change'),('hits10','hits10_change')]:
                same(float(a[field])-float(b[field]),row[col],'account')
            same((float(row['gain'])-float(row['loss']))/int(row['n']),row['rr_change'],'gain')
    comp=table('contrasts.csv','site','family','metric','group','left','right')
    for family,count in [('primary',12),('secondary',28)]:
        rr=sorted([x for x in comp.values() if x['family']==family],key=lambda x:float(x['p']))
        assert len(rr)==count
        holm=0;passed=0
        for i,x in enumerate(rr):
            num=lambda k:float(x[k])
            tau=stats[family]['critical']
            same(tau,num('critical'),'critical')
            calc=lambda k:float(metrics[x['site'],x['group'],x[k]][x['metric']])
            same(calc('left')-calc('right'),num('estimate'),'estimate')
            same(num('estimate')-num('sd')*tau,num('lower'),'lower bound')
            same(num('estimate')+num('sd')*tau,num('upper'),'upper bound')
            holm=min(1.,max(holm,(count-i)*num('p')))
            same(holm,num('p_holm'),'Holm')
            assert int(x['pass'])==int(num('lower')>0 and holm<.05)
            passed+=int(x['pass'])
        assert passed==stats[family]['passed']==rc['recomputed'][family]['passed']
    assert (stats['decision']=='SUPPORTED')==(stats['primary']['passed']==12)
    print('PASS bindings, models by digest, checks, 150 rows, 40 contrasts, group decomposition, decision',stats['decision'])
if __name__=='__main__':main()
