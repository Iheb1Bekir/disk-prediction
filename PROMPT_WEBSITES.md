# PROMPT — Two websites for P01 (Risk Console + GitHub portfolio)

Act as a senior front-end engineer and data-product designer. Build two static websites for the ISIMA Big Data
project **P01 — predictive maintenance of hard drives from SMART data** (HDFS → Java MapReduce on YARN → Apache
Iceberg → RandomForest). Both are served by **GitHub Pages from `/docs` on `main`**, without a build step,
framework, CDN or tracker: plain HTML + CSS + vanilla JS that also works when opened from disk (`file://`).

## Hard rules
- **Every number comes from the repository** (`results/runs/full-20261202T202443Z/**`, `results/*.md`,
  `docs/report/SOURCES.md`). Nothing is invented or rounded in a way that changes its meaning; limits are shown
  (silent failures, scores are rankings and not probabilities, one Docker host, so no speed-up claim).
- The Console reads its data from one generated file, `docs/console/data.js`, written by
  `scripts/export_web_data.py --run <run-dir>`: a new pipeline run refreshes the site with one command.
  (`data.js` sets `window.P01_DATA`; a script tag works on `file://`, where `fetch()` of JSON is blocked.)
- English for the sites (international audience); the French report and slides are linked as they are.
- Accessible: semantic sections, alt text, keyboard-usable controls, contrast ≥ 4.5:1, `prefers-reduced-motion`.
- Same visual identity as the defence slides: dark navy background, cyan `#22d3ee` and violet `#a78bfa`
  accents, glass cards, monospace for numbers. System fonts only.

## Site 1 — `docs/console/` : SMART Risk Console (the site *to use*)
Audience: a data-centre operator who must decide which disks to inspect first. Architecture:
`results/runs/<run>/` → `scripts/export_web_data.py` → `docs/console/data.js` (+ ML figures copied to
`docs/console/img/`) → `index.html` renders everything client-side.

| Section | Content (source) |
|---|---|
| Header | run id, dataset id, ranking date, "experimental — ranking, not calibrated probabilities" badge |
| KPIs | disks, daily records, failed disks, positive 7-day labels, test PR-AUC vs baseline, precision@100 |
| Disks to inspect first | top-25 ranking (`ml/risk_ranking_top25_*.csv`): search, model filter, "above threshold" toggle, sortable columns, risk bar, error counters (SMART 5/187/197/198) highlighted, row → detail panel with every SMART attribute explained |
| Model quality | RF vs baseline (test, validation), bootstrap CI by disk, per-model table, disk-disjoint check, confusion matrix, event-level recall, PR curves and feature importance figures (`ml/metrics.json`, `ml/error_analysis.md`) |
| Pipeline run | 8 stage durations (bars), MR1 and MR2 counters, MR2 label status (`pipeline_summary.json`, `mr*_counters.json`, `mr2_label_summary.json`) |
| Lakehouse | Iceberg two-batch load as a snapshot timeline, gold snapshot, exported rows, time-travel SQL (`lakehouse/vars.json`) |
| Footer | how to refresh the data, link to the portfolio |

## Site 2 — `docs/index.html` : project portfolio (everything in the report and the defence)
One long page with a sticky navigation; each section = one claim + its evidence.
1. **Hero** — one-sentence value proposition, team, key numbers, buttons: video, Risk Console, report PDF,
   slides PDF, GitHub.
2. **Video** — the LinkedIn video (`docs/video/P01_LinkedIn.mp4`).
3. **Problem & data** — why failures are a needle in a haystack (prevalence 0.05 %); Backblaze archive →
   deterministic selection → 3 models, 90 days, 3,741,472 rows, 41,756 disks, 264 failures.
4. **Architecture** — inline SVG of the Docker cluster and the data flow, plus the report's workflow figure.
5. **MapReduce** — MR1 validation/profiling counters, MR2 secondary sort, leakage-free 7-day labels, 12 JUnit tests.
6. **Lakehouse** — Iceberg silver/gold tables, snapshots, time travel, validation assertions.
7. **Machine learning** — chronological split with 7-day purge, metrics with CI, honest limits.
8. **Reproducibility** — two full runs, 50 checks, 0 differences; stage timings.
9. **Gallery** — real UI screenshots from the report (`docs/report/img/`), with captions.
10. **Defence slides** — all slides as an accessible carousel (`docs/assets/slides/`), PDF/PPTX downloads.
11. **Run it** — `demo.cmd` and `docker compose run --rm --build pipeline`.
12. **Team & credits** — Iheb BEKIR, Med Abderrahmen ESSAFI, ISIMA; data: Backblaze Drive Stats.

## Acceptance checks
- Both pages open from disk and from GitHub Pages with no console error and no external request.
- Every number on the pages matches its source file; the Console changes after re-running the export script.
- Layout works from 360 px to 1920 px wide; headless screenshots of both pages are kept for the video.
