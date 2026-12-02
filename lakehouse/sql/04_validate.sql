-- P01 lakehouse validation: catalog, schemas, content, data quality, labels, metadata tables.
-- @name tables registered in the catalog
-- @show
SHOW TABLES IN lakehouse.smart;

-- @name gold schema
-- @show 60
DESCRIBE TABLE lakehouse.smart.gold_features;

-- @name silver table details (provider, location, partitioning, properties)
-- @show 60
DESCRIBE TABLE EXTENDED lakehouse.smart.silver_observations;

-- @name silver content for this run (keys never NULL, all disks present)
-- @show
-- @assert int(row['disks']) == int(v['expected_disks']) and int(row['null_keys']) == 0
SELECT count(*) AS rows_, count(DISTINCT serial_number) AS disks, min(obs_date) AS first_day, max(obs_date) AS last_day,
       sum(failure) AS failure_rows, sum(CASE WHEN serial_number IS NULL OR obs_date IS NULL THEN 1 ELSE 0 END) AS null_keys
FROM lakehouse.smart.silver_observations WHERE mr1_run_id = '${run_id}';

-- @name uniqueness of (serial_number, obs_date) in silver
-- @show
-- @assert int(row['duplicates']) == 0
SELECT count(*) - count(DISTINCT serial_number, obs_date) AS duplicates
FROM lakehouse.smart.silver_observations WHERE mr1_run_id = '${run_id}';

-- @name share of NULL (missing, never replaced by 0) per attribute and model
-- @show
SELECT model, count(*) AS rows_,
       round(avg(CASE WHEN smart_5_raw IS NULL THEN 1.0 ELSE 0.0 END), 5) AS miss_5,
       round(avg(CASE WHEN smart_9_raw IS NULL THEN 1.0 ELSE 0.0 END), 5) AS miss_9,
       round(avg(CASE WHEN smart_187_raw IS NULL THEN 1.0 ELSE 0.0 END), 5) AS miss_187,
       round(avg(CASE WHEN smart_188_raw IS NULL THEN 1.0 ELSE 0.0 END), 5) AS miss_188,
       round(avg(CASE WHEN smart_194_raw IS NULL THEN 1.0 ELSE 0.0 END), 5) AS miss_194,
       round(avg(CASE WHEN smart_197_raw IS NULL THEN 1.0 ELSE 0.0 END), 5) AS miss_197,
       round(avg(CASE WHEN smart_198_raw IS NULL THEN 1.0 ELSE 0.0 END), 5) AS miss_198
FROM lakehouse.smart.silver_observations WHERE mr1_run_id = '${run_id}' GROUP BY model ORDER BY model;

-- @name label audit in gold: positives, negatives, censored
-- @show
SELECT label_status, label, count(*) AS rows_, count(DISTINCT serial_number) AS disks
FROM lakehouse.smart.gold_features WHERE mr2_run_id = '${run_id}' GROUP BY label_status, label ORDER BY label_status;

-- @name labeled rows and positives per month and model
-- @show 40
SELECT date_format(obs_date, 'yyyy-MM') AS month, model, count(*) AS labeled, sum(label) AS positives
FROM lakehouse.smart.gold_features WHERE mr2_run_id = '${run_id}' AND label IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2;

-- @name disk end status from MR1 profiles (disappearance is not a failure)
-- @show
SELECT end_status, count(*) AS disks, round(avg(coverage), 4) AS avg_coverage, sum(gap_days) AS gap_days,
       sum(duplicates_dropped) AS duplicates_dropped
FROM lakehouse.smart.silver_disk_profiles WHERE mr1_run_id = '${run_id}' GROUP BY end_status ORDER BY end_status;

-- @name metadata: gold snapshots
-- @show
SELECT committed_at, snapshot_id, parent_id, operation, summary['added-records'] AS added_records,
       summary['total-records'] AS total_records
FROM lakehouse.smart.gold_features.snapshots ORDER BY committed_at;

-- @name metadata: gold partitions
-- @show
SELECT partition, record_count, file_count FROM lakehouse.smart.gold_features.partitions ORDER BY partition;

-- @name metadata: gold data files
-- @show
SELECT count(*) AS data_files, sum(record_count) AS records, sum(file_size_in_bytes) AS bytes
FROM lakehouse.smart.gold_features.files;

-- @name metadata: silver history (current ancestors)
-- @show
SELECT made_current_at, snapshot_id, parent_id, is_current_ancestor
FROM lakehouse.smart.silver_observations.history ORDER BY made_current_at;

-- @name trace of one failed disk in gold (pseudonymised identifier)
-- @show 10
SELECT substr(sha2(serial_number, 256), 1, 12) AS disk_pseudo, obs_date, smart_5_raw_last, smart_187_raw_last,
       smart_197_raw_last, smart_198_raw_last, label, label_status
FROM lakehouse.smart.gold_features
WHERE mr2_run_id = '${run_id}' AND serial_number = (SELECT min(serial_number) FROM lakehouse.smart.silver_disk_profiles
                                             WHERE mr1_run_id = '${run_id}' AND failure = 1)
ORDER BY obs_date DESC LIMIT 10;
