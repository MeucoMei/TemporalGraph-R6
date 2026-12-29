"""Select by input quality only. Headers, never edges or scores."""
from clockcheck import *
from acquire import urllib,concurrent,calendar
options=dict(ce='https://lists.centos.org/pipermail/centos/',asx='https://lists.digium.com/pipermail/asterisk-users/',sa='https://lists.samba.org/archive/samba/',gp='https://lists.osgeo.org/pipermail/grass-user/',tu='https://mail.python.org/pipermail/tutor/',tx='https://lists.openstreetmap.org/pipermail/talk/',gm='https://lists.gnu.org/archive/mbox/help-gnu-emacs/',an='https://lists.ubuntu.com/archives/kubuntu-users/',kd='https://mail.kde.org/pipermail/kde/',sp='https://lists.spamassassin.apache.org/archives/users/',dk='https://mailman.videolan.org/pipermail/vlc-devel/')
def one(s):
 url=options[s]+('2010-01' if s=='gm' else '2010-January.txt'+('' if s in ['tu','an'] else '.gz'))
 f=P/('check_'+s)
 rec=dict(url=url,attempts=[])
 for i in range(12):
  try:
   if f.exists():b=f.read_bytes()
   else:
    with urllib.request.urlopen(url,timeout=15) as h:b=h.read()
   raw=gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b
   rec.update(hash=hashlib.sha256(b).hexdigest(),bytes=len(b),**check(raw))
   if not f.exists() and rec.get('entries'):f.write_bytes(b)
   print(s,rec.get('entries'),rec.get('near'),flush=True)
   break
  except Exception as e:
   rec['attempts'].append([now(),type(e).__name__,getattr(e,'code',None)])
   if getattr(e,'code',None) in (403,404,429):break
   time.sleep(.6)
 return rec
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(4) as e:zz=dict(zip(options,e.map(one,options)))
 save(R/'extra_screen.json',zz)
