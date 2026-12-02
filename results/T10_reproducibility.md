# T10 - reproducibility check

* A = `results/runs/full-20261202T200850Z`
* B = `results/runs/full-20261202T202443Z`

| Check | A | B | Identical |
|---|---:|---:|:---:|
| raw daily files, SHA-256 of each file | 90 files | 90 files | yes |
| source archive SHA-256 | 7a230565f72fdb3882c05fdcfab361c801e9a545ba18543899fc7618174171ec | 7a230565f72fdb3882c05fdcfab361c801e9a545ba18543899fc7618174171ec | yes |
| selected models | ST8000NM0055, ST12000NM0008, ST8000DM002 | ST8000NM0055, ST12000NM0008, ST8000DM002 | yes |
| dataset rows | 3,741,472 | 3,741,472 | yes |
| dataset bytes | 1,547,105,532 | 1,547,105,532 | yes |
| dataset disks | 41,756 | 41,756 | yes |
| dataset failure_rows | 264 | 264 | yes |
| dataset failed_disks | 264 | 264 | yes |
| MR1 CLEANED_RECORDS | 3,741,472 | 3,741,472 | yes |
| MR1 DISKS | 41,756 | 41,756 | yes |
| MR1 DISKS_ACTIVE_AT_END | 41,438 | 41,438 | yes |
| MR1 DISKS_DISAPPEARED | 54 | 54 | yes |
| MR1 DISKS_FAILED | 264 | 264 | yes |
| MR1 HEADER_LINES | 90 | 90 | yes |
| MR1 INPUT_LINES | 3,741,562 | 3,741,562 | yes |
| MR1 VALID_RECORDS | 3,741,472 | 3,741,472 | yes |
| MR1 missing values in valid records / smart_187_raw | 3 | 3 | yes |
| MR1 missing values in valid records / smart_188_raw | 3 | 3 | yes |
| MR1 missing values in valid records / smart_194_raw | 3 | 3 | yes |
| MR1 missing values in valid records / smart_197_raw | 3 | 3 | yes |
| MR1 missing values in valid records / smart_198_raw | 3 | 3 | yes |
| MR1 missing values in valid records / smart_5_raw | 3 | 3 | yes |
| MR1 missing values in valid records / smart_9_raw | 3 | 3 | yes |
| MR1 records per reducer / reducer-000 | 933,182 | 933,182 | yes |
| MR1 records per reducer / reducer-001 | 926,675 | 926,675 | yes |
| MR1 records per reducer / reducer-002 | 940,451 | 940,451 | yes |
| MR1 records per reducer / reducer-003 | 941,164 | 941,164 | yes |
| MR2 DISKS | 41,756 | 41,756 | yes |
| MR2 DISKS_ACTIVE_AT_END | 41,438 | 41,438 | yes |
| MR2 DISKS_DISAPPEARED | 54 | 54 | yes |
| MR2 DISKS_FAILED | 264 | 264 | yes |
| MR2 FEATURE_ROWS | 3,741,208 | 3,741,208 | yes |
| MR2 INPUT_RECORDS | 3,741,472 | 3,741,472 | yes |
| MR2 LABELED_ROWS | 3,450,914 | 3,450,914 | yes |
| MR2 label status / CENSORED_END_OF_PERIOD | 290,294 | 290,294 | yes |
| MR2 label status / EXCLUDED_FAILURE_DAY | 264 | 264 | yes |
| MR2 label status / NEGATIVE | 3,449,345 | 3,449,345 | yes |
| MR2 label status / POSITIVE | 1,569 | 1,569 | yes |
| label audit CENSORED_END_OF_PERIOD | 290,294 | 290,294 | yes |
| label audit CENSORED_NO_FOLLOW_UP | 0 | 0 | yes |
| label audit EXCLUDED_AFTER_FAILURE | 0 | 0 | yes |
| label audit EXCLUDED_FAILURE_DAY | 264 | 264 | yes |
| label audit NEGATIVE | 3,449,345 | 3,449,345 | yes |
| label audit POSITIVE | 1,569 | 1,569 | yes |
| Iceberg expected_silver_rows | 3741472 | 3741472 | yes |
| Iceberg expected_gold_rows | 3741208 | 3741208 | yes |
| Iceberg expected_disks | 41756 | 41756 | yes |
| Iceberg batch2_rows | 1286490 | 1286490 | yes |
| Iceberg exported_rows | 3741208 | 3741208 | yes |
| ML test pr_auc (ML configuration differs) | 0.131332 | 0.107649 | no (expected) |
| ML test precision (ML configuration differs) | 0.153005 | 0.151741 | no (expected) |
| ML test recall (ML configuration differs) | 0.184818 | 0.20132 | no (expected) |
| ML test f1 (ML configuration differs) | 0.167414 | 0.17305 | no (expected) |
| ML test false_alarm_rate (ML configuration differs) | 0.000534 | 0.000587 | no (expected) |
| ML stage repeated on the same gold export: metrics.json identical (floats within 1e-9 relative) | pipeline training | second training | yes |

Data-level checks: 50, differences: 0.
