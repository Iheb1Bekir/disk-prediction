# P01 — Predictive monitoring of hard-drive failures (SMART · Hadoop MapReduce · Iceberg Lakehouse)

ISIMa Mahdia — Mastère 1 IA & DS — Big Data, project P01.
Chain implemented and executed end to end:

```
Backblaze Drive Stats 2025 Q1 (zip) ──► deterministic subset + manifest ──► HDFS /p01/raw (read-only, snapshot)
   ──► MR1 Java MapReduce on YARN: validation, rejects, dedup, SMART profiles   (/p01/staging/mr1/<run>)
   ──► MR2 Java MapReduce on YARN: past-only temporal features + 7-day labels  (/p01/staging/mr2/<run>)
   ──► Apache Iceberg (Hadoop catalog on HDFS, Spark SQL for integration only): silver + gold tables
   ──► scikit-learn: majority baseline + RandomForest, chronological split with 7-day purges
   ──► evaluation (precision, recall, F1, PR-AUC, false-alarm rate, confusion matrix) + Top-N risk ranking
```

Full design: [PROJECT_EXECUTION_PLAN.md](PROJECT_EXECUTION_PLAN.md) · report and diagrams: [docs/REPORT.md](docs/REPORT.md) ·
measured evidence: [results/](results/).

## Showcase

GitHub Pages serves the `gh-pages` branch, a copy of `docs/`. Publish a change with
`git push -f origin $(git subtree split --prefix=docs main):refs/heads/gh-pages`.

| | |
|---|---|
| Project portfolio (report, slides, evidence) | https://iheb1bekir.github.io/disk-prediction/ |
| SMART Risk Console (drives to inspect first) | https://iheb1bekir.github.io/disk-prediction/console/ — refresh with `python -I scripts/export_web_data.py --run results/runs/<run-id>` |
| LinkedIn video (58 s) and post | [docs/video/P01_LinkedIn.mp4](docs/video/P01_LinkedIn.mp4), [docs/video/LINKEDIN_POST.md](docs/video/LINKEDIN_POST.md) — re-render with `python -I docs/video/make_video.py` |
| Report and defence slides (French) | [docs/report/RAPPORT_P01.pdf](docs/report/RAPPORT_P01.pdf), [docs/slides/SOUTENANCE_P01.pdf](docs/slides/SOUTENANCE_P01.pdf) |
| Prompts used | [websites](docs/PROMPT_WEBSITES.md), [report and slides](docs/PROMPT_REPORT_AND_SLIDES.md), [futuristic slides](docs/PROMPT_FUTURISTIC_SLIDES.md), [low-token sessions](docs/PROMPT_SESSION_LOW_TOKENS.md) |

## 1. Prerequisites

| Item | Needed |
|---|---|
| Docker Engine + Compose v2 | Docker Desktop (Windows/macOS) or Docker Engine (Linux); tested with Engine 29.9.2, Compose v5.6.1 |
| Docker VM resources | ≥ 4 CPUs, ≥ 8 GB RAM (YARN is given 4.6 GB, the Spark driver 2 GB) |
| Disk | ≈ 12 GB free: images ≈ 4.5 GB, archive 1.02 GB, extracted subset 1.55 GB, HDFS copy 1.55 GB, outputs |
| Network | first run only: images and the 1.02 GB Backblaze archive (resumable download, SHA-256 recorded) |

Nothing else is installed on the host: Java, Maven, Hadoop, Spark, Iceberg and Python libraries live in containers.

## 2. Frozen versions

| Component | Version | Where |
|---|---|---|
| Hadoop (HDFS + YARN + MapReduce) | 3.3.6, Java 8 runtime | image `apache/hadoop:3.3.6` |
| MapReduce build | Maven 3.9.9, Temurin 11 compiler, `--release 8`, hadoop-client 3.3.6 (provided), JUnit 5.10.2 | `maven:3.9.9-eclipse-temurin-11` |
| Spark (Iceberg integration only) | 3.5.5, Scala 2.12, Java 11 | `apache/spark:3.5.5-scala2.12-java11-python3-ubuntu` |
| Apache Iceberg | 1.8.1 `iceberg-spark-runtime-3.5_2.12` (SHA-1 checked at build) | Hadoop catalog `lakehouse` → `hdfs://namenode:8020/p01/warehouse` |
| Python ML | Python 3.8.10 (interpreter of the Spark image), scikit-learn 1.3.2, pandas 2.0.3, numpy 1.24.4, pyarrow 17.0.0 ([requirements](docker/workbench/requirements.txt)) | workbench image `p01-workbench:1.0` |
| Dataset | Backblaze Drive Stats `data_Q1_2025.zip` (1,020,483,699 bytes) | [config/selection.json](config/selection.json) |

## 3. Hands-free demonstration (defence)

