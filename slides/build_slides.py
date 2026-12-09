"""Futuristic defence deck for P01 (python-pptx). Numbers come from results/ (same sources as the report)."""
import csv
import json
import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt, Emu
from lxml import etree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
IMG = os.path.join(ROOT, "docs", "report", "img")
REF = "full-20261202T202443Z"
ML = os.path.join(ROOT, "results", "runs", REF, "ml")
m = json.load(open(os.path.join(ML, "metrics.json")))
rf, bl = m["random_forest"]["test"], m["baseline_majority"]["test"]
rk = list(csv.DictReader(open(os.path.join(ML, "risk_ranking_top25_2025-03-31.csv"))))

BG1, BG2 = RGBColor(0x06, 0x0B, 0x18), RGBColor(0x0B, 0x17, 0x30)
CYAN, VIOLET, GREEN = RGBColor(0x00, 0xE5, 0xFF), RGBColor(0x7C, 0x4D, 0xFF), RGBColor(0x00, 0xE6, 0x76)
AMBER, RED, WHITE = RGBColor(0xFF, 0xB3, 0x00), RGBColor(0xFF, 0x52, 0x52), RGBColor(0xFF, 0xFF, 0xFF)
TXT, MUTED = RGBColor(0xC9, 0xD6, 0xEA), RGBColor(0x7A, 0x8B, 0xA8)
CARD = RGBColor(0x12, 0x22, 0x40)
MONO, SANS = "Consolas", "Segoe UI"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5
count = [0]


def fr(x, d=3):
    return f"{x:.{d}f}".replace(".", ",")


def sp(n):
    return f"{n:,}".replace(",", " ")


def background(s):
    f = s.background.fill
    f.gradient(); f.gradient_angle = 135
    st = f.gradient_stops
    st[0].color.rgb, st[0].position = BG1, 0.0
    st[1].color.rgb, st[1].position = BG2, 1.0
    # faint grid
    for i in range(1, 14):
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(i), Inches(0), Inches(i), Inches(H))
        ln.line.color.rgb = RGBColor(0x14, 0x26, 0x44); ln.line.width = Pt(0.5)
    for j in range(1, 8):
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0), Inches(j), Inches(W), Inches(j))
        ln.line.color.rgb = RGBColor(0x14, 0x26, 0x44); ln.line.width = Pt(0.5)


def text(s, x, y, w, h, t, size=18, color=TXT, bold=False, font=SANS, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05); tf.margin_top = tf.margin_bottom = Inches(0.02)
    lines = t if isinstance(t, list) else [t]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        parts = line.split("**")
        for k, part in enumerate(parts):
            r = p.add_run(); r.text = part
            r.font.size, r.font.name, r.font.color.rgb = Pt(size), font, color
            r.font.bold = bold or (k % 2 == 1)
            if k % 2 == 1:
                r.font.color.rgb = WHITE
    return tb


def glow(shape, color=CYAN, size=6):
    spPr = shape._element.spPr
    eff = etree.SubElement(spPr, qn("a:effectLst"))
    g = etree.SubElement(eff, qn("a:glow")); g.set("rad", str(Pt(size)))
    c = etree.SubElement(g, qn("a:srgbClr")); c.set("val", str(color))
    a = etree.SubElement(c, qn("a:alpha")); a.set("val", "40000")


def card(s, x, y, w, h, border=CYAN, fill=CARD, transp=None, shadow=True):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.adjustments[0] = 0.08
    sh.fill.solid(); sh.fill.fore_color.rgb = fill
    sh.line.color.rgb = border; sh.line.width = Pt(1.25)
    if shadow:
        glow(sh, border, 4)
    sh.text_frame.text = ""
    return sh


def bullets(s, x, y, w, h, items, size=18, dot=CYAN):
    yy = y
    for it in items:
        d = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(yy + 0.13), Inches(0.12), Inches(0.12))
        d.fill.solid(); d.fill.fore_color.rgb = dot; d.line.fill.background(); glow(d, dot, 4)
        text(s, x + 0.25, yy, w - 0.25, 0.6, it, size=size)
        yy += h
    return yy


def kpi(s, x, y, w, h, value, label, color=CYAN, vsize=30):
    card(s, x, y, w, h, border=color)
    text(s, x + 0.1, y + 0.12, w - 0.2, h * 0.55, value, size=vsize, color=color, bold=True, font=MONO, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.1, y + h * 0.6, w - 0.2, h * 0.38, label, size=12.5, color=TXT, align=PP_ALIGN.CENTER)


def picture(s, path, x, y, w=None, h=None, caption=None, border=CYAN):
    path = path if os.path.isabs(path) else os.path.join(IMG, path)
    pic = s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    pic.line.color.rgb = border; pic.line.width = Pt(1.25); glow(pic, border, 5)
    if caption:
        text(s, x, y + pic.height / 914400 + 0.05, pic.width / 914400, 0.35, caption, size=10.5, color=MUTED, font=MONO)
    return pic


