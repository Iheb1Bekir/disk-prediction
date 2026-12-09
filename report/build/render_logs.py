"""Render exact excerpts of real log/result files as terminal-style PNG captures (Edge headless).
Lines are copied verbatim from the source file; only a selection of lines is made (documented per capture)."""
import html
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
IMG = os.path.join(ROOT, "docs", "report", "img")
TMP = os.path.join(ROOT, "docs", "report", "build", "html")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
REF = "full-20261202T202443Z"
LOG = os.path.join(ROOT, "logs", REF, "pipeline.log")


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()


def between(lines, start_pat, end_pat, include_end=True, nth=1):
    """Lines from the nth line matching start_pat up to the next line matching end_pat."""
    hits = [i for i, l in enumerate(lines) if re.search(start_pat, l)]
    i = hits[nth - 1]
    for j in range(i + 1, len(lines)):
        if re.search(end_pat, lines[j]):
            return lines[i:j + 1] if include_end else lines[i:j]
    return lines[i:]


def render(name, title, source, lines, width=1500):
    os.makedirs(TMP, exist_ok=True)
    body = []
    for l in lines:
        e = html.escape(l.replace("\t", "    "))
        if re.search(r"SUCCESS|ASSERT OK|T03 OK|completed successfully|BUILD SUCCESS|Failures: 0", l):
            e = f'<span class="ok">{e}</span>'
        elif re.match(r"^\[\d/8\]", l) or l.startswith("#") or l.startswith("===="):
            e = f'<span class="hd">{e}</span>'
        body.append(e)
    height = 92 + 19 * len(lines)
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#1e1e1e;font-family:Consolas,'Cascadia Mono',monospace}}
.bar{{background:#323233;color:#ccc;font:13px Segoe UI,sans-serif;padding:8px 14px}}
.bar b{{color:#fff}} pre{{margin:0;padding:12px 16px;color:#d4d4d4;font-size:14px;line-height:19px;white-space:pre}}
.ok{{color:#6ad46a;font-weight:bold}} .hd{{color:#4fc1ff;font-weight:bold}}
</style></head><body><div class="bar"><b>{html.escape(title)}</b> &nbsp;—&nbsp; extrait verbatim de {html.escape(source)}</div>
<pre>{chr(10).join(body)}</pre></body></html>"""
    hp = os.path.join(TMP, name + ".html")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(page)
    out = os.path.join(IMG, name + ".png")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--screenshot={out}",
                    f"--window-size={width},{height}", "--force-device-scale-factor=1.5",
                    "file:///" + hp.replace("\\", "/")], check=True, capture_output=True, timeout=120)
    crop(out)
    print("captured", out, len(lines), "lines")


def crop(path):
    """Trim the unused dark area on the right/bottom of a capture (content untouched)."""
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB"); w, h = im.size; bar = int(45 * 1.5)
    body = im.crop((0, bar, w, h))
    diff = ImageChops.difference(body, Image.new("RGB", body.size, (30, 30, 30))).convert("L").point(lambda v: 255 if v > 40 else 0)
    box = diff.getbbox()
    if box:
        right = min(w, max(box[2] + 40, int(w * 0.45))); bottom = min(h, bar + box[3] + 25)
        im.crop((0, 0, right, bottom)).save(path)


def main():
    log = read(LOG)
    rel = f"logs/{REF}/pipeline.log"
    # 07 banners: every stage banner and its completion line, then the final SUCCESS line (first run of stage 8)
    end = next(i for i, l in enumerate(log) if l.startswith("[pipeline] SUCCESS"))
    banners = [l for l in log[:end + 1] if re.match(r"^\[\d/8\]", l) or l.startswith("[pipeline] SUCCESS")]
    render("07_pipeline_etapes", "Exécution complète du pipeline (8 étapes)", rel, banners)
    # 08 MR1 counters
    mr1 = between(log, r"tn\.isima\.p01\.mr1\.Mr1Counter", r"^P01_MR1_SUMMARY")
    render("08_mr1_compteurs", "MR1 sur YARN : compteurs applicatifs", rel, mr1, width=1300)
    # 10 MR2 label status + counters + summary
    mr2 = between(log, r"MR2 label status", r"^\s+POSITIVE=") + [""] + \
        between(log, r"tn\.isima\.p01\.mr2\.Mr2Counter", r"^P01_MR2_SUMMARY")
    render("10_mr2_labels", "MR2 sur YARN : statuts des labels et compteurs", rel, mr2, width=1300)
    # 11 Iceberg: append snapshot check, time travel and row-count assertions
    ice = between(log, r"metadata check: last snapshot is an append", r"profiles of this run = MR1 DISKS", include_end=False)
    ice = [l for l in ice if len(l) < 400]
    render("11_iceberg_snapshots", "Iceberg : append, lignée des snapshots, time travel, assertions", rel, ice, width=1700)
    # 11b gold label audit + end status
    audit = between(log, r"label audit in gold", r"metadata: gold snapshots", include_end=False)
    render("11b_iceberg_audit_labels", "Iceberg gold : audit des labels, positifs par mois et modèle, statut des disques", rel, audit, width=1100)
    # 07b ML stage
    ml = between(log, r"^\[7/8\]", r"^\[7/8\] completed")
    render("15_ml_execution", "Étape ML : protocole et métriques mesurées", rel, ml, width=1700)
    # 09 quality demo on YARN
    q = read(os.path.join(ROOT, "results", "quality_demo_yarn.txt"))
    qsel = between(q, r"MR1 rejected by reason", r"BAD_ID", include_end=False) + [""] + \
        [l for l in q if l.startswith("[quality]") and "input files" not in l and "Found" not in l and "-r--r--r--" not in l]
    render("09_qualite_yarn", "MR1 sur YARN : chemins qualité (jeu de test JUnit)", "results/quality_demo_yarn.txt", qsel, width=1400)
    # 16 risk ranking top 10 (markdown table rows)
    rk = read(os.path.join(ROOT, "results", "runs", REF, "ml", "risk_ranking_top25_2025-03-31.md"))
    rows = [l for l in rk if l.startswith("|")][:12]
    keep = [0, 1, 3, 4, 5, 6, 8, 12, 13]  # rank, pseudo, model, score, flag, smart_5, smart_187, smart_197/198 subset
    out = []
    for r in rows:
        cells = [c.strip() for c in r.strip("|").split("|")]
        out.append(" | ".join(cells[k].ljust(14 if k in (1, 3) else 9)[:16] for k in keep if k < len(cells)))
    warn = [l for l in rk if "EXPERIMENTAL" in l][:1]
    if False: render("16_top25", "Classement de risque Top-25 du 2025-03-31 (10 premiers, colonnes choisies)",
           f"results/runs/{REF}/ml/risk_ranking_top25_2025-03-31.md", warn + [""] + out, width=1500)
    extra = sys.argv[1:]
    for path in extra:  # optional: name=title=file renders a whole small file
        name, title, f = path.split("=", 2)
        render(name, title, os.path.relpath(f, ROOT), read(f))


if __name__ == "__main__":
    main()
