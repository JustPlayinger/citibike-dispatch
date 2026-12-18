#!/bin/bash
# Run from ~/bike-q3 on the login host via salloc, with one task per compute node.
set -euo pipefail
umask 077
cd "$HOME/bike-q3"
root="$HOME/bike-q3-slurm"
python3 -c 'import json;[print(r["sha256"]," data/csv/"+r["file"]) for r in json.load(open("results/manifest.json"))]' >SHA256SUMS
test "$(wc -l <SHA256SUMS)" -eq 17
srun --chdir=/tmp bash -c 'umask 077; mkdir -p "$HOME/bike-q3-slurm"'
for file in SHA256SUMS m7.tgz m8.tgz m9.tgz; do
    if [[ ! -e $file ]]; then
        m=${file:1:1}
        tar -cf - data/csv/20250"$m"-*.csv | gzip -1 > "$file"
    fi
    sbcast --force --size=4M "$file" "$root/$file"
    echo "$(date -Is) copied $file"
done
srun --chdir="$root" bash -c 'set -e; umask 077; for f in m7.tgz m8.tgz m9.tgz; do tar xzf "$f"; done; sha256sum -c --quiet SHA256SUMS; echo "$(hostname) verified $(wc -l < SHA256SUMS) files"'
