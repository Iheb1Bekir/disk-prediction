# P01 — Predictive monitoring of hard-drive failures: technical report

SMART measurements · Hadoop MapReduce · Apache Iceberg Lakehouse · classical ML
ISIMa Mahdia — Mastère 1 IA & DS — Big Data.

All figures below were **measured** on the runs stored in [`results/`](../results/) unless they are explicitly
marked as *PDF reference*. Reference run: `full-20261202T202443Z` (whole quarter, rebuilt from a clean environment);
small run: `dev-20261202T204750Z`. Machine: one Windows 11 host, Docker Desktop VM with 16 CPUs and 7.6 GiB RAM.

## 1. Need and scope

Backblaze publishes one CSV line per disk and per day with SMART counters and a `failure` flag. The goal is a
reproducible batch chain that keeps the raw files immutable, validates and profiles them with a first MapReduce job,
builds past-only temporal variables and 7-day labels with a second one, materialises the prepared and analytical
data as Iceberg tables, and trains/evaluates a classical classifier that ranks disks by short-term risk. The output
is a pedagogical experiment, not an operational alerting system (out of scope per the PDF: streaming, real-time
prediction, deep learning, cloud, high availability).

## 2. Data

### 2.1 Source and measured audit

| Item | Value |
|---|---|
| Source | Backblaze Drive Stats — `data_Q1_2025.zip` (https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data) |
| *PDF reference* | 90 daily CSV files, ≈ 1.02 GB archive, ≈ 10.89 GB decompressed (figures published by Backblaze) |
| Measured archive | 1,020,483,699 bytes, SHA-256 `7a230565f72fdb3882c05fdcfab361c801e9a545ba18543899fc7618174171ec` |
| Measured content | 90 daily CSV members (2025-01-01 … 2025-03-31), 10,891,076,206 bytes decompressed (zip directory), CRC-32 checked on full read |
| Rows / columns | 27,799,986 data rows, 197 columns, **one** header signature for the 90 files |
| Quality (whole quarter) | 0 rows with a wrong field count, 0 BOM, 0 quoted fields, 0 non-UTF-8 model names, 0 dates different from the file date |
| Models | 76 distinct models |

Evidence: `results/dataset/*_manifest.json` (`schema_audit`, `selection.model_audit`).

### 2.2 Attribute availability decides the model family

The seven attributes of the PDF (5, 9, 187, 188, 194, 197, 198, raw values) are not reported by every vendor. The
audit measured the non-null share of each attribute per model over the quarter:

| Model (top failures) | Drives day 1 | Rows | Failures | Availability of 187 / 188 | Eligible |
|---|---:|---:|---:|---|:---:|
| TOSHIBA MG07ACA14TA | 37,703 | 3,385,931 | 133 | 0 % / 0 % | no |
| HGST HUH721212ALN604 | 10,192 | 911,546 | 124 | 0 % / 0 % | no |
| **ST8000NM0055** | 13,532 | 1,212,798 | 109 | 100 % / 100 % | **yes** |
| **ST12000NM0008** | 19,033 | 1,714,395 | 104 | 99.9998 % / 99.9998 % | **yes** |
| TOSHIBA MG08ACA16TA | 40,129 | 3,616,128 | 94 | 0 % / 0 % | no |
| HGST HUH721212ALE604 | 13,312 | 1,197,864 | 93 | 0 % / 0 % | no |
| WDC WUH722222ALE6L4 | 30,001 | 2,870,372 | 56 | 0 % / 0 % | no |
| **ST8000DM002** | 9,077 | 814,279 | 51 | 100 % / 100 % | **yes** |

SMART 187 (reported uncorrectable errors) and 188 (command timeouts) are Seagate-specific: comparing vendors on the
same seven attributes would mix "not reported" with "zero". The selection rule
([config/selection.json](../config/selection.json)) therefore keeps models with ≥ 2,000 drives on the first day and
≥ 99 % non-null values for every attribute, and takes the three eligible models with the most failures.

### 2.3 Deterministic subsets