With Docker Desktop running, double-click **`demo.cmd`** (or run `.\demo.ps1`). Without any interaction it starts the
cluster, runs the real pipeline on the dev profile (MR1 and MR2 on YARN, Iceberg, ML, about 4–5 minutes), shows the
HDFS zones, runs the MR1 quality demo on YARN, queries the Iceberg tables, prints the ML results of the reference
full-quarter run, then opens the YARN and HDFS web UIs, the figures and the report. Options: `-Full` (whole quarter,
about 10 minutes), `-NoOpen` (no windows opened).

## 3b. One command

```powershell
docker compose run --rm --build pipeline
```

This single command starts the HDFS/YARN containers, compiles and unit-tests the two MapReduce jobs (`builder`
service, the pipeline does not start if a test fails), builds the workbench image, then runs the 8 stages:

| Stage | What runs | Main evidence |
|---|---|---|
| [1/8] | versions, HDFS safe mode, live DataNode, running NodeManager | `results/runs/<run>/versions.txt` |
| [2/8] | download (once) + SHA-256, CRC-checked audit of the 90 daily files, model selection, disk sampling, manifest | `results/dataset/*_manifest.json` |
| [3/8] | HDFS zones, raw upload, write protection, HDFS snapshot, re-read SHA-256 check through WebHDFS | `hdfs_raw.txt`, `hdfs_raw_listing.txt` |
| [4/8] | **MR1** `yarn jar p01-mapreduce-1.0.0-mr1.jar` | `mr1_counters.json`, `mr1_outputs.txt`, `mr1_samples.txt`, YARN logs |
| [5/8] | **MR2** `yarn jar p01-mapreduce-1.0.0-mr2.jar` | `mr2_counters.json`, `mr2_label_summary.json`, YARN logs |
| [6/8] | Iceberg DDL, silver load in two appends, gold load, validation queries, metadata tables, time travel, ML export | `lakehouse/*.txt`, `lakehouse/vars.json` |
| [7/8] | baseline + RandomForest training and evaluation | `ml/metrics.json`, `ml/*.png`, `ml/model_config.json` |
| [8/8] | model reloaded from disk, Top-N ranking of the latest day, error analysis, run summary | `ml/risk_ranking_top25_*.{csv,md}`, `ml/error_analysis.md`, `SUMMARY.md` |

Profiles (dataset size), run id and stages are chosen with environment variables / arguments:

```powershell
$env:PROFILE='dev'; docker compose run --rm --build pipeline
```

```powershell
$env:PROFILE='full'; $env:RUN_ID='full-demo'; docker compose run --rm pipeline 6 7 8
```

* `PROFILE=dev`: 2025-01-01..2025-02-11, 10 % of the disks of the selected models (hash-based, seed fixed).
* `PROFILE=full` (default): the whole quarter 2025-01-01..2025-03-31, all disks of the selected models.
* Stages can be re-run individually with the same `RUN_ID`; MapReduce outputs are never overwritten silently
  (the driver exits with code 2 if `/p01/staging/mr*/<run>` exists — use a new `RUN_ID`).
* Exit codes: 0 success; 2 existing output / integrity mismatch; 3 failed validation (order violation, bad input,
  download error); 4 missing prerequisite (JARs, manifest); others = code of the failing command. The failing stage
  is printed and everything is logged in `logs/<run>/pipeline.log`.

Benchmark of the two sizes (T09), after one `dev` and one `full` run:

```powershell
docker compose run --rm --no-deps --entrypoint python3 pipeline -I scripts/collect_evidence.py --compare results/runs/<dev-run> results/runs/<full-run> --out results/benchmark_T09.md
```

Measured on the reference run `full-20261202T202443Z` (details and limits in [docs/REPORT.md](docs/REPORT.md)):

| | |
|---|---|
| Dataset | 90 daily files, 3,741,472 rows, 1.55 GB, 41,756 disks, 264 failures (3 Seagate models) |
| MR1 on YARN | 90 maps / 4 reduces, 123.9 s, 0 rejected, 0 duplicates, 3 rows with NULL attributes kept as NULL |
| MR2 on YARN | 4 maps / 4 reduces, 73.6 s, 3,741,208 feature rows: 1,569 positive, 3,449,345 negative, 290,294 censored |
| Iceberg | silver append verified by snapshot metadata and time travel, gold 3,741,208 rows, 8 SQL assertions passed |
| ML (test 2025-03-11..24) | RandomForest PR-AUC 0.108 (baseline 0.0005), precision 0.152, recall 0.201, false-alarm rate 0.06 % |
| Reproducibility | clean rebuild: 90 identical file hashes, 50/50 data-level checks identical ([T10](results/T10_reproducibility.md)) |

## 4. Commands per technology