def slide(title, kicker=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    background(s)
    count[0] += 1
    if kicker:
        text(s, 0.6, 0.28, 9, 0.35, kicker.upper(), size=12, color=CYAN, font=MONO, bold=True)
    text(s, 0.6, 0.55, 12.2, 0.9, title, size=32 if len(title) <= 46 else (27 if len(title) <= 56 else 24), color=WHITE, bold=True)
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.6), Inches(1.42), Inches(4.2), Inches(1.42))
    ln.line.color.rgb = CYAN; ln.line.width = Pt(2.5)
    ln2 = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(4.2), Inches(1.42), Inches(6.0), Inches(1.42))
    ln2.line.color.rgb = VIOLET; ln2.line.width = Pt(2.5)
    text(s, 0.6, 7.05, 8, 0.3, "P01 · Big Data · ISIMa · Mastère 1 IA&DS", size=10, color=MUTED, font=MONO)
    text(s, 11.6, 7.05, 1.2, 0.3, f"{count[0]:02d}", size=11, color=CYAN, font=MONO, align=PP_ALIGN.RIGHT, bold=True)
    s.notes_slide.notes_text_frame.text = notes
    return s


def flow(s, y, steps, colors=None, h=1.05):
    n = len(steps); gap = 0.32; x0 = 0.6; w = (W - 1.2 - gap * (n - 1)) / n
    for i, (t, sub) in enumerate(steps):
        c = (colors or [CYAN] * n)[i]
        x = x0 + i * (w + gap)
        card(s, x, y, w, h, border=c)
        text(s, x + 0.05, y + 0.1, w - 0.1, 0.45, t, size=16, color=c, bold=True, align=PP_ALIGN.CENTER)
        text(s, x + 0.05, y + 0.5, w - 0.1, h - 0.5, sub, size=11, color=TXT, align=PP_ALIGN.CENTER)
        if i < n - 1:
            a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + w + 0.04), Inches(y + h / 2 - 0.12), Inches(gap - 0.08), Inches(0.24))
            a.fill.solid(); a.fill.fore_color.rgb = c; a.line.fill.background(); glow(a, c, 4)


def table(s, x, y, colw, rows, size=12, head=CYAN, rowh=0.36):
    t = s.shapes.add_table(len(rows), len(colw), Inches(x), Inches(y), Inches(sum(colw)), Inches(rowh * len(rows))).table
    for j, cw in enumerate(colw):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(rowh)
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = str(v)
            c.fill.solid(); c.fill.fore_color.rgb = RGBColor(0x0E, 0x2A, 0x4A) if i == 0 else (CARD if i % 2 else RGBColor(0x0D, 0x1A, 0x33))
            c.margin_left = c.margin_right = Inches(0.06); c.margin_top = c.margin_bottom = Inches(0.02)
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(size); r.font.name = MONO if (i > 0 and j > 0) else SANS
                    r.font.color.rgb = head if i == 0 else TXT; r.font.bold = i == 0
    return t


# 1 ---------------------------------------------------------------- cover
s = prs.slides.add_slide(BLANK); background(s); count[0] += 1
text(s, 0.8, 0.7, 11, 0.4, "ISIMA · MASTÈRE 1 IA & DS · MODULE BIG DATA · PROJET P01", size=14, color=CYAN, font=MONO, bold=True)
text(s, 0.8, 1.5, 11.8, 1.6, "Surveillance prédictive des pannes de disques durs", size=44, color=WHITE, bold=True)
text(s, 0.8, 3.0, 11.5, 0.6, "à partir des mesures SMART — HDFS · Hadoop MapReduce · Apache Iceberg · ML", size=22, color=TXT)
flow(s, 4.0, [("HDFS", "zone brute immuable"), ("MR1", "validation · profils"), ("MR2", "variables · labels 7 j"),
              ("ICEBERG", "silver · gold"), ("ML", "score de risque")], [CYAN, VIOLET, VIOLET, GREEN, AMBER], h=0.95)
text(s, 0.8, 5.5, 8, 0.4, "Présenté par : **Iheb BEKIR**  ·  **Med Abderrahmen ESSAFI**", size=16, color=TXT)
text(s, 0.8, 5.95, 8, 0.4, "Encadrante : Dr. Ing. Takwa Ben Aïcha Gader", size=16, color=TXT)
text(s, 0.8, 6.4, 8, 0.4, "Année universitaire 2026 – 2027", size=14, color=MUTED, font=MONO)
s.notes_slide.notes_text_frame.text = ("Bonjour. Nous présentons le projet P01 : prédire à 7 jours les pannes de disques durs à partir des "
    "compteurs SMART, avec une chaîne Big Data réellement exécutée : HDFS, deux jobs MapReduce Java, un Lakehouse Iceberg et un modèle classique.")

