#!/bin/bash
# Use salloc -N4 -n4 -c6 --ntasks-per-node=1 --mem=12G -w 'slurm-node[01-04]' -t 18 bash scripts/slurm_spark.sh 3
set -euo pipefail
umask 077
cd "$HOME/bike-q3"
root="$HOME/bike-q3-slurm"
n=$SLURM_JOB_NUM_NODES
job=$SLURM_JOB_ID
runs=${1:-3}
cores=4
first=$(scontrol show hostnames "$SLURM_JOB_NODELIST" | head -1)
ip=$(scontrol show node "$first" | awk -F'[= ]+' '/NodeAddr=/{print $3}')
test -n "$ip"
port=$((21000+job%8000))
conf=$(mktemp)
pid=''
function finish() {
    rm -f "$conf"
    if [[ -n "$pid" ]]; then
        kill -TERM "$pid" 2>/dev/null || :
        wait "$pid" || :
    fi
    srun --overlap --chdir="$root" bash -c 'rm -f "app-$SLURM_JOB_ID.conf"' || :
}
trap finish EXIT
echo "JOB $job $SLURM_JOB_NODELIST $n 4cores $(date -Is)"
sha256sum spark-bike.jar SHA256SUMS
printf "spark.authenticate true\nspark.authenticate.secret %s\nspark.network.crypto.enabled true\nspark.ui.enabled false\nspark.port.maxRetries 12\nspark.local.dir %s/tmp-%s\n" "$(openssl rand -hex 32)" "$root" "$job" > "$conf"
sbcast -f "$conf" "$root/app-$job.conf"
sbcast -f spark-bike.jar "$root/spark-bike.jar"
export BIKE_MASTER="spark://$ip:$port" BIKE_PORT="$port" BIKE_ROOT="$root"
srun --overlap --chdir="$root" bash -c '
    set -e
    umask 077
    export SPARK_HOME=/opt/module/spark-yarn
    export SPARK_LOCAL_IP=$(hostname -I | tr " " "\n" | grep "^192\.168\.31\." | head -1)
    test -n "$SPARK_LOCAL_IP"
    job=$SLURM_JOB_ID
    opt="app-$job.conf"
    echo "WORKER $(hostname) $SPARK_LOCAL_IP $(date -Is)"
    mkdir -p "tmp-$job" "work-$job"
    if [ "$SLURM_PROCID" = 0 ]; then
        "$SPARK_HOME/bin/spark-class" org.apache.spark.deploy.master.Master --host "$SPARK_LOCAL_IP" --port "$BIKE_PORT" --webui-port "$((BIKE_PORT+9000))" --properties-file "$opt" >"master-$job.log" 2>&1 &
    fi
    sleep 3
    exec "$SPARK_HOME/bin/spark-class" org.apache.spark.deploy.worker.Worker --host "$SPARK_LOCAL_IP" --cores 4 --memory 6g --webui-port "$((BIKE_PORT+18000))" --work-dir "$BIKE_ROOT/work-$job" --properties-file "$opt" "$BIKE_MASTER" >"worker-$job.log" 2>&1
' &
pid=$!
sleep 10
srun --overlap --nodes=1 --ntasks=1 -w "$first" --chdir="$root" bash -c '
    set -e
    umask 077
    export SPARK_HOME=/opt/module/spark-yarn
    export SPARK_LOCAL_IP=$(hostname -I | tr " " "\n" | grep "^192\.168\.31\." | head -1)
    job=$SLURM_JOB_ID
    "$SPARK_HOME/bin/spark-submit" --master "$BIKE_MASTER" --properties-file "app-$job.conf" --class BikeSpark --driver-memory 2g --executor-memory 5g --executor-cores 4 --total-executor-cores "$(($1*$2))" spark-bike.jar "$BIKE_MASTER" "$1" "$2" "$3" 2>&1 | tee "driver-$job.log" | grep --line-buffered -E "^(APP|RESULT|Exception|Caused by:)| (ERROR|WARN) " | stdbuf -oL cut -c1-350
    exit "${PIPESTATUS[0]}"
' _ "$n" "$cores" "$runs"
echo "FINISH $job $(date -Is)"
