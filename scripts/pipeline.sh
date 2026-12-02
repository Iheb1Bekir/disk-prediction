#!/usr/bin/env bash
# P01 end-to-end pipeline (runs inside the workbench container):
#   Dataset -> HDFS raw -> MR1 (YARN) -> MR2 (YARN) -> Iceberg silver/gold (Spark SQL) -> ML -> ranking
# Usage (host): docker compose run --rm --build pipeline [all | "6 7 8"]      env: PROFILE=dev|full, RUN_ID=...
# Exit code: 0 success, otherwise the exit code of the failing command (stage printed).
set -Eeuo pipefail
cd /workspace
export PROFILE=${PROFILE:-full}
export RUN_ID=${RUN_ID:-${PROFILE}-$(date -u +%Y%m%dT%H%M%SZ)}
STAGES=${*:-all}
[ "$STAGES" = "all" ] && STAGES="1 2 3 4 5 6 7 8"
LOG_DIR=logs/$RUN_ID
RES=results/runs/$RUN_ID
ART=artifacts/ml/$RUN_ID
mkdir -p "$LOG_DIR" "$RES" "$ART"
exec > >(tee -a "$LOG_DIR/pipeline.log") 2>&1
TEE_PID=$!
# let tee write the last lines (SUCCESS/FAILED) before the container stops
trap 'exec 1>&- 2>&-; wait "$TEE_PID" 2>/dev/null || true' EXIT

CURRENT="init"
trap 'rc=$?; echo; echo "[pipeline] FAILED during [$CURRENT] (exit code $rc) - see $LOG_DIR/pipeline.log"; exit $rc' ERR
stage() {
  CURRENT="$1/8 $2"; T0=$(date +%s)
  echo; echo "================================================================================"
  echo "[$1/8] $2    (run $RUN_ID, profile $PROFILE, $(date -u +%H:%M:%SZ))"
  echo "================================================================================"
}
done_stage() {
  local s=$(( $(date +%s) - T0 ))
  printf '%s\t%s\n' "$CURRENT" "$s" >> "$LOG_DIR/stage_times.tsv"
  echo "[${CURRENT%% *}] completed in ${s}s"
}
want() { [[ " $STAGES " == *" $1 "* ]]; }
json() { python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2], {}, {'d': d}))" "$@"; }

CFG=config/selection.json
ATTRS=$(json "$CFG" "','.join(d['attributes'])")
QUARTER=$(json "$CFG" "d['source']['quarter'].lower()")
DATASET_ID=bb${QUARTER}_${PROFILE}
MANIFEST=data/raw/$DATASET_ID/_MANIFEST.json
MR1_OUT=/p01/staging/mr1/$RUN_ID
MR2_OUT=/p01/staging/mr2/$RUN_ID
MR1_JAR=mapreduce/target/p01-mapreduce-1.0.0-mr1.jar
MR2_JAR=mapreduce/target/p01-mapreduce-1.0.0-mr2.jar
EXPORT_DIR=/workspace/data/ml/$RUN_ID/gold_export
REDUCERS=${MR_REDUCERS:-4}

yarn_logs() {  # application id, destination; aggregated logs appear a few seconds after the job ends
  local app=$1 dest=$2
  for _ in $(seq 1 20); do
    if yarn logs -applicationId "$app" > "$dest" 2>/dev/null && [ -s "$dest" ]; then
      echo "[yarn] aggregated logs of $app: $(wc -l < "$dest") lines -> $dest"; return 0
    fi
    sleep 3
  done
  echo "[yarn] WARN aggregated logs of $app not available yet"
}

if want 1; then
  stage 1 "Environment, versions and Hadoop/YARN availability"
  bash scripts/check_hadoop.sh 300
  [ -f "$MR1_JAR" ] && [ -f "$MR2_JAR" ] || { echo "[pipeline] ERROR MapReduce JARs missing (builder service)"; exit 4; }
  {
    echo "hadoop  : $(hadoop version 2>/dev/null | head -1)"
    echo "java    : $(java -version 2>&1 | head -1)"
    echo "spark   : $(basename /opt/spark/jars/spark-core_*.jar .jar)"
    echo "iceberg : $(basename /opt/spark/jars/iceberg-spark-runtime-*.jar .jar)"
    python3 -I -c "import sys,sklearn,pandas,numpy,pyarrow; print('python  :', sys.version.split()[0], '| scikit-learn', sklearn.__version__, '| pandas', pandas.__version__, '| numpy', numpy.__version__, '| pyarrow', pyarrow.__version__)"
    sha256sum "$MR1_JAR" "$MR2_JAR" | sed 's/^/jar     : /'
  } | tee "$RES/versions.txt"
  done_stage
