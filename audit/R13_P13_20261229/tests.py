"""Negative control and day-boundary unit tests with synthetic users."""
from design import *
def run_tests():
 start=now();tic=time.perf_counter()
 assert len(set(cols))==len(cols)==44
 c=conn()
 c.execute("""create temp table syn(d int,u int,a int,pre int,post int,ms int,react int);
 insert into syn values (1,1,2,1,1,30000,1),(2,1,2,0,1,3000,1),(8,1,3,0,0,1000,0),(8,2,2,0,0,31000,1),(9,1,2,0,0,0,0),(10,1,2,0,1,20000000,1);
 create temp view past as select * from syn where d<9;
 create temp table misslog(d int,u int,a int,n int);
 insert into misslog values (2,1,2,3),(6,1,3,2),(1,1,2,50),(9,1,2,80);
 create temp view misses as select * from misslog where d between 2 and 8;
 create temp table live(d int,u int,a int,room int,t timestamp,src varchar,act varchar,auto int,post int,ms int);
 insert into live values(9,1,2,1,'2026-03-11 16:00:00','test','test',0,1,123456),(9,1,99,1,'2026-03-11 16:00:00','test','test',1,0,0);
 create temp view query as select d,u,a,room,t,src,act,auto from live;
 """)
 x=design(c,9)
 hand={'u_views':3,'p_views':2,'p_converted':1,'p_known':1,'a_at_risk':2,'p_at_risk':1,'a_rate':.5,'p_rate':1,'p_recent':1,'p_lag':7,'p_miss':3,'p_days':1,'p_miss_lag':7,'p_share':.6,'u_miss':5,'p_logtime':np.log(4),'p_longshare':0,'a_longshare':.5,'u_response':.5,'hr':0,'weekday':4,'vs_user':np.log(4)-(np.log(4)+np.log(2))/2}
 for k,v in hand.items():assert np.isclose(x[k][0],v),(k,x[k][0],v)
 assert x['p_miss_lag'][1]==99 and x['p_lag'][1]==99 and x['vs_author'][1]==0
 c.execute("""update live set post=1-post,ms=ms+80000;delete from misslog where d>=9; delete from syn where d>=9""")
 y=design(c,9)
 assert all(np.array_equal(x[k],y[k]) for k in cols)
 c.execute("insert into syn values(8,1,2,0,0,31000,1)")
 assert design(c,9)['p_recent'][0]==2
 c.close()
 rec(start,tic,'tests',['design.py','tests.py'],[],status='PASS',handchecked=len(hand),checks=['current outcome perturbation','future truncation','timing boundaries','prior signal sensitivity','empty dyad','7 day lower bound','local midnight'])
if __name__=='__main__':run_tests()
