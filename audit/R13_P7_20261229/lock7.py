from history import *
def get():
    code='protocol.md sources/multilayer.json history.py fit.py merge.py bidir.py check_bidir.py check_bidir.json lock7.py test7.py stat7.py gate7.py'.split()
    d=dict(registration='b43e6c334cec5a037db8bd438b65ba9d890264ee',sha256={f:filehash(root/f) for f in code},private={})
    assert d['sha256']['protocol.md']=='c7aafbfc435c68d78bb29475950b0211e9e59c9d52762295711eb11feafb75f9'
    for f,h in read(root/'check_bidir.json')['sha256'].items():assert d['sha256'][f]==h
    for site in sites:
        f=site+'_fit.json';r=read(root/f)
        assert r['site']==site and r['phase']=='dev' and r['softmax']['converged'] and r['rounds']==32
        for a,h in r['code'].items():assert d['sha256'][a]==h
        d['sha256'][f]=filehash(root/f)
        for m,h in r['models'].items():
            assert filehash(priv/m)==h
            d['private'][m]=h
    assert len(d['private'])==6
    return d
def check():
    obj=read(root/'lock.json');assert obj['binding']==get()
    return filehash(root/'lock.json')
if __name__=='__main__':
    assert not any(priv.glob('*.npz'))
    write(root/'lock.json',dict(time=stamp(),binding=get()))
    print('LOCKED',check())
