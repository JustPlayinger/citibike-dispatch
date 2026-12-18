"""Run after local.ps1 tests/edge.csv build/edge. The input is synthetic."""
import sys
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else "build/edge")
def output(name):
    return sorted(row for p in (root/name).glob('part-r-*') for row in p.read_text().splitlines())
assert len(output('clean'))==3
assert output('hourly')==sorted([
    '001.10\t2025-08-25\t07\t1\t0','002\t2025-08-25\t08\t0\t1',
    '002\t2025-08-31\t23\t1\t0','001.10\t2025-09-01\t00\t0\t1',
    '002\t2025-09-01\t07\t1\t0','001.10\t2025-09-01\t09\t0\t1'])
f=output('forecast')
assert len(f)==44
assert '001.10\t2025-09-01\t1\t0.25' in f
assert '002\t2025-09-01\t-1\t-0.25' in f
assert '002\t2025-09-08\t1\t0.0' in f
assert '001.10\t2025-09-08\t0\t0.25' in f
print("Synthetic edge cases passed: duplicate/conflict, invalid time, missing ID, quoted CSV, midnight, 09:00 cutoff, rolling history.")