| Profile | Period | Disks kept | Files | Rows | Size | Disks | Failed disks | Failure rows / rows |
|---|---|---|---:|---:|---:|---:|---:|---:|
| dev | 2025-01-01 … 2025-02-11 | first 8 bytes of SHA-256(`P01-2025Q1:` + serial) / 2⁶⁴ < 0.10 | 42 | 176,162 | 73.0 MB | 4,205 | 11 | 6.2 × 10⁻⁵ |
| full | 2025-01-01 … 2025-03-31 | all disks of the 3 models | 90 | 3,741,472 | 1,547.1 MB | 41,756 | 264 | 7.1 × 10⁻⁵ |

The preparation script copies the **original CSV lines byte for byte** (original header included) into one file per
day, records the SHA-256 of every file in `_MANIFEST.json`, and reuses a subset only if the archive hash, the
configuration hash, the script hash and every file hash still match. The full quarter was kept as the demonstration
volume: 264 failures give 1,569 positive examples, enough for a chronological train/validation/test split (§7).

## 3. Architecture

### 3.1 Workflow

```mermaid
flowchart LR
  A["Backblaze data_Q1_2025.zip<br/>SHA-256 recorded"] -->|"prepare_dataset.py<br/>audit + selection + manifest"| B["data/raw/bb2025q1_full<br/>90 daily CSV (original lines)"]
  B -->|"put, chmod a-w, snapshot,<br/>SHA-256 re-read via WebHDFS"| C[("HDFS /p01/raw")]
  C -->|"MR1 JAR on YARN"| D[("HDFS /p01/staging/mr1/run<br/>cleaned · profiles · rejected")]
  D -->|"MR2 JAR on YARN"| E[("HDFS /p01/staging/mr2/run<br/>features · quality")]
  D -->|"Spark SQL INSERT"| F[["Iceberg silver_observations<br/>+ silver_disk_profiles"]]
  E -->|"Spark SQL INSERT"| G[["Iceberg gold_features"]]
  G -->|"VERSION AS OF snapshot<br/>Parquet export"| H["scikit-learn<br/>baseline + RandomForest"]
  H --> I["metrics · figures · model.joblib<br/>Top-N risk ranking"]
```

### 3.2 Deployment

```mermaid
flowchart TB
  subgraph host["Docker host (single machine)"]
    subgraph cluster["Hadoop 3.3.6 pseudo-distributed cluster (Java 8)"]
      NN["namenode :9870"] --- DN["datanode (replication 1)"]
      RM["resourcemanager :8088"] --- NM["nodemanager (4.6 GB, 8 vcores)"]
    end
    BU["builder: Maven 3.9.9 + JDK 11<br/>mvn package (JUnit) -> 2 JARs"]
    WB["workbench p01-workbench:1.0<br/>Hadoop client · Spark 3.5.5 local + Iceberg 1.8.1 · Python 3.8 ML<br/>scripts/pipeline.sh"]
  end
  BU -->|"mapreduce/target/*.jar"| WB
  WB -->|"hdfs dfs / WebHDFS"| NN
  WB -->|"yarn jar MR1, MR2"| RM
  WB -->|"Iceberg Hadoop catalog files"| NN
```

One command (`docker compose run --rm --build pipeline`) starts the cluster, runs the builder (compilation + 12
JUnit tests; the pipeline does not start if a test fails) and executes the 8 stages of
[scripts/pipeline.sh](../scripts/pipeline.sh). Every stage prints a banner, its real output and its duration; the
first failing command stops the run with its exit code.

### 3.3 Lakehouse zones

| Zone | Location | Content | Format | Written by |
|---|---|---|---|---|
| Raw (bronze) | `hdfs:///p01/raw/<dataset_id>` | original CSV lines, read-only, HDFS snapshot | CSV | `hdfs_load_raw.sh` |
| MapReduce transit | `/p01/staging/mr1/<run>`, `/p01/staging/mr2/<run>` | outputs versioned by run id, never overwritten silently | CSV / TSV + `_HEADER.*`, `_COUNTERS.json`, `_SUMMARY.json` | MR1, MR2 |
| Silver | `lakehouse.smart.silver_observations`, `silver_disk_profiles` | normalised daily observations with quality columns; disk profiles | Iceberg v2, Parquet zstd, `months(obs_date)` | Spark SQL |
| Gold | `lakehouse.smart.gold_features` | past-only variables + 7-day label and status | Iceberg v2, Parquet zstd, `months(obs_date)` | Spark SQL |
| Consumption | `data/ml/<run>/gold_export`, `artifacts/ml/<run>`, `results/runs/<run>/ml` | export of a pinned snapshot, model, metrics, ranking | Parquet, joblib, CSV/MD/PNG | `train.py`, `predict.py` |

