# PROMPT — Continue P01 with very few tokens

Paste the block below at the start of a **new** conversation (a new chat costs far less than a long one), then
replace the last line with your task. In Claude Code you can also lower the effort for simple tasks.

```text
CONTEXT (already done — do not re-explore, do not re-read whole files):
- Project P01 (ISIMA Big Data): D:\Claude\p01-smart-lakehouse, GitHub Iheb1Bekir/disk-prediction
  (branch main), site https://iheb1bekir.github.io/disk-prediction/ (Pages serves branch gh-pages = docs/; after a change on main:
  git push -f origin $(git subtree split --prefix=docs main):refs/heads/gh-pages).
- Team: Iheb BEKIR, Med Abderrahmen ESSAFI. Reference run: results/runs/full-20261202T202443Z.
- Facts: 3,741,472 rows, 41,756 drives, 264 failures, 90 days (Backblaze Q1 2025, 3 models); MR1 0 rejected;
  MR2 labels POSITIVE 1,569 / NEGATIVE 3,449,345; Iceberg 2,454,982 + 1,286,490 rows (2 snapshots);
  RandomForest test PR-AUC 0.108 (CI 0.049-0.192) vs baseline 0.0005, ROC-AUC 0.903, precision@100 0.30,
  disk-disjoint 0.080, 19/59 failures flagged; reproducibility 50 checks / 0 differences; 12 JUnit tests.
- Deliverables: docs/report/RAPPORT_P01.(pdf|docx) [build/build_report.py], docs/slides/SOUTENANCE_P01.(pdf|pptx)
  [build_slides.py], docs/slides/QUESTIONS_REPONSES.md, docs/index.html (portfolio), docs/console/ (Risk Console,
  data from scripts/export_web_data.py), docs/video/P01_LinkedIn.mp4 [make_video.py], docs/video/LINKEDIN_POST.md,
  demo.cmd (hands-free defence demo). CV: D:\Claude\CV\*.tex (compile with D:\Claude\tools\tectonic\tectonic.exe).

RULES (my token budget is small):
1. Answer in at most 8 lines unless I ask for more. No recap of my request, no list of options you will not use.
2. Read only what you need: grep or a line range, never a whole large file; never re-read a file you just edited.
3. No screenshots or images unless I ask; check results with short text output.
4. Batch work: one command or one edit instead of many small ones. Reuse the scripts listed above.
5. Ask me only if the answer changes the result; otherwise take the obvious default and say it in one line.
6. Effort: low for questions and small edits, medium for code changes, high only for new features.
7. Never invent a number: take it from the facts above or from results/.

TASK: <one sentence>
```

## Ready-made tasks (replace the TASK line)
- `Change <old value> to <new value> everywhere (report, slides, portfolio, video text) and rebuild the PDFs.`
- `A new run is in results/runs/<id>: refresh the Risk Console and the numbers on the portfolio.`
- `Re-render the LinkedIn video after <change>.`
- `Defence drill: ask me 5 likely professor questions one at a time, wait for my answer, correct me in 3 lines max using QUESTIONS_REPONSES.md.`
- `Commit and push my changes with a short message.`