fi

if want 2; then
  stage 2 "Dataset download, integrity, schema audit and deterministic selection"
  python3 -I scripts/prepare_dataset.py --config "$CFG" --profile "$PROFILE" --workdir /workspace | tee "$LOG_DIR/dataset.log"
  mkdir -p results/dataset
  cp "$MANIFEST" "results/dataset/${DATASET_ID}_manifest.json"; cp "$MANIFEST" "$RES/dataset_manifest.json"
  done_stage
fi

[ -f "$MANIFEST" ] || { echo "[pipeline] ERROR $MANIFEST missing: run stage 2 first"; exit 4; }
MODELS=$(json "$MANIFEST" "','.join(d['selection']['selected_models'])")
P_START=$(json "$MANIFEST" "d['period']['start']")
P_END=$(json "$MANIFEST" "d['period']['end']")

if want 3; then
  stage 3 "HDFS zones and immutable raw load"
  bash scripts/hdfs_init.sh
  bash scripts/hdfs_load_raw.sh "data/raw/$DATASET_ID" "$DATASET_ID" | tee "$RES/hdfs_raw.txt"
  hdfs dfs -ls "/p01/raw/$DATASET_ID" > "$RES/hdfs_raw_listing.txt"
  hdfs dfs -ls /p01/raw/.snapshot >> "$RES/hdfs_raw_listing.txt"
  done_stage
fi

if want 4; then
  stage 4 "MR1 - SMART profiling and validation (Java MapReduce on YARN)"
  echo "[mr1] models: $MODELS | period $P_START..$P_END | reducers $REDUCERS"
  yarn jar "$MR1_JAR" --input "/p01/raw/$DATASET_ID" --output "$MR1_OUT" --attributes "$ATTRS" --models "$MODELS" \
    --period-start "$P_START" --period-end "$P_END" --reducers "$REDUCERS" --run-id "$RUN_ID" --dataset-id "$DATASET_ID" \
    2>&1 | tee "$LOG_DIR/mr1_job.log"
  APP=$(grep -o 'P01_APPLICATION_ID=application_[0-9_]*' "$LOG_DIR/mr1_job.log" | cut -d= -f2)
  hdfs dfs -cat "$MR1_OUT/_COUNTERS.json" > "$RES/mr1_counters.json"
  yarn_logs "$APP" "$LOG_DIR/yarn_${APP}_mr1.log"
  { hdfs dfs -ls -R "$MR1_OUT" | grep -v '/_temporary'; echo; hdfs dfs -du -s "$MR1_OUT"/cleaned "$MR1_OUT"/profiles "$MR1_OUT"/rejected; } | tee "$RES/mr1_outputs.txt" | tail -4
  for d in cleaned profiles rejected; do
    echo "--- sample $d"; hdfs dfs -cat "$MR1_OUT/$d/_HEADER.*"; hdfs dfs -cat "$MR1_OUT/$d/part-*" 2>/dev/null | head -3 || true
  done | tee "$RES/mr1_samples.txt"
  done_stage
fi