# 2 ---------------------------------------------------------------- problem
s = slide("Anticiper la panne d'un disque, 7 jours avant", "01 · Problème", "Contexte data centre ; SMART ; objectif 7 jours ; on classe les disques par risque, on ne décide pas d'une maintenance.")
bullets(s, 0.7, 1.9, 6.4, 0.75, ["Une panne de disque = reconstruction coûteuse et risque de **perte de données**",
                                 "Chaque disque publie chaque jour ses compteurs **SMART** (secteurs réalloués, erreurs…)",
                                 "Objectif : **classer les disques selon leur risque de panne dans les 7 jours**",
                                 "Contrainte : une vraie chaîne **Big Data batch**, reproductible en une commande"])
kpi(s, 7.6, 1.95, 2.45, 1.55, "27,8 M", "lignes Backblaze\n(T1 2025)")
kpi(s, 10.3, 1.95, 2.45, 1.55, "197", "colonnes par ligne", VIOLET)
kpi(s, 7.6, 3.75, 2.45, 1.55, "7", "attributs SMART\nimposés", GREEN)
kpi(s, 10.3, 3.75, 2.45, 1.55, "7 j", "horizon de prédiction", AMBER)
card(s, 7.6, 5.55, 5.15, 1.1, border=AMBER)
text(s, 7.75, 5.65, 4.9, 0.95, "Le score produit est **expérimental** : une aide à la priorisation, pas une décision de maintenance.", size=14, color=TXT)

# 3 ---------------------------------------------------------------- requirements
s = slide("Un cahier des charges strict, respecté point par point", "02 · Exigences", "Rappeler la chaîne imposée et les interdits ; tout ce qui est montré a été exécuté.")
flow(s, 1.9, [("Données", "Backblaze vérifiable\nsélection reproductible"), ("HDFS", "chargement\nimmuable"),
              ("2 × MapReduce", "jobs Java natifs\nsur YARN"), ("Iceberg", "catalogue + ≥ 2 tables\nconsultables"),
              ("ML classique", "baseline + modèle\nprotocole défendable")], [CYAN, CYAN, VIOLET, GREEN, AMBER], h=1.35)
card(s, 0.6, 3.65, 6.0, 3.0, border=GREEN)
text(s, 0.8, 3.75, 5.6, 0.4, "✔ RÉALISÉ", size=15, color=GREEN, bold=True, font=MONO)
bullets(s, 0.8, 4.2, 5.7, 0.55, ["Pipeline complet en **une commande** Docker", "Variables **≤ t**, labels **(t, t+7]**, censure",
                                 "3 tables Iceberg v2 avec **snapshots**", "Démo autonome **demo.cmd** (≈ 5 min)"], size=15, dot=GREEN)
card(s, 6.85, 3.65, 5.9, 3.0, border=RED)
text(s, 7.05, 3.75, 5.5, 0.4, "✖ VOLONTAIREMENT EXCLU", size=15, color=RED, bold=True, font=MONO)
bullets(s, 7.05, 4.2, 5.6, 0.55, ["PySpark à la place de MapReduce", "Dossiers CSV/Parquet à la place d'Iceberg",
                                  "Kafka, Flink, deep learning, cloud, temps réel", "failure comme variable · manquant → 0"], size=15, dot=RED)

# 4 ---------------------------------------------------------------- data
s = slide("Des données réelles, auditées, et un choix de modèles justifié", "03 · Données",
          "187/188 absents chez Toshiba/HGST/WDC : comparer serait mélanger 'non mesuré' et 'zéro'. D'où 3 modèles Seagate.")
kpi(s, 0.6, 1.85, 2.9, 1.45, "1,02 Go", "archive · SHA-256 vérifié")
kpi(s, 3.7, 1.85, 2.9, 1.45, "90", "fichiers journaliers", VIOLET)
kpi(s, 6.8, 1.85, 2.9, 1.45, "3 741 472", "lignes retenues (full)", GREEN, vsize=26)
kpi(s, 9.9, 1.85, 2.85, 1.45, "264", "disques en panne", RED)
table(s, 0.6, 3.6, [3.4, 1.6, 1.3, 2.3, 1.2], [
    ["Modèle", "Disques j1", "Pannes", "Dispo 187 / 188", "Retenu"],
    ["TOSHIBA MG07ACA14TA", "37 703", "133", "0 % / 0 %", "non"],
    ["HGST HUH721212ALN604", "10 192", "124", "0 % / 0 %", "non"],
    ["ST8000NM0055", "13 532", "109", "100 % / 100 %", "OUI"],
    ["ST12000NM0008", "19 033", "104", "99,9998 %", "OUI"],
    ["ST8000DM002", "9 077", "51", "100 % / 100 %", "OUI"]], size=12)
card(s, 10.65, 3.6, 2.1, 2.2, border=AMBER)
text(s, 10.75, 3.7, 1.9, 2.0, "SMART 187/188 n'existent que chez Seagate → comparaison homogène", size=12.5, color=TXT)
text(s, 0.6, 6.0, 9.8, 0.8, "dev : 42 j · 176 162 lignes · 4 205 disques   |   full : 90 j · 41 756 disques",
     size=13, color=MUTED, font=MONO)

# 5 ---------------------------------------------------------------- architecture
s = slide("Architecture Lakehouse : chaque composant a un rôle précis", "04 · Architecture",
          "Lire le schéma de gauche à droite ; souligner que Spark SQL ne sert qu'à l'intégration Iceberg.")
