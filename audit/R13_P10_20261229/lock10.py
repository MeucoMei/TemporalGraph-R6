from history import *
def get():
    files='protocol.md sources/structure10.py sources/structure10.json history.py fit.py merge.py bidir.py allocate.py net.py decision.py develop.py preflight.py preflight.json lock10.py test10.py gate10.py stat10.py recheck10.py analyze10.py'.split()
    d=dict(registration='7e1cc1e1489d405bd6205a920436ad4a8a11c168',sha256={k:filehash(root/k) for k in files},private={})
    assert d['sha256']['protocol.md']=='05ba68bd6a03f2a836ef60840f6f8425252bef7878233e6ad99459582bbf6985'
    assert read(root/'preflight.json')['status']=='PASS'
    for site in sites:
        for suffix in ['fit','learn','cal','develop']:
            f=site+'_'+suffix+'.json'
            d['sha256'][f]=filehash(root/f)
            r=read(root/f)
            if suffix=='fit':d['private'].update(r['models'])
            elif suffix=='develop':d['private'][site+'_ridge.npz']=r['model']
            else:d['private'][r['out']]=r['sha256']
    for k in d['sha256']:
        if not k.endswith('.json'):continue
        rec=read(root/k)
        for m,v in rec.get('code',rec.get('bindings',{})).items():assert d['sha256'][m]==v
    for f,h in d['private'].items():assert filehash(priv/f)==h
    assert len(d['private'])==18
    return d
def check():
    assert __debug__ and read(root/'lock.json')['binding']==get()
    return filehash(root/'lock.json')
if __name__=='__main__':
    assert __debug__ and not any((priv/(s+'.npz')).exists() or (priv/(s+'_blocks')).exists() for s in sites)
    write(root/'lock.json',dict(time=stamp(),binding=get()))
    print('SEALED',check())
