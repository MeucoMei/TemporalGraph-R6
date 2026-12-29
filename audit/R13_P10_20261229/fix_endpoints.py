"""Technical correction P10. No model calls. Keep stat10.py and recheck10.py as locked."""
import csv,sys,shutil,os,io
from history import *
import stat10, recheck10, lock10
def execute():
    assert __debug__
    old=root/'repairs/01';old.mkdir(parents=True,exist_ok=True)
    gate=read(root/'gate10.json')
    assert gate['status']=='PASS' and gate['lock_sha256']==lock10.check()
    assert read(root/'recheck10.json')['reason']=='CSV identities'
    before=read(root/'stats.json')
    assert before['code']==filehash(root/'stat10.py') and before['gate']==filehash(root/'gate10.json')
    initial=before['files'].copy()
    initial.update({k:filehash(root/k) for k in ['stats.json','recheck10.json']})
    for k,h in initial.items():
        assert filehash(root/k)==h and not (old/k).exists()
    expected={(f,m,g,a,b) for f,items in recheck10.FAMILIES.items() for m,g,a,b in items}
    original={tuple(p) for p in stat10.pairs}
    repaired=[p[:-1]+['net'] if p[-2:]==['direct','direct'] else p for p in stat10.pairs]
    assert original-expected=={('secondary','mrr',g,'direct','direct') for g in ('all','U')}
    assert expected-original=={('secondary','mrr',g,'direct','net') for g in ('all','U')}
    assert len(repaired)==len(expected)==36 and set(map(tuple,repaired))==expected
    for s,h in gate['results'].items():assert filehash(priv/(s+'.npz'))==h
    # Archive each original output first. No overwrite. All outputs are names fixed here.
    assert set(initial)=={'stats.json','recheck10.json','changes.csv','contrasts.csv','metrics.csv','coverage.csv'}
    for k in sorted(initial):
        source=(root/k).resolve();destination=(old/k).resolve()
        assert source.parent==root and destination.parent==old and not destination.exists()
        source.rename(destination)
        assert filehash(destination)==initial[k]
    reg=dict(start=stamp(),correction_sha256=filehash(Path(__file__)),lock=gate['lock_sha256'],gate=before['gate'],
        original_files=initial,omitted=sorted(expected-original),removed=sorted(original-expected),per_site=repaired)
    write(root/'correction.json',reg)
    stat10.pairs=repaired
    stat10.run()
    def rows(dir):return [x for x in csv.DictReader((dir/'contrasts.csv').open()) if x['family']=='primary']
    assert rows(root)==rows(old) and len(rows(root))==12
    now=read(root/'stats.json')
    for k in ('metrics.csv','coverage.csv','changes.csv'):assert filehash(root/k)==initial[k]
    assert before['primary']==now['primary'] and before['sites']==now['sites']
    assert lock10.check()==gate['lock_sha256']
    write(root/'correction_pass.json',dict(end=stamp(),correction=filehash(root/'correction.json'),original_primary_preserved=12,
        site_bindings_preserved=True,unchanged=['metrics.csv','coverage.csv','changes.csv'],corrected_stats=filehash(root/'stats.json')))
    print('PASS contrasts reassembled from original preregistration and independent frozen definitions')
if __name__=='__main__':execute()
