#!/usr/bin/env bash
# T01/T02/T03 on the real cluster: the selected Backblaze subset contains no malformed line, so the MR1 quality
# paths are also exercised on YARN with the small JUnit fixture (absent smart_187_raw column, malformed lines,
# invalid dates/values, out-of-scope model, duplicate serial/date) and the profiles are compared with the
# hand-computed reference. Usage (workbench): bash scripts/quality_demo_yarn.sh [run_id]    exit 1 on mismatch.
set -Eeuo pipefail
cd /workspace
RUN=${1:-quality-$(date -u +%Y%m%dT%H%M%SZ)}
SRC=mapreduce/src/test/resources/mr1
DEST=/p01/raw/fixture_quality
OUT=/p01/staging/mr1/$RUN
if ! hdfs dfs -test -d "$DEST"; then
  hdfs dfs -mkdir -p "$DEST" && hdfs dfs -put "$SRC"/raw/*.csv "$DEST"/ && hdfs dfs -chmod -R a-w "$DEST"
fi
echo "[quality] input files:"; hdfs dfs -ls "$DEST" | sed 's/^/[quality]   /'
yarn jar mapreduce/target/p01-mapreduce-1.0.0-mr1.jar --input "$DEST" --output "$OUT" \
  --attributes smart_5_raw,smart_187_raw,smart_197_raw --models ST4000DM000 \
  --period-start 2025-01-01 --period-end 2025-01-05 --reducers 2 --run-id "$RUN" --dataset-id fixture_quality 2>&1 \
  | grep -E "P01_|Job .* completed|MR1 |=" | grep -vE "^\s+(FILE|HDFS):" || true
echo "[quality] rejected records by reason (TSV journal $OUT/rejected):"
hdfs dfs -cat "$OUT/rejected/part-*" | cut -f1 | sort | uniq -c | sed 's/^/[quality]   /'
echo "[quality] cleaned record of DISK_A on 2025-01-04 (file without smart_187_raw -> empty field, never 0):"
hdfs dfs -cat "$OUT/cleaned/part-*" | grep '^DISK_A,2025-01-04' | sed 's/^/[quality]   /'
echo "[quality] DISK_B duplicates on 2025-01-02 (kept: fewest missing values; dup_count=2):"
hdfs dfs -cat "$OUT/cleaned/part-*" | grep '^DISK_B,2025-01-02' | sed 's/^/[quality]   /'
if diff <(hdfs dfs -cat "$OUT/profiles/part-*" | sort) <(grep -v "^#" "$SRC/expected_profiles.csv" | sort); then
  echo "[quality] T03 OK: the 6 MR1 profiles computed on YARN are identical to the hand-computed reference"
else
  echo "[quality] T03 FAILED: profiles differ from $SRC/expected_profiles.csv"; exit 1
fi
