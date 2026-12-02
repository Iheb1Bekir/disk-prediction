# P01 — Project Execution Plan

Predictive monitoring of hard-drive failures — SMART, Hadoop MapReduce, Lakehouse (ISIMa, M1 IA&DS, Big Data).
The PDF specification (`P01.pdf`) is authoritative; this plan freezes the technical decisions taken to satisfy it.

> Status 2026-12-02: implemented and executed end to end (dev and full profiles, clean-environment rebuild).
> Deviations decided during execution: no `p01.sh`/`trace_record.sh`/`.env` (the compose commands are enough; the
> pseudonymised trace is a query of `04_validate.sql`), `quality_demo_yarn.sh` and `verify_reproducibility.py` added,
> YARN memory 4608 MB and speculative execution disabled (single host), Python 3.8 ML stack (Spark image), and
> `history_days` excluded from the model inputs (calendar proxy). Results: [docs/REPORT.md](docs/REPORT.md).

## 0. Execution brief (optimized prompt derived from the PDF)

> Build a reproducible **batch** pipeline `Backblaze CSV → HDFS raw → MR1 (Java) → MR2 (Java) → Iceberg silver/gold (Spark SQL only) → scikit-learn baseline + one classical model → metrics + Top-N risk ranking`, on a small pseudo-distributed Hadoop 3.x cluster in Docker Compose, with one command.
> Work on a deterministic subset of 2025 Q1 (dev subset first, then the expanded subset), never modify sources, never treat missing as zero, never use `failure` as a feature, compute features only from dates `<= t`, label `y(t)` from `(t, t+7]` only, censor everything without complete follow-up, split chronologically with 7-day purges, fit preprocessing on train only, report precision/recall/F1/confusion/false-alarm rate/PR-AUC honestly.
> Prove every claim with real command output: HDFS listings, YARN application ids/logs, Hadoop counters, Iceberg DDL/queries/snapshots, ML metrics files.

## 1. Requirement → implementation map

| PDF item | Implementation | Evidence |
|---|---|---|
| F01 raw in HDFS, originals kept | `scripts/hdfs_load_raw.sh`: put subset + manifest, `chmod a-w`, HDFS snapshot, SHA-256 re-read check | `results/<run>/hdfs_raw_listing.txt` |
| F02 qualify/select data | `scripts/prepare_dataset.py` (audit all 90 files, deterministic rule, manifest) | `results/dataset/*.json` |
| F03 MR1 | `mapreduce/…/mr1` → `p01-mapreduce-1.0.0-mr1.jar` on YARN | counters JSON, YARN logs, cleaned/profiles/rejected |
| F04/F05 MR2 + 7-day labels | `mapreduce/…/mr2` → `…-mr2.jar` on YARN | features/quality, label audit summary |
| F06 Lakehouse | Iceberg 1.8.1 Hadoop catalog on HDFS, `lakehouse/sql/*.sql` via Spark SQL | DDL, queries, snapshots/history/files |
| F07/F08 ML | `ml/train.py` (Dummy baseline + RandomForest), `ml/predict.py` | metrics.json, confusion, PR curve, model.joblib |
| F09 display | matplotlib figures + Top-N CSV/Markdown | `results/<run>/ml/` |
| F10 reproduce | `docker compose run --rm --build pipeline` + README | `pipeline_summary.json` |
| T01–T06 | JUnit 5 unit tests + LocalJobRunner job tests (real shuffle/secondary sort) | `mvn test` report |
| T07 | SQL asserts in `lakehouse/sql/04_validate.sql` (append + metadata) | lakehouse evidence log |
| T08 | chronological split + purge asserted in `ml/train.py` | metrics.json `split` block |
| T09 | dev vs full runs: input bytes, duration, launched tasks | `results/benchmark_T09.md` |
| T10 | clean rebuild: `docker compose down -v` then the one command | README + logs |

## 2. Architecture (frozen versions)