Catalog: Iceberg **Hadoop catalog** `lakehouse` whose warehouse is `hdfs://namenode:8020/p01/warehouse` — no extra
catalog service is needed; table metadata (JSON + Avro manifests) lives next to the data in HDFS.

### 3.4 Why a Lakehouse rather than Lambda or Kappa

| Criterion | Lambda | Kappa | Lakehouse (retained) |
|---|---|---|---|
| Primary need | batch + low latency | stream processing and replay | keep and exploit history |
| Data at hand | daily snapshots: no fast path needed | no native stream | historical CSV, batch transformations |
| Place of MapReduce | batch layer only | unnatural as a stream engine | batch preparation at the core |
| Complexity | two code paths to keep consistent | streaming infrastructure and replay | catalog/tables + ingestion |
| What this project uses | — | — | immutable raw zone, run-versioned MR outputs, ACID tables with snapshots, time travel, metadata queries |

The data arrive once per day and the question is retrospective (7-day horizon), so a low-latency layer would add a
second code path without a use. The Lakehouse adds what a folder of CSV files lacks: a schema enforced at write
time, atomic commits, snapshot history (used here to prove an append and to pin the ML export) and queryable
metadata.

## 4. MR1 — SMART profiling and validation (Java MapReduce)

### 4.1 Design

```mermaid
flowchart LR
  subgraph MAP["Mr1Mapper (one split per daily file)"]
    L["raw line"] --> P{"RawRecordParser<br/>columns resolved by header name"}
    P -->|invalid| R["rejected TSV: reason, file, offset, detail, record"]
    P -->|model not selected| X["counter FILTERED_OUT_OF_SCOPE_MODEL"]
    P -->|valid| K["key DiskDayKey(serial, epochDay)<br/>value ObservationWritable (presence bitmask)"]
  end
  K -->|"partition: hash(serial) · sort: serial, day · group: serial"| RED
  subgraph RED["Mr1Reducer (one call per disk, days in ascending order)"]
    D["same-day records -> DuplicateResolver"] --> C["cleaned CSV"]
    D --> J["rejected DUPLICATE_SERIAL_DATE"]
    D --> PR["DiskProfile -> profiles CSV"]
  end
```

* **Validation** (mapper, in this order): required columns present in the header, empty line, field count, serial,
  date (strict `yyyy-MM-dd`), study period, date equal to the file date, model, model in scope, `failure` ∈ {0,1},
  capacity (≤ 0 or empty → NULL), SMART values (empty or absent column → **NULL, never 0**; non-numeric → rejected).
  Every rejected line goes to `rejected/` with its reason, file and byte offset, and to a counter per reason.
* **Secondary sort**: composite key (serial, day) with a raw-byte sort comparator; the partitioner and the grouping
  comparator only use the serial, so one `reduce()` call sees all days of one disk in chronological order — the
  reducer verifies it (counter `ORDER_VIOLATIONS`, job exit code 3 if > 0).
* **Duplicate rule** (same serial and date): keep the record with the fewest missing attributes, then the smallest
  (source file, byte offset); `failure` = max over the duplicates; the others are written to `rejected/` as
  `DUPLICATE_SERIAL_DATE`. The rule does not depend on input order (unit test T02).
* **Profiles**: per disk — first/last date, observations, span, coverage, gaps, duplicates, failure date, records
  after failure, end status (`FAILED`, `ACTIVE_AT_END`, `DISAPPEARED`), and per attribute missing rate/min/max/mean.
* No combiner (the reducer needs every record); outputs written with `MultipleOutputs` + `LazyOutputFormat`.

### 4.2 Input/output formats

