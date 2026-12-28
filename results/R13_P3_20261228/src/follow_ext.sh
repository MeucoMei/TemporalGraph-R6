#!/bin/bash
set -euo pipefail
umask 077
cd "$P"
f=$1
waitfile(){ while ! test -s "$1";do sleep 5;done; test "$(cat "$1")" = 0; }
phase(){
 local n=$1
 shift
 test ! -e "log/$n.host"
 local ret=0
 bash "src/$@" >"log/$n.host" 2>&1 || ret=$?
 echo "$ret" >"log/$n.return"
 test "$ret" = 0
}
if [[ $f == new ]];then
 waitfile log/neural.return
 phase dev2-new read_ext.sh new fit
fi
waitfile "log/dev2-$f.return"
test -e "log/$f.ready"
sha256sum --quiet -c "log/$f.lock"
python3 - "$f" <<'PY'
import sys,json,hashlib
from pathlib import Path
f=sys.argv[1]
a=json.load(open('public/lock-'+f+'.json'))
assert a['status']=='P3_LOCKED' and a['fits']==32 and a['family']==f and not a['selection_uses_test']
assert a['protocol']==hashlib.sha256(Path('src/protocol.md').read_bytes()).hexdigest()
assert sorted(a['entries'])==(['bitcoin-alpha'] if f=='new' else ['sx-askubuntu','sx-superuser'])
for name,h in a['entries'].items():
 p=Path('public/fits-'+name+'.json')
 assert hashlib.sha256(p.read_bytes()).hexdigest()==h
 r=json.loads(p.read_text())
 assert r['status']=='PASS' and r['dataset']==name and r['code']==a['code'] and not r['test_mounted']
 assert r['original_validation_ranks_exact']==3 and r['reverse_strict_sweep_exact'] and all(i['converged'] for i in r['rows'])
 assert len(r['rows'])==(32 if f=='new' else 16)
 assert not Path('private/test-'+name).exists()
print('P3_CHECKED_BEFORE_TEST',f,hashlib.sha256(Path('public/lock-'+f+'.json').read_bytes()).hexdigest(),flush=True)
PY
date -u
phase "score-$f" read_ext.sh "$f" score
phase "stats-$f" paired_ext.sh "$f"
date -u
