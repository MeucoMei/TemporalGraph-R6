from history import *
def get():
    code=['fit.py','history.py','protocol.md','sources/positive_time.json','merge.py','check_merge.py','statistics6.py','lock.py','test6.py']
    d={'registration':'15cda0090bb2e4f1e5f346ac313689dd92738ee6','sha256':{f:filehash(root/f) for f in code},'private':{}}
    assert d['sha256']['protocol.md']=='0c4f1fd11a37e839265a605f8fc5c45607cc113844887f07098c9c94051be3c9'
    for site in keys:
        f=site+'_fit.json';r=read(root/f)
        assert r['phase']=='dev' and r['site']==site and r['softmax']['converged'] and r['rounds']==32
        for x,h in r['code'].items():assert d['sha256'][x]==h
        d['sha256'][f]=filehash(root/f)
        for name,h in r['models'].items():
            assert filehash(priv/name)==h
            d['private'][name]=h
    return d
def check():
    obj=read(root/'lock.json');assert obj['binding']==get()
    return filehash(root/'lock.json')
if __name__=='__main__':
    assert not any(priv.glob('*.npz'))
    write(root/'lock.json',dict(time=stamp(),binding=get()))
    print('LOCKED',check())
