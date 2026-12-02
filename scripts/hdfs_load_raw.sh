#!/usr/bin/env bash
# Loads a prepared subset into the immutable raw zone: /p01/raw/<dataset_id>/ (CSV files + _MANIFEST.json).
# Upload goes to a temporary directory then is renamed (atomic publication); files are made read-only,
# an HDFS snapshot is taken, and every file is re-read and compared with the SHA-256 of the manifest.
# Usage: hdfs_load_raw.sh <local_subset_dir> <dataset_id>
set -euo pipefail
LOCAL=$1; ID=$2; DEST=/p01/raw/$ID
if hdfs dfs -test -e "$DEST/_MANIFEST.json"; then
  echo "[raw] $DEST already loaded -> not rewritten (immutable zone)"
else
  hdfs dfs -rm -r -f -skipTrash "$DEST._tmp" >/dev/null 2>&1 || true
  hdfs dfs -mkdir -p "$DEST._tmp"
  t0=$(date +%s)
  hdfs dfs -put "$LOCAL"/*.csv "$LOCAL"/_MANIFEST.json "$DEST._tmp/"
  hdfs dfs -mv "$DEST._tmp" "$DEST"
  hdfs dfs -chmod -R a-w "$DEST"
  hdfs dfs -createSnapshot /p01/raw "load-$ID-$(date -u +%Y%m%dT%H%M%SZ)" | sed 's/^/[raw] /'
  echo "[raw] uploaded $(ls "$LOCAL"/*.csv | wc -l) files in $(( $(date +%s) - t0 ))s"
fi
hdfs dfs -count -h "$DEST" | sed 's/^/[raw] DIR_COUNT FILE_COUNT CONTENT_SIZE PATH: /'
{ hdfs dfs -ls "$DEST" | head -4 | sed 's/^/[raw]   /'; } || true
python3 -I "$(dirname "$0")/hdfs_verify_raw.py" "$LOCAL/_MANIFEST.json" "$DEST"
