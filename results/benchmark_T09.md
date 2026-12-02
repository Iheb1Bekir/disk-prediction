# T09 - small vs enlarged dataset (measured on the same single-host cluster)

| Measure | dev-20261202T204750Z | full-20261202T202443Z | ratio |
|---|---:|---:|---:|
| Daily files | 42 | 90 | 2.14 |
| Input rows | 176,162 | 3,741,472 | 21.24 |
| Input MB (raw CSV subset) | 73.0 | 1,547.1 | 21.19 |
| Disks | 4,205 | 41,756 | 9.93 |
| Failed disks | 11 | 264 | 24.00 |
| MR1 wall time (s) | 45.5 | 123.9 | 2.72 |
| MR1 map tasks | 42 | 90 | 2.14 |
| MR1 reduce tasks | 4 | 4 | 1.00 |
| MR1 killed attempts (speculative) | 0 | 0 |  |
| MR1 map time all tasks (s) | 127 | 376 | 2.96 |
| MR1 reduce time all tasks (s) | 11 | 84 | 7.64 |
| MR1 shuffle MB | 14.2 | 302.9 | 21.33 |
| MR1 HDFS written MB | 17.8 | 370.8 | 20.83 |
| MR2 wall time (s) | 24.1 | 73.6 | 3.05 |
| MR2 map tasks | 4 | 4 | 1.00 |
| MR2 reduce tasks | 4 | 4 | 1.00 |
| MR2 killed attempts (speculative) | 0 | 0 |  |
| MR2 map time all tasks (s) | 9 | 60 | 6.67 |
| MR2 reduce time all tasks (s) | 12 | 64 | 5.33 |
| MR2 shuffle MB | 14.2 | 302.9 | 21.33 |
| MR2 HDFS written MB | 27.8 | 585.5 | 21.06 |
| MR2 feature rows | 176,151 | 3,741,208 | 21.24 |
| MR2 labeled rows | 146,815 | 3,450,914 | 23.51 |
| Stage 4/8 wall time (s) | 66 | 146 | 2.21 |
| Stage 5/8 wall time (s) | 43 | 93 | 2.16 |
| Stage 6/8 wall time (s) | 28 | 70 | 2.50 |
| Stage 7/8 wall time (s) | 7 | 101 | 14.43 |

Ratios are reported as measured. All daemons and tasks share one Docker host, so no speed-up is claimed: a larger input mostly increases map work and shuffle volume, while fixed costs (job submission, container start-up, Spark session, Iceberg commits) dominate the small run.
