# Source map of the report and slides

| Claim | Source file |
|---|---|
| Archive size, SHA-256, 27,799,986 rows, 197 columns, 76 models | `results/dataset/*_manifest.json`, `docs/REPORT.md` §2.1 |
| Attribute availability per model, selection rule | `results/dataset/*_manifest.json` (`selection.model_audit`), `config/selection.json` |
| dev / full subsets (files, rows, disks, failures) | `results/benchmark_T09.md`, `results/runs/*/SUMMARY.md` |
| MR1 counters, durations, tasks, reducer balance | `results/runs/full-20261202T202443Z/SUMMARY.md`, `logs/full-20261202T202443Z/pipeline.log` |
| MR2 label counts | same as above, `mr2_label_summary.json` |
| Iceberg snapshots, assertions, export | `results/runs/full-…/lakehouse/*.txt`, `vars.json`, pipeline.log |
| ML metrics, bootstrap, per-model | `results/runs/full-…/ml/metrics.json` |
| Split sizes, disk-disjoint PR-AUC 0.080, top-25 on 03-24 | `logs/full-…/pipeline.log` stage 7/8 |
| Error analysis (silent failures, 19/59, false alarms) | `results/runs/full-…/ml/error_analysis.md` |
| Top-25 ranking | `results/runs/full-…/ml/risk_ranking_top25_2025-03-31.csv` |
| history_days impact 0.131 → 0.108 | `results/T10_reproducibility.md` (ML rows A vs B) |
| T09 ratios | `results/benchmark_T09.md` |
| T10 50/50 checks | `results/T10_reproducibility.md` |
| Quality demo on YARN | `results/quality_demo_yarn.txt` |
| Disappearing disks 7/9, 2/9 | `results/disappearance_check.txt` |
| Record journey (offset 9 221 589 …) | `docs/report/build/trace.json` (grep raw CSV + HDFS outputs, spark-sql, 2026-12-03) |
| JUnit 12/12 | `docs/report/build/builder_output.txt` (builder run 2026-12-03) |
| UI screenshots | live cluster after `demo.cmd -NoOpen` run `demodev-20261203T190416Z` |
