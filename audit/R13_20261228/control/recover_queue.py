"""Exclusive recovery of an interrupted scoring pass, no training or sealed mounts."""
from common_v2 import *
import traceback,fcntl,datetime
nvs='/usr/bin/nvidia-smi'
prehash='9f4f7e3c56497ade24c373af798c4c010f9bff9bc655d8b8586da8665de8a63f'
vdir=base/'validation01'
vname='r13rec01-validation'
suffix=P('runs/dev_r13_v2/sx-superuser/dygformer/config0/seed1')
events=base/'log/queue.jsonl'
def event(state,**data):
    logged(events,dict(state=state,**data))
    print(datetime.datetime.now().isoformat(timespec='seconds'),state,flush=True)
def resources(tag,gpus=True):
    mem=int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))/2**20
    load=os.getloadavg()[0]
    disk=shutil.disk_usage(base).free/2**30
    ready=mem>=32 and load<=min(44,.78*len(os.sched_getaffinity(0))) and disk>=8
    info=dict(phase=tag,memory_free_GiB=round(mem,2),free_disk_GiB=round(disk,2),load=load,ready=ready)
    free=[]
    if gpus:
        fmt='--format=csv,noheader,nounits'
        lines=query(nvs,'--query-gpu=index,uuid,name,utilization.gpu,memory.free,memory.total,temperature.gpu',fmt).splitlines()
        owners=[x.split(',')[0].strip() for x in query(nvs,'--query-compute-apps=gpu_uuid,pid',fmt).splitlines()]
        cards={}
        for line in lines:
            i,uid,model,u,m,t,c=[x.strip() for x in line.split(',')]
            count=owners.count(uid)
            cards[i]=dict(util=int(u),free_MiB=int(m),total_MiB=int(t),temp=int(c),compute=count)
            if ready and i in ('0','1','2') and 'RTX 3090' in model and not count and int(u)==0 and int(m)>=.90*int(t)+64 and int(c)<78:
                free.append(i)
        assert set(cards)=={'0','1','2'}
        assert not set(owners)-{x.split(',')[1].strip() for x in lines}
        info.update(cards=cards,idle=free)
    logged('log/resources.jsonl',info)
    return ready,free
def idle(tag,reserved=()):
    options=[i for i in resources(tag)[1] if i not in reserved]
    for _ in range(2):
        if not options:return None
        time.sleep(2)
        eligible=resources(tag)[1]
        options=[i for i in options if i in eligible]
    return options[0] if options else None
def no_other_run():
    assert not any(n.startswith(('r13p-','r13rec','r13-')) for n in query('docker','ps','--format','{{.Names}}').splitlines())
    for root in (original,base):
        assert not list((root/'runs').rglob('release.json'))
        assert not (root/'release.json').exists() and not (root/'locked/release.json').exists()
        assert not (root/'runs/parallel01/dev_checks.json').exists()
        assert not (root/suffix/'validation_ranks.npz').exists()
        assert not (root/'runs/parallel01'/task/'receipt.json').exists()
    assert not stage.exists()
    assert len(list(b.glob('r13p-*/receipt.json')))==9 and len(list(b.glob('*_handover.json')))==2
    assert not list(b.glob('r13p-*/failure.json'))
    assert query('docker','inspect','-f','{{.State.Status}} {{.State.ExitCode}}',task)=='exited 255'
def verify_pre():
    verify_original()
    check('audit/cpu_validation.json',prehash)
    pre=read('audit/cpu_validation.json')
    assert pre['status']=='PREFLIGHT_PASS' and pre['strict_load'] and not pre['training_performed'] and not pre['test_arrays_opened']
    check('control/validate_v2.py',pre['script_sha256'])
    check('audit/interrupted_docker.log',pre['train_log_sha256'])
    check(base/suffix/'best.pt',pre['checkpoint_sha256'])
    check(original/suffix/'best.pt',pre['checkpoint_sha256'])
    for f,h in pre['input_hashes'].items():check(run/'inputs_dev'/pre['dataset']/f,h)
    no_other_run()
