"""Repeated, interleaved Hadoop controls on the complete July 1 departure cohort."""
import csv,sys,os,hashlib,subprocess,shutil,tempfile
from pathlib import Path
import statistics as st
sys.path.insert(0,'tools/python')
import duckdb

def compare():
    java=Path(os.environ.get('BIKE_JDK') or os.environ.get('JAVA_HOME',''))/'bin/java.exe'
    if not java.exists(): java=Path(os.environ['JAVA_HOME'])/'bin/java.exe'
    src=Path('build/july1.csv')
    duckdb.sql("""set threads=2;copy (select * from read_csv('data/csv/202507-*.csv', all_varchar=true, header=true)
                 where started_at like '2025-07-01%' order by ride_id) to 'build/july1.csv' (format CSV,header)""")
    work=Path(tempfile.mkdtemp(prefix='bike-bench-'))
    rows=[]
    for trial in range(4):
        for comb in (['true','false'] if trial%2==0 else ['false','true']):
            dest=work/f'run-{trial}-{comb}'
            args=[str(java),'-Xmx820m','-Dorg.slf4j.simpleLogger.defaultLogLevel=error',
                  '-cp','build;build/bike.jar;tools/*','WindowsLocal',
                  '-Dfs.file.impl=com.globalmentor.apache.hadoop.fs.BareLocalFileSystem',
                  '-Dmapreduce.framework.name=local','-Dmapreduce.task.io.sort.mb=64',
                  '-Dhadoop.tmp.dir='+work.as_posix()+'/tmp','-Dbike.reducers=4','-Dbike.combine='+comb,
                  src.as_posix(),dest.as_posix()]
            result=subprocess.run(args,capture_output=True,text=True,encoding='utf8',errors='replace')
            if result.returncode: raise RuntimeError(result.stderr)
            stage=next(row.split('\t') for row in result.stdout.splitlines() if row.startswith('STAGE\tB\t'))
            digest=hashlib.sha256()
            for part in sorted((dest/'hourly').glob('part-r-*')): digest.update(part.read_bytes())
            rows.append([trial,comb,*stage[2:],digest.hexdigest()])
            print(rows[-1],flush=True)
            if rows[0][-1]!=rows[-1][-1]: raise ValueError('output differs')
    with open('results/combiner.csv','w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('trial enabled job seconds input output shuffle combine_in combine_out sha256'.split())
        w.writerows(rows)
    for flag in ['true','false']:
        print(flag,st.median(float(row[3]) for row in rows if row[0] and row[1]==flag))
    # Remove only the directories created by this run, including Hadoop scratch.
    if work.resolve().parent==Path(tempfile.gettempdir()).resolve() and work.name.startswith('bike-bench-'):
        shutil.rmtree(work)
if __name__=='__main__':compare()
