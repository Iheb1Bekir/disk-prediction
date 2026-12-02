-- P01 gold load from MR2 features (HDFS staging).
-- @name view over MR2 features (explicit schema, FAILFAST)
CREATE OR REPLACE TEMPORARY VIEW mr2_features (
  serial_number STRING, obs_date DATE, model STRING, history_days INT, obs_count_7d INT, days_since_prev_obs INT,
  smart_5_raw_last BIGINT, smart_5_raw_missing INT, smart_5_raw_mean7 DOUBLE, smart_5_raw_diff7 BIGINT,
  smart_9_raw_last BIGINT, smart_9_raw_missing INT, smart_9_raw_mean7 DOUBLE, smart_9_raw_diff7 BIGINT,
  smart_187_raw_last BIGINT, smart_187_raw_missing INT, smart_187_raw_mean7 DOUBLE, smart_187_raw_diff7 BIGINT,
  smart_188_raw_last BIGINT, smart_188_raw_missing INT, smart_188_raw_mean7 DOUBLE, smart_188_raw_diff7 BIGINT,
  smart_194_raw_last BIGINT, smart_194_raw_missing INT, smart_194_raw_mean7 DOUBLE, smart_194_raw_diff7 BIGINT,
  smart_197_raw_last BIGINT, smart_197_raw_missing INT, smart_197_raw_mean7 DOUBLE, smart_197_raw_diff7 BIGINT,
  smart_198_raw_last BIGINT, smart_198_raw_missing INT, smart_198_raw_mean7 DOUBLE, smart_198_raw_diff7 BIGINT,
  label INT, label_status STRING)
USING csv OPTIONS (path '${mr2_dir}/features', header 'false', mode 'FAILFAST', dateFormat 'yyyy-MM-dd');

-- @name idempotent re-run: remove rows previously loaded for this run id
DELETE FROM lakehouse.smart.gold_features WHERE mr2_run_id = '${run_id}';

-- @name gold_features load
INSERT INTO lakehouse.smart.gold_features
SELECT *, '${dataset_id}', '${run_id}', current_timestamp() FROM mr2_features;

-- @name gold rows of this run = MR2 FEATURE_ROWS counter
-- @show
-- @assert int(row['n']) == int(v['expected_gold_rows'])
SELECT count(*) AS n FROM lakehouse.smart.gold_features WHERE mr2_run_id = '${run_id}';
