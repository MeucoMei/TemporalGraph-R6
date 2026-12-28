"""Wait for all independent worker receipts. Verify development only, no test release."""
from pathlib import Path
import time,subprocess,json,hashlib,datetime
root=Path(__file__).resolve().parents[1]
runs=root/'runs'
base=runs/'parallel01'
ds=('sx-askubuntu','sx-superuser')
r10=root.parent/'R10_External_Frozen_Validation_20261208'
run=r10/'runs/r10c_bound_external_validation_20261209/run05_causal'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
print('WAITING_FOR_ALL_FITS',datetime.datetime.now().isoformat(),flush=True)
while True:
    for d in ds:
        old=runs/'dev_r13_v2'/d/'dygformer'
        fail=old/'failure.json'
        tag=base/(d+'_handover.json')
        if fail.exists() and not tag.exists():
            time.sleep(2)
            j=json.load(fail.open())
            assert j['error']=="[Errno 17] File exists: '/out/dev_r13_v2/"+d+"/dygformer/config0/seed1'" and 'FileExistsError' in j['traceback'],j['error']
            assert (base/('r13p-'+d+'-0-1')/'claim.json').exists()
            paths=[old/'config0/seed0/best.pt',old/'config0/seed0/validation_ranks.npz',fail,runs/('dev_gpu_v2_'+d+'.log')]
            with tag.open('x') as f:json.dump(dict(status='SERIAL_BOUNDARY_REACHED_PENDING_FULL_VERIFY',dataset=d,sha256={str(p.relative_to(runs)):sha(p) for p in paths}),f,indent=2)
            print(d,'handover recorded',flush=True)
    if list(base.glob('r13p-*/failure.json')):raise SystemExit('Review shard failure')
    if len(list(base.glob('r13p-*/receipt.json')))==10 and len(list(base.glob('*_handover.json')))==2:break
    time.sleep(60)
time.sleep(10)
for d in ds:
    for path,h in json.load((base/(d+'_handover.json')).open())['sha256'].items():assert sha(runs/path)==h
dest=base/'verified'
dest.mkdir()
cmd=['docker','run','--rm','--network','none','--cpus=2']
for src,tgt in [(root/'runtime','/runtime'),(root/'execution_kit_v2','/r13'),(runs,'/out'),(run/'inputs_dev','/inputs'),(run/'code','/runner'),(run/'reference','/reference'),(r10/'runs/sx_replacement_run01/kit/R10_SX_Replacement_Execution','/frozen'),(dest,'/merged')]:
    assert src.is_dir()
    cmd+=['-v',str(src)+':'+tgt+('' if tgt=='/merged' else ':ro')]
cmd+=['--entrypoint','python3','7693a9e0f67b','-B','-u','/runtime/collect_parallel01.py']
subprocess.run(cmd,check=True)
with (base/'dev_checks.json').open('x') as f:json.dump(dict(status='DEVELOPMENT_CHECKS_COMPLETE',test_released=False,hashes={str(p.relative_to(dest)):sha(p) for p in sorted(dest.rglob('*')) if p.is_file()}),f,indent=2)
