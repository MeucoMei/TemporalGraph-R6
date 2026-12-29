"""Full source hash first. Exclusions and preprocessing only. No outcome summaries here."""
from common import *
def prepare():
 tic=time.perf_counter();start=now();f=check_file(0);c=conn()
 c.execute("SET threads=1; SET memory_limit='1150MB'")
 print('sha_ok',now(),flush=True)
 c.execute("""CREATE VIEW raw AS select * from read_csv('"""+f+"""',header=true,all_varchar=true,delim=',',quote='"',auto_detect=false,columns={"""+','.join("'"+k+"':'VARCHAR'" for k in 'user_id author_id live_id live_play_start_timestamp live_play_end_timestamp p_date live_source_category enter_live_action is_auto_play is_follow_enter is_follow_leave play_duration like_cnt comment_cnt send_gift_cnt send_gift_num follow_author_cnt cancel_follow_author_cnt share_cnt report_live_cnt'.split())+"})")
 expected='user_id,author_id,live_id,live_play_start_timestamp,live_play_end_timestamp,p_date,live_source_category,enter_live_action,is_auto_play,is_follow_enter,is_follow_leave,play_duration,like_cnt,comment_cnt,send_gift_cnt,send_gift_num,follow_author_cnt,cancel_follow_author_cnt,share_cnt,report_live_cnt'
 with open(f,'rb') as h:assert h.readline().decode().strip()==expected
 c.execute("create temp table census as select try_cast(user_id as bigint) user_id,count(*) n from raw group by 1")
 total=c.sql('select sum(n),sum(if(user_id>0,0,n)) from census').fetchone()
 nu,ns=cohort(c,'census')
 print('census',now(),total,nu,ns,flush=True)
 # Hash rule is applied to integer user identity before any engagement selection.
 # Stream an exact subset. Compare every selected user's count to the full scan.
 from collections import Counter
 members=dict(c.sql("select user_id,n from census join sample on user_id=uid").fetchall())
 file=Q/'sample2.csv'
 counts=Counter()
 with open(f,'rb') as source,file.open('xb') as h:
  h.write(source.readline())
  for line in source:
   uid=int(line.partition(b',')[0])
   if uid in members:
    h.write(line);counts[uid]+=1
 assert counts==members
 n=sum(counts.values())
 c.execute("""CREATE VIEW filtered AS SELECT * FROM read_csv('private/sample2.csv',header=true,all_varchar=true,delim=',')""")
 assert c.sql('select count(*) from filtered').fetchone()[0]==n
 print('selected',now(),n,flush=True)
 c.execute("""COPY (SELECT DISTINCT * FROM filtered) TO 'private/unique.parquet' (format parquet)""")
 c.execute("""create temp view cleaned as
 WITH parsed AS (SELECT try_cast(user_id as bigint) u,try_cast(author_id as bigint) a,try_cast(live_id as bigint) room,
 try_cast(live_play_start_timestamp as timestamp) t,try_cast(live_play_end_timestamp as timestamp) fin,p_date,
 coalesce(live_source_category,'Unknown') src,coalesce(enter_live_action,'Unknown') act,coalesce(try_cast(is_auto_play as int),-1) auto,
 try_cast(is_follow_enter as int) pre,try_cast(is_follow_leave as int) post,
 greatest(0,coalesce(try_cast(play_duration as bigint),0)) ms,
 (greatest(0,try_cast(like_cnt as int),try_cast(comment_cnt as int))>0)::int react,
 try_cast(follow_author_cnt as bigint) adds,try_cast(cancel_follow_author_cnt as bigint) drops
 FROM 'private/unique.parquet'),
 units AS (SELECT *,count(*) over (partition by u,a,room,t) freq,
 (t+interval 8 hour)::date - DATE '2026-03-03' AS d,
 (fin+interval 8 hour)::date - DATE '2026-03-03' AS finish FROM parsed)
 SELECT *,CASE WHEN freq<>1 THEN 'ambiguous'
 WHEN NOT coalesce(u>0 AND a>0 AND room>0,false) THEN 'identity'
 WHEN t is null OR fin is null OR t>=fin THEN 'clock'
 WHEN d NOT BETWEEN 1 AND 28 THEN 'outside'
 WHEN finish<>d THEN 'crossday'
 WHEN pre is null OR post is null OR pre not in (0,1) OR post not in (0,1) THEN 'state'
 ELSE 'valid' END reason FROM units""")
 c.execute("copy cleaned to 'private/checked.parquet' (format parquet)")
 z=dict(c.sql("select reason,count(*) from 'private/checked.parquet' group by 1").fetchall())
 dates=c.sql("""select count(*) filter(where strftime(t+interval 8 hour,'%Y%m%d') is distinct from p_date),
 min(t)::varchar,max(t)::varchar,count(distinct d),count(distinct u)
 from 'private/checked.parquet' where reason='valid'""").fetchone()
 assert dates[3]==28 and z.get('valid',0)>0
 files=[]
 for day in range(1,29):
  path='sessions%02d.parquet'%day
  c.execute(f"""COPY (select d,u,a,room,t,fin,src,act,auto,pre,post,ms,react,adds,drops from 'private/checked.parquet'
    where reason='valid' and d={day} order by u,a,t,room) to 'private/{path}' (format parquet)""")
  files.append(path)
 rec(start,tic,'sessions',['sessions.py'],files,rows=total[0],invalid_user=total[1],users=nu,sampled_users=ns,raw_sample=n,per_user_counts_checked=len(counts),duplicates=n-sum(z.values()),after_dedup=z,partition_mismatch=dates[0],first=dates[1],last=dates[2],valid_users=dates[4])
 print('prepared',now(),z,dates,flush=True)
if __name__=='__main__':prepare()
