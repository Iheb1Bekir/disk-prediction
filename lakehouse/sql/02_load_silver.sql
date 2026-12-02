-- P01 silver load from MR1 outputs (HDFS staging). Two batches demonstrate an Iceberg APPEND + metadata check.
-- @name view over MR1 cleaned records (explicit schema, FAILFAST)
CREATE OR REPLACE TEMPORARY VIEW mr1_cleaned (
  serial_number STRING, obs_date DATE, model STRING, capacity_bytes BIGINT, failure INT,
  smart_5_raw BIGINT,
  smart_9_raw BIGINT,
  smart_187_raw BIGINT,
  smart_188_raw BIGINT,
  smart_194_raw BIGINT,
  smart_197_raw BIGINT,
  smart_198_raw BIGINT,
  missing_attr_count INT, dup_count INT, source_file STRING, source_offset BIGINT)
USING csv OPTIONS (path '${mr1_dir}/cleaned', header 'false', mode 'FAILFAST', dateFormat 'yyyy-MM-dd');

-- @name view over MR1 disk profiles
CREATE OR REPLACE TEMPORARY VIEW mr1_profiles (
  serial_number STRING, model STRING, models_seen INT, first_date DATE, last_date DATE, n_obs INT, span_days INT,
  coverage DOUBLE, gap_days INT, max_gap_days INT, duplicates_dropped INT, failure INT, failure_date DATE,
  obs_after_failure INT, end_status STRING,
  smart_5_raw_missing_rate DOUBLE, smart_5_raw_min BIGINT, smart_5_raw_max BIGINT, smart_5_raw_mean DOUBLE,
  smart_9_raw_missing_rate DOUBLE, smart_9_raw_min BIGINT, smart_9_raw_max BIGINT, smart_9_raw_mean DOUBLE,
  smart_187_raw_missing_rate DOUBLE, smart_187_raw_min BIGINT, smart_187_raw_max BIGINT, smart_187_raw_mean DOUBLE,
  smart_188_raw_missing_rate DOUBLE, smart_188_raw_min BIGINT, smart_188_raw_max BIGINT, smart_188_raw_mean DOUBLE,
  smart_194_raw_missing_rate DOUBLE, smart_194_raw_min BIGINT, smart_194_raw_max BIGINT, smart_194_raw_mean DOUBLE,
  smart_197_raw_missing_rate DOUBLE, smart_197_raw_min BIGINT, smart_197_raw_max BIGINT, smart_197_raw_mean DOUBLE,
  smart_198_raw_missing_rate DOUBLE, smart_198_raw_min BIGINT, smart_198_raw_max BIGINT, smart_198_raw_mean DOUBLE)
USING csv OPTIONS (path '${mr1_dir}/profiles', header 'false', mode 'FAILFAST', dateFormat 'yyyy-MM-dd');

-- @name idempotent re-run: remove rows previously loaded for this run id
DELETE FROM lakehouse.smart.silver_observations WHERE mr1_run_id = '${run_id}';

-- @name silver batch 1 (obs_date < ${append_date})
INSERT INTO lakehouse.smart.silver_observations
SELECT serial_number, obs_date, model, capacity_bytes, failure, smart_5_raw, smart_9_raw, smart_187_raw, smart_188_raw, smart_194_raw, smart_197_raw, smart_198_raw, missing_attr_count, dup_count, source_file, source_offset,
       '${dataset_id}', '${run_id}', 'batch-1', current_timestamp()
FROM mr1_cleaned WHERE obs_date < DATE '${append_date}';

-- @capture snap_batch1
SELECT snapshot_id FROM lakehouse.smart.silver_observations.snapshots ORDER BY committed_at DESC LIMIT 1;
-- @capture rows_after_batch1
SELECT count(*) FROM lakehouse.smart.silver_observations;
-- @capture batch2_rows
SELECT count(*) FROM mr1_cleaned WHERE obs_date >= DATE '${append_date}';

-- @name APPEND silver batch 2 (obs_date >= ${append_date})
INSERT INTO lakehouse.smart.silver_observations
SELECT serial_number, obs_date, model, capacity_bytes, failure, smart_5_raw, smart_9_raw, smart_187_raw, smart_188_raw, smart_194_raw, smart_197_raw, smart_198_raw, missing_attr_count, dup_count, source_file, source_offset,
       '${dataset_id}', '${run_id}', 'batch-2-append', current_timestamp()
FROM mr1_cleaned WHERE obs_date >= DATE '${append_date}';

-- @name snapshot history after the append
-- @show
SELECT committed_at, snapshot_id, parent_id, operation, summary['added-records'] AS added_records,
       summary['total-records'] AS total_records, summary['added-data-files'] AS added_files
FROM lakehouse.smart.silver_observations.snapshots ORDER BY committed_at;

-- @name metadata check: last snapshot is an append of batch 2 on top of the batch-1 snapshot
-- @show
-- @assert row['operation'] == 'append' and int(row['added_records']) == int(v['batch2_rows']) and str(row['parent_id']) == str(v['snap_batch1'])
SELECT snapshot_id, parent_id, operation, summary['added-records'] AS added_records
FROM lakehouse.smart.silver_observations.snapshots ORDER BY committed_at DESC LIMIT 1;

-- @name time travel: the pre-append snapshot still returns the batch-1 state
-- @show
-- @assert int(row['n']) == int(v['rows_after_batch1'])
SELECT count(*) AS n FROM lakehouse.smart.silver_observations VERSION AS OF ${snap_batch1};

-- @name silver rows of this run = MR1 CLEANED_RECORDS counter
-- @show
-- @assert int(row['n_run']) == int(v['expected_silver_rows'])
SELECT count(*) AS n_total, sum(CASE WHEN mr1_run_id = '${run_id}' THEN 1 ELSE 0 END) AS n_run
FROM lakehouse.smart.silver_observations;

-- @name profiles: idempotent re-run
DELETE FROM lakehouse.smart.silver_disk_profiles WHERE mr1_run_id = '${run_id}';

-- @name silver_disk_profiles load
INSERT INTO lakehouse.smart.silver_disk_profiles
SELECT *, '${dataset_id}', '${run_id}', current_timestamp() FROM mr1_profiles;

-- @name profiles of this run = MR1 DISKS counter
-- @show
-- @assert int(row['n']) == int(v['expected_disks'])
SELECT count(*) AS n FROM lakehouse.smart.silver_disk_profiles WHERE mr1_run_id = '${run_id}';
