"""Compare the Java output and independent reference by exact multiset difference."""
import sys, json, hashlib
from pathlib import Path
sys.path.insert(0,'tools/python')
import duckdb
root=Path(sys.argv[1] if len(sys.argv)>1 else 'build/q3')
log=Path(sys.argv[2] if len(sys.argv)>2 else 'build/q3.log')
report=Path(sys.argv[3] if len(sys.argv)>3 else 'results/local.json')
db=duckdb.connect()
q=db.execute
q("set memory_limit='800MB'; set threads=2; set temp_directory='build/check-spill'")
stats=json.loads(Path('results/quality.json').read_text())
raw={}
stages=[]
for line in log.read_text(encoding='utf-8',errors='replace').splitlines():
    a=line.split('\t')
    if a[0]=='STAGE':
        stages.append(dict(zip('name job seconds input output shuffle combine_in combine_out'.split(),
                            [a[1],a[2],float(a[3]),*map(int,a[4:])])))
    if a[0]=='QUALITY':raw[a[1]]=int(a[2])
assert [s['name'] for s in stages]==['A','B','C']
assert raw['UNIQUE']==stats['unique'] and raw['HEADER']==17
assert sum(raw.values())==stages[0]['input']==stats['rows']+17
for a,b in [('MISSING_STATION','missing_station'),('BAD_TIME','bad_time'),('BAD_ID','bad_id'),
            ('DUPLICATES','duplicate_rows'),('CONFLICT_ROWS','conflict_rows')]:
    assert raw[a]==stats.get(b,0),(a,raw[a])
def table(name,types):
    files=sorted((root/name).glob('part-r-*'))
    if not files: raise ValueError(name)
    spec={x.split(':')[0]:x.split(':')[1] for x in types.split()}
    q(f"""create view {name} as select * from read_csv({[p.as_posix() for p in files]},
          header=false,delim='\\t',quote='',columns={spec})""")
table('hourly','station:VARCHAR dt:DATE hr:INTEGER departures:INTEGER arrivals:INTEGER')
table('forecast','station:VARCHAR dt:DATE prev:INTEGER avg4:DOUBLE')
q("create view ref as select * from 'build/hourly.parquet'")
q("create view ref_pred as select * from read_csv('results/forecast.csv',header=true,types={'station':'VARCHAR'})")
def compare(a,b):
    counts=q(f"select count(*) from {a}").fetchone()[0]
    assert counts==q(f"select count(*) from {b}").fetchone()[0]
    delta=q(f"select count(*) from (select * from {a} except all select * from {b})").fetchone()[0]
    print(a,counts,'mismatches',delta,flush=True)
    if delta: raise ValueError(f'{a}: {delta} mismatch')
    return dict(rows=counts,differences=delta)
checks={'hourly':compare('hourly','ref'),'forecast':compare('forecast','ref_pred')}
totals=q("select sum(departures),sum(arrivals) from hourly").fetchone()
assert totals==(raw['UNIQUE'],)*2
# Only export verified predictions to the interactive pipeline.
if report.name=='local.json' and all(s['job'].startswith('job_local') for s in stages):
    q("copy (select * from forecast order by station,dt) to 'results/forecast_mr.csv' (header, delimiter ',')")
doc=dict(stages=stages,quality=raw,checks=checks,totals=totals,
         input_manifest_sha256=hashlib.sha256(Path('results/manifest.json').read_bytes()).hexdigest())
report.write_text(json.dumps(doc,indent=2))
print(report)
