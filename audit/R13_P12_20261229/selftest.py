from features import *
def check():
 start=now();results={}
 for s in sites:
  def digest(tr):
   h=hashlib.sha256();n=0
   for key,ids,x,p in stream(s,dt(3)+3*day,tr):
    h.update(np.array(key).tobytes())
    if ids is not None:
     n+=1
     for y in (ids,x,p):h.update(y.tobytes())
   return n,h.hexdigest()
  assert digest(False)==(d:=digest(True)) and d[0]
  results[s]=d
 # Equal-time future values must not change candidate features. Duplicate rows give one query.
 C=dt(3)
 data=[[C-400,j,-1,-1,j,0,5,0] for j in range(24)]
 data+=[[C-100,0,23,23,23,0,7,1],[C-90,1,23,23,23,0,6,0],[C-20,22,0,0,0,0,3,0],
        [C,0,1,1,1,0,8,0],[C,0,1,1,1,0,8,0],[C,2,3,3,3,1,8,1],[C,2,0,0,0,0,8,1]]
 vec=np.ones((len(data),64))/8
 def run(vec):
  ans=[]
  for k,ch,make in history(np.array(data),vec,[(24,1),(25,1)],C+1):
   if k[0]==0:
    assert 23 not in ch and 22 not in ch and 2 in ch
    ans.append(make([1]+ch[:19]))
  return np.array(ans)
 a=run(vec);vec[-4:]*=-1
 assert a.shape==(1,20,83) and np.array_equal(a,run(vec))
 assert np.allclose(a[0,0,-5:],[1,1,100,1,1]) and np.isclose(a[0,0,67],1)
 m=email.message_from_bytes(b'Content-Type: text/plain\n\nWhere can help arrive now?\n> where can help arrive now?\n-- \nfooter\n')
 w,q,k=body(m);assert k and len(shingles(w)&shingles(q))==1 and 'footer' not in w
 save(R/'tests.json',dict(status='PASS',start=start,end=now(),source=hashes(['archive.py','features.py','selftest.py']),prefix=results,checks=['future truncation','batch ties','late query exclusion','deduplication','reverse contact','common quote','question','signature','current text mutation']))
if __name__=='__main__':check()
