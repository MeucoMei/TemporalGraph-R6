from after_dev import *
import stat
protected()
verify_original()
assert_original_unreleased()
assert not any(t.exists() for t in (testroot,locked,out,flag))
assert not list(P('audit').glob('*test*'))
assert not any(n.startswith('r13') for n in query('docker','ps','--format','{{.Names}}').splitlines())
assert (b/'dev_checks.json').stat().st_size==0
target=stage/'dev/sx-superuser/dygformer/config0/seed1/validation_ranks.npz'
s=target.lstat()
assert target.resolve()==target and s.st_nlink==1 and s.st_uid==s.st_gid==0 and stat.S_ISREG(s.st_mode) and stat.S_IMODE(s.st_mode)==0o600
assert not os.access(str(target),os.R_OK)
assert [p for p in stage.rglob('*') if p.is_file() and not os.access(str(p),os.R_OK)]==[target]
for n,rc in ((vname,0),('r13rec01-collect',1)):
    rec=read('audit/'+n+'.exit.json')
    assert rec['returncode']==rc
    check('log/'+n+'.log',rec['log_sha256'])
err=P('log/r13rec01-collect.log').read_text()
assert '6 DEVELOPMENT RECEIPTS VERIFIED' in err and 'PermissionError' in err and str(target) in err
r=read(vdir/'receipt.json')
h=r['validation_sha256']
check(vdir/'validation_ranks.npz',h)
check(base/suffix/'validation_ranks.npz',h)
check(b/task/'receipt.json',sha(vdir/'receipt.json'))
check(vdir/'recovery.json',r['recovery_sha256'])
assert r['result']['full_validation']['queries']==79345 and r['result']['best_epoch']==17
assert r['status']=='SINGLE_FIT_COMPLETE' and not r['test_arrays_opened'] and not r['recovery']['training_performed']
assert os.getuid()==os.getgid()==1004
preserve=['runs/parallel01/dev_checks.json','audit/queue_failure.json','audit/post_failure.json','log/queue.host','log/post.host','log/queue.jsonl','log/r13rec01-collect.log','audit/r13rec01-collect.exit.json','audit/r13rec01-collect.launch.json']
save('audit/permission_before.json',dict(target=str(target.relative_to(base)),original_uid=s.st_uid,original_gid=s.st_gid,mode=oct(s.st_mode),inode=s.st_ino,size=s.st_size,expected_sha256=h,preserved={p:sha(p) for p in preserve},time=time.time()))
code="""import os,sys,hashlib,stat
p='/target'
s=os.stat(p)
assert stat.S_ISREG(s.st_mode) and stat.S_IMODE(s.st_mode)==0o600 and s.st_uid==s.st_gid==0 and s.st_nlink==1
assert s.st_ino==int(sys.argv[2]) and hashlib.sha256(open(p,'rb').read()).hexdigest()==sys.argv[1]
os.chown(p,1004,1004)
print('single-file owner fixed',s.st_ino,sys.argv[1])"""
run_logged('r13rec01-permission',['docker','run','--name','r13rec01-permission','--network','none','--read-only','--cap-drop=ALL','--cap-add=CHOWN','--security-opt=no-new-privileges','-e','NVIDIA_VISIBLE_DEVICES=void','--mount','type=bind,source='+str(target)+',target=/target','--entrypoint','python3',img,'-B','-c',code,h,str(s.st_ino)])
u=target.stat()
assert (u.st_ino,u.st_mode,u.st_size,u.st_uid,u.st_gid)==(s.st_ino,s.st_mode,s.st_size,1004,1004)
check(target,h)
for k,v in read('audit/permission_before.json')['preserved'].items():check(k,v)
save('audit/permission_after.json',dict(uid=u.st_uid,gid=u.st_gid,mode=oct(u.st_mode),inode=u.st_ino,sha256=sha(target),time=time.time(),success=True))
print('SINGLE_FILE_ACCESS_REPAIRED',sha(target))
