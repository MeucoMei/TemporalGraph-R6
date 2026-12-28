import time,json,sys,os,subprocess,fcntl,shutil,traceback
from pathlib import Path
from datetime import datetime
runtime=Path(__file__).resolve().parent
runs=runtime.parent/'runs'
base=runs/'parallel01'
mutex=(base/'queue.lock').open('a')
fcntl.flock(mutex,fcntl.LOCK_EX|fcntl.LOCK_NB)
jobs=[('sx-superuser',1,2),('sx-superuser',0,2),('sx-askubuntu',1,1),('sx-askubuntu',1,2),('sx-askubuntu',0,2)]
originals={'95f02b0d8519':0,'63394dea5599':1}
def call(*cmd):
    return subprocess.check_output(cmd,universal_newlines=True,timeout=15).strip()
def name(ds,c,s):return 'r13p-%s-%d-%d'%(ds,c,s)
def resources():
    ours={}
    states={}
    ids=dict(originals)
    for f in base.glob('r13p-*/docker.json'):
        d=json.load(f.open())
        ids[d['id']]=int(d['gpu'])
    for row in call('docker','ps','--no-trunc','--format','{{.ID}} {{.Names}}').splitlines():
        ident,n=row.split()
        if ident[:12] in originals or ident in ids:
            pid=call('docker','inspect','-f','{{.State.Pid}}',ident)
            ours[pid]=ids.get(ident,ids.get(ident[:12]))
            states[n]=pid
    gpus=[]
    for line in call('/usr/bin/nvidia-smi','--query-gpu=index,memory.free,memory.total,temperature.gpu,utilization.gpu,power.draw','--format=csv,noheader,nounits').splitlines():
        idx,free,total,temp,util,w=line.split(',')
        idx,free,total,temp,util=map(int,(idx,free,total,temp,util))
        pids=call('/usr/bin/nvidia-smi','-i',str(idx),'--query-compute-apps=pid','--format=csv,noheader,nounits').split()
        count=list(ours.values()).count(idx)
        ok=(count<3 and all(ours.get(p)==idx for p in pids) and (bool(pids) or util==0) and temp<76 and free>=.90*total+64 and len(pids)==count)
        gpus.append(dict(gpu=idx,free=free,temp=temp,util=util,watts=float(w),ours=count,other=sum(ours.get(p)!=idx for p in pids),ok=ok))
    mem=int(next(l.split()[1] for l in open('/proc/meminfo') if l.startswith('MemAvailable:')))//1024
    return dict(time=datetime.now().astimezone().isoformat(),gpus=gpus,pids=states,mem_mib=mem,load=os.getloadavg()[0],disk_gib=shutil.disk_usage(runs).free//2**30)
while True:
    try:
        st=resources()
        pending=[job for job in jobs if not (base/name(*job)).exists()]
        failed=[p.name for p in base.glob('r13p-*') if (p/'failure.json').exists() or (p.name not in st['pids'] and not (p/'receipt.json').exists())]
        st.update(pending=pending,failed=failed)
        with (base/'resources.jsonl').open('a') as f: print(json.dumps(st),file=f)
        if failed:raise SystemExit('Review stopped shard: '+str(failed))
        if (base/'PAUSE_DISPATCH').exists():
            time.sleep(45)
            continue
        available=sorted((g for g in st['gpus'] if g['ok']),key=lambda g:(g['ours'],g['temp']))
        if pending and available and st['mem_mib']>32768 and st['disk_gib']>15 and st['load']<44:
            job=pending[0]
            gpu=available[0]['gpu']
            print(st['time'],'dispatch',job,gpu,flush=True)
            subprocess.run([sys.executable,str(runtime/'dispatch.py'),*map(str,job),str(gpu)],check=True,timeout=60)
        if not pending and len(list(base.glob('r13p-*/receipt.json')))==10 and not st['pids']:
            print('All workers exited; verify both handovers and all twelve fits.',flush=True)
            break
    except Exception:traceback.print_exc()
    time.sleep(45)