| Output | Format (header in `_HEADER.*`) |
|---|---|
| `cleaned/part-r-*` | `serial_number,obs_date,model,capacity_bytes,failure,smart_5_raw,smart_9_raw,smart_187_raw,smart_188_raw,smart_194_raw,smart_197_raw,smart_198_raw,missing_attr_count,dup_count,source_file,source_offset` |
| `profiles/part-r-*` | `serial_number,model,models_seen,first_date,last_date,n_obs,span_days,coverage,gap_days,max_gap_days,duplicates_dropped,failure,failure_date,obs_after_failure,end_status` + per attribute `_missing_rate,_min,_max,_mean` |
| `rejected/part-[mr]-*` | TSV `reason, source_file, source_offset, detail, record` |
| `_COUNTERS.json` | all framework + application counters and run metadata |

### 4.3 Measured results (full run)

| Measure | Value |
|---|---:|
| Map / reduce tasks | 90 / 4 (one split per daily file) |
| Job duration | 123.9 s |
| Input lines (incl. 90 headers) | 3,741,562 |
| Valid = cleaned records | 3,741,472 |
| Rejected records | **0** |
| Duplicate (serial, date) groups | **0** |
| Valid rows with missing attributes | 3 rows, all 7 attributes NULL (kept, NULL in silver — never replaced by 0) |
| Disks: FAILED / ACTIVE_AT_END / DISAPPEARED | 264 / 41,438 / 54 |
| Records per reducer | 926,675 … 941,164 (balanced within 1.6 %) |
| Shuffle | 302.9 MB |
| Outputs | cleaned 361.4 MB, profiles 9.5 MB, rejected 47 bytes (header only) |

The selected Backblaze subset is clean, so the rejection paths are not exercised by real data. They are exercised
twice with the JUnit fixture (absent `smart_187_raw` column, malformed lines, invalid dates/values, out-of-period
and out-of-scope records, a duplicate): by the local-runner job test, **and on the real YARN cluster** by
[scripts/quality_demo_yarn.sh](../scripts/quality_demo_yarn.sh)
([results/quality_demo_yarn.txt](../results/quality_demo_yarn.txt)): 9 rejected lines with the expected reasons, the
day without the `smart_187_raw` column kept with an empty field and `missing_attr_count = 1`, the duplicate resolved
with `dup_count = 2`, and the six profiles **identical** to the hand-computed reference (T03).

## 5. MR2 — temporal variables and 7-day labels (Java MapReduce)

