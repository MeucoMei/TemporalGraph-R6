"""Wait for the independent collector, verify one lock, then dispatch only locked tests."""
from recover_queue import *
import concurrent.futures as cf
import csv
locked=base/'locked'
testroot=base/'test_out'
lockfile=locked/'release.json'
out=base/'comparisons'
devmount=(stage/'dev','/family/dev',False)
lockmount=(locked,'/release',False)
rpath='/release/release.json'
flag=P('audit/recovered_dev.json')
def protected():
    for script,digest in read('audit/post_start.json')['scripts'].items():
        check(P('control')/script,digest)
def assert_original_unreleased():
    assert not list((original/'runs').rglob('release.json'))
    assert not (original/'release.json').exists() and not (original/'runs/parallel01/dev_checks.json').exists()
    assert not (original/suffix/'validation_ranks.npz').exists()
    assert not (original/'runs/parallel01'/task/'receipt.json').exists()
    assert not list((base/'runs').rglob('release.json'))
    assert not any(n.startswith(('r13p-','r13-')) for n in query('docker','ps','--format','{{.Names}}').splitlines())
def verify_dev():
    protected()
    assert_original_unreleased()
    assert not P('audit/queue_failure.json').exists()
    verify_original()
    check('audit/cpu_validation.json',prehash)
    d=read(flag)
    assert d['status']=='FULL_DEVELOPMENT_VERIFIED' and d['preflight_sha256']==prehash and d['training'] is False and d['tests'] is False
    assert d['dev_checks_sha256']==verify_stage()
    for name in (vname,'r13rec01-collect'):
        rec=read('audit/'+name+'.exit.json')
        assert rec['returncode']==0
        check('log/'+name+'.log',rec['log_sha256'])
    for p in (b/task,vdir):check(p/'receipt.json',d['validation_receipt_sha256'])
    assert '6 DEVELOPMENT RECEIPTS VERIFIED' in P('log/r13rec01-collect.log').read_text()
    assert len(list(b.glob('r13p-*/receipt.json')))==10
    assert not list(b.glob('r13p-*/failure.json'))
def lock_dev():
    verify_dev()
    assert not testroot.exists() and not out.exists() and not locked.exists() and not (base/'release.json').exists()
    locked.mkdir()
    name='r13rec01-lock'
    args=['/r13/run_baselines.py','lock','--dev-root','/family/dev','--test-root','/family/test','--out',rpath]
    run_logged(name,cmd(name,[devmount,(locked,'/release',True)],args,threads=True))
    digest=sha(lockfile)
    name='r13rec01-verify-lock'
    run_logged(name,cmd(name,[devmount,lockmount],['/control/verify_lock.py'],threads=True))
    check(lockfile,digest)
    assert ('LOCK_VERIFIED_NO_TEST_INPUT '+digest) in P('log/'+name+'.log').read_text()
    verify_dev()
    assert not testroot.exists()
    save('audit/lock_verified.json',dict(time=time.time(),sha256=digest,checks=sha(b/'dev_checks.json'),verified_entries=6,no_test_mount=True))
    event('UNIFIED_LOCK_VERIFIED',sha256=digest)
    return digest
def check_lock(digest):
    protected()
    assert_original_unreleased()
    check(lockfile,digest)
    rec=read('audit/lock_verified.json')
    assert rec['sha256']==digest and rec['verified_entries']==6
    check(b/'dev_checks.json',rec['checks'])
    for k,v in read('audit/original_files.json')['execution_kit_v2'].items():
        check(base/'execution_kit_v2'/k,v)
    x=read(lockfile)
    assert x['status']=='R13_BASELINE_TEST_RELEASED' and not x['selection_uses_test'] and x['test_root']=='/family/test'
    assert set(x['entries'])=={d+'/'+m for d in dslist for m in methods}
    for k,e in x['entries'].items():
        assert e['receipt']=='/family/dev/'+k+'/receipt.json' and e['test_out']=='/family/test/'+k
        check(stage/'dev'/k/'receipt.json',e['receipt_sha256'])
    return x
def verify_test(d,m,digest):
    p=testroot/d/m
    assert not (p/'failure.json').exists()
    x=check_lock(digest)
    e=x['entries'][d+'/'+m]
    r=read(p/'receipt.json')
    assert r['action']=='test' and r['dataset']==d and r['method']==m
    assert r['status']=='LOCKED_TEST_COMPLETE' and r['release_sha256']==digest and r['selected']==e['selected']
    assert r['test_arrays_opened'] and not r['selection_uses_test'] and r['source_hashes']==x['source_hashes']
    assert [row['seed'] for row in r['test_results']]==([0,1,2] if m=='dygformer' else [None])
    files={z['path']:z['sha256'] for z in r['rank_files']}
    paths={'seed%d_ranks.npz'%s for s in range(3)} if m=='dygformer' else {'deterministic_ranks.npz'}
    assert set(files)==paths==set(f.name for f in p.glob('*_ranks.npz'))
    for f,h in files.items():check(p/f,h)
    return sha(p/'receipt.json')