picture(s, "01_workflow.png", 0.6, 1.75, w=8.0, caption="docs/report/img/01_workflow.png")
card(s, 8.9, 1.75, 3.85, 4.8, border=VIOLET)
text(s, 9.05, 1.85, 3.6, 0.4, "POURQUOI LAKEHOUSE ?", size=14, color=VIOLET, bold=True, font=MONO)
bullets(s, 9.05, 2.35, 3.6, 0.95, ["Données **quotidiennes**, question rétrospective : pas besoin de Lambda/Kappa",
                                   "Iceberg : **schéma**, commits **atomiques**, **snapshots**, time travel",
                                   "Lignage : run id, lot d'ingestion, snapshot figé pour le ML",
                                   "Catalogue Hadoop dans HDFS : **aucun service en plus**"], size=13, dot=VIOLET)

# 6 ---------------------------------------------------------------- deployment
s = slide("Un vrai cluster Hadoop, démarré en une commande", "05 · Déploiement",
          "4 conteneurs Hadoop 3.3.6 ; HDFS en lecture seule pour les données brutes ; snapshot HDFS au chargement.")
picture(s, "ui_02_docker_ps.png", 0.6, 1.8, w=6.2, caption="docker compose ps")
picture(s, "ui_06_hdfs_raw_full.png", 7.1, 1.8, w=5.65, caption="HDFS :9870 — /p01/raw (r--r--r--)")
bullets(s, 0.6, 3.6, 6.2, 0.62, ["Hadoop **3.3.6** · Spark **3.5.5** · Iceberg **1.8.1** · scikit-learn **1.3.2**",
                                 "Zone brute **immuable** : chmod a-w + snapshot HDFS",
                                 "Intégrité : **90/90** fichiers HDFS = SHA-256 du manifeste",
                                 "JAR compilés après **12 tests JUnit** (sinon pas de pipeline)"], size=15)

# 7 ---------------------------------------------------------------- MR1 design
s = slide("MR1 : valider et profiler chaque disque grâce au tri secondaire", "06 · MapReduce MR1",
          "Clé composite (serial, jour) ; partition et groupement sur serial : un reduce = un disque, jours dans l'ordre.")
picture(s, "03_mr1_tri_secondaire.png", 0.6, 1.8, w=8.3)
bullets(s, 9.2, 1.85, 3.6, 0.92, ["Colonnes lues **par nom** d'en-tête", "Manquant → **NULL**, jamais 0",
                                  "Doublon : on garde le plus **complet**", "Statut : FAILED / ACTIVE / **DISAPPEARED**",
                                  "Rejets tracés : **raison + offset**"], size=14)
kpi(s, 0.6, 5.35, 2.6, 1.35, "90 / 4", "tâches map / reduce")
kpi(s, 3.4, 5.35, 2.6, 1.35, "123,9 s", "durée MR1 (full)", VIOLET)
kpi(s, 6.2, 5.35, 2.6, 1.35, "≤ 1,6 %", "écart entre reducers", GREEN)

# 8 ---------------------------------------------------------------- MR1 results
s = slide("MR1 sur YARN : 3,7 millions de lignes validées, 0 rejet", "07 · Résultats MR1",
          "Montrer la page YARN : 3 applications SUCCEEDED pendant la démo. Compteurs = preuves de cohérence.")
picture(s, "ui_07_yarn_apps.png", 0.6, 1.8, w=7.6, caption="YARN :8088 — applications MapReduce terminées (démo)")
kpi(s, 8.5, 1.8, 2.05, 1.3, "3 741 472", "nettoyées", GREEN, vsize=20)
kpi(s, 10.7, 1.8, 2.05, 1.3, "0", "rejet · doublon", GREEN)
kpi(s, 8.5, 3.3, 2.05, 1.3, "41 756", "disques profilés", CYAN, vsize=22)
kpi(s, 10.7, 3.3, 2.05, 1.3, "264", "FAILED", RED)
kpi(s, 8.5, 4.8, 2.05, 1.3, "41 438", "ACTIVE_AT_END", CYAN, vsize=22)
kpi(s, 10.7, 4.8, 2.05, 1.3, "54", "DISAPPEARED", AMBER)

# 9 ---------------------------------------------------------------- quality
s = slide("Les chemins d'erreur sont prouvés sur le cluster, pas seulement en théorie", "08 · Qualité des données",
          "Les vraies données étant propres, le jeu JUnit est envoyé sur YARN : 9 rejets attendus, colonne absente → vide, doublon résolu, profils identiques.")
picture(s, "09_qualite_yarn.png", 0.6, 1.75, h=4.85, caption="results/quality_demo_yarn.txt")
bullets(s, 9.3, 1.9, 3.5, 0.95, ["**9** lignes rejetées, chacune avec sa **raison**", "Colonne smart_187 absente → champ **vide**",
                                 "Doublon : dup_count = **2**", "**6 profils = référence** calculée à la main (T03)"], size=14, dot=GREEN)

