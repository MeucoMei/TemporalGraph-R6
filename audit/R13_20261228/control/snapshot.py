"""One-time recovery copy. Never write into source or reuse an existing run."""
import sys,os,shutil,time,json,datetime,hashlib,subprocess,zipfile,ast
from pathlib import Path as P
root=P(__file__).resolve().parents[1]
os.chdir(root);os.umask(0o077)
src=root.parent/'R13_TemporalGraph_Completion_20261213'
name='r13p-sx-superuser-0-1'
prior=P('control/prior.json')
def sha(path):
    h=hashlib.sha256()
    with P(path).open('rb') as f:
        for a in iter(lambda:f.read(1048576), b''):h.update(a)
    return h.hexdigest()
def save(path,obj):
    with P(path).open('x') as f:json.dump(obj,f,indent=2,sort_keys=True,allow_nan=False)
def read(path):return json.loads(P(path).read_text())
def query(*args):return subprocess.check_output(args,universal_newlines=True).strip()
def tree(p):return {str(f.relative_to(p)):sha(f) for f in sorted(p.rglob('*')) if f.is_file()}
if not __debug__:raise RuntimeError('assertions required')
assert not P('runs').exists() and not P('audit/snapshot.json').exists()
assert sha(prior)=='c2b1ce4f62c63419e4e899e5ea5ee827491aca0e734c6568c08b89445dc7d160'
a=read(prior)
for p,h in a['sha256'].items():assert sha(src/p)==h,p
assert not list((src/'runs').rglob('release.json'))
state=json.loads(query('docker','inspect','-f','{{json .State}}',name))
assert all(state[k]==v for k,v in a['docker_state'].items())
assert state['Status']=='exited' and state['ExitCode']==255
image=query('docker','inspect','-f','{{.Image}}',name)
assert image==query('docker','image','inspect','-f','{{.Id}}','7693a9e0f67b')=='sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a'
save('audit/stopped_container.json',dict(state=state,image=image,container=name,observed=time.time()))
with open('audit/interrupted_docker.log','xb') as f:subprocess.run(['docker','logs',name],stdout=f,stderr=subprocess.STDOUT,check=True)
assert sha('audit/interrupted_docker.log')==sha(src/'runs/parallel01'/name/'train.log')
assert not (src/'runs/parallel01/dev_checks.json').exists()
for p in ['runs','execution_kit_v2']:
    parent=src/p
    assert not any(f.is_symlink() for f in parent.rglob('*'))
    shutil.copytree(str(parent),p)
    assert tree(parent)==tree(P(p))
P('runtime/bin').mkdir(parents=True)
for p in ['bin/git','split_fit.py','collect_parallel01.py','finish_dev01.py','queue01.py','dispatch.py']:
    shutil.copy2(str(src/'runtime'/p),str(P('runtime')/p))
assert sha('execution_kit_v2/R13_EXECUTION_SHA256SUMS.txt')=='2593d6186d62920a09d843b683d8e70d4b0360d3d967a0e82b39aad66f42a952'
for p,manifest in [('runs','parallel01/scheduler_SHA256SUMS.txt'),('execution_kit_v2','R13_EXECUTION_SHA256SUMS.txt')]:
    subprocess.run(['sha256sum','-c',manifest],cwd=p,check=True)
for p in ['Base3','DyGLib']:
    upstream=next((src/'upstream'/(p+'-codeload')).glob(p+'-*'))
    assert not any(q.is_symlink() for q in upstream.rglob('*'))
    shutil.copytree(str(upstream),p)
    assert tree(upstream)==tree(P(p))
b=P('runs/parallel01')
d=P('runs/dev_r13_v2')
assert len(list(b.glob('r13p-*/receipt.json')))==9 and len(list(b.glob('*_handover.json')))==2 and not list(b.glob('r13p-*/failure.json'))
assert len(list(d.glob('*/dygformer/config*/seed*/best.pt')))==12 and len(list(d.glob('*/dygformer/config*/seed*/validation_ranks.npz')))==11
for f in b.glob('*_handover.json'):
    for k,h in read(f)['sha256'].items():assert sha(P('runs')/k)==h
for f in b.glob('r13p-*/receipt.json'):
    m=read(f);s=m['result'];ck=d/m['dataset']/'dygformer'/s['checkpoint']
    assert m['status']=='SINGLE_FIT_COMPLETE' and not m['test_arrays_opened'] and not m['selection_uses_test'] and abs(m['seconds']-m['ended']+m['started'])<0.0001
    assert sha(ck)==s['sha256'] and sha(ck.parent/'validation_ranks.npz')==m['validation_sha256']
ck=d/'sx-superuser/dygformer/config0/seed1/best.pt'
assert not (ck.parent/'validation_ranks.npz').exists() and not (b/name/'receipt.json').exists()
with zipfile.ZipFile(ck) as z:assert z.testzip() is None
assert not list(P('runs').rglob('release.json'))
h={k:tree(P(k)) for k in ['runs','runtime','execution_kit_v2']}
save('audit/original_files.json',h)
save('audit/snapshot.json',dict(status='INTERRUPTION_EVIDENCE_VERIFIED',prior_sha256=sha(prior),file_manifest_sha256=sha('audit/original_files.json'),container_receipt_sha256=sha('audit/stopped_container.json'),time=time.time(),sha256=sha(ck),log_sha256=sha('audit/interrupted_docker.log'),receipt_count=9,handover_count=2,checkpoint_count=12,validation_count=11,original_writes=False,training=False,test_inputs_opened=False))
print('SNAPSHOT_OK',sha('audit/snapshot.json'))