def task_command(d,m,digest,gpu):
    e=check_lock(digest)['entries'][d+'/'+m]
    assert (gpu is not None)==(m=='dygformer')
    assert not (testroot/d/m).exists() and not (testroot/d/m).is_symlink()
    name='r13rec01-test-'+d+'-'+m
    assert not P('audit/'+name+'.launch.json').exists()
    repos={'base3':('Base3',),'dygformer':('DyGLib',),'ppr':()}[m]
    args=['/r13/run_baselines.py','test','--inputs','/inputs','--frozen','/frozen','--runner','/runner','--reference','/reference','--dataset',d,'--method',m,'--release',rpath,'--out',e['test_out']]
    if m=='base3':args+=['--base3-repo','/base3']
    if m=='dygformer':args+=['--dygformer-repo','/dyglib','--r6-scripts','/r6scripts']
    mounts=[devmount,lockmount,(run/'inputs_score','/inputs',False),(testroot/d,'/family/test/'+d,True)]
    return name,cmd(name,mounts,args,gpu,cpus=3 if gpu is not None else 2,threads=gpu is None,repos=repos)
def execute_one(d,m,digest,gpu,name,command):
    check_lock(digest)
    assert not (testroot/d/m).exists()
    event('LOCKED_TEST_DISPATCH',dataset=d,method=m,gpu=gpu)
    run_logged(name,command)
    h=verify_test(d,m,digest)
    event('LOCKED_TEST_VERIFIED',dataset=d,method=m,gpu=gpu,sha256=h)
def dispatch(digest):
    check_lock(digest)
    testroot.mkdir()
    for d in dslist:(testroot/d).mkdir()
    todo=[(d,m) for m in methods for d in reversed(dslist)]
    active={}
    built={}
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        while todo or active:
            for future in list(active):
                if future.done():
                    future.result()
                    del active[future]
            if not todo and not active:break
            ready,_=resources('locked-tests')
            if ready:
                for d,m in list(todo):
                    if any(f.done() and f.exception() for f in active):break
                    gpu=None
                    if m=='dygformer':
                        gpu=idle('locked-'+d,active.values())
                        if gpu is None:break
                    if (d,m) not in built:built[d,m]=task_command(d,m,digest,gpu)
                    name,command=built[d,m]
                    if gpu is not None:
                        command[command.index('--gpus')+1]='device='+gpu
                        if gpu not in resources(name+'-final')[1]:break
                    active[pool.submit(execute_one,d,m,digest,gpu,name,command)]=gpu
                    todo.remove((d,m))
            if active:cf.wait(active,timeout=45,return_when=cf.FIRST_COMPLETED)
            else:time.sleep(45)
    verify_dev()
    result={d+'/'+m:verify_test(d,m,digest) for d in dslist for m in methods}
    save('audit/all_tests_verified.json',dict(time=time.time(),release_sha256=digest,receipts=result))
def compare(digest):
    check_lock(digest)
    assert read('audit/all_tests_verified.json')['release_sha256']==digest
    out.mkdir()
    name='r13rec01-compare'
    command=cmd(name,[devmount,lockmount,(testroot,'/family/test',False),(out,'/compare',True)],['/r13/compare_locked.py','--release',rpath,'--out','/compare/descriptive'],threads=True)
    run_logged(name,command)
    check_lock(digest)
    d=out/'descriptive'
    assert read(d/'comparison.json')['status']=='COMPLETE_DESCRIPTIVE_ONLY'
    with (d/'descriptive.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==12 and {(r['dataset'],r['baseline'],r['pool']) for r in rows}=={(a,m,p) for a in dslist for m in methods for p in ('ordinary','difficult')}
    save('audit/descriptive_verified.json',dict(time=time.time(),count=len(rows),release_sha256=digest,sha256={p.name:sha(p) for p in d.iterdir() if p.is_file()}))
    event('DESCRIPTIVE_VERIFIED_CHECK_ORIGINAL_PRIVATE_D_BINDINGS')
def main():
    event('WAITING_FOR_DEVELOPMENT_VERIFICATION')
    while not flag.exists():
        assert not P('audit/queue_failure.json').exists(),'upstream recovery failure'
        os.kill(read('audit/queue_start.json')['pid'],0)
        time.sleep(30)
    with P('audit/queue.lock').open('a') as handle:fcntl.flock(handle,fcntl.LOCK_EX)
    digest=lock_dev()
    dispatch(digest)
    compare(digest)
if __name__=='__main__':
    lock=open('audit/post.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert sys.argv[1:]==['run']
    save('audit/post_start.json',dict(time=time.time(),pid=os.getpid(),scripts={p.name:sha(p) for p in P('control').glob('*.py')}))
    try:main()
    except BaseException:
        save('audit/post_failure.json',dict(time=time.time(),error=traceback.format_exc()))
        event('POST_STOPPED_REVIEW_REQUIRED')
        raise