# 10 --------------------------------------------------------------- MR2
s = slide("MR2 : le passé pour les variables, le futur seulement pour le label", "09 · MapReduce MR2",
          "Les variables à t n'utilisent que des dates ≤ t (testé T05). Disparition ≠ panne : 7 disques sur 9 'disparus' sont revenus.")
table(s, 0.6, 1.85, [3.9, 3.6, 1.1], [["Cas (F = panne, H = 7 j)", "Statut", "Label"],
                                     ["0 < F − t ≤ 7", "POSITIVE", "1"], ["observé à t+7, sans panne", "NEGATIVE", "0"],
                                     ["t + 7 > fin de période", "CENSORED_END_OF_PERIOD", "NULL"],
                                     ["perdu de vue avant t+7", "CENSORED_NO_FOLLOW_UP", "NULL"],
                                     ["t = F", "exclu", "—"]], size=13, rowh=0.45)
kpi(s, 9.4, 1.85, 3.35, 1.2, "1 569", "lignes POSITIVE (261 disques)", GREEN)
kpi(s, 9.4, 3.2, 3.35, 1.2, "3 449 345", "lignes NEGATIVE", CYAN, vsize=24)
kpi(s, 9.4, 4.55, 3.35, 1.2, "290 294", "censurées (jamais négatives)", AMBER, vsize=24)
text(s, 0.6, 4.85, 8.6, 1.6, ["31 variables : **last**, **mean7**, **diff7**, **missing** pour les 7 attributs + couverture",
                              "Disques « disparus » (dev) : **7/9 revenus**, **2/9 en panne plus tard** → censure justifiée"], size=15)

# 11 --------------------------------------------------------------- Iceberg
s = slide("Iceberg : un append prouvé par les métadonnées, un passé consultable", "10 · Lakehouse Iceberg",
          "Lot 1 puis append du mois de mars ; le snapshot parent est vérifié ; le time travel rend l'état d'avant.")
nodes = [("snapshot lot 1", "2264501616598244424", "2 454 982 lignes", CYAN),
         ("APPEND lot 2", "1444615843937703550", "+1 286 490 lignes", GREEN),
         ("export ML", "gold 5705095615438639037", "3 741 208 lignes", AMBER)]
for i, (t, sid, sub, c) in enumerate(nodes):
    x = 0.6 + i * 4.15
    card(s, x, 1.85, 3.7, 1.35, border=c)
    text(s, x + 0.1, 1.9, 3.5, 0.4, t.upper(), size=14, color=c, bold=True, font=MONO, align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 2.3, 3.5, 0.4, sid, size=13, color=WHITE, font=MONO, align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 2.7, 3.5, 0.4, sub, size=12.5, color=TXT, align=PP_ALIGN.CENTER)
    if i < 2:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 3.75), Inches(2.4), Inches(0.38), Inches(0.26))
        a.fill.solid(); a.fill.fore_color.rgb = c; a.line.fill.background()
picture(s, "11_iceberg_snapshots.png", 0.6, 3.4, h=2.45, caption="assertions SQL — logs/full-…/pipeline.log")
card(s, 0.6, 6.2, 12.15, 0.6, border=GREEN, shadow=False)
text(s, 0.75, 6.27, 11.9, 0.5, "**8 / 8 ASSERT OK**   ·   silver = compteur MR1   ·   gold = compteur MR2   ·   0 clé nulle, 0 doublon   ·   time travel = lot 1",
     size=15, color=GREEN, font=MONO)

# 12 --------------------------------------------------------------- ML protocol
s = slide("Un protocole ML sans fuite : découpage chronologique et purges", "11 · Protocole ML",
          "Purge de 7 jours = horizon du label. Imputation et échantillonnage sur la période d'apprentissage seulement. history_days exclue.")
segs = [("APPRENTISSAGE", "01-01 → 02-10", "1 706 938 lignes · 666 +", 4.7, CYAN), ("purge", "7 j", "", 0.75, MUTED),
        ("VALIDATION", "02-18 → 03-03", "581 427 · 359 +", 2.6, VIOLET), ("purge", "7 j", "", 0.75, MUTED),
        ("TEST", "03-11 → 03-24", "580 956 · 303 +", 2.6, AMBER)]
x = 0.6
for t, d, sub, w, c in segs:
    sh = card(s, x, 1.9, w - 0.08, 1.4, border=c, shadow=c != MUTED)
    text(s, x + 0.05, 1.95, w - 0.18, 0.4, t, size=14 if w > 1 else 11, color=c, bold=True, font=MONO, align=PP_ALIGN.CENTER)
    text(s, x + 0.05, 2.35, w - 0.18, 0.4, d, size=13, color=WHITE, font=MONO, align=PP_ALIGN.CENTER)
    text(s, x + 0.05, 2.75, w - 0.18, 0.4, sub, size=12, color=TXT, align=PP_ALIGN.CENTER)
    x += w
