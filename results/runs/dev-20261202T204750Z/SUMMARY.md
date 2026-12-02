# Run dev-20261202T204750Z - measured summary

| Stage | Seconds |
|---|---:|
| 1/8 Environment, versions and Hadoop/YARN availability | 7 |
| 2/8 Dataset download, integrity, schema audit and deterministic selection | 51 |
| 3/8 HDFS zones and immutable raw load | 30 |
| 4/8 MR1 - SMART profiling and validation (Java MapReduce on YARN) | 66 |
| 5/8 MR2 - temporal features and 7-day failure labels (Java MapReduce on YARN) | 43 |
| 6/8 Iceberg lakehouse - silver/gold tables via Spark SQL (integration only) | 28 |
| 7/8 Machine learning - baseline + RandomForest, chronological split with 7-day purge | 7 |
| 8/8 Risk ranking with the reloaded model + evidence summary | 2 |

Dataset `bb2025q1_dev`: 42 daily files, 176,162 rows, 73.0 MB, 4,205 disks, 11 failed disks; models ST8000NM0055, ST12000NM0008, ST8000DM002.

**MR1** job_1796242945452_0003: 45.5 s, 42 map / 4 reduce tasks, HDFS read 73.3 MB, written 17.8 MB.

| Counter | Value |
|---|---:|
| INPUT_LINES | 176,204 |
| HEADER_LINES | 42 |
| VALID_RECORDS | 176,162 |
| REJECTED_RECORDS | 0 |
| FILTERED_OUT_OF_SCOPE_MODEL | 0 |
| CAPACITY_UNKNOWN | 0 |
| CLEANED_RECORDS | 176,162 |
| DUPLICATE_GROUPS | 0 |
| DUPLICATE_RECORDS_DROPPED | 0 |
| DUPLICATE_CONFLICTS | 0 |
| DISKS | 4,205 |
| DISKS_FAILED | 11 |
| DISKS_DISAPPEARED | 9 |
| DISKS_ACTIVE_AT_END | 4,185 |
| DISKS_MODEL_CHANGE | 0 |
| ORDER_VIOLATIONS | 0 |
| *MR1 records per reducer* | |
| reducer-000 | 42,571 |
| reducer-001 | 44,009 |
| reducer-002 | 44,847 |
| reducer-003 | 44,735 |

**MR2** job_1796242945452_0004: 24.1 s, 4 map / 4 reduce tasks, HDFS read 16.8 MB, written 27.8 MB.

| Counter | Value |
|---|---:|
| INPUT_RECORDS | 176,162 |
| BAD_INPUT_LINES | 0 |
| FEATURE_ROWS | 176,151 |
| LABELED_ROWS | 146,815 |
| DISKS | 4,205 |
| DISKS_FAILED | 11 |
| DISKS_DISAPPEARED | 9 |
| DISKS_ACTIVE_AT_END | 4,185 |
| DUPLICATE_DATES | 0 |
| ORDER_VIOLATIONS | 0 |
| *MR2 label status* | |
| CENSORED_END_OF_PERIOD | 29,305 |
| CENSORED_NO_FOLLOW_UP | 31 |
| EXCLUDED_FAILURE_DAY | 11 |
| NEGATIVE | 146,752 |
| POSITIVE | 63 |

Iceberg: batch2_rows=46089, exported_rows=176151, gold_snapshot=6200753203973377924, rows_after_batch1=3871545, snap_batch1=921351437035815901

| Model | Split | n | positives | precision | recall | F1 | false alarm rate | PR-AUC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_majority | validation | 16,775 | 3 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0002 |
| baseline_majority | test | 16,754 | 18 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0011 |
| random_forest | validation | 16,775 | 3 | 0.0088 | 1.0000 | 0.0174 | 0.0202 | 0.0067 |
| random_forest | test | 16,754 | 18 | 0.0168 | 0.3333 | 0.0320 | 0.0210 | 0.0423 |
