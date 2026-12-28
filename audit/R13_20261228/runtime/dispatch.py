import json,subprocess,sys,time,os,shlex,pathlib,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
runs=root/'runs'
base=runs/'parallel01'
base.mkdir(exist_ok=True)
ds,ci,seed,gpu=sys.argv[1:]
assert ds in ('sx-askubuntu','sx-superuser') and ci in ('0','1') and seed in ('0','1','2') and gpu in ('0','1','2') and (ci,seed)!=('0','0')
name='r13p-'+ds+'-'+ci+'-'+seed
out=runs/'dev_r13_v2'/ds/'dygformer'
assert not (out/('config'+ci)/('seed'+seed)).exists()
def query(*a):return subprocess.check_output(a,universal_newlines=True).strip()
def gate():
    raw=query('/usr/bin/nvidia-smi','-i',gpu,'--query-gpu=memory.free,memory.total,temperature.gpu,utilization.gpu','--format=csv,noheader,nounits')
    free,total,temp,util=map(int,raw.split(','))
    pids=query('/usr/bin/nvidia-smi','-i',gpu,'--query-compute-apps=pid','--format=csv,noheader,nounits').split()
    own={ '0':['37599'],'1':['37644'],'2':[] }[gpu]
    for record in base.glob('r13p-*/docker.json'):
        data=json.load(record.open())
        if data['gpu']==gpu and data['id']:
            try:own.append(query('docker','inspect','-f','{{.State.Pid}}',data['id']))
            except subprocess.CalledProcessError:pass
    print(gpu,raw,pids,flush=True)
    assert set(pids)<=set(own) and len(pids)<4 and free>=.90*total+64 and temp<78 and os.getloadavg()[0]<44
    assert (pids or util==0)
    return dict(pids=pids,free=free,total=total,temp=temp,util=util)
env=gate()
job=base/name
job.mkdir()
r10=root.parent/'R10_External_Frozen_Validation_20261208'
run=r10/'runs/r10c_bound_external_validation_20261209/run05_causal'
repo=next((root/'upstream/DyGLib-codeload').glob('DyGLib-*'))
deps=root.parent/'R9_D1_Technical_Repair_20261208/dependency_repair/run02/site'
args=['docker','run','-d','--name',name,'--network','none','--cpus=3','--gpus','device='+gpu]
for path,mount in [(root/'execution_kit_v2','/r13'),(run/'inputs_dev','/inputs'),(r10/'runs/sx_replacement_run01/kit/R10_SX_Replacement_Execution','/frozen'),(run/'code','/runner'),(run/'reference','/reference'),(run/'r6_causal','/r6scripts'),(repo,'/dyglib'),(repo/'.git','/dyglib/.git'),(root/'runtime','/runtime'),(Path('/usr/bin/git'),'/hostgit'),(Path('/usr/lib64/libpcre.so.1.2.0'),'/hostlib/libpcre.so.1'),(deps,'/deps'),(out,'/devjob'),(job,'/job'),(runs/'pilot_repair_v2'/ds/'dygformer','/pilot')]:
    assert path.exists()
    args+=['-v',str(path)+':'+mount+('' if mount in ['/devjob','/job','/dyglib/.git'] else ':ro')]
args+=['-e','PATH=/runtime/bin:/opt/conda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin','-e','PYTHONPATH=/deps','--entrypoint','python3','7693a9e0f67b','-B','-u','/runtime/split_fit.py',ds,ci,seed,gpu]
with (job/'launch.json').open('x') as f:json.dump(dict(command=args,resources=env,time=time.time(),dispatcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),f,indent=2)
cid=query(*args)
with (job/'docker.json').open('x') as f:json.dump(dict(id=cid,gpu=gpu),f)
with (job/'train.log').open('xb') as f:subprocess.Popen(['docker','logs','-f',cid],stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
print(name,cid)
