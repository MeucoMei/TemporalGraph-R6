from history import *
def get():
    code='protocol.md sources/structure8.json history.py fit.py merge.py bidir.py allocate.py math/policy_checks.py math/policy_checks.json math/quota_check.py math/quota_check.json preflight.py preflight.json lock8.py test8.py stat8.py gate8.py recheck8.py'.split()
    d=dict(registration='a9e1a9187f29c60a428de3cbe40dfdc89232fb24',sha256={f:filehash(root/f) for f in code},private={})
    assert d['sha256']['protocol.md']=='42698e4895558cb1dbbbf7271cb3ece7098e7e4707848dddd88819aed7f4d9e5'
    for f,h in read(root/'preflight.json')['sha256'].items():assert d['sha256'][f]==h
    z=read(root/'math/policy_checks.json')
    assert z['status']==read(root/'preflight.json')['status']==read(root/'math/quota_check.json')['status']=='PASS'
    assert z['audit_script']==d['sha256']['math/policy_checks.py'] and z['implementation']==d['sha256']['allocate.py']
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
