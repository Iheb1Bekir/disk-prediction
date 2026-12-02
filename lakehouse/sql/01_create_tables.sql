-- P01 Iceberg DDL. Catalog "lakehouse" = Iceberg Hadoop catalog on HDFS (conf/spark/spark-defaults.conf).
-- @name namespace lakehouse.smart
CREATE NAMESPACE IF NOT EXISTS lakehouse.smart;

-- @name DDL silver_observations: validated, de-duplicated daily SMART observations (MR1 cleaned) + quality + lineage
CREATE TABLE IF NOT EXISTS lakehouse.smart.silver_observations (
  serial_number STRING COMMENT 'disk identifier',
  obs_date DATE COMMENT 'observation day',
  model STRING,
  capacity_bytes BIGINT COMMENT 'NULL when unknown in the source',
  failure INT COMMENT '1 = last operational day before a declared failure (never a model input)',
  smart_5_raw BIGINT,
  smart_9_raw BIGINT,
  smart_187_raw BIGINT,
  smart_188_raw BIGINT,
  smart_194_raw BIGINT,
  smart_197_raw BIGINT,
  smart_198_raw BIGINT,
  missing_attr_count INT COMMENT 'selected SMART attributes NULL this day',
  dup_count INT COMMENT 'records received for this serial/day before de-duplication',
  source_file STRING COMMENT 'raw CSV in HDFS', source_offset BIGINT COMMENT 'byte offset of the original line',
  dataset_id STRING, mr1_run_id STRING, ingest_batch STRING, ingested_at TIMESTAMP)
USING iceberg
PARTITIONED BY (months(obs_date))
TBLPROPERTIES ('format-version'='2', 'write.parquet.compression-codec'='zstd');

-- @name DDL silver_disk_profiles: MR1 longitudinal profile per disk
CREATE TABLE IF NOT EXISTS lakehouse.smart.silver_disk_profiles (
  serial_number STRING, model STRING, models_seen INT, first_date DATE, last_date DATE, n_obs INT, span_days INT,
  coverage DOUBLE, gap_days INT, max_gap_days INT, duplicates_dropped INT, failure INT, failure_date DATE,
  obs_after_failure INT, end_status STRING,
  smart_5_raw_missing_rate DOUBLE, smart_5_raw_min BIGINT, smart_5_raw_max BIGINT, smart_5_raw_mean DOUBLE,
  smart_9_raw_missing_rate DOUBLE, smart_9_raw_min BIGINT, smart_9_raw_max BIGINT, smart_9_raw_mean DOUBLE,
  smart_187_raw_missing_rate DOUBLE, smart_187_raw_min BIGINT, smart_187_raw_max BIGINT, smart_187_raw_mean DOUBLE,
  smart_188_raw_missing_rate DOUBLE, smart_188_raw_min BIGINT, smart_188_raw_max BIGINT, smart_188_raw_mean DOUBLE,
  smart_194_raw_missing_rate DOUBLE, smart_194_raw_min BIGINT, smart_194_raw_max BIGINT, smart_194_raw_mean DOUBLE,
  smart_197_raw_missing_rate DOUBLE, smart_197_raw_min BIGINT, smart_197_raw_max BIGINT, smart_197_raw_mean DOUBLE,
  smart_198_raw_missing_rate DOUBLE, smart_198_raw_min BIGINT, smart_198_raw_max BIGINT, smart_198_raw_mean DOUBLE,
  dataset_id STRING, mr1_run_id STRING, ingested_at TIMESTAMP)
USING iceberg
TBLPROPERTIES ('format-version'='2', 'write.parquet.compression-codec'='zstd');

-- @name DDL gold_features: MR2 temporal features (dates <= t) and 7-day labels ((t, t+7]); label NULL = censored
CREATE TABLE IF NOT EXISTS lakehouse.smart.gold_features (
  serial_number STRING, obs_date DATE, model STRING, history_days INT, obs_count_7d INT, days_since_prev_obs INT,
  smart_5_raw_last BIGINT, smart_5_raw_missing INT, smart_5_raw_mean7 DOUBLE, smart_5_raw_diff7 BIGINT,
  smart_9_raw_last BIGINT, smart_9_raw_missing INT, smart_9_raw_mean7 DOUBLE, smart_9_raw_diff7 BIGINT,
  smart_187_raw_last BIGINT, smart_187_raw_missing INT, smart_187_raw_mean7 DOUBLE, smart_187_raw_diff7 BIGINT,
  smart_188_raw_last BIGINT, smart_188_raw_missing INT, smart_188_raw_mean7 DOUBLE, smart_188_raw_diff7 BIGINT,
  smart_194_raw_last BIGINT, smart_194_raw_missing INT, smart_194_raw_mean7 DOUBLE, smart_194_raw_diff7 BIGINT,
  smart_197_raw_last BIGINT, smart_197_raw_missing INT, smart_197_raw_mean7 DOUBLE, smart_197_raw_diff7 BIGINT,
  smart_198_raw_last BIGINT, smart_198_raw_missing INT, smart_198_raw_mean7 DOUBLE, smart_198_raw_diff7 BIGINT,
  label INT, label_status STRING,
  dataset_id STRING, mr2_run_id STRING, ingested_at TIMESTAMP)
USING iceberg
PARTITIONED BY (months(obs_date))
TBLPROPERTIES ('format-version'='2', 'write.parquet.compression-codec'='zstd');

-- @name tables in the catalog
-- @show
SHOW TABLES IN lakehouse.smart;
