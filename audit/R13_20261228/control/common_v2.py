import os,sys,time,hashlib,json,subprocess,shutil
from pathlib import Path as P
base=P(__file__).resolve().parents[1]
os.chdir(base)
os.umask(0o077)
if not __debug__:raise RuntimeError('assertions required')
original=base.parent/'R13_TemporalGraph_Completion_20261213'
r10=base.parent/'R10_External_Frozen_Validation_20261208'
run=r10/'runs/r10c_bound_external_validation_20261209/run05_causal'
frozen=r10/'runs/sx_replacement_run01/kit/R10_SX_Replacement_Execution'
deps=base.parent/'R9_D1_Technical_Repair_20261208/dependency_repair/run02/site'
img='sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a'
task='r13p-sx-superuser-0-1'
dslist=['sx-askubuntu','sx-superuser']
methods=['ppr','base3','dygformer']
b=base/'runs/parallel01'
stage=b/'verified'
def query(*args):return subprocess.check_output(args,universal_newlines=True).strip()
def save(p,v):
    with P(p).open('x') as f:json.dump(v,f,allow_nan=False,indent=2,sort_keys=True)
def read(f):return json.loads(P(f).read_text())
def sha(f):
    h=hashlib.sha256()
    with P(f).open('rb') as g:
        for part in iter(lambda:g.read(1<<20),b''):h.update(part)
    return h.hexdigest()
def check(f,h):
    if sha(f)!=h:raise RuntimeError('hash mismatch '+str(f))
def logged(f,obj):
    with P(f).open('a') as w:w.write(json.dumps(dict(obj,at=time.time()),allow_nan=False)+'\n')
def verify_original():
    check('audit/snapshot.json','a118388203b67f557035b2132b7a6570a75fc81d001ff0964f2c9500b1b7e1d8')
    s=read('audit/snapshot.json')
    check('audit/original_files.json',s['file_manifest_sha256'])
    check('control/prior.json',s['prior_sha256'])
    for group,files in read('audit/original_files.json').items():
        for k,h in files.items():check(P(group)/k,h)
    for k,h in read('control/prior.json')['sha256'].items():check(original/k,h)
    assert query('docker','image','inspect','-f','{{.Id}}',img)==img
def cmd(name,mounts,argv,gpu=None,cpus=3,threads=False,repos=()):
    result=['docker','run','--name',name,'--network','none','--cpus='+str(cpus)]
    if gpu is not None:result+=['--gpus','device='+str(gpu)]
    else:result+=['-e','NVIDIA_VISIBLE_DEVICES=void','-e','CUDA_VISIBLE_DEVICES=']
    if threads:result+=['-e','OMP_NUM_THREADS=1','-e','OPENBLAS_NUM_THREADS=1','-e','MKL_NUM_THREADS=1','-e','NUMEXPR_NUM_THREADS=1']
    allmounts=[(base/'execution_kit_v2','/r13',False),(base/'control','/control',False),(base/'runtime','/runtime',False),(P('/usr/bin/git'),'/hostgit',False),(P('/usr/lib64/libpcre.so.1.2.0'),'/hostlib/libpcre.so.1',False),(deps,'/deps',False),(run/'code','/runner',False),(run/'reference','/reference',False),(frozen,'/frozen',False),(run/'r6_causal','/r6scripts',False)]
    for repo in repos:
        assert repo in ('Base3','DyGLib')
        target='/'+repo.lower()
        allmounts.append((base/repo,target,False))
        # Legacy host git may refresh the index. Only a disposable copy may be updated.
        gitdir=base/'git_views'/name/repo
        shutil.copytree(str(base/repo/'.git'),str(gitdir))
        allmounts.append((gitdir,target+'/.git',True))
    for path,target,rw in allmounts+mounts:
        assert P(path).exists(),path
        result+=['--mount','type=bind,source='+str(P(path).resolve())+',target='+target+('' if rw else ',readonly')]
    result+=['-e','PATH=/runtime/bin:/opt/conda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin','-e','PYTHONPATH=/deps','--entrypoint','python3',img,'-B','-u']+argv
    return result
def validation_command(name,result,gpu=None):
    mounts=[(run/'inputs_dev','/inputs',False),(base/'runs','/out',False),(base/'audit','/audit',False),(result,'/result',True)]
    return cmd(name,mounts,['/control/validate_v2.py']+(['preflight'] if gpu is None else ['recover',str(gpu)]),gpu,threads=gpu is None,repos=('DyGLib','Base3'))
def run_logged(name,command):
    save('audit/'+name+'.launch.json',dict(command=command,time=time.time()))
    with open('log/'+name+'.log','xb') as log:
        t=time.time()
        ret=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
    end=time.time()
    save('audit/'+name+'.exit.json',dict(returncode=ret.returncode,started=t,ended=end,seconds=end-t,log_sha256=sha('log/'+name+'.log')))
    ret.check_returncode()
if __name__=='__main__':
    verify_original()
    assert sys.argv[1]=='preflight'
    name='r13rec01-preflight-'+sys.argv[2]
    result=base/name
    result.mkdir()
    run_logged(name,validation_command(name,result))
    assert read(result/'cpu_validation.json')['status']=='PREFLIGHT_PASS'
    with P('audit/cpu_validation.json').open('xb') as f:f.write((result/'cpu_validation.json').read_bytes())
    print('CPU_PREFLIGHT_PASS',sha('audit/cpu_validation.json'))
