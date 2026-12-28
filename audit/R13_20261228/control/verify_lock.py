"""Recheck every release entry with no input mounts or scoring."""
import sys
from pathlib import Path as P
from types import SimpleNamespace as NS
sys.path.insert(0,'/r13')
import run_baselines as rb
from r13_common import need,sha,read
p=P('/release/release.json')
need(not P('/inputs').exists() and not P('/family/test').exists(),'lock scope')
lock=read(p)
need(lock['test_root']=='/family/test' and lock['test_design_after_r10_results'] is True,'test root or scope')
for d in rb.R10:
    for m in rb.METHODS:
        key=d+'/'+m
        args=NS(release=p,dataset=d,method=m,out=P('/family/test')/key)
        path,receipt,digest=rb.test_release(args)
        need(path==P('/family/dev')/key and receipt['action']=='dev' and digest==sha(p),'invalid lock')
        need(lock['entries'][key]['test_out']==str(args.out),'binding')
        print('VERIFIED',key,digest)
print('LOCK_VERIFIED_NO_TEST_INPUT',sha(p))
