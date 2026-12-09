# PROMPT — futuristic, attractive defence presentation (P01)

Act as a senior presentation designer and data-visualisation specialist. Redesign the P01 defence deck
(`docs/slides/SOUTENANCE_P01.pptx`) with a **futuristic, high-tech look** that stays readable on a classroom
projector and keeps every number exact.

## Content rules (unchanged, non-negotiable)
- Same slide plan and facts as `docs/PROMPT_REPORT_AND_SLIDES.md` §4; every number comes from `results/` files.
- Screenshots stay real (UIs, verbatim log captures); decoration never covers data.
- One message per slide, written as the slide title; ≤ 6 short lines of body text; speaker notes in French.

## Visual identity — "data-centre control room"
- **Background**: deep navy/black gradient (`#060B18` → `#0B1730`), subtle grid or circuit lines at 5–8 % opacity.
- **Accents**: neon cyan `#00E5FF` (primary), electric violet `#7C4DFF` (secondary), signal green `#00E676`
  for "OK / validated", amber `#FFB300` for warnings and limits, red `#FF5252` only for failures.
- **Typography**: titles in Segoe UI Semibold / Montserrat, 32–40 pt, white; body 18–22 pt, `#C9D6EA`;
  numbers in a monospace (Consolas / JetBrains Mono) to evoke telemetry.
- **Shapes**: rounded "glass" cards (fill white 6–10 % transparency, 1 pt cyan border), thin neon divider lines,
  small glowing dots for bullet points, hexagon or circuit motifs only as low-opacity decoration.
- **Data**: KPI tiles with a big monospace number + small label (e.g. `3 741 472` lignes, `0` rejet,
  `PR-AUC 0,108` vs `0,0005`); pipeline drawn as a horizontal neon flow HDFS → MR1 → MR2 → Iceberg → ML.
- **Screenshots**: placed in dark rounded frames with a thin cyan glow and a one-line caption with the source.
- **Consistency**: slide number + "P01 · Big Data · ISIMa" footer in small grey monospace on every slide.

## Slide-specific ideas
- Cover: title with a glowing pipeline line, project subtitle, students, teacher, date.
- Architecture: animated-looking flow (Appear/Wipe transitions in sequence, no gimmicks).
- MR1/MR2: key → shuffle → reducer diagram in neon outline; counters as KPI tiles.
- Iceberg: snapshot timeline (batch-1 → append batch-2) as connected nodes with snapshot ids in monospace.
- ML: baseline vs RandomForest as two contrasted tiles + PR curve screenshot; limits in an amber card.
- "Record journey" slide (required by the PDF): one pseudonymised disk followed from CSV line → MR1 → silver →
  MR2 → gold → score, as a vertical timeline of glass cards.
- Closing: 3 takeaways as glowing tiles + "Questions ?".

## Technical
- Build with python-pptx (16:9, 13.33 × 7.5 in); transitions: Fade/Morph only, ≤ 0.5 s.
- Export slide PNGs with PowerPoint COM and check each one: contrast ≥ 4.5:1 for text, nothing overflowing,
  screenshots legible at 1280 px wide.
- Deliver `SOUTENANCE_P01.pptx` + `SOUTENANCE_P01.pdf`.
