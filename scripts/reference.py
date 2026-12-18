"""Independent single-machine calculation from all original CSVs. No server required."""
import sys, json, time
from pathlib import Path
sys.path.insert(0,'tools/python')
import duckdb
from download import sha
out=Path('results')
cache=Path('build/ref')
cache.mkdir(parents=True,exist_ok=True)
db=duckdb.connect()
q=db.execute
q("set threads=3; set memory_limit='1250MB'; set preserve_insertion_order=false; set temp_directory='build/spill'")
clock=time.perf_counter
start=clock()
def lap(name):
    print(name,round(clock()-start,2),flush=True)

def export(name,sql):
    q(f"COPY ({sql}) TO 'results/{name}.csv' (HEADER, DELIMITER ',')")

manifest=json.loads((out/'manifest.json').read_text())
assert len(manifest)==17
for rec in manifest:
    path=Path('data/csv')/rec['file']
    if sha(path)!=rec['sha256']: raise ValueError(path)
    target=cache/(path.stem+'.parquet')
    # Keep station identifiers as strings. Fingerprint all source fields for conflict checks.
    q(f"""COPY (SELECT ride_id id, try_cast(started_at as timestamp) t0, try_cast(ended_at as timestamp) t1,
       start_station_id s0,end_station_id s1,start_station_name n0,end_station_name n1,
       try_cast(start_lat as double) y0,try_cast(start_lng as double) x0,
       try_cast(end_lat as double) y1,try_cast(end_lng as double) x1,
       hash(ride_id,rideable_type,started_at,ended_at,start_station_name,start_station_id,end_station_name,end_station_id,
            start_lat,start_lng,end_lat,end_lng,member_casual) sig
       FROM read_csv('{path.as_posix()}', header=true, all_varchar=true, delim=',',quote='"',escape='"')
       ) TO '{target.as_posix()}' (FORMAT PARQUET)""")
    lap(path.name)

q("""create view raw as select *, case when nullif(trim(id),'') is null then 'bad_id'
   when t0 is null or t1 is null or t1<t0 then 'bad_time'
   when nullif(trim(s0),'') is null or nullif(trim(s1),'') is null then 'missing_station'
   else 'valid' end reason from 'build/ref/2025*.parquet' """)
stats=dict(q("select reason,count(*) from raw group by 1").fetchall())
stats['rows']=sum(stats.values())
lap(stats)
q("""create temp table repeated as select id, count(*) copies,min(sig)<>max(sig) is_conflicted
     from raw where reason='valid' group by id having count(*)>1""")
stats['conflict_rows'],stats['duplicate_rows']=q("""select coalesce(sum(if(is_conflicted,copies,0)),0)::bigint,
   coalesce(sum(if(is_conflicted,0,copies-1)),0)::bigint from repeated""").fetchone()
stats['unique']=stats['valid']-stats['conflict_rows']-stats['duplicate_rows']
lap(stats)
clean="select * from raw where reason='valid'"
if stats['valid']!=stats['unique']:
    clean=f"""select * from ({clean}) anti join repeated using (id)
       union all select distinct raw.* from raw join repeated using (id) where reason='valid' and not is_conflicted"""
q('create view clean as '+clean)
q("""copy (select s0 station,n0 AS "label",t0 AS stamp,y0 AS lat,x0 AS lon,1 as dep from clean
    union all select s1,n1,t1,y1,x1,0 from clean) to 'build/events.parquet' (format parquet)""")
q("""create view ev as select *, cast(stamp as date) as dt, hour(stamp) as hr from 'build/events.parquet' """)
lap('events')
stats['no_coord_events']=q("select count(*) from ev where not coalesce(lat between 40 and 41.5 and lon between -75 and -73,false)").fetchone()[0]
q("""copy (select station,dt,hr,sum(dep)::int as departures, (count(*)-sum(dep))::int as arrivals
       from ev group by 1,2,3) to 'build/hourly.parquet' (format parquet)""")
q("create view h as select * from 'build/hourly.parquet'")
totals=q("select sum(departures),sum(arrivals),count(*) from h").fetchone()
assert totals[:2]==(stats['unique'],)*2,totals
stats['hourly_keys']=totals[2]
lap('hourly')
export('traffic',"""select dt,hr,sum(departures) departures,sum(arrivals) arrivals from h
          where dt between '2025-07-01' and '2025-09-30' group by 1,2 order by 1,2""")
assert q("select count(distinct dt) from h where departures>0 and dt between '2025-07-01' and '2025-09-30'").fetchone()[0]==92
q("""create temp table stations as select station, arg_max("label",stamp) AS "label",
   median(if(lat between 40 and 41.5 and lon between -75 and -73,lat,null)) lat,
   median(if(lat between 40 and 41.5 and lon between -75 and -73,lon,null)) lon
   from ev where dt<'2025-09-01' group by 1""")
export('stations','select * from stations order by 1')
stats['stations'],stats['unlocated']=q("select count(*),count(*) filter(lat is null) from stations").fetchone()
stats['new_stations'],stats['excluded_peak_events']=q("""select count(distinct station),sum(departures+arrivals)
 from h anti join stations using(station) where dt between '2025-09-01' and '2025-09-30' and hr in (7,8) and isodow(dt)<=5""").fetchone()
q("""create temp table peak as select station,dt,sum(departures)::int dep,sum(arrivals)::int arr
    from h where hr in (7,8) group by 1,2""")
export('peak',"""select station,dt,coalesce(dep,0) dep,coalesce(arr,0) arr from
   (select station, d::date dt from stations cross join generate_series(date '2025-07-01',date '2025-09-30',interval 1 day) dates(d))
   left join peak using(station,dt) order by 1,2""")
export('forecast',"""with series as (select *,dep-arr net from read_csv('results/peak.csv',header=true,types={'station':'VARCHAR'})),
   lagged as (select *,lag(net,7) over w prev, (lag(net,7) over w+lag(net,14) over w+lag(net,21) over w+lag(net,28) over w)/4.0 avg4
     from series window w as (partition by station order by dt))
   select station,dt,prev,avg4 from lagged where dt>='2025-09-01' and isodow(dt)<=5 order by 1,2""")
stats['engine']='DuckDB '+duckdb.__version__
(out/'quality.json').write_text(json.dumps(stats,indent=2))
lap(stats)
