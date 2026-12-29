"""Scan public research source and summaries. No raw data or row outputs."""
import os,re,json,hashlib,sys
from pathlib import Path
def prior(roots):
 stats=dict(roots=len(roots),read=0,failed=0,terms=['lists.centos.org/pipermail/centos','centos-users'],matches={},excluded='raw data, private, temp, envs, third party, compiled, large, compressed and unarchived material')
 p=re.compile(rb'(?:lists\.centos\.org/pipermail/centos|centos[-_]users\b)',re.I)
 found={}
 for root in roots:
  for d,ds,fs in os.walk(root):
   ds[:]=[k for k in ds if not k.startswith('.') and k.lower() not in 'private temp tmp cache private_data raw envs deps node_modules data baselines official checkpoints inputs transfer __pycache__'.split() and not k.lower().startswith('p14_')]
   for f in fs:
    if Path(f).suffix.lower() not in ('.py','.md','.rst','.tex','.sh','.ps1','.json','.yaml','.yml'):continue
    x=Path(d)/f
    try:
     if x.stat().st_size>2500000:continue
     b=x.read_bytes();stats['read']+=1
     if p.search(b):found[hashlib.sha256(b).hexdigest()]=sorted(set(a.decode().lower() for a in p.findall(b)))
    except OSError:stats['failed']+=1
 stats['matches']=found
 return stats
if __name__=='__main__':
 r=prior(sys.argv[1:])
 with open('rel/prior_extra.json','x') as f:json.dump(r,f,indent=1)
 print(r['roots'],r['read'],r['failed'],len(r['matches']))