Cluster only, and web UIs (NameNode http://localhost:9870, ResourceManager http://localhost:8088):

```powershell
docker compose up -d
```

```powershell
docker compose exec namenode hdfs dfs -ls -R /p01
```

```powershell
docker compose exec resourcemanager yarn application -list -appStates ALL
```

MapReduce build and tests (JUnit 5, Hadoop local runner for the job-level tests):

```powershell
docker compose run --rm builder
```

The commands below use `--no-deps`: start the cluster first with `docker compose up -d` (and build the JARs once with
the builder). Running a job by hand (inside the workbench, same JARs as the pipeline):

```powershell
docker compose run --rm --no-deps --entrypoint bash pipeline
```

```bash
yarn jar mapreduce/target/p01-mapreduce-1.0.0-mr1.jar --input /p01/raw/bb2025q1_dev --output /p01/staging/mr1/manual-1 \
  --models ST8000NM0055,ST12000NM0008,ST8000DM002 --period-start 2025-01-01 --period-end 2025-02-11 --reducers 4
yarn jar mapreduce/target/p01-mapreduce-1.0.0-mr2.jar --input /p01/staging/mr1/manual-1/cleaned \
  --output /p01/staging/mr2/manual-1 --period-end 2025-02-11 --horizon 7 --reducers 4
```

Iceberg queries (Spark SQL, catalog `lakehouse`, namespace `smart`):

```powershell
docker compose run --rm --no-deps --entrypoint spark-sql pipeline -e "SELECT label_status, count(*) FROM lakehouse.smart.gold_features GROUP BY label_status"
```

```powershell
docker compose run --rm --no-deps --entrypoint spark-sql pipeline -e "SELECT snapshot_id, operation, summary['added-records'] FROM lakehouse.smart.silver_observations.snapshots"
```

The SQL actually executed by the pipeline is in [lakehouse/sql/](lakehouse/sql/) (run by
[lakehouse/run_sql.py](lakehouse/run_sql.py), which also checks the assertions written in the SQL comments).

Machine learning on the controlled gold export (`data/ml/<run>/gold_export`, written from a pinned Iceberg snapshot):

```bash
python3 -I ml/train.py --config ml/config.json --export data/ml/<run>/gold_export --out artifacts/ml/<run> --results results/runs/<run>/ml
python3 -I ml/predict.py --model-dir artifacts/ml/<run> --input data/ml/<run>/gold_export --top-n 25 --out results/runs/<run>/ml
```

`predict.py` also accepts a CSV with the gold columns (`--input new_rows.csv --date YYYY-MM-DD`) to score new
observations with the saved model.

Quality paths of MR1 on the real cluster (T01/T02/T03: absent column, malformed lines, duplicates, profiles compared
with the hand-computed reference; output kept in [results/quality_demo_yarn.txt](results/quality_demo_yarn.txt)):

```powershell
docker compose run --rm --no-deps --entrypoint bash pipeline scripts/quality_demo_yarn.sh
```

Reproducibility check between two runs of the same profile (T10; exit code 1 if a data-level value differs):

```powershell
docker compose run --rm --no-deps --entrypoint python3 pipeline -I scripts/verify_reproducibility.py results/runs/<run-A> results/runs/<run-B> --out results/T10_reproducibility.md
```

Stop everything (add `-v` to also delete the HDFS volumes and the Maven cache):

```powershell
docker compose --profile pipeline down
```

## 5. Data (downloaded separately, never committed)

* Source: Backblaze Drive Stats, page https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data,
  archive `data_Q1_2025.zip`. Stage 2 downloads it once into `data/source/` (resumable), checks the size and records
  its SHA-256; later runs refuse an archive whose hash changed.
* Selection rule ([config/selection.json](config/selection.json), [scripts/prepare_dataset.py](scripts/prepare_dataset.py)):
  the 7 SMART attributes of the study; eligible models have ≥ 2,000 drives on day 1 and ≥ 99 % non-null values for
  every attribute over the quarter; the 3 eligible models with the most failures are kept; a disk is kept when the
  first 8 bytes of `SHA-256("P01-2025Q1:" + serial)`, read as a big-endian integer, divided by 2⁶⁴ are below the
  profile's rate. Original CSV lines are copied byte for byte (no cleaning before HDFS).
* The manifests in `results/dataset/` list every file with its row count, size and SHA-256 and the failed disks;
  `data/`, `logs/`, `artifacts/` and `mapreduce/target/` are ignored by Git.

## 6. Repository layout

```
config/selection.json        dataset period, attributes, model rule, dev/full profiles
scripts/                     prepare_dataset.py, hdfs_init.sh, hdfs_load_raw.sh, hdfs_verify_raw.py,
                             check_hadoop.sh, pipeline.sh (orchestrator), collect_evidence.py,
                             quality_demo_yarn.sh, verify_reproducibility.py
mapreduce/                   Maven project: common/ (keys, writables, parser), mr1/, mr2/, JUnit tests + fixtures
conf/hadoop, conf/spark      cluster and Spark/Iceberg configuration mounted into the containers
docker/workbench/            client image: Hadoop 3.3.6 client + Spark 3.5.5 + Iceberg 1.8.1 + Python ML stack
lakehouse/                   run_sql.py + sql/01..05 (DDL, silver, gold, validation, export)
ml/                          config.json, train.py, predict.py
results/                     small committed evidence (counters, queries, metrics, figures, rankings, benchmark)
docs/REPORT.md               technical report, diagrams, measured results and limitations
```
