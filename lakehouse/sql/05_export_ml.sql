-- P01 controlled export of the gold table (this run, pinned snapshot) for scikit-learn.
-- @capture gold_snapshot
SELECT snapshot_id FROM lakehouse.smart.gold_features.snapshots ORDER BY committed_at DESC LIMIT 1;

-- @name export gold rows of this run at the pinned snapshot to Parquet
INSERT OVERWRITE DIRECTORY '${export_dir}' USING parquet
SELECT * FROM lakehouse.smart.gold_features VERSION AS OF ${gold_snapshot} WHERE mr2_run_id = '${run_id}';

-- @name exported rows = gold rows of this run
-- @capture exported_rows
-- @assert int(row['n']) == int(v['expected_gold_rows'])
SELECT count(*) AS n FROM parquet.`${export_dir}`;
