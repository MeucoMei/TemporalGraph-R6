from common import *
def prepare():
 tic=time.perf_counter();start=now();f=check_file(1);c=conn()
 c.execute("CREATE VIEW events AS SELECT * FROM read_parquet('"+f+"')")
 total=c.sql("select count(*),min(show_timestamp)::varchar,max(show_timestamp)::varchar from events").fetchone()
 nu,ns=cohort(c,'events')
 c.execute("""CREATE TEMP TABLE subset AS SELECT user_id::bigint u,author_id::bigint a,live_id::bigint room,show_timestamp AS t,cast(show_timestamp+interval 8 hour as date)-date '2026-03-03' AS d FROM events SEMI JOIN sample ON user_id=uid""")
 raw=c.sql('select count(*) from subset').fetchone()[0]
 c.execute("CREATE TEMP VIEW valid AS SELECT * FROM subset WHERE u>0 AND a>0 AND room>0 AND d BETWEEN 1 AND 28")
 n=c.sql('select count(*) from valid').fetchone()[0]
 file='shows.parquet';assert not (Q/file).exists()
 c.execute("""COPY (select d,u,a,count(*)::int n from (select distinct * from valid) group by all order by d,u,a) to 'private/shows.parquet' (format parquet)""")
 clean=c.sql("select sum(n),min(d),max(d),count(*) from 'private/shows.parquet'").fetchone()
 assert clean[1:3]==(1,28)
 rec(start,tic,'shows',['show.py'],[file],raw=total,users=nu,sampled_users=ns,sampled_shows=raw,invalid=raw-n,duplicates=n-clean[0],retained=clean[0],daily_pairs=clean[3])
 print(now(),nu,ns,raw,n,clean)
if __name__=='__main__':prepare()