bullets(s, 0.6, 3.75, 6.3, 0.65, ["**failure** n'est jamais une variable (refusée à l'export)", "Censurées **exclues**, jamais comptées négatives",
                                  "Médiane + indicateurs de manquants, ajustés sur **train**", "Négatifs sous-échantillonnés à **25 %** (train)"], size=15)
card(s, 7.2, 3.75, 5.55, 2.8, border=AMBER)
text(s, 7.35, 3.85, 5.3, 0.4, "DÉCISION MÉTHODOLOGIQUE", size=14, color=AMBER, bold=True, font=MONO)
text(s, 7.35, 4.3, 5.3, 2.2, ["**history_days** exclue : en split chronologique elle code la **date** (train 0–40, test 69–83), pas l'âge du disque.",
                              "Avec : PR-AUC 0,131 · sans : **0,108**. On garde la version honnête."], size=14)

# 13 --------------------------------------------------------------- ML results
s = slide(f"RandomForest : PR-AUC {fr(rf['pr_auc'])}, ≈ 200 × la baseline", "12 · Résultats ML",
          "Accuracy inutile (99,95 % pour la baseline). PR-AUC adaptée à la classe rare. Intervalle bootstrap par disque.")
kpi(s, 0.6, 1.85, 2.35, 1.4, fr(bl["pr_auc"], 4), "PR-AUC baseline", MUTED, vsize=26)
kpi(s, 3.1, 1.85, 2.35, 1.4, fr(rf["pr_auc"]), "PR-AUC RandomForest", GREEN, vsize=30)
kpi(s, 0.6, 3.45, 2.35, 1.4, fr(rf["roc_auc"]), "ROC-AUC", CYAN, vsize=26)
kpi(s, 3.1, 3.45, 2.35, 1.4, fr(rf["precision_at_100"], 2), "précision top-100", VIOLET, vsize=26)
kpi(s, 0.6, 5.05, 2.35, 1.4, fr(rf["recall"]), "rappel (seuil 0,773)", AMBER, vsize=26)
kpi(s, 3.1, 5.05, 2.35, 1.4, fr(rf["precision"]), "précision", AMBER, vsize=26)
picture(s, os.path.join(ML, "pr_curves.png"), 5.8, 1.85, w=6.95, caption="results/runs/full-…/ml/pr_curves.png")
b = m["random_forest"]["test_bootstrap_by_disk"]
text(s, 5.8, 5.6, 6.95, 0.9, [f"IC 95 % bootstrap par disque : **{fr(b['pr_auc_p2_5'])} – {fr(b['pr_auc_p97_5'])}**",
                              "Disques jamais vus en apprentissage : PR-AUC **0,080**"], size=14)

# 14 --------------------------------------------------------------- errors
s = slide("Ce que le modèle voit… et ce qu'il ne peut pas voir", "13 · Analyse des erreurs",
          "Les pannes silencieuses (compteurs à 0) sont invisibles ; 7 'fausses alertes' sont des pannes plus tardives.")
picture(s, os.path.join(ML, "feature_importance.png"), 0.6, 1.8, w=6.5, caption="importance (impureté, non causale)")
kpi(s, 7.5, 1.85, 2.55, 1.4, "19 / 59", "disques en panne alertés\n(niveau événement)", GREEN, vsize=26)
kpi(s, 10.2, 1.85, 2.55, 1.4, "0 %", "rappel des pannes\nsilencieuses", RED, vsize=28)
kpi(s, 7.5, 3.45, 2.55, 1.4, "≈ 24 / j", "fausses alertes\nsur ≈ 41 500 disques", AMBER, vsize=24)
kpi(s, 10.2, 3.45, 2.55, 1.4, "7", "« fausses » alertes =\npannes plus tardives", VIOLET, vsize=28)
text(s, 7.5, 5.1, 5.25, 1.5, ["Signal dominant : **SMART 187** (erreurs non corrigées) et **SMART 5** (secteurs réalloués)",
                              "ST8000DM002 presque jamais détecté (rappel 3 %)"], size=14)

# 15 --------------------------------------------------------------- record journey
tr = json.load(open(os.path.join(ROOT, "docs", "report", "build", "trace.json"), encoding="utf-8"))
s = slide("Parcours d'un enregistrement : du CSV source au score", "14 · Traçabilité",
          "Exigé par le sujet. Disque pseudonymisé 9bb643af5bb7, rang 1. L'offset 9 221 589 relie la ligne brute à MR1 et silver.")
cols = [CYAN, CYAN, VIOLET, GREEN, VIOLET, GREEN, AMBER]
yy = 1.75
for i, st in enumerate(tr["steps"]):
    c = cols[i]
    dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.7), Inches(yy + 0.16), Inches(0.3), Inches(0.3))
    dot.fill.solid(); dot.fill.fore_color.rgb = c; dot.line.fill.background(); glow(dot, c, 6)
    if i < len(tr["steps"]) - 1:
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.85), Inches(yy + 0.46), Inches(0.85), Inches(yy + 0.73))
        ln.line.color.rgb = c; ln.line.width = Pt(2)
    card(s, 1.2, yy, 11.55, 0.62, border=c, shadow=False)
    text(s, 1.3, yy + 0.08, 2.9, 0.5, f"{st['etape']} · {st['composant']}", size=12.5, color=c, bold=True)
    text(s, 4.2, yy + 0.08, 8.5, 0.5, st["donnee"], size=11.5, color=TXT)
    yy += 0.73