MR2 reads `mr1/<run>/cleaned` (after checking that its header is exactly MR1's), re-uses the same composite key and
secondary sort, and processes each disk's series in date order.

### 5.1 Variables (computed at date t from the prefix of observations dated ≤ t only)

| Variable | Definition |
|---|---|
| `history_days` | t − first observation of the disk in the extracted period |
| `obs_count_7d` | observed days in the calendar window [t−6, t] (missing dates shrink it) |
| `days_since_prev_obs` | t − previous observed day |
| `a_last` | last non-null value of attribute a at or before t |
| `a_missing` | 1 if a is NULL at t |
| `a_mean7` | mean of the non-null values of a dated in [t−6, t] |
| `a_diff7` | `a_last(t)` − last non-null value dated ≤ t−7 (NULL if none) |

for the 7 attributes → 31 variables. `FeatureCalculator.compute` receives `series.subList(0, i+1)` and refuses a
history whose last date is not t (unit test), so a date after t cannot enter a variable by construction.

### 5.2 Labels (horizon H = 7 days, F = declared failure date, `failure` is never an input)

| Case | Status | Label |
|---|---|---|
| t = F | `EXCLUDED_FAILURE_DAY` (row not written) | — |
| t > F | `EXCLUDED_AFTER_FAILURE` (row not written) | — |
| t + H > end of period | `CENSORED_END_OF_PERIOD` | NULL |
| 0 < F − t ≤ H | `POSITIVE` | 1 |
| last observation < t + H (no failure) | `CENSORED_NO_FOLLOW_UP` | NULL |
| otherwise (observed at/after t + H, no failure in (t, t+H]) | `NEGATIVE` | 0 |

A declared failure is the last record of a disk, so being observed at or after t + H proves that no failure occurred
in (t, t + H] even if a daily file misses the disk on some intermediate day.

### 5.3 Measured results (full run)

| Measure | Value |
|---|---:|
| Map / reduce tasks, duration | 4 / 4, 73.6 s |
| Feature rows (= cleaned − 264 failure days) | 3,741,208 |
| POSITIVE | 1,569 rows on 261 disks |
| NEGATIVE | 3,449,345 |
| CENSORED_END_OF_PERIOD | 290,294 |
| CENSORED_NO_FOLLOW_UP | 0 |
| EXCLUDED_FAILURE_DAY / AFTER_FAILURE | 264 / 0 |
| Outputs | features 582.5 MB, quality 3.1 MB |

Three failed disks have no positive row: each was observed only once, on 2025-01-01, which is also its failure day.
Trace of one failed disk (pseudonymised, `results/runs/full-…/lakehouse/04_validate.txt`): failure declared on
2025-01-14, no record on 2025-01-13; the six observed days 01-07 … 01-12 are positive and 01-06 (8 days before) is
negative — the gap does not shift the window. On the ten days listed before its failure this disk shows SMART
5/187/197/198 = 0 (a "silent" failure, see §7.4).

**Disappearing disks.** In the dev window (ending 2025-02-11) 9 disks looked "disappeared". Looked up in the full
quarter ([results/disappearance_check.txt](../results/disappearance_check.txt)): **7 came back** after gaps of up to
8 days and were active on 2025-03-31, and **2 failed later** (2025-02-21 and 2025-02-27). Treating a disappearance as
a failure would be wrong 7 times out of 9; treating it as "no failure" would be wrong twice — hence the censoring
(`CENSORED_NO_FOLLOW_UP`). In the full quarter the 54 "disappeared" disks were all last seen on 2025-03-30 (absent from
the last daily file only), so their rows fall in the end-of-period censoring.

## 6. Iceberg Lakehouse (Spark SQL used only for integration)

[lakehouse/sql/](../lakehouse/sql/) is executed statement by statement by
[lakehouse/run_sql.py](../lakehouse/run_sql.py); assertions written in SQL comments stop the run if they fail.

| Table | Columns | Partitioning |
|---|---|---|
| `silver_observations` | 16 MR1 columns + `dataset_id, mr1_run_id, ingest_batch, ingested_at` | `months(obs_date)` |
| `silver_disk_profiles` | 43 MR1 profile columns + `dataset_id, mr1_run_id, ingested_at` | — |
| `gold_features` | `serial_number, obs_date, model`, 31 variables, `label, label_status, dataset_id, mr2_run_id, ingested_at` | `months(obs_date)` |

All tables are Iceberg format v2, Parquet with zstd. Loading reads the MR outputs through temporary views with an
explicit schema and `mode FAILFAST` (a malformed MR line stops the load), deletes the rows of the same run id first
(idempotent re-run), then inserts.

Measured (full run, clean environment):

| Check | Result |
|---|---|
| Silver batch 1 (obs_date < 2025-03-01) | append snapshot `2264501616598244424`, 2,454,982 rows |
| Silver batch 2 (March) — **append** | snapshot `1444615843937703550`, operation `append`, `added-records` 1,286,490, parent = batch-1 snapshot ✔ |
| Time travel `VERSION AS OF 2264501616598244424` | 2,454,982 rows ✔ |
| Silver rows of the run = MR1 `CLEANED_RECORDS` | 3,741,472 ✔ |
| Profiles = MR1 `DISKS` | 41,756 ✔ |
| Gold rows = MR2 `FEATURE_ROWS` | 3,741,208 ✔ (3 data files, one per month, 24.3 MB vs 582.5 MB of MR2 CSV) |
| Keys never NULL, (serial, date) unique in silver | 0 NULL keys, 0 duplicates ✔ |
| ML export of gold snapshot `5705095615438639037` | 3,741,208 rows ✔ |

8 assertions, all passed; evidence in `results/runs/<run>/lakehouse/*.txt` (DDL, `DESCRIBE EXTENDED`, snapshots,
history, partitions, files, label audit per month and model, NULL shares per attribute and model, end status of the
disks) and `warehouse_metadata_files.txt` (Iceberg metadata files listed from HDFS).

## 7. Machine learning

### 7.1 Protocol ([ml/train.py](../ml/train.py), [ml/config.json](../ml/config.json))

* Input: Parquet export of a **pinned** gold snapshot (lineage recorded in `model_config.json`). The `failure` column
  is not in gold; the script refuses an export that contains it and asserts that no label/identifier is a feature.
* Rows: labeled rows only (3,450,914; 1,569 positives). Censored rows (290,294) are never used as negatives.
* Chronological split of the labeled dates with **7-day purges** (≥ horizon) between the parts:
  train 2025-01-01 … 02-10 (1,706,938 rows, 666 positives), validation 02-18 … 03-03 (581,427 / 359),
  test 03-11 … 03-24 (580,956 / 303).
* Training period only: median imputation + missing indicators and one-hot encoding of `model` (fitted in an
  sklearn `Pipeline`), and under-sampling of negatives (all positives + 25 % of negatives = 427,255 rows).
* Models: **baseline** `DummyClassifier(most_frequent)`; **RandomForest** (300 trees, depth 12, min 20 samples per
  leaf, `balanced_subsample`), chosen because SMART counters are zero-inflated and heavy-tailed (no scaling needed,
  threshold effects). One model, fixed parameters, no hyper-parameter search.
* Decision threshold: maximum F1 on the validation period (0.7730), applied unchanged to the test period.
* Inputs: 30 numeric variables + model. `history_days` is excluded by configuration: it counts days since the first
  observation *inside the extracted period*, so under a chronological split it encodes the calendar position (train
  0–40, test 69–83) rather than the disk age, which `smart_9_raw` (power-on hours) already gives. With it, the first
  full run obtained a test PR-AUC of 0.131; without it, 0.108 — inside the disk-bootstrap interval below, and the
  methodological reason prevails.

### 7.2 Results (test period, never seen during training or threshold choice)

| Model | Split | n | Positives | Precision | Recall | F1 | False-alarm rate | PR-AUC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline (majority) | validation | 581,427 | 359 | 0.000 | 0.000 | 0.000 | 0.0000 | 0.0006 |
| Baseline (majority) | test | 580,956 | 303 | 0.000 | 0.000 | 0.000 | 0.0000 | 0.0005 |
| RandomForest | validation | 581,427 | 359 | 0.187 | 0.240 | 0.210 | 0.00064 | 0.078 |
| RandomForest | test | 580,956 | 303 | 0.152 | 0.201 | 0.173 | 0.00059 | 0.108 |

Test confusion matrix: TN 580,312 · FP 341 · FN 242 · TP 61. ROC-AUC 0.903, precision among the 100 highest scores 0.30.
PR-AUC 95 % interval by resampling **disks** (200 resamples): 0.049 – 0.192. The baseline's PR-AUC equals the
prevalence (0.052 %); the forest's PR-AUC is about 200 times the prevalence, but at the chosen threshold only one
alert in 6.6 is followed by a failure within 7 days.

![PR curves](../results/runs/full-20261202T202443Z/ml/pr_curves.png)
![Feature importance](../results/runs/full-20261202T202443Z/ml/feature_importance.png)

| Test per model | Positives | Precision | Recall | PR-AUC |
|---|---:|---:|---:|---:|
| ST12000NM0008 | 120 | 0.175 | 0.325 | 0.236 |
| ST8000NM0055 | 121 | 0.124 | 0.165 | 0.065 |
| ST8000DM002 | 62 | 0.118 | 0.032 | 0.020 |

**Same-disk optimism.** 41,547 disks appear in both the training and the test periods. A complementary evaluation
trains on 70 % of the disks (hash split) and tests on the other 30 % in the same test period: PR-AUC 0.080, recall
0.110, precision 0.065 on 91 positives — lower than the 0.108 above, i.e. part of the result comes from having seen
the same disks earlier.

Impurity importance (not causal) is dominated by SMART 187 (`mean7`, `last`) and SMART 5 (reallocated sectors),
then power-on hours and the 7-day differences of 187 and 5.

### 7.3 Risk ranking

* Test period, last labeled day 2025-03-24 (outcome known): 4 of the 25 highest-scored disks fail within 7 days
  (`results/runs/full-…/ml/risk_ranking_test_lastday.csv`).
* Latest day 2025-03-31 (outcome unknown, `CENSORED_END_OF_PERIOD`): the model is **reloaded from disk** by
  [ml/predict.py](../ml/predict.py) and scores the 41,438 observations of the day; the Top-25 table lists the disk
  id (pseudonymised in the Markdown, serial in the CSV), the date, the score, the threshold flag and the SMART values,
  with the warning *experimental score — not a calibrated probability, not a maintenance decision*
  (`ml/risk_ranking_top25_2025-03-31.{csv,md}`).

### 7.4 Interpreted errors ([ml/error_analysis.py](../ml/error_analysis.py), `ml/error_analysis.md`)

"Signal" means at least one of SMART 5/187/197/198 > 0 on day t. (This step was added to stage 8 after the reference
run; stage 8 was then re-executed on the same run id, with the same saved model and gold export.)

* **Silent failures are invisible to these attributes**: the 15 positive rows without any error signal all received
  no alert (recall 0 %), against 21.2 % for positive rows with a signal.
* **Event level**: 19 of the 59 disks failing in the test period got at least one alert in their last 7 days
  (32.2 %); row-level recall (20.1 %) understates this because the 7 positive days of one failure are dependent.
* **False alarms**: 341 rows on 58 disks (≈ 24 alerts per day among ≈ 41,500 disks); 100 % of them carry an error
  signal — but 16.2 % of the non-alerted negative disk-days also carry one, so a non-zero counter is common and not
  specific.
  7 of the 58 alerted disks do fail later in the quarter, beyond the 7-day horizon: counted as false alarms by the
  protocol although they are early warnings.
* **Model ST8000DM002** is almost never detected (recall 3 %). It has the fewest positive rows of the three models
  (73 in January, 122 in February, against 186–268 for the others), so the forest is driven by the two other families;
  the cause was not investigated further, and a per-family model would need more failures.
* SMART raw values are vendor-encoded: Seagate's 188 packs 16-bit counters, e.g. the observed value 4,297,064,480 is
  `0x0001_0020_0020`. Values were kept raw, which trees tolerate but which limits interpretation.

## 8. Load and volume (T09)

[results/benchmark_T09.md](../results/benchmark_T09.md), same cluster, same configuration:

| Measure | dev | full | ratio |
|---|---:|---:|---:|
| Input rows / MB | 176,162 / 73.0 | 3,741,472 / 1,547.1 | 21.2 |
| MR1 wall time · map tasks · shuffle | 45.5 s · 42 · 14.2 MB | 123.9 s · 90 · 302.9 MB | 2.7 · 2.1 · 21.3 |
| MR1 cumulated map time | 127 s | 376 s | 3.0 |
| MR2 wall time · map tasks · HDFS written | 24.1 s · 4 · 27.8 MB | 73.6 s · 4 · 585.5 MB | 3.1 · 1.0 · 21.1 |
| Iceberg stage / ML stage | 28 s / 7 s | 70 s / 101 s | 2.5 / 14.4 |

21 × more data cost ≈ 3 × more MapReduce wall time on this host: the small run is dominated by fixed costs (job
submission, one container JVM per task, 42 tiny splits of 1.7 MB), and all containers share one machine, so no
speed-up is claimed. Maps were `rack-local`, not `data-local`, because the DataNode and the NodeManager are
different containers. Speculative execution was disabled: on one host a duplicate attempt only competes with the
original (the first full run, with speculation on, launched 1 extra reduce attempt in MR1 and 1 map + 1 reduce
attempt in MR2, all killed).
The 8 stages of the full run take ≈ 10 minutes when the subset is cached (`full-20261202T200850Z`, 576 s) and
≈ 20 minutes from a clean environment (1,204 s), of which 612 s re-extract the subset through the Windows bind mount.

## 9. Tests and validation

| Test | Procedure | Result | Evidence |
|---|---|---|---|
| T01 schema | file without `smart_187_raw`, malformed lines | column recognised absent → NULL, `missing_attr_count` 1; 9 rejects traced with reason | JUnit `CommonTest`, `Mr1Test`; YARN: `results/quality_demo_yarn.txt` |
| T02 duplicates | two records same disk/date, in both orders | complete record kept, `dup_count` 2, loser in `rejected/` | `Mr1Test`, YARN demo |
| T03 MR1 profiling | 6 disks vs hand-computed reference | identical (local runner and YARN) | `expected_profiles.csv`, YARN demo |
| T04 MR2 chronology | shuffled input over two files | windows built in date order, 0 order violation | `Mr2Test`; counters of every run |
| T05 anti-leakage | modify observations after t | variables ≤ t unchanged, only labels change; history after t refused | `Mr2Test` |
| T06 censoring | no 7 observable future days | `CENSORED_END_OF_PERIOD` / `CENSORED_NO_FOLLOW_UP`, label NULL | `Mr2Test`; label audit in gold |
| T07 Lakehouse | 3 Iceberg tables, loads, queries, append + metadata | 8 SQL assertions passed | `results/runs/*/lakehouse/` |
| T08 ML | chronological split with purges + baseline | metrics reproducible (§10), limits in §11 | `results/runs/*/ml/` |
| T09 load | dev vs full | times, volumes and tasks reported | `results/benchmark_T09.md` |
| T10 integration | rebuild from a clean environment | identical data results | `results/T10_reproducibility.md` |

The Maven build runs 12 JUnit tests (6 common, 2 MR1, 4 MR2) before every pipeline run.

## 10. Reproducibility (T10)

The HDFS volumes, the Maven cache, the JARs, the extracted subsets, the exports and the models were deleted
(`docker compose --profile pipeline down -v`), only the downloaded archive was kept; the single command rebuilt
everything (`full-20261202T202443Z`). Compared with the first full run (`full-20261202T200850Z`):

* the 90 extracted daily files have **identical SHA-256** (first extraction on Windows/Python 3.11, second in the
  Linux container/Python 3.8);
* all 50 data-level checks are identical: dataset totals, every MR1/MR2 application counter, records per reducer,
  label audit, Iceberg row counts and export size ([results/T10_reproducibility.md](../results/T10_reproducibility.md));
* the ML stage repeated on the same gold export gives the same metrics; the only difference found is the last bit
  of the threshold (…601 vs …602, parallel averaging of the trees), with identical confusion matrices;
* the ML metrics of the two full runs differ only because the `history_days` exclusion was introduced in between.

## 11. Limitations

* Single-host pseudo-cluster (replication 1, shared CPUs and memory); the measurements describe this setup only.
* The raw zone stores the deterministic subset of original lines, not the complete original files; the complete
  archive is kept outside HDFS with its SHA-256 and the manifest allows to re-derive the subset.
* One quarter and three Seagate models; 264 failures, 303 positive test rows from 59 disks: the metrics have wide
  intervals (PR-AUC 0.049–0.192) and positive rows of one disk are dependent.
* Labels follow the pedagogical protocol of the PDF: `failure = 1` is the last day of operation reported by
  Backblaze; failures without SMART warning cannot be anticipated with these attributes.
* Scores are not calibrated (training negatives under-sampled, class weights) and the threshold depends on the
  validation prevalence; the ranking is an experimental prioritisation, not a maintenance decision.
* Same disks in training and test (temporal split); the disk-disjoint check shows lower performance.
* Spark runs in local mode inside the workbench, only for Iceberg integration; the processing runs as MapReduce on YARN.
* The official Spark 3.5.5 image ships Python 3.8 (end of life); the ML libraries are pinned to the last releases
  supporting it (scikit-learn 1.3.2, pandas 2.0.3, numpy 1.24.4).

## 12. Reproduction

See [README.md](../README.md): `docker compose run --rm --build pipeline` (full) or with `PROFILE=dev`; per-stage
commands, HDFS/YARN/Iceberg/ML commands, the quality demo and the reproducibility check are listed there.
