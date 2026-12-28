"""Generate a vector forest plot of the 12 registered effects from public aggregates."""
from pathlib import Path
import json
a=Path(__file__).resolve().parent
out=a.parents[1]/'results/R13C_20261228'
rows=json.loads((out/'paired.json').read_bytes())['paired_endpoints']
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="643" viewBox="0 0 1140 643" role="img" aria-labelledby="title desc">',
'<title id="title">R13-C paired effects and two 95% intervals</title>',
'<desc id="desc">Six noninferiority contrasts and six raw difficult-pool contrasts. All intervals lie above zero. Post hoc analysis.</desc>',
'<rect width="1140" height="643" fill="white"/>',
'<g font-family="Arial, Helvetica, sans-serif" fill="#132D40">']
def text(x,y,s,size=14,bold=False,c='#132D40',anchor='start'):
    svg.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{s}</text>')
def line(x,y,u,v,c='#D5DEE6',w=1):
    svg.append(f'<path d="M{x:.2f} {y}L{u:.2f} {v}" fill="none" stroke="{c}" stroke-width="{w}"/>')
def dot(x,y,col,r=4):
    svg.append(f'<circle cx="{x:.2f}" cy="{y}" r="{r}" fill="{col}"/>')
text(34,38,'R13-C   /   Paired effects in first-link ranking',24,True)
text(34,66,'Post hoc supplement  •  3 seeds  •  2,000 paired bootstrap draws per contrast  •  12 tests in one Holm family',15,False,'#466073')
for x,col,s in [(37,'#086C80','Source clusters'),(243,'#B44724','Source clusters × seeds')]:
    line(x,97,x+34,97,col,3)
    dot(x+17,97,col)
    text(x+43,102,s+'  ·  95% CI',14)
text(1100,102,'Point values are the tested effects',14,False,'#466073','end')
for i,ds in enumerate(['sx-askubuntu','sx-superuser']):
    y=203+164*i
    text(34,y,'Ask Ubuntu' if i==0 else 'Super User',16,True)
    text(34,y+21,'45,284 queries' if i==0 else '77,512 queries',13,False,'#466073')
    for j,m in enumerate(['PPR','Base3','DyGFormer']):
        text(165,y+13+j*44,m,15)
        line(165,y+30+j*44,1100,y+30+j*44,'#E5EAEE')
for col,pool in enumerate(['ordinary','difficult']):
    x0=295+421*col
    xx=lambda val:x0+val*1030
    text(x0,144,'Ordinary   /   2% noninferiority' if col==0 else 'Difficult   /   absolute gain',17,True)
    text(x0,165,'D − 0.98 × baseline MRR' if col==0 else 'D − baseline MRR',14,False,'#466073')
    for tick in [0,.1,.2,.3]:
        x=xx(tick)
        line(x,181,x,491,'#728999' if tick==0 else '#DCE4EA',1.5 if tick==0 else 1)
        text(x,513,f'{tick:.1f}',13,False,'#466073','middle')
    for i,z in enumerate([v for v in rows if v['pool']==pool]):
        y=211+i//3*164+i%3*44
        for k,offset,c in [('source_ci',-5,'#086C80'),('cross_ci',5,'#B44724')]:
            lo,hi=z[k]
            line(xx(lo),y+offset,xx(hi),y+offset,c,2.5)
            for t in [lo,hi]:line(xx(t),y+offset-3,xx(t),y+offset+3,c,1.6)
            dot(xx(z['effect']),y+offset,c,3.4)
        text(x0+381,y+5,format(z['effect'],'+.4f'),14,True,anchor='end')
line(34,538,1100,538)
text(34,568,'Interpretation',15,True)
text(161,568,'The ordinary-pool intervals apply to the noninferiority contrast. They do not test superiority.',15)
text(34,595,'The difficult-pool minimum gain of 0.005 applies to the point estimate. Both interval lower bounds are compared with zero.',14,False,'#466073')
text(34,618,'PPR and Base3 use one deterministic score vector per dataset. Reusing it across three D seeds creates no additional replicates.',14,False,'#466073')
svg.append('</g></svg>')
(out/'effects.svg').write_bytes(('\n'.join(svg)+'\n').encode())