# 16 --------------------------------------------------------------- top 25
s = slide("Classement de risque du 31 mars 2025 (modèle rechargé)", "15 · Top-25",
          "Le modèle est rechargé depuis le disque (model.joblib) et note 41 438 disques. Issue inconnue : fin de période. Sur 2025-03-24 (issue connue), 4 des 25 premiers tombent en panne sous 7 jours.")
rows = [["#", "Disque (pseudo)", "Modèle", "Score", "SMART 5", "SMART 187", "SMART 197"]]
rows += [[r["rank"], r["disk_pseudo"], r["model"], r["risk_score"].replace(".", ","), r["smart_5_raw_last"], r["smart_187_raw_last"],
          r["smart_197_raw_last"]] for r in rk[:8]]
table(s, 0.6, 1.8, [0.6, 2.2, 2.3, 1.2, 1.3, 1.4, 1.4], rows, size=12.5, rowh=0.42)
card(s, 11.2, 1.8, 1.55, 3.8, border=AMBER)
text(s, 11.25, 1.9, 1.45, 3.6, ["SCORE", "EXPÉRI-", "MENTAL", "", "pas une probabilité calibrée", "", "pas une décision de maintenance"], size=11.5, color=AMBER, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.6, 5.85, 10.4, 0.8, "4 des 25 disques les mieux classés le 2025-03-24 (dernier jour de test) tombent effectivement en panne dans les 7 jours.",
     size=14, color=TXT)

# 17 --------------------------------------------------------------- tests / perf / repro
s = slide("Tests, performance et reproductibilité mesurés", "16 · Validation",
          "12 JUnit avant chaque run ; T09 dev vs full ; T10 reconstruction depuis zéro : 50/50 vérifications identiques.")
kpi(s, 0.6, 1.85, 2.9, 1.45, "12 / 12", "tests JUnit réussis", GREEN)
kpi(s, 3.7, 1.85, 2.9, 1.45, "10", "tests T01 → T10", CYAN)
kpi(s, 6.8, 1.85, 2.9, 1.45, "50 / 50", "vérifications T10 identiques", GREEN)
kpi(s, 9.9, 1.85, 2.85, 1.45, "90 / 90", "SHA-256 identiques", VIOLET)
table(s, 0.6, 3.6, [3.6, 2.4, 2.6, 1.4], [["T09 : petit vs grand", "dev", "full", "ratio"],
                                           ["Lignes en entrée", "176 162", "3 741 472", "21,2"],
                                           ["MR1 durée", "45,5 s", "123,9 s", "2,7"],
                                           ["MR2 durée", "24,1 s", "73,6 s", "3,1"],
                                           ["Shuffle MR1", "14,2 Mo", "302,9 Mo", "21,3"]], size=13, rowh=0.44)
card(s, 10.8, 3.6, 1.95, 2.2, border=AMBER)
text(s, 10.88, 3.7, 1.8, 2.0, "21 × plus de données ≈ 3 × plus de temps : coûts fixes, une seule machine", size=12, color=TXT)

# 18 --------------------------------------------------------------- limits
s = slide("Limites assumées et perspectives", "17 · Esprit critique", "Présenter les limites comme des résultats mesurés, pas comme des excuses.")
card(s, 0.6, 1.85, 6.0, 4.8, border=AMBER)
text(s, 0.8, 1.95, 5.6, 0.4, "LIMITES", size=15, color=AMBER, bold=True, font=MONO)
bullets(s, 0.8, 2.45, 5.7, 0.72, ["Cluster **mono-machine** (réplication 1)", "1 trimestre, 3 modèles Seagate, **59** disques en panne au test",
                                  "Pannes **silencieuses** non anticipables", "Scores **non calibrés**, précision 0,15",
                                  "Mêmes disques train/test (disjoints : **0,080**)"], size=14.5, dot=AMBER)
card(s, 6.85, 1.85, 5.9, 4.8, border=CYAN)
text(s, 7.05, 1.95, 5.5, 0.4, "PERSPECTIVES", size=15, color=CYAN, bold=True, font=MONO)
bullets(s, 7.05, 2.45, 5.6, 0.72, ["Plusieurs **trimestres** → plus de pannes", "Seuils **par modèle** de disque",
                                   "**Calibration** des scores", "Évaluation **par événement** de panne", "Cluster **multi-nœuds** (localité des données)"], size=14.5)