def put(src,dst,digest):
    check(src,digest)
    assert not dst.exists() and not dst.is_symlink()
    with src.open('rb') as inp,dst.open('xb') as out:
        shutil.copyfileobj(inp,out)
        out.flush();os.fsync(out.fileno())
    check(dst,digest)
def validate():
    verify_pre()
    vdir.mkdir()
    command=validation_command(vname,vdir,'0')
    event('WAITING_FOR_EXCLUSIVE_IDLE_GPU',full_queries=79345)
    while True:
        gpu=idle('validation')
        if gpu is not None:
            verify_pre()
            command[command.index('--gpus')+1]='device='+gpu
            assert command[-2:] == ['recover','0'] and 'inputs_score' not in ' '.join(command)
            command[-1]=gpu
            if gpu in resources('validation-final')[1]:break
            command[-1]='0'
        time.sleep(45)
    event('VALIDATION_DISPATCH',gpu=gpu)
    run_logged(vname,command)
    verify_pre()
    r=read(vdir/'receipt.json')
    c=read(vdir/'recovery.json')
    check(vdir/'recovery.json',r['recovery_sha256'])
    check(vdir/'validation_claim.json',c['claim'])
    assert sha('audit/cpu_validation.json')==read(vdir/'validation_claim.json')['preflight_sha256']
    assert r['recovery']==c and c['status']=='FULL_VALIDATION_RECOVERED' and str(c['gpu_index'])==gpu
    for k,v in read('audit/cpu_validation.json').items():
        if k not in ('started','ended','device','status'):assert c[k]==v,k
    assert r['validation_sha256']==c['validation_sha256'] and r['result']['sha256']==c['checkpoint_sha256']
    assert r['result']['full_validation']['queries']==79345 and r['status']=='SINGLE_FIT_COMPLETE'
    assert r['result']['best_epoch']==17 and len(r['result']['history'])==23 and not r['test_arrays_opened']
    put(vdir/'validation_ranks.npz',base/suffix/'validation_ranks.npz',c['validation_sha256'])
    put(vdir/'receipt.json',b/task/'receipt.json',sha(vdir/'receipt.json'))
    event('RECOVERED_VALIDATION_COMPLETE',seconds=c['seconds_scoring'],gpu=gpu)
    assert len(list(b.glob('r13p-*/receipt.json')))==10
    run_logged('r13rec01-collect',[sys.executable,'-B','-u',str(base/'runtime/finish_dev01.py')])
    verify_original()
    hc=verify_stage()
    save('audit/recovered_dev.json',dict(status='FULL_DEVELOPMENT_VERIFIED',preflight_sha256=prehash,validation_receipt_sha256=sha(vdir/'receipt.json'),dev_checks_sha256=hc,training=False,tests=False,at=time.time()))
    event('FULL_DEVELOPMENT_VERIFIED')
def verify_stage():
    devcheck=read(b/'dev_checks.json')
    assert devcheck['status']=='DEVELOPMENT_CHECKS_COMPLETE' and devcheck['test_released'] is False
    assert devcheck['hashes']=={str(f.relative_to(stage)):sha(f) for f in stage.rglob('*') if f.is_file()}
    for ds in dslist:
        for m,size in zip(methods,(12,3,2)):
            d=stage/'dev'/ds/m
            r=read(d/'receipt.json')
            assert r['status']=='DEVELOPMENT_COMPLETE' and not r['selection_uses_test'] and not r['test_arrays_opened'] and len(r['grid'])==size
            if m=='dygformer':
                assert len(r['fits'])==6 and len(list(d.glob('config*/seed*/best.pt')))==6 and len(list(d.glob('config*/seed*/validation_ranks.npz')))==6
    return sha(b/'dev_checks.json')
if __name__=='__main__':
    lock=open('audit/queue.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if sys.argv[1:]==['check']:
        verify_pre()
        print('preflight and host integrity OK',resources('preflight'))
    else:
        assert sys.argv[1:]==['run']
        save('audit/queue_start.json',dict(time=time.time(),pid=os.getpid(),scripts={p.name:sha(p) for p in P('control').glob('*.py')}))
        try:validate()
        except BaseException:
            save('audit/queue_failure.json',dict(time=time.time(),error=traceback.format_exc()))
            event('STOPPED_REVIEW_REQUIRED')
            raise
