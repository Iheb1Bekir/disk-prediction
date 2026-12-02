# Run full-20261202T202443Z - measured summary

| Stage | Seconds |
|---|---:|
| 1/8 Environment, versions and Hadoop/YARN availability | 7 |
| 2/8 Dataset download, integrity, schema audit and deterministic selection | 612 |
| 3/8 HDFS zones and immutable raw load | 172 |
| 4/8 MR1 - SMART profiling and validation (Java MapReduce on YARN) | 146 |
| 5/8 MR2 - temporal features and 7-day failure labels (Java MapReduce on YARN) | 93 |
| 6/8 Iceberg lakehouse - silver/gold tables via Spark SQL (integration only) | 70 |
| 7/8 Machine learning - baseline + RandomForest, chronological split with 7-day purge | 101 |
| 8/8 Risk ranking with the reloaded model + evidence summary | 3 |

Dataset `bb2025q1_full`: 90 daily files, 3,741,472 rows, 1,547.1 MB, 41,756 disks, 264 failed disks; models ST8000NM0055, ST12000NM0008, ST8000DM002.

**MR1** job_1796242945452_0001: 123.9 s, 90 map / 4 reduce tasks, HDFS read 1,547.9 MB, written 370.8 MB.

| Counter | Value |
|---|---:|
| INPUT_LINES | 3,741,562 |
| HEADER_LINES | 90 |
| VALID_RECORDS | 3,741,472 |
| REJECTED_RECORDS | 0 |
| FILTERED_OUT_OF_SCOPE_MODEL | 0 |
| CAPACITY_UNKNOWN | 0 |
| CLEANED_RECORDS | 3,741,472 |
| DUPLICATE_GROUPS | 0 |
| DUPLICATE_RECORDS_DROPPED | 0 |
| DUPLICATE_CONFLICTS | 0 |
| DISKS | 41,756 |
| DISKS_FAILED | 264 |
| DISKS_DISAPPEARED | 54 |
| DISKS_ACTIVE_AT_END | 41,438 |
| DISKS_MODEL_CHANGE | 0 |
| ORDER_VIOLATIONS | 0 |
| *MR1 missing values in valid records* | |
| smart_187_raw | 3 |
| smart_188_raw | 3 |
| smart_194_raw | 3 |
| smart_197_raw | 3 |
| smart_198_raw | 3 |
| smart_5_raw | 3 |
| smart_9_raw | 3 |
| *MR1 records per reducer* | |
| reducer-000 | 933,182 |
| reducer-001 | 926,675 |
| reducer-002 | 940,451 |
| reducer-003 | 941,164 |

**MR2** job_1796242945452_0002: 73.6 s, 4 map / 4 reduce tasks, HDFS read 361.4 MB, written 585.5 MB.

| Counter | Value |
|---|---:|
| INPUT_RECORDS | 3,741,472 |
| BAD_INPUT_LINES | 0 |
| FEATURE_ROWS | 3,741,208 |
| LABELED_ROWS | 3,450,914 |
| DISKS | 41,756 |
| DISKS_FAILED | 264 |
| DISKS_DISAPPEARED | 54 |
| DISKS_ACTIVE_AT_END | 41,438 |
| DUPLICATE_DATES | 0 |
| ORDER_VIOLATIONS | 0 |
| *MR2 label status* | |
| CENSORED_END_OF_PERIOD | 290,294 |
| EXCLUDED_FAILURE_DAY | 264 |
| NEGATIVE | 3,449,345 |
| POSITIVE | 1,569 |

Iceberg: batch2_rows=1286490, exported_rows=3741208, gold_snapshot=5705095615438639037, rows_after_batch1=2454982, snap_batch1=2264501616598244424

| Model | Split | n | positives | precision | recall | F1 | false alarm rate | PR-AUC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_majority | validation | 581,427 | 359 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0006 |
| baseline_majority | test | 580,956 | 303 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0005 |
| random_forest | validation | 581,427 | 359 | 0.1870 | 0.2396 | 0.2100 | 0.0006 | 0.0778 |
| random_forest | test | 580,956 | 303 | 0.1517 | 0.2013 | 0.1730 | 0.0006 | 0.1076 |