# 19 --------------------------------------------------------------- demo
s = slide("Démonstration en direct : demo.cmd (≈ 5 min)", "18 · Démo", "Lancer demo.cmd avant de parler de cette diapositive ; en cas de problème, les captures du rapport servent de secours.")
steps = [("1", "Cluster", "4 conteneurs Hadoop"), ("2", "Pipeline", "MR1 + MR2 sur YARN,\nIceberg, ML"), ("3", "HDFS", "zones, snapshot,\nsorties versionnées"),
         ("4", "Qualité", "rejets sur YARN,\nT03 OK"), ("5", "Iceberg", "requêtes Spark SQL,\nsnapshots"), ("6", "ML", "métriques, erreurs,\nTop-25")]
for i, (n_, t, sub) in enumerate(steps):
    x = 0.6 + (i % 3) * 4.1; y = 1.9 + (i // 3) * 2.2
    c = [CYAN, VIOLET, CYAN, GREEN, GREEN, AMBER][i]
    card(s, x, y, 3.85, 1.9, border=c)
    text(s, x + 0.15, y + 0.1, 0.8, 0.8, n_, size=40, color=c, bold=True, font=MONO)
    text(s, x + 1.0, y + 0.2, 2.7, 0.5, t, size=19, color=WHITE, bold=True)
    text(s, x + 1.0, y + 0.75, 2.7, 1.1, sub, size=13, color=TXT)
text(s, 0.6, 6.35, 12, 0.5, "Interfaces ouvertes à la fin : YARN :8088 · HDFS :9870 · courbes PR · rapport", size=14, color=MUTED, font=MONO)

# 20 --------------------------------------------------------------- conclusion
s = slide("Conclusion", "19 · À retenir", "Trois messages, puis questions.")
for i, (v, t, c) in enumerate([("CHAÎNE RÉELLE", "HDFS → 2 jobs MapReduce Java sur YARN → 3 tables Iceberg → ML, exécutée en une commande", CYAN),
                               ("SANS FUITE", "variables passées, labels futurs, censure, split chronologique purgé, history_days exclue", VIOLET),
                               ("RÉSULTAT HONNÊTE", "PR-AUC 0,108 vs 0,0005 ; utile pour prioriser, aveugle aux pannes silencieuses", GREEN)]):
    x = 0.6 + i * 4.1
    card(s, x, 1.9, 3.85, 2.6, border=c)
    text(s, x + 0.15, 2.05, 3.55, 0.5, v, size=17, color=c, bold=True, font=MONO, align=PP_ALIGN.CENTER)
    text(s, x + 0.2, 2.7, 3.45, 2.1, t, size=15, color=TXT, align=PP_ALIGN.CENTER)
text(s, 0.6, 5.0, 12.1, 1.0, "Merci — Questions ?", size=40, color=WHITE, bold=True, align=PP_ALIGN.CENTER)

# backups ---------------------------------------------------------
s = slide("Annexe · Lambda vs Kappa vs Lakehouse", "Backup", "Si la question de l'architecture est posée.")
table(s, 0.6, 1.9, [2.8, 3.0, 3.0, 3.3], [["Critère", "Lambda", "Kappa", "Lakehouse (retenu)"],
                                          ["Besoin", "batch + faible latence", "flux + rejeu", "exploiter l'historique"],
                                          ["Données", "instantanés quotidiens", "pas de flux natif", "CSV historiques, batch"],
                                          ["MapReduce", "couche batch seule", "peu naturel", "au cœur de la préparation"],
                                          ["Complexité", "2 chemins de code", "infra streaming", "catalogue + tables"]], size=14, rowh=0.6)
s = slide("Annexe · Résultats de test par modèle de disque", "Backup", "ST12000NM0008 le mieux détecté ; ST8000DM002 a le moins de positifs.")
tbm = m["test_by_model"]
table(s, 0.6, 1.9, [3.6, 1.8, 1.8, 1.8, 1.8], [["Modèle", "Positifs", "Précision", "Rappel", "PR-AUC"]] +
      [[k, v["positives"], fr(v["precision"]), fr(v["recall"]), fr(v["pr_auc"])] for k, v in sorted(tbm.items(), key=lambda kv: -kv[1]["pr_auc"])],
      size=15, rowh=0.6)
s = slide("Annexe · Barème → preuves", "Backup", "Où trouver chaque preuve dans le dépôt.")
table(s, 0.6, 1.9, [5.0, 7.1], [["Critère (points)", "Preuves"],
                                ["Besoins et données (10)", "manifestes, config/selection.json, rapport §2–3"],
                                ["Architecture Lakehouse (20)", "docker-compose.yml, lakehouse/sql, rapport §4, §7"],
                                ["MapReduce (30)", "mapreduce/src, tests JUnit, logs YARN, rapport §5–6"],
                                ["Pipeline et intégration (15)", "scripts/pipeline.sh, logs/<run>/pipeline.log"],
                                ["Tests et résultats (10)", "metrics.json, error_analysis.md, T09"],
                                ["Documentation, reproductibilité (10)", "README, T10_reproducibility.md, demo.cmd"],
                                ["Soutenance (5)", "demo.cmd, ces diapositives"]], size=14, rowh=0.55)

out = os.path.join(ROOT, "docs", "slides", "SOUTENANCE_P01.pptx")
prs.save(out)
print("saved", out, "slides", len(prs.slides))
