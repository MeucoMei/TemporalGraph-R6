import csv,re
from pathlib import Path as P
from retrieve import clean,write
root=P(__file__).resolve().parent
rows={};topics=set()
for d in [root,root/'retry']:
 for r in csv.DictReader((d/'hits.csv').open(encoding='utf8')):
    topics.add(r['topic'])
    k=r['doi'].lower() or clean(r['title']+r['first_author']+r['year'])
    if k not in rows:
        title=r['title'].lower()
        tags=[]
        for g,pat in [('selection',r'selective query|query performance|predict.*retrieval|predict.*effectiveness|ranker selection|retrieval performance|predict.*gain|re-ranking|reranking|selective rank|selective search|selective (?:pseudo|feedback)'),('risk',r'conformal risk|risk-sensitive|learning to defer|risk control|calibrat.*ranking|safe learning|risk.aware rank|multicalibrat|post.selection|selective prediction'),('access',r'candidate generation|candidate set|reciproc.*recomm|reciproc.*link|temporal link prediction|fair ranking|two.stage recommend|top.k rank')]:
            if re.search(pat,title):tags.append(g)
        rows[k]=[len(rows)+1,r['doi'],r['year'],r['title'],r['first_author'],r['source'],','.join(tags)]
write(root,'combined.csv','work doi year title first_author source screen',rows.values())
print(len(topics),len(rows),sum(bool(v[-1]) for v in rows.values()))