if want 5; then
  stage 5 "MR2 - temporal features and 7-day failure labels (Java MapReduce on YARN)"
  yarn jar "$MR2_JAR" --input "$MR1_OUT/cleaned" --output "$MR2_OUT" --attributes "$ATTRS" --period-end "$P_END" \
    --horizon 7 --reducers "$REDUCERS" --run-id "$RUN_ID" --dataset-id "$DATASET_ID" 2>&1 | tee "$LOG_DIR/mr2_job.log"
  APP=$(grep -o 'P01_APPLICATION_ID=application_[0-9_]*' "$LOG_DIR/mr2_job.log" | cut -d= -f2)
  hdfs dfs -cat "$MR2_OUT/_COUNTERS.json" > "$RES/mr2_counters.json"
  hdfs dfs -cat "$MR2_OUT/_SUMMARY.json" | tee "$RES/mr2_label_summary.json"
  yarn_logs "$APP" "$LOG_DIR/yarn_${APP}_mr2.log"
  { hdfs dfs -ls -R "$MR2_OUT" | grep -v '/_temporary'; echo; hdfs dfs -du -s "$MR2_OUT"/features "$MR2_OUT"/quality; } > "$RES/mr2_outputs.txt"
  for d in features quality; do
    echo "--- sample $d"; hdfs dfs -cat "$MR2_OUT/$d/_HEADER.csv"; hdfs dfs -cat "$MR2_OUT/$d/part-*" 2>/dev/null | head -3 || true
  done | tee "$RES/mr2_samples.txt"
  done_stage
fi

if want 6; then
  stage 6 "Iceberg lakehouse - silver/gold tables via Spark SQL (integration only)"
  APPEND_DATE=$(python3 -I -c "import sys; print(sys.argv[1][:8] + '01')" "$P_END")
  CLEANED=$(json "$RES/mr1_counters.json" "d['counters']['tn.isima.p01.mr1.Mr1Counter']['CLEANED_RECORDS']")
  FEATURES=$(json "$RES/mr2_counters.json" "d['counters']['tn.isima.p01.mr2.Mr2Counter']['FEATURE_ROWS']")
  DISKS=$(json "$RES/mr1_counters.json" "d['counters']['tn.isima.p01.mr1.Mr1Counter']['DISKS']")
  rm -rf "$EXPORT_DIR"
  spark-submit --name "P01 Iceberg integration [$RUN_ID]" lakehouse/run_sql.py --evidence "$RES/lakehouse" \
    --var run_id="$RUN_ID" --var dataset_id="$DATASET_ID" --var mr1_dir="hdfs://namenode:8020$MR1_OUT" \
    --var mr2_dir="hdfs://namenode:8020$MR2_OUT" --var append_date="$APPEND_DATE" --var expected_silver_rows="$CLEANED" \
    --var expected_gold_rows="$FEATURES" --var expected_disks="$DISKS" --var export_dir="file://$EXPORT_DIR" \
    lakehouse/sql/01_create_tables.sql lakehouse/sql/02_load_silver.sql lakehouse/sql/03_load_gold.sql \
    lakehouse/sql/04_validate.sql lakehouse/sql/05_export_ml.sql 2>&1 | grep -vE '^(WARNING|[0-9/: ]+ (WARN|INFO) )' | tee "$LOG_DIR/lakehouse.log"
  hdfs dfs -ls -R /p01/warehouse | grep -E 'metadata/.*(json|avro)$' | tee "$RES/lakehouse/warehouse_metadata_files.txt" | tail -5
  done_stage
fi

if want 7; then
  stage 7 "Machine learning - baseline + RandomForest, chronological split with 7-day purge"
  python3 -I ml/train.py --config ml/config.json --export "$EXPORT_DIR" --lakehouse-vars "$RES/lakehouse/vars.json" \
    --out "$ART" --results "$RES/ml" 2>&1 | tee "$LOG_DIR/ml_train.log"
  done_stage
fi

if want 8; then
  stage 8 "Risk ranking with the reloaded model, error analysis, evidence summary"
  python3 -I ml/predict.py --model-dir "$ART" --input "$EXPORT_DIR" --top-n 25 --out "$RES/ml" 2>&1 | tee "$LOG_DIR/ml_predict.log"
  python3 -I ml/error_analysis.py --model-dir "$ART" --export "$EXPORT_DIR" --out "$RES/ml" 2>&1 | tee "$LOG_DIR/ml_errors.log"
  python3 -I scripts/collect_evidence.py --run-id "$RUN_ID" --results "$RES" --logs "$LOG_DIR"
  done_stage
fi
echo; echo "[pipeline] SUCCESS run=$RUN_ID  results=$RES  model=$ART  logs=$LOG_DIR"
