#!/usr/bin/env bash
# Usage: bash scripts/cluster.sh upload | run [name] [true|false] | export [name]
set -euo pipefail
cd "$(dirname "$0")/.."
base=${BIKE_HDFS:-/user/$USER/bike-q3}
name=${2:-run-$(date +%Y%m%d-%H%M%S)}
combine=${3:-true}
[[ "$name" =~ ^[a-zA-Z0-9_-]+$ && "$combine" =~ ^(true|false)$ ]] || exit 2
if [[ "$name" == local || "$name" == input ]]; then echo 'Reserved run name.' >&2; exit 2; fi
dest="$base/$name"
mkdir -p build/cluster
case "${1:-}" in
  upload)
    # The local input directory must contain the same verified 17 files.
    python3 - <<'PY'
import hashlib, json, pathlib
items=json.load(open('results/manifest.json'))
assert len(items)==17
for item in items:
    path=pathlib.Path('data/csv')/item['file']
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    if h.hexdigest()!=item['sha256']: raise ValueError(path)
PY
    if hdfs dfs -test -e "$base/input"; then echo 'Input already exists. Use another BIKE_HDFS.' >&2; exit 1; fi
    hdfs dfs -mkdir -p "$base/input"
    hdfs dfs -put data/csv/20250[789]-citibike-tripdata_*.csv "$base/input/"
    hdfs dfs -count "$base/input"
    ;;
  run)
    [[ -f build/bike.jar ]] || {
      mkdir -p build/classes
      javac -source 8 -target 8 -encoding UTF-8 -cp "$(hadoop classpath --glob)" -d build/classes src/BikeJobs.java
      jar cf build/bike.jar -C build/classes .
    }
    log="build/cluster/$name.log"
    if [[ -e "$log" ]] || hdfs dfs -test -e "$dest"; then echo 'Choose a fresh run name.' >&2; exit 1; fi
    {
      date -Is
      sha256sum build/bike.jar results/manifest.json
      hadoop version
      hdfs dfs -count "$base/input"
      yarn node -list -all
      echo "reducers=${REDUCERS:-4} combine=$combine"
      time hadoop jar build/bike.jar BikeJobs "-Dbike.reducers=${REDUCERS:-4}" "-Dbike.combine=$combine" \
        -Dmapreduce.task.io.sort.mb=64 -Dmapreduce.input.fileinputformat.split.minsize=67108864 \
        "$base/input" "$dest"
      date -Is
    } 2>&1 | tee "$log"
    ;;
  export)
    mkdir -p "build/cluster/$name"
    for folder in hourly forecast; do
       hdfs dfs -get "$dest/$folder" "build/cluster/$name/"
    done
    echo "python scripts/verify.py build/cluster/$name build/cluster/$name.log results/$name.json"
    ;;
  *) echo 'Use upload | run NAME [true|false] | export NAME' >&2; exit 2;;
esac
