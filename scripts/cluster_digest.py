"""Reference digest for all station hours and forecasts, exactly like BikeSpark."""
import base64, hashlib, json, sys
from pathlib import Path
sys.path.insert(0,'tools/python')
import duckdb

def digest(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode('ascii')

folder=Path('results/cluster')
folder.mkdir(exist_ok=True)
db=duckdb.connect()
db.execute("set memory_limit='1250MB'; set threads=3; set temp_directory='build/check-spill'")
# Deterministic station text, including the quarter-unit predictions and LF.
db.execute("""create view hourly as select * from read_parquet('build/hourly.parquet')""")
db.execute("""create view pred as select * from read_csv('results/forecast_mr.csv',header=true,types={'station':'VARCHAR'})""")
rows=db.execute("""
with h as (
  select station, sum(departures) as dep,sum(arrivals) as arr, count(*) as n,
  to_base64(unhex(sha256(string_agg(station||chr(9)||dt||chr(9)||lpad(hr::varchar,2,'0')||
       chr(9)||departures||chr(9)||arrivals||chr(10),'' order by dt,hr)))) as hhash
  from hourly group by station),
f as (
  select station,count(*) as c,
  to_base64(unhex(sha256(string_agg(station||chr(9)||dt||chr(9)||prev||chr(9)||avg4||chr(10),'' order by dt)))) as phash
  from pred group by station)
select station,dep,arr,n,coalesce(c,0),hhash,coalesce(phash,to_base64(unhex(sha256(''))))
from h left join f using(station) order by station
""").fetchall()
payload=''.join('\t'.join(map(str,row))+'\n' for row in rows).encode()
totals=[sum(r[i] for r in rows) for i in range(1,5)]
assert totals==[15344656,15344656,3365727,50512]
(folder/'reference.tsv').write_bytes(payload)
print(len(rows),totals,digest(payload))