| Component | Version | Role |
|---|---|---|
| Hadoop HDFS + YARN + MapReduce | 3.3.6 (`apache/hadoop:3.3.6`) | 1 NameNode, 1 DataNode, 1 ResourceManager, 1 NodeManager (pseudo-distributed, replication 1) |
| JDK / Maven | Temurin 11, Maven 3.9.9 (`maven:3.9.9-eclipse-temurin-11`), bytecode `--release 8` | build + unit tests |
| Spark SQL | 3.5.5 Scala 2.12 Java 11 (`apache/spark:3.5.5-…-java11-python3-ubuntu`) | integration only (load/DDL/query), local mode |
| Apache Iceberg | 1.8.1 `iceberg-spark-runtime-3.5_2.12`, **Hadoop catalog** `lakehouse` at `hdfs://namenode:8020/p01/warehouse` | silver/gold tables, no extra catalog service |
| Python ML | Python 3.8.10 (interpreter of the official Spark 3.5.5 image), scikit-learn 1.3.2, pandas 2.0.3, numpy 1.24.4, pyarrow 17.0.0 | baseline + RandomForest |

```
Backblaze zip (immutable, SHA-256) ─► prepare_dataset.py ─► HDFS /p01/raw/<dataset_id>/ (read-only + snapshot)
   ─► MR1 (YARN) ─► /p01/staging/mr1/<run_id>/{cleaned,profiles,rejected}
   ─► MR2 (YARN) ─► /p01/staging/mr2/<run_id>/{features,quality}
   ─► Spark SQL ─► Iceberg lakehouse.smart.{silver_observations, silver_disk_profiles, gold_features} (/p01/warehouse)
   ─► controlled export (Parquet, gold snapshot id recorded) ─► scikit-learn ─► metrics, model, Top-N ranking
```

## 3. Project structure (minimum)

```
docker-compose.yml                          # cluster + one-command pipeline
conf/hadoop/*.xml                           # single Hadoop config shared by all containers
docker/workbench/Dockerfile                 # Spark+Iceberg+Hadoop client+Python ML image
config/selection.json                       # period, attributes, model rule, profiles, seed
scripts/                                    # pipeline.sh, prepare_dataset.py, hdfs_*.sh, check_hadoop.sh, collect_evidence.py, quality_demo_yarn.sh, verify_reproducibility.py
mapreduce/                                  # Maven project: common/, mr1/, mr2/, tests + fixtures
lakehouse/                                  # run_sql.py (Spark SQL runner) + sql/*.sql
ml/                                         # train.py, predict.py, config.json
docs/REPORT.md                              # technical report + diagrams (measured results only)
results/                                    # small committed evidence; data/, logs/, artifacts/ are git-ignored
```

## 4. Implementation order

1. Plan, pinned versions, compose + Hadoop config; verify HDFS/YARN with real commands.
2. Dataset: download once, SHA-256, schema/model audit of all 90 files (streamed from the zip, never extracted), deterministic selection, manifests.
3. MR1 + tests (fixtures, hand-computed references) → run on YARN (dev subset).
4. MR2 + tests (ordering, gaps, windows, censoring, leakage, invariance) → run on YARN (dev subset).
5. Iceberg DDL/load/append/metadata queries + controlled export.
6. ML train/eval/predict.
7. Orchestrate all stages in `scripts/pipeline.sh`; run dev profile end-to-end, then full profile.
8. README, report, diagrams from measured outputs only.

## 5. Dataset selection strategy

- Source: `data_Q1_2025.zip` (official Backblaze URL, 1,020,483,699 bytes advertised by HTTP `Content-Length`); SHA-256 computed locally (Backblaze publishes no checksum).
- Pass 1 (audit): every daily file read as bytes from the zip: header/encoding check, schema signature, rows, per-model drives/failures/non-null rate of candidate attributes.
- Attributes (PDF §6.2 + command timeout): `smart_5_raw, smart_9_raw, smart_187_raw, smart_188_raw, smart_194_raw, smart_197_raw, smart_198_raw`.
- Model rule (deterministic): models with ≥ `min_drives` drives and every attribute available ≥ `min_attr_availability`; rank by observed failures desc, then name; keep the top `max_models` (compatible vendor family: same SMART semantics).
- Disk rule: profile `full` keeps all disks of the selected models (no sampling → real class prevalence); profile `dev` keeps disks with `sha256(seed:serial) < rate` on a shorter period.
- Pass 2 (extract): original lines copied **byte-for-byte** (header + selected rows) into one file per day; per-file SHA-256 and counts in `_MANIFEST.json`.

## 6. MapReduce designs

Common: key `DiskDayKey(serial: Text, epochDay: int)` with raw-byte sort comparator; `DiskPartitioner` (hash of serial only); `DiskGroupingComparator` (serial only) → **secondary sort**: one `reduce()` per disk, values in date order; value `ObservationWritable` (model, capacity, failure, nullable SMART longs + presence bitmask, source file/offset, dup count). No combiner (reducer logic is not associative). Output dirs are versioned by `run_id`; an existing output makes the driver exit `2` unless `--overwrite`.

