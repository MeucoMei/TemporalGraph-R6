from after_dev import *
old=base
new=base.parent/'R13_Recovery_20261227_02'
verify_original()
protected()
assert_original_unreleased()
assert not any(t.exists() for t in (testroot,locked,out,flag))
assert not any(n.startswith('r13') for n in query('docker','ps','--format','{{.Names}}').splitlines())
for p,h in read('audit/permission_before.json')['preserved'].items(): check(p,h)
assert read('audit/permission_after.json')['success']
assert len(list(b.glob('r13p-*/receipt.json')))==10 and len(list(b.glob('*_handover.json')))==2
assert not list(b.glob('r13p-*/failure.json'))
assert len(list((base/'runs/dev_r13_v2').glob('*/dygformer/config*/seed*/validation_ranks.npz')))==12
assert not any(x.is_symlink() for x in (base/'runs').rglob('*'))
new.mkdir(mode=0o700)
for d in ('log','audit','git_views','tools'): (new/d).mkdir()
def skip(path,files):
    return ['verified','dev_checks.json'] if P(path)==b else []
for name in ['runs','control','runtime','execution_kit_v2','Base3','DyGLib','validation01']:
    shutil.copytree(str(base/name),str(new/name),ignore=skip)
for name in ['cpu_validation.json','snapshot.json','original_files.json','interrupted_docker.log','stopped_container.json','r13rec01-validation.launch.json','r13rec01-validation.exit.json','permission_before.json','permission_after.json']:
    shutil.copy2(str(base/'audit'/name),str(new/'audit'/name))
shutil.copy2(str(base/'log'/('r13rec01-validation.log')),str(new/'log'/('r13rec01-validation.log')))
def manifest(root):
    return {str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
failmanifest=manifest(stage)
assert len(failmanifest)>=34
for name in ['runs','control','runtime','execution_kit_v2','Base3','DyGLib','validation01','audit','log']:
    for rel,h in manifest(new/name).items():check(old/name/rel,h)
assert not (new/'runs/parallel01/dev_checks.json').exists()
assert not (new/'runs/parallel01/verified').exists()
wrapper=new/'tools/docker'
with wrapper.open('x') as f:
    f.write("""#!/bin/sh
set -eu
test "$1" = run
shift
test "$1" = --rm
test "$2" = --network
test "$3" = none
case "$*" in
  *inputs_score*|*sealed_test*) exit 61 ;;
  *'/runtime/collect_parallel01.py') ;;
  *) exit 62 ;;
esac
exec /usr/bin/docker run --user 1004:1004 -e NVIDIA_VISIBLE_DEVICES=void -e CUDA_VISIBLE_DEVICES= "$@"
""")
wrapper.chmod(0o700)
save(new/'audit/continuation.json',dict(time=time.time(),previous=old.name,previous_stage_hashes=failmanifest,previous_failures=read('audit/permission_before.json')['preserved'],validation_receipt=sha(vdir/'receipt.json'),host_wrapper_sha256=sha(wrapper),action='rerun original collector as host UID, reuse the complete recovered validation',tests_opened=False,training=False))
print('verified private continuation',new,len(failmanifest))
