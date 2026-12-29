from history import *
def get():
    code='protocol.md sources/structure9.json history.py fit.py merge.py bidir.py allocate.py net.py math/check.py math/check.json sources/structure9.py preflight.py preflight.json lock9.py test9.py stat9.py gate9.py recheck9.py'.split()
    d=dict(registration='81370cac1277e4cc45c771ebf6e815d7eb8caf78',sha256={f:filehash(root/f) for f in code},private={})
    assert d['sha256']['protocol.md']=='3132eca0d0003a28fc055252c26eda74e88cd07a5da75fbf2f3d59977c72bfc3'
    for f,h in read(root/'preflight.json')['sha256'].items():assert d['sha256'][f]==h
    z=read(root/'math/check.json')
    assert z['status']==read(root/'preflight.json')['status']=='PASS'
    assert z['code']==d['sha256']['net.py'] and z['test']==d['sha256']['math/check.py']
    assert d['sha256']['sources/structure9.py']=='1f873808a46def866a0cc3c692567e55b92858a0ca46d8d51640176624bbcc5e'
    for site in sites:
        f=site+'_fit.json';r=read(root/f)
        assert r['site']==site and r['phase']=='dev' and r['softmax']['converged'] and r['rounds']==32
        for a,h in r['code'].items():assert d['sha256'][a]==h
        d['sha256'][f]=filehash(root/f)
        for m,h in r['models'].items():
            assert filehash(priv/m)==h
            d['private'][m]=h
    assert len(d['private'])==8
    return d
def check():
    obj=read(root/'lock.json');assert obj['binding']==get()
    return filehash(root/'lock.json')
if __name__=='__main__':
    assert not any(priv.glob('*.npz'))
    write(root/'lock.json',dict(time=stamp(),binding=get()))
    print('LOCKED',check())