**MR1 — SMART profiling & validation**: mapper reads each file's own header (schema-tolerant), validates encoding/field count/date/file-date/serial/model/failure/numbers, emits valid records, writes rejects (`rejected/`, TSV with reason + source link). Reducer: duplicate `(serial,date)` resolution (rule: fewest missing attributes, then smallest `(source_file, offset)`), order check, cleaned daily rows (`cleaned/`), disk profile (`profiles/`: span, coverage, gaps, duplicates, failure date, end status, per-attribute missing rate/min/max/mean). Counters: input/valid/rejected by reason/duplicates/missing per attribute/partition sizes.

**MR2 — temporal features & labels**: input `mr1/cleaned`; same key/sort. Reducer computes for each observed date `t` features from the prefix `dates <= t` only (`last`, `missing`, `mean7` over `[t-6,t]`, `diff7` vs last value `<= t-7`, plus `history_days`, `obs_count_7d`, `days_since_prev_obs`) and the label from `(t, t+7]` only: excluded if `t >= failure_date`; censored if `t+7 > period_end`; positive if `0 < failure_date - t <= 7`; censored if the disk is no longer observed at/after `t+7` (disappearance ≠ failure); else negative. Outputs `features/` (all rows, label null when censored/excluded) and `quality/` (per-disk coverage/censoring) + `_SUMMARY.json`.

## 7. Iceberg design

Catalog `lakehouse` (type `hadoop`, warehouse `hdfs://namenode:8020/p01/warehouse`), namespace `smart`, format v2, Parquet:
- `silver_observations` (validated daily rows + quality + lineage: dataset_id, mr1_run_id, ingest_batch), `PARTITIONED BY (months(obs_date))`.
- `silver_disk_profiles` (MR1 profiles).
- `gold_features` (MR2 features + `label`, `label_status`, lineage), `PARTITIONED BY (months(obs_date))`.
Append proof: silver loaded in two batches (before/after a cut-off date) → `snapshots`/`history`/`files` checked, time-travel count of snapshot 1 + batch 2 = current count (asserted). Re-runs are idempotent per `run_id` (`DELETE … WHERE run_id` then insert).

## 8. ML protocol

Input = controlled Parquet export of `gold_features` for the run (snapshot id recorded). Labeled dates split chronologically 60/20/20 with **7-day purge** gaps (train → purge → validation → purge → test). Features: SMART-derived + coverage + one-hot model; never serial/failure/label metadata. Train-only fitting of imputer (+ missing indicators); negative under-sampling on train only (seeded). Models: `DummyClassifier(most_frequent)` and `RandomForestClassifier` (heavy-tailed, zero-inflated counters, threshold effects; no scaling needed), fixed hyper-parameters, threshold chosen on validation (max F1). Metrics on validation and test: precision, recall, F1, confusion matrix, false-alarm rate, PR-AUC (if both classes), plus per-model breakdown; complementary disk-disjoint evaluation. Saved: model pipeline, preprocessor, config, metrics, predictions, Top-N ranking (disk, date, score, SMART values, warning).

## 9. Automation

`docker compose run --rm --build pipeline` → starts HDFS/YARN, builds + tests JARs (builder service), then `scripts/pipeline.sh` runs `[1/8]…[8/8]` with per-stage timing, logs in `logs/<run_id>/`, `set -euo pipefail`, nonzero exit on any failure. `PROFILE=dev|full`, `RUN_ID` override.

## 10. Mandatory validation checklist

Big Data: raw in HDFS + unchanged (SHA-256) · deterministic selection · MR1/MR2 on YARN with logs · outputs present · tests pass · temporal order · no leakage.
Lakehouse: catalog · silver & gold queryable with real rows · metadata · verified append.
ML: baseline · RF · chronological split + purge · metrics · saved/loaded model · predictions · Top-N.
Automation: image build · services up · full pipeline · nonzero exit on error · clean-environment rerun.

## 11. Deliverables

Java sources + 2 JARs + tests · dataset scripts/manifests · HDFS scripts · Iceberg SQL + tables · ML pipeline + artifacts · ranking · compose + one command · this plan · README · report with diagrams and measured evidence (PDF reference figures labelled as such).
