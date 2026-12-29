from retrieve import *
root=Path(sys.argv[1])
with (root/'queries.csv').open(encoding='utf8') as f:completed={int(r['topic']) for r in csv.DictReader(f) if r['source']=='Crossref' and r['status']=='ok'}
def run2(i):
 a=[];b=[]
 for t in range(4):
  q,b=lookup(i,'Crossref')
  for row in q:row[2]+=t*6
  a+=q
  if b:break
 return a,b
if __name__=='__main__':
 attempts=[];items=[]
 with ThreadPoolExecutor(2) as ex:
  for l,x in ex.map(run2,[i for i in range(len(TERMS)) if i+1 not in completed]):attempts+=l;items+=x
 write(root,'retry.csv','topic source attempt utc query url status hits response_sha256',attempts)
 write(root,'recovered.csv','topic source position doi title year first_author openalex',items)
 with (root/'hits.csv').open(encoding='utf8') as f:records=list(csv.DictReader(f))
 print('total',len(records)+len(items),'unique',len(set([r['doi'] for r in records]+[r[3] for r in items])))
