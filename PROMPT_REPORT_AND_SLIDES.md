# PROMPT — P01 final report (with screenshots) and defence presentation

Act as a senior Big Data engineer and academic technical writer. Produce the **final report** and the **defence
presentation** of project P01 (ISIMa, Mastère 1 IA&DS, module Big Data, Dr. Takwa Ben Aïcha Gader):
*predictive monitoring of disk failures from SMART data* — HDFS → Java MapReduce MR1/MR2 on YARN → Apache Iceberg
silver/gold (Spark SQL for integration only) → classical ML (baseline + RandomForest) → evaluation and Top-N risk ranking.

Project folder: `D:\Claude\p01-smart-lakehouse` (branch `feat/p01-smart-lakehouse-pipeline`).
Reference run: `full-20261202T202443Z` (full 2025 Q1). Demo run: latest `demodev-*` in `results\runs\`.

---

## 0. Non-negotiable rules

1. **Every number, table and figure comes from a file in the project.** Never invent, round away or "improve" a result.
   Before writing a number, read it from its source and keep a source map (`docs/report/SOURCES.md`: claim → file).
2. **Every screenshot is real**: a capture of a running UI or of a real log/output file. A terminal screenshot rendered
   from a log file must say so in its caption (e.g. *"rendered from logs/<run>/pipeline.log"*). No mock-ups.
3. Report limitations honestly (low precision, silent failures undetected, same-disk optimism, Seagate-only scope,
   single-node pseudo-distributed cluster). A weakness explained is worth more than a weakness hidden.
4. Do not change the pipeline code, results or Git history. Only add files under `docs/report/` and `docs/slides/`.
5. Do not commit the screenshots or binaries unless asked; do not push.
6. Language: **French** (academic register) for the report and slides, keep technical terms (MapReduce, shuffle,
   snapshot, PR-AUC…) in English where usual. Speaker notes in French.

---

## 1. Read before writing (in this order)

- The assignment PDF `P01 (1).pdf` (requirements, mandatory technologies, expected deliverables, grading criteria).
- `README.md`, `PROJECT_EXECUTION_PLAN.md`, `docs/REPORT.md` (existing technical report — reuse, do not contradict).
- `results/runs/full-20261202T202443Z/`: `SUMMARY.md`, `pipeline_summary.json`, `ml/metrics.json`,
  `ml/error_analysis.md`, `ml/risk_ranking_top25_2025-03-31.md`, `ml/*.png`.
- `results/dataset/*_manifest.json`, `results/benchmark_T09.md`, `results/T10_reproducibility.md`,
  `results/quality_demo_yarn.txt`, `results/disappearance_check.txt`.
- `logs/<run>/pipeline.log` of the reference run and of the latest demo run.
- Code: `mapreduce/src/main/java/...` (MR1, MR2, DiskDayKey, partitioner, grouping comparator), `lakehouse/sql/*.sql`,
  `ml/train.py`, `ml/predict.py`, `ml/error_analysis.py`, `scripts/pipeline.sh`, `docker-compose.yml`, `demo.ps1`.

Build a requirement → evidence matrix (PDF requirement, where it is implemented, which file proves it). It becomes an
annex of the report and the "conformity" slide.

---

## 2. Screenshots to capture (`docs/report/img/`, PNG, numbered)

Start the cluster (`docker compose up -d`) and, if the UIs show no job, run `demo.cmd -NoOpen` first.
Use Edge headless (`msedge --headless --screenshot=<file> --window-size=1600,1000 <url>`) or the built-in browser.

| # | Capture | Source |
|---|---|---|
| 01 | Architecture diagram (render the Mermaid diagram of `docs/REPORT.md` to PNG) | REPORT.md |
| 02 | `docker compose ps` — 4 Hadoop containers running | terminal |
| 03 | HDFS NameNode overview (live DataNode, capacity) | http://localhost:9870 |
| 04 | HDFS explorer `/p01` (raw / staging / warehouse) and `/p01/raw/bb2025q1_full` read-only files | http://localhost:9870/explorer.html#/p01 |
| 05 | YARN ResourceManager — list of finished applications (MR1, MR2, quality demo) | http://localhost:8088/cluster/apps |
| 06 | YARN application detail of MR1 (maps/reduces, elapsed time) | 8088 → application page |
| 07 | Pipeline banners `[1/8]…[8/8]` and final `SUCCESS` line | pipeline.log (rendered) |
| 08 | MR1 counters: valid / rejected / duplicates / disks by end status | pipeline.log (rendered) |
| 09 | Quality demo on YARN: rejected reasons, missing column kept empty, `T03 OK` | results/quality_demo_yarn.txt |
| 10 | MR2 label status counters and failed-disk trace (POSITIVE window) | pipeline.log (rendered) |
| 11 | Iceberg: `SHOW TABLES`, snapshot history (append on parent), time travel ASSERT OK | pipeline.log / spark-sql |
| 12 | Iceberg table files on HDFS (`metadata/*.metadata.json`, data Parquet files) | 9870 explorer |
| 13 | ML: PR curves | ml/pr_curves.png |
| 14 | ML: feature importance | ml/feature_importance.png |
| 15 | ML: confusion matrix | ml/confusion_matrix*.png |
| 16 | Top-25 risk ranking with EXPERIMENTAL warning | risk_ranking_top25_2025-03-31.md (rendered) |
| 17 | JUnit tests: `Tests run: 12, Failures: 0` and `BUILD SUCCESS` | builder output |
| 18 | T10 reproducibility verdict | results/T10_reproducibility.md (rendered) |

Rendered text captures: wrap the exact lines in a dark monospaced HTML page and screenshot it; never edit the lines.
Crop to the meaningful part; add a 1-line caption and the source file under every figure.

---

## 3. Report — `docs/report/RAPPORT_P01.docx` + `RAPPORT_P01.pdf` (≈ 25–35 pages)

Front matter: cover page (ISIMa, Mastère 1 IA&DS, module, project title, students, teacher, academic year 2026–2027),
abstract (FR, ~150 words, with the 3 key results), table of contents, list of figures and tables, abbreviations.

1. **Introduction** — context (disk failures in data centres), problem, objectives, contributions, plan.
2. **Cahier des charges** — PDF requirements, mandatory technologies, constraints (no PySpark for processing, Iceberg
   mandatory, no Kafka/DL/cloud), deliverables.
3. **Données** — Backblaze 2025 Q1 (size, SHA-256, rows, columns, models), SMART attributes 5/9/187/188/194/197/198 and
   their meaning, availability audit per vendor → justification of the 3 Seagate models, dev vs full subsets,
   deterministic selection and manifests.
4. **Architecture** — diagram (img 01), zones HDFS raw/staging/warehouse, Lambda vs Kappa discussion and choice,
   Docker deployment (img 02–04), versions table.
5. **MR1 — profiling and validation** — design (mapper validation rules, secondary sort on DiskDayKey, partitioner,
   grouping comparator, MultipleOutputs, counters), missing values never set to 0, duplicate rule, disk end status
   (FAILED / ACTIVE_AT_END / DISAPPEARED), results and counters (img 05, 06, 08), quality demo (img 09).
6. **MR2 — temporal features and labels** — 7-day window features (last, mean7, diff7, missing flags), label definition
   (t, t+7], censoring rules, why `failure` is never an input, results (img 10).
7. **Lakehouse Iceberg** — silver/gold schemas, partitioning months(obs_date), idempotent loads, append + snapshot
   lineage, time travel, assertions, export at pinned snapshot (img 11, 12).
8. **Machine learning** — protocol (chronological 60/20/20 with 7-day purges, train-only imputation, negative
   under-sampling, threshold from validation), exclusion of `history_days` (calendar proxy, impact 0.131→0.108),
   results table (baseline vs RF, validation and test), bootstrap CI, disk-disjoint check, per-model results,
   figures 13–15, error analysis (silent failures, early warnings counted as false alarms), Top-25 (img 16).
9. **Performance and reproducibility** — T09 benchmark (dev vs full timings), T10 (50/50 checks identical), tests (img 17, 18).
10. **Limites et perspectives** — single node, quarter-only, Seagate-only, low precision, no calibration, possible
    improvements (more quarters, per-model thresholds, survival analysis) — stay within the PDF's scope.
11. **Conclusion**.
Annexes: A requirement→evidence matrix, B how to run (`demo.cmd`, one command), C repository layout, D source map.

Style: numbered figures/tables referenced in the text, every figure captioned with its source, consistent units
(rows with thousands separators, times in s/min), no marketing language.

Production: build with python-docx (or the docx skill) → export PDF with Word COM or Edge; check every page visually
(no overflowing tables, images ≤ page width, TOC updated).

---

## 4. Presentation — `docs/slides/SOUTENANCE_P01.pptx` + PDF (15–18 slides, 15 min + live demo)

Clean academic template (white background, one accent colour, ISIMa name on the cover, slide numbers, one message per
slide in the title). Max ~6 lines of text per slide; prefer figures and screenshots. Speaker notes on every slide.

1. Title — project, students, teacher, date.
2. Problem and objective — why predict disk failures; 7-day horizon.
3. Requirements and constraints from the PDF (mandatory chain).
4. Dataset — Backblaze 2025 Q1 key figures; SMART attributes; why 3 Seagate models.
5. Architecture — diagram (img 01).
6. Deployment — Docker Hadoop cluster, HDFS zones (img 03/04).
7. MR1 — design (secondary sort) + key counters.
8. Data quality — rejection reasons, NULL never 0, duplicates (img 09).
9. MR2 — features and 7-day labels, censoring (failed-disk trace, img 10).
10. Iceberg — silver/gold, snapshots, append and time travel (img 11).
11. ML protocol — chronological split with purges, leakage prevention (`failure` and `history_days` excluded).
12. ML results — table baseline vs RF + PR curve (img 13).
13. What the model sees — feature importance + error analysis (silent failures, early warnings).
14. Top-25 risk ranking (img 16) with the EXPERIMENTAL warning.
15. Quality, performance, reproducibility — tests, T09, T10.
16. Limits and perspectives.
17. Live demo plan — `demo.cmd` (5.5 min): what the jury will see at each of the 6 steps; backup = screenshots.
18. Conclusion — 3 takeaways; Questions.

Backup slides (after "Questions"): Lambda vs Kappa, label/censoring rules detail, per-model PR-AUC, disk-disjoint result,
versions table, requirement→evidence matrix.

Production: build with python-pptx (or the pptx skill); export slide PNGs with PowerPoint COM and inspect each one
(text not overflowing, images readable at projector size, fonts ≥ 18 pt for body text).

---

## 5. Defence preparation — `docs/slides/QUESTIONS_REPONSES.md`

Prepare short, sourced answers to the questions the teacher is likely to ask:
- Why Java MapReduce and not Spark for processing? Why Spark SQL at all?
- How does the secondary sort work? Why 4 reducers? What do the counters prove?
- Why only Seagate models? Why 2025 Q1?
- How is leakage prevented (failure column, history_days, purges, train-only imputation)?
- Why is PR-AUC 0.108 a meaningful result when the baseline is 0.0005? Why is precision low?
- Why are disappearing disks censored rather than labelled as failures?
- What does Iceberg add compared with Parquet folders (snapshots, atomic append, time travel, schema)?
- How do you prove reproducibility? What would change on a real multi-node cluster?

---

## 6. Final verification (before declaring done)

- Every number in report and slides matches `SOURCES.md` (re-read the files, do not trust memory).
- Every screenshot exists, is readable, captioned, and listed in the list of figures.
- Report PDF and slides PDF open without errors; page/slide count within the targets.
- `git status` shows only new files under `docs/report/` and `docs/slides/`.
- Final message: paths of the deliverables, page and slide counts, and anything that could not be captured (with reason).
