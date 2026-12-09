"""Build docs/report/RAPPORT_P01.docx (French). Every figure in the text comes from results/ (see SOURCES.md)."""
import json
import os

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
IMG = os.path.join(ROOT, "docs", "report", "img")
REF = "full-20261202T202443Z"
ML = os.path.join(ROOT, "results", "runs", REF, "ml")
NAVY = RGBColor(0x1F, 0x3A, 0x5F)
missing = []
fig_no = [0]
tab_no = [0]
figures, tables = [], []

doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
for side in ("left_margin", "right_margin"):
    setattr(sec, side, Cm(2.2))
sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
st = doc.styles["Normal"]
st.font.name, st.font.size = "Calibri", Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.paragraph_format.space_after = Pt(5)
st.paragraph_format.line_spacing = 1.12
for lvl, size in ((1, 16), (2, 13), (3, 11.5)):
    h = doc.styles[f"Heading {lvl}"]
    h.font.name, h.font.size, h.font.color.rgb, h.font.bold = "Calibri", Pt(size), NAVY, True
    h.element.rPr.rFonts.set(qn("w:asciiTheme"), "") if False else None


def field(par, instr):
    r = par.add_run()
    for tag, text in (("begin", None), (None, instr), ("separate", None), (None, "(clic droit → Mettre à jour)"), ("end", None)):
        if tag:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tag); r._r.append(e)
        elif text == instr:
            t = OxmlElement("w:instrText"); t.set(qn("xml:space"), "preserve"); t.text = instr; r._r.append(t)
        else:
            t = OxmlElement("w:t"); t.text = text; r._r.append(t)


def footer_page_numbers():
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("P01 — Surveillance prédictive des pannes de disques · page "); r.font.size = Pt(8.5)
    field(p, "PAGE")


def H(text, lvl=1):
    return doc.add_heading(text, level=lvl)


def P(text, bold=False, italic=False, size=None, align=None):
    p = doc.add_paragraph()
    parts = text.split("**")
    for i, part in enumerate(parts):
        r = p.add_run(part)
        r.bold = bold or (i % 2 == 1)
        r.italic = italic
        if size:
            r.font.size = Pt(size)
    if align:
        p.alignment = align
    return p


def B(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        parts = it.split("**")
        for i, part in enumerate(parts):
            p.add_run(part).bold = (i % 2 == 1)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), hexcolor)
    tcPr.append(s)


def T(header, rows, caption, widths=None, size=9.5):
    tab_no[0] += 1
    tables.append(f"Tableau {tab_no[0]} — {caption}")
    cp = doc.add_paragraph(); r = cp.add_run(f"Tableau {tab_no[0]} — {caption}"); r.bold = True; r.font.size = Pt(9.5)
    r.font.color.rgb = NAVY
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; run = c.paragraphs[0].add_run(h); run.bold = True; run.font.size = Pt(size)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF); shade(c, "1F3A5F")
    for k, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v)); run.font.size = Pt(size)
            if k % 2 == 1:
                shade(cells[i], "EEF3F9")
            if i > 0 and str(v).replace(" ", "").replace(",", "").replace(".", "").replace("%", "").replace("–", "").lstrip("-").isdigit():
                cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def F(name, caption, source, width=16.5):
    path = name if os.path.isabs(name) else os.path.join(IMG, name)
    if not os.path.exists(path):
        missing.append(path); P(f"[figure manquante : {os.path.basename(path)}]", italic=True); return
    fig_no[0] += 1
    figures.append(f"Figure {fig_no[0]} — {caption}")
    doc.add_picture(path, width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"Figure {fig_no[0]} — {caption}"); r.bold = True; r.font.size = Pt(9)
    r2 = p.add_run(f"\nSource : {source}"); r2.italic = True; r2.font.size = Pt(8); r2.font.color.rgb = RGBColor(0x66, 0x66, 0x66)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


m = json.load(open(os.path.join(ML, "metrics.json")))
rf, bl = m["random_forest"], m["baseline_majority"]
trace_path = os.path.join(os.path.dirname(__file__), "trace.json")
trace = json.load(open(trace_path, encoding="utf-8")) if os.path.exists(trace_path) else None


def f3(x):
    return f"{x:.3f}".replace(".", ",")


def f4(x):
    return f"{x:.4f}".replace(".", ",")


def n(x):
    return f"{x:,}".replace(",", " ")


# ------------------------------------------------------------------ cover
footer_page_numbers()
for _ in range(2):
    doc.add_paragraph()
P("Institut Supérieur d'Informatique de Mahdia (ISIMa)", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER)
P("Mastère 1 Intelligence Artificielle & Data Science — Module Big Data", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph(); doc.add_paragraph()
P("Rapport de projet P01", bold=True, size=24, align=WD_ALIGN_PARAGRAPH.CENTER)
P("Surveillance prédictive des pannes de disques durs à partir des mesures SMART", bold=True, size=16,
  align=WD_ALIGN_PARAGRAPH.CENTER)
P("HDFS · Hadoop MapReduce (Java) · Apache Iceberg (Lakehouse) · apprentissage automatique classique", size=12,
  align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph()
F("01_workflow.png", "Chaîne de traitement réalisée", "docs/report/build/diagrams.py", width=15)
fig_no[0] -= 1; figures.pop(); doc.paragraphs[-1].clear()
doc.add_paragraph()
P("Réalisé par : Iheb BEKIR  &  Med Abderrahmen ESSAFI", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
P("Encadrante : Dr. Ing. Takwa Ben Aïcha Gader", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
P("Année universitaire 2026 – 2027", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
page_break()

# ------------------------------------------------------------------ abstract + TOC
H("Résumé", 1)
P("Ce projet construit une chaîne Big Data batch, reproductible en une seule commande, qui prédit à 7 jours les pannes "
  "de disques durs à partir des données publiques Backblaze Drive Stats (1er trimestre 2025). Les fichiers bruts sont "
  "chargés en lecture seule dans HDFS ; un premier job **Java MapReduce (MR1)** valide et profile "
  f"{n(3741472)} observations journalières de {n(41756)} disques, un second **(MR2)** calcule des variables temporelles "
  "strictement passées et des labels futurs avec gestion de la censure. Les résultats sont matérialisés dans trois "
  "tables **Apache Iceberg** (silver/gold, snapshots, time travel). Un **RandomForest**, évalué par découpage "
  "chronologique avec purges, atteint sur la période de test une PR-AUC de "
  f"**{f3(rf['test']['pr_auc'])}** contre **{f4(bl['test']['pr_auc'])}** pour la baseline (intervalle bootstrap par "
  f"disque {f3(rf['test_bootstrap_by_disk']['pr_auc_p2_5'])} – {f3(rf['test_bootstrap_by_disk']['pr_auc_p97_5'])}), "
  "et produit un classement Top-25 des disques à risque. Les limites (pannes silencieuses, précision faible, même "
  "disques en apprentissage et test, cluster mono-machine) sont mesurées et discutées.")
P("**Mots-clés :** Hadoop, MapReduce, HDFS, YARN, Apache Iceberg, Lakehouse, SMART, maintenance prédictive, RandomForest, PR-AUC.")
H("Table des matières", 1)
field(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u')
page_break()

# ------------------------------------------------------------------ 1 intro
H("1. Introduction", 1)
P("Dans un centre de données, la panne d'un disque dur entraîne une reconstruction coûteuse et un risque de perte de "
  "données. Les disques exposent des compteurs d'auto-diagnostic **SMART** (secteurs réalloués, erreurs non corrigées, "
  "température…). L'objectif est d'exploiter l'historique de ces compteurs pour **classer les disques selon leur "
  "risque de panne dans les 7 jours**, avec une chaîne Big Data réellement exécutée : HDFS, deux traitements Hadoop "
  "MapReduce écrits en Java, un Lakehouse Apache Iceberg et un modèle d'apprentissage classique.")
P("Le rapport suit l'ordre de la chaîne : analyse des besoins et des données (§2–3), architecture (§4), les deux jobs "
  "MapReduce (§5–6), le Lakehouse (§7), l'apprentissage automatique (§8), le parcours d'un enregistrement (§9), "
  "les tests, performances et reproductibilité (§10), puis les limites (§11). La correspondance exigence → preuve "
  "est donnée en annexe A.")

# ------------------------------------------------------------------ 2 besoins
H("2. Analyse des besoins et contraintes", 1)
T(["Exigence du cahier des charges", "Réalisation"], [
    ["Données Backblaze vérifiables, sélection reproductible", "archive SHA-256, sélection déterministe, manifeste par fichier"],
    ["Chargement HDFS", "zone /p01/raw en lecture seule + snapshot HDFS, intégrité re-vérifiée"],
    ["Deux jobs Hadoop MapReduce Java distincts", "MR1 (validation, profilage) et MR2 (variables, labels) sur YARN"],
    ["Calcul temporel sans fuite, censure justifiée", "variables ≤ t, labels (t, t+7], statuts de censure"],
    ["Lakehouse réel, catalogue, ≥ 2 tables Iceberg", "catalogue Hadoop « lakehouse », 3 tables Iceberg v2"],
    ["Baseline + modèle classique, protocole défendable", "DummyClassifier + RandomForest, split chronologique purgé"],
    ["Démonstration reproductible, rapport critique", "une commande, demo.cmd, test T10 de reproductibilité"],
], "Exigences principales et leur réalisation", widths=[7.5, 9])
P("**Contraintes respectées :** pas de remplacement de MapReduce par PySpark (Spark SQL sert uniquement à "
  "l'intégration Iceberg), pas de simple dossier CSV/Parquet à la place d'Iceberg, pas de Kafka, Flink, deep "
  "learning, cloud ni temps réel ; la colonne `failure` n'est jamais une variable d'entrée et une valeur manquante "
  "n'est jamais remplacée par 0.")

# ------------------------------------------------------------------ 3 données
H("3. Données", 1)
H("3.1 Source et audit mesuré", 2)
T(["Élément", "Valeur mesurée"], [
    ["Source", "Backblaze Drive Stats, data_Q1_2025.zip"],
    ["Archive", "1 020 483 699 octets, SHA-256 7a230565…174171ec"],
    ["Contenu", "90 fichiers CSV journaliers (2025-01-01 … 2025-03-31), 10 891 076 206 octets décompressés"],
    ["Lignes / colonnes", "27 799 986 lignes, 197 colonnes, une seule signature d'en-tête"],
    ["Qualité (trimestre complet)", "0 ligne au nombre de champs erroné, 0 date différente de celle du fichier"],
    ["Modèles de disques", "76 modèles distincts"],
], "Audit de la source (results/dataset/*_manifest.json)", widths=[4.5, 12])
H("3.2 Attributs SMART retenus et choix des modèles", 2)
T(["Attribut", "Signification"], [
    ["SMART 5", "secteurs réalloués"], ["SMART 9", "heures de fonctionnement"],
    ["SMART 187", "erreurs non corrigibles signalées"], ["SMART 188", "délais de commande dépassés (timeouts)"],
    ["SMART 194", "température"], ["SMART 197", "secteurs en attente de réallocation"],
    ["SMART 198", "secteurs non corrigibles hors ligne"],
], "Les 7 attributs (valeurs brutes) imposés par le sujet", widths=[3.5, 13])
P("L'audit de disponibilité par modèle montre que les attributs 187 et 188 sont **absents à 100 %** chez Toshiba, "
  "HGST et WDC : comparer des fabricants mélangerait « non mesuré » et « zéro ». La règle de sélection "
  "(config/selection.json) conserve les modèles ayant ≥ 2 000 disques le premier jour et ≥ 99 % de valeurs non "
  "nulles pour chaque attribut, puis prend les trois modèles éligibles ayant le plus de pannes.")
T(["Modèle", "Disques jour 1", "Lignes", "Pannes", "Dispo. 187 / 188", "Éligible"], [
    ["TOSHIBA MG07ACA14TA", "37 703", "3 385 931", "133", "0 % / 0 %", "non"],
    ["HGST HUH721212ALN604", "10 192", "911 546", "124", "0 % / 0 %", "non"],
    ["ST8000NM0055", "13 532", "1 212 798", "109", "100 % / 100 %", "oui"],
    ["ST12000NM0008", "19 033", "1 714 395", "104", "99,9998 % / 99,9998 %", "oui"],
    ["TOSHIBA MG08ACA16TA", "40 129", "3 616 128", "94", "0 % / 0 %", "non"],
    ["ST8000DM002", "9 077", "814 279", "51", "100 % / 100 %", "oui"],
], "Disponibilité des attributs par modèle (extrait des modèles les plus touchés)", size=9)
H("3.3 Sous-ensembles déterministes", 2)
T(["Profil", "Période", "Fichiers", "Lignes", "Taille", "Disques", "Disques en panne"], [
    ["dev", "2025-01-01 … 02-11", "42", "176 162", "73,0 Mo", "4 205", "11"],
    ["full", "2025-01-01 … 03-31", "90", "3 741 472", "1 547,1 Mo", "41 756", "264"],
], "Sous-ensembles extraits (sélection des disques dev par hachage SHA-256 du numéro de série)", size=9.5)
P("Le script de préparation recopie les **lignes CSV originales octet par octet**, enregistre le SHA-256 de chaque "
  "fichier dans un manifeste et ne réutilise un sous-ensemble que si tous les hachages correspondent encore.")

# ------------------------------------------------------------------ 4 architecture
H("4. Architecture", 1)
F("01_workflow.png", "Workflow de bout en bout", "docs/report/build/diagrams.py (d'après docs/REPORT.md §3)")
H("4.1 Zones du Lakehouse", 2)
T(["Zone", "Emplacement", "Contenu", "Format"], [
    ["Brute (bronze)", "hdfs:///p01/raw/<dataset>", "lignes CSV originales, lecture seule, snapshot", "CSV"],
    ["Transit MapReduce", "/p01/staging/mr1|mr2/<run>", "sorties versionnées par run, compteurs", "CSV/TSV + JSON"],
    ["Silver", "lakehouse.smart.silver_*", "observations validées, profils de disques", "Iceberg v2 (Parquet zstd)"],
    ["Gold", "lakehouse.smart.gold_features", "variables passées + label 7 jours", "Iceberg v2 (Parquet zstd)"],
    ["Consommation", "data/ml, artifacts/ml, results", "export d'un snapshot figé, modèle, métriques", "Parquet, joblib, CSV/PNG"],
], "Zones de données", size=9)
F("02_deploiement.png", "Déploiement Docker Compose sur une machine", "docker-compose.yml, docs/REPORT.md §3.2")
P("Versions figées : Hadoop 3.3.6 (Java 8), Spark 3.5.5 + Iceberg 1.8.1, Python 3.8.10 avec scikit-learn 1.3.2, "
  "pandas 2.0.3, numpy 1.24.4, pyarrow 17.0.0 ; JAR compilés avec Maven 3.9.9 / JDK 11 en `--release 8`.")
F("ui_02_docker_ps.png", "Conteneurs du cluster en fonctionnement", "capture du terminal (docker compose ps)", width=14)
F("ui_04_hdfs_overview.png", "Interface NameNode HDFS : DataNode actif et capacité", "http://localhost:9870")
F("ui_05_hdfs_p01.png", "Explorateur HDFS : zones raw / staging / warehouse", "http://localhost:9870/explorer.html#/p01")
F("ui_06_hdfs_raw_full.png", "Fichiers bruts du trimestre en lecture seule (r--r--r--)", "http://localhost:9870/explorer.html#/p01/raw/bb2025q1_full")
H("4.2 Pourquoi un Lakehouse plutôt que Lambda ou Kappa", 2)
T(["Critère", "Lambda", "Kappa", "Lakehouse (retenu)"], [
    ["Besoin principal", "batch + faible latence", "flux et rejeu", "conserver et exploiter l'historique"],
    ["Données disponibles", "instantanés quotidiens", "pas de flux natif", "CSV historiques, traitements batch"],
    ["Place de MapReduce", "couche batch seulement", "peu naturel", "au cœur de la préparation"],
    ["Complexité", "deux chemins de code", "infrastructure de streaming", "catalogue + tables + ingestion"],
], "Comparaison des architectures", size=9)
P("Les données arrivent une fois par jour et la question est rétrospective (horizon 7 jours) : une couche faible "
  "latence n'apporterait rien. Iceberg apporte ce qu'un dossier de fichiers n'a pas : schéma imposé à l'écriture, "
  "commits atomiques, historique de snapshots (utilisé pour prouver un append et figer l'export ML) et métadonnées "
  "interrogeables en SQL.")

# ------------------------------------------------------------------ 5 MR1
H("5. MR1 — profilage et validation SMART (Java MapReduce)", 1)
F("03_mr1_tri_secondaire.png", "Conception de MR1 : clé composite et tri secondaire", "docs/report/build/diagrams.py")
B(["**Validation (mapper)** : colonnes résolues par nom d'en-tête ; nombre de champs, numéro de série, date stricte, "
   "période, date = date du fichier, modèle dans le périmètre, failure ∈ {0,1}, valeurs SMART numériques. Toute ligne "
   "rejetée est écrite dans rejected/ avec sa raison, son fichier et son offset, et comptée par raison.",
   "**Valeurs manquantes** : champ vide ou colonne absente → NULL (masque de présence dans ObservationWritable), "
   "**jamais 0**.",
   "**Tri secondaire** : clé (serial, jour), partitionneur et comparateur de groupement sur le seul serial : un appel "
   "reduce() voit tous les jours d'un disque dans l'ordre (vérifié par le compteur ORDER_VIOLATIONS).",
   "**Doublons** (même disque, même jour) : on garde l'enregistrement le plus complet puis le plus petit (fichier, "
   "offset) ; règle indépendante de l'ordre d'arrivée (test T02).",
   "**Profils** : première/dernière date, couverture, trous, date de panne, statut final FAILED / ACTIVE_AT_END / "
   "DISAPPEARED, taux de manquants et min/max/moyenne par attribut.",
   "Pas de combiner (le reducer a besoin de tous les enregistrements) ; sorties via MultipleOutputs + LazyOutputFormat."])
T(["Mesure (run complet)", "Valeur"], [
    ["Tâches map / reduce", "90 / 4 (un split par fichier journalier)"], ["Durée du job", "123,9 s"],
    ["Lignes en entrée (dont 90 en-têtes)", "3 741 562"], ["Enregistrements valides = nettoyés", "3 741 472"],
    ["Rejets / doublons", "0 / 0"], ["Lignes valides avec attributs manquants", "3 (gardées, NULL en silver)"],
    ["Disques FAILED / ACTIVE_AT_END / DISAPPEARED", "264 / 41 438 / 54"],
    ["Enregistrements par reducer", "926 675 … 941 164 (écart ≤ 1,6 %)"], ["Volume du shuffle", "302,9 Mo"],
], "Résultats mesurés de MR1 (results/runs/full-…/SUMMARY.md)", widths=[8, 8.5])
F("ui_07_yarn_apps.png", "ResourceManager YARN : applications MapReduce terminées avec succès", "http://localhost:8088/cluster/apps")
F("ui_08_yarn_app_mr1.png", "Détail d'une application MR1 dans YARN", "http://localhost:8088/cluster/app/<id>")
F("08_mr1_compteurs.png", "Compteurs applicatifs de MR1 (run complet)", f"logs/{REF}/pipeline.log", width=14)
P("Le sous-ensemble réel étant propre (0 rejet), les chemins de rejet sont démontrés **sur le cluster YARN** avec le "
  "jeu de test JUnit (colonne smart_187_raw absente, lignes malformées, dates invalides, hors période, doublon) :")
F("09_qualite_yarn.png", "Chemins qualité de MR1 exécutés sur YARN (9 rejets attendus, profils = référence)",
  "results/quality_demo_yarn.txt", width=15.5)

# ------------------------------------------------------------------ 6 MR2
H("6. MR2 — variables temporelles et labels à 7 jours (Java MapReduce)", 1)
P("MR2 lit la sortie nettoyée de MR1, réutilise la même clé composite et traite la série de chaque disque dans "
  "l'ordre des dates. À la date t, les variables ne sont calculées qu'à partir des observations datées ≤ t "
  "(la fonction reçoit le préfixe de la série et refuse un historique dont la dernière date n'est pas t).")
T(["Variable", "Définition"], [
    ["obs_count_7d", "jours observés dans la fenêtre calendaire [t−6, t]"],
    ["days_since_prev_obs", "t − jour observé précédent"],
    ["a_last", "dernière valeur non nulle de l'attribut a à t ou avant"],
    ["a_missing", "1 si a est NULL à t"], ["a_mean7", "moyenne des valeurs non nulles de a sur [t−6, t]"],
    ["a_diff7", "a_last(t) − dernière valeur non nulle datée ≤ t−7"],
    ["history_days", "t − première observation (calculée mais exclue du modèle, voir §8)"],
], "Variables calculées par MR2 (7 attributs → 31 variables)", widths=[4, 12.5])
T(["Cas (F = date de panne déclarée, H = 7 jours)", "Statut", "Label"], [
    ["t = F", "EXCLUDED_FAILURE_DAY (ligne non écrite)", "—"], ["t > F", "EXCLUDED_AFTER_FAILURE", "—"],
    ["t + H dépasse la fin de période", "CENSORED_END_OF_PERIOD", "NULL"], ["0 < F − t ≤ H", "POSITIVE", "1"],
    ["dernière observation < t + H, sans panne", "CENSORED_NO_FOLLOW_UP", "NULL"],
    ["observé à t + H ou après, sans panne", "NEGATIVE", "0"],
], "Règles d'étiquetage et de censure", size=9.5)
P("**Disques qui disparaissent.** Dans la fenêtre dev, 9 disques semblaient « disparus » ; vérifiés sur le trimestre "
  "complet, **7 sont revenus** et **2 sont tombés en panne plus tard** (results/disappearance_check.txt). Considérer "
  "une disparition comme une panne serait faux 7 fois sur 9, comme une non-panne faux 2 fois : d'où la censure.")
T(["Mesure (run complet)", "Valeur"], [
    ["Tâches map / reduce, durée", "4 / 4, 73,6 s"], ["Lignes de variables", "3 741 208"],
    ["POSITIVE", "1 569 lignes (261 disques)"], ["NEGATIVE", "3 449 345"],
    ["CENSORED_END_OF_PERIOD", "290 294"], ["CENSORED_NO_FOLLOW_UP", "0"], ["EXCLUDED_FAILURE_DAY", "264"],
], "Résultats mesurés de MR2", widths=[8, 8.5])
F("10_mr2_labels.png", "Compteurs de MR2 : statuts des labels", f"logs/{REF}/pipeline.log", width=14)

# ------------------------------------------------------------------ 7 Iceberg
H("7. Lakehouse Apache Iceberg (Spark SQL pour l'intégration)", 1)
P("Les scripts lakehouse/sql/*.sql sont exécutés instruction par instruction ; des assertions écrites en commentaires "
  "SQL arrêtent le pipeline si une vérification échoue. Catalogue Hadoop « lakehouse » dont l'entrepôt est "
  "hdfs://namenode:8020/p01/warehouse (aucun service de catalogue supplémentaire).")
T(["Table", "Contenu", "Partitionnement"], [
    ["silver_observations", "16 colonnes MR1 + dataset_id, mr1_run_id, ingest_batch, ingested_at", "months(obs_date)"],
    ["silver_disk_profiles", "43 colonnes de profil + lignage", "—"],
    ["gold_features", "clé, 31 variables, label, label_status + lignage", "months(obs_date)"],
], "Tables Iceberg (format v2, Parquet zstd)", size=9)
T(["Vérification (run complet)", "Résultat"], [
    ["Silver lot 1 (obs_date < 2025-03-01)", "snapshot 2264501616598244424, 2 454 982 lignes"],
    ["Silver lot 2 (mars) — append", "snapshot 1444615843937703550, opération append, +1 286 490, parent = lot 1 ✔"],
    ["Time travel VERSION AS OF lot 1", "2 454 982 lignes ✔"], ["Lignes silver = compteur MR1", "3 741 472 ✔"],
    ["Profils = disques MR1", "41 756 ✔"], ["Lignes gold = compteur MR2", "3 741 208 ✔ (24,3 Mo contre 582,5 Mo de CSV)"],
    ["Clés non nulles, unicité (serial, date)", "0 clé nulle, 0 doublon ✔"],
    ["Export ML du snapshot gold 5705095615438639037", "3 741 208 lignes ✔"],
], "Les 8 assertions Iceberg, toutes validées", widths=[7, 9.5], size=9)
F("11_iceberg_snapshots.png", "Append Iceberg, lignée des snapshots et time travel vérifiés", f"logs/{REF}/pipeline.log")
F("11b_iceberg_audit_labels.png", "Requêtes Iceberg : audit des labels et statut des disques", f"logs/{REF}/pipeline.log", width=13)
F("ui_09_iceberg_hdfs.png", "Fichiers de métadonnées et de données Iceberg dans HDFS", "http://localhost:9870 (warehouse/smart)")

# ------------------------------------------------------------------ 8 ML
H("8. Apprentissage automatique", 1)
H("8.1 Protocole", 2)
B(["Entrée : export Parquet d'un **snapshot gold figé** (lignage enregistré). La colonne failure n'existe pas en gold ; "
   "le script refuse un export qui la contiendrait.",
   "Lignes étiquetées uniquement (3 450 914, dont 1 569 positives) ; les 290 294 lignes censurées ne servent jamais de négatifs.",
   "**Découpage chronologique avec purges de 7 jours** : apprentissage 2025-01-01 … 02-10 (1 706 938 lignes, 666 positives), "
   "validation 02-18 … 03-03 (581 427 / 359), test 03-11 … 03-24 (580 956 / 303).",
   "Sur la période d'apprentissage seulement : imputation par la médiane + indicateurs de manquants, encodage one-hot "
   "du modèle, sous-échantillonnage des négatifs (25 %) → 427 255 lignes.",
   "Modèles : baseline DummyClassifier (classe majoritaire) et RandomForest (300 arbres, profondeur 12, 20 exemples "
   "min. par feuille, balanced_subsample) — paramètres fixes, pas de recherche d'hyper-paramètres.",
   "Seuil de décision : F1 maximal sur la validation (0,7730), appliqué tel quel au test.",
   "**history_days exclue** : dans un découpage chronologique elle code la position calendaire (apprentissage 0–40, "
   "test 69–83) plutôt que l'âge du disque (déjà donné par SMART 9). Avec elle la PR-AUC test était 0,131, sans elle "
   "0,108 : la raison méthodologique l'emporte."])
H("8.2 Résultats sur la période de test", 2)
rows = []
for name, d in (("Baseline (majoritaire)", bl), ("RandomForest", rf)):
    for sp, lab in (("validation", "validation"), ("test", "test")):
        x = d[sp]
        rows.append([name, lab, n(x["n"]), n(x["positives"]), f3(x["precision"]), f3(x["recall"]), f3(x["f1"]),
                     f"{x['false_alarm_rate']:.5f}".replace(".", ","), f4(x["pr_auc"])])
T(["Modèle", "Partie", "n", "Positifs", "Précision", "Rappel", "F1", "Taux fausses alertes", "PR-AUC"], rows,
  "Métriques mesurées (results/runs/full-…/ml/metrics.json)", size=8.5)
cm = rf["test"]["confusion_matrix"]
P(f"Matrice de confusion test : VN {n(cm['tn'])} · FP {n(cm['fp'])} · FN {n(cm['fn'])} · VP {n(cm['tp'])}. "
  f"ROC-AUC {f3(rf['test']['roc_auc'])}, précision parmi les 100 scores les plus élevés {f3(rf['test']['precision_at_100'])}. "
  f"La PR-AUC de la baseline vaut la prévalence ({rf['test']['prevalence']*100:.3f} %) ; celle du RandomForest est "
  "environ 200 fois supérieure, mais au seuil choisi une alerte sur 6,6 seulement est suivie d'une panne sous 7 jours. "
  "L'accuracy n'est volontairement pas utilisée (elle vaudrait 99,95 % pour la baseline).")
F(os.path.join(ML, "pr_curves.png"), "Courbes précision-rappel (validation et test)", f"results/runs/{REF}/ml/pr_curves.png", width=14)
F(os.path.join(ML, "confusion_matrix_test.png"), "Matrice de confusion sur la période de test", f"results/runs/{REF}/ml/confusion_matrix_test.png", width=10)
tbm = m["test_by_model"]
T(["Modèle de disque", "Positifs", "Précision", "Rappel", "PR-AUC"],
  [[k, n(v["positives"]), f3(v["precision"]), f3(v["recall"]), f3(v["pr_auc"])] for k, v in sorted(tbm.items(), key=lambda kv: -kv[1]["pr_auc"])],
  "Résultats de test par modèle de disque", widths=[5, 2.8, 2.8, 2.8, 2.8])
P("**Optimisme « mêmes disques ».** 41 547 disques apparaissent à la fois en apprentissage et en test. Une évaluation "
  "complémentaire à disques disjoints (70 % / 30 % par hachage) donne une PR-AUC de 0,080 (rappel 0,110, précision "
  "0,065, 91 positifs) : une partie du résultat vient d'avoir déjà vu les mêmes disques.")
F(os.path.join(ML, "feature_importance.png"), "Importance des variables (impureté, non causale)", f"results/runs/{REF}/ml/feature_importance.png", width=14)
F("15_ml_execution.png", "Sortie de l'étape ML : découpage, échantillonnage, métriques", f"logs/{REF}/pipeline.log")
H("8.3 Analyse des erreurs", 2)
B(["**Pannes silencieuses** : les 15 lignes positives sans aucun compteur d'erreur (SMART 5/187/197/198 = 0) n'ont "
   "reçu aucune alerte (rappel 0 %), contre 21,2 % pour les positives avec signal.",
   "**Au niveau des pannes** : 19 des 59 disques tombés en panne pendant le test ont reçu au moins une alerte dans "
   "leurs 7 derniers jours (32,2 %).",
   "**Fausses alertes** : 341 lignes sur 58 disques (≈ 24 alertes par jour pour ≈ 41 500 disques), toutes avec un "
   "signal d'erreur ; 7 de ces disques tombent en panne plus tard dans le trimestre (alertes précoces comptées comme "
   "fausses par le protocole).",
   "**ST8000DM002** est presque jamais détecté (rappel 3 %) : c'est le modèle ayant le moins de positifs.",
   "Les valeurs brutes SMART sont encodées par le fabricant (ex. SMART 188 Seagate = compteurs 16 bits concaténés)."])
H("8.4 Classement de risque", 2)
import csv  # noqa: E402
rk = list(csv.DictReader(open(os.path.join(ML, "risk_ranking_top25_2025-03-31.csv"))))
T(["Rang", "Disque (pseudo)", "Modèle", "Score", "SMART 5", "SMART 187", "SMART 197", "Statut"],
  [[r["rank"], r["disk_pseudo"], r["model"], r["risk_score"].replace(".", ","), r["smart_5_raw_last"],
    r["smart_187_raw_last"], r["smart_197_raw_last"], "censuré (fin)"] for r in rk[:10]],
  "Top-10 du classement du 2025-03-31 (modèle rechargé depuis le disque)", size=8.5)
P("**Avertissement affiché avec le classement :** score expérimental pédagogique, ni probabilité calibrée ni décision "
  "de maintenance. Sur le dernier jour de test dont l'issue est connue (2025-03-24), 4 des 25 disques les mieux "
  "classés tombent en panne dans les 7 jours.", italic=False)

# ------------------------------------------------------------------ 9 trace
H("9. Parcours d'un enregistrement, du CSV au score", 1)
P("Le sujet demande de suivre un enregistrement pseudonymisé à travers toute la chaîne. Disque suivi : rang 1 du "
  "classement du 2025-03-31.")
if trace:
    T(["Étape", "Composant", "Donnée observée"], [[s["etape"], s["composant"], s["donnee"]] for s in trace["steps"]],
      f"Parcours du disque {trace['pseudo']} le {trace['date']} (valeurs lues dans chaque zone)", widths=[3.2, 3.6, 9.7], size=8)
else:
    missing.append("trace.json"); P("[trace manquante]", italic=True)

# ------------------------------------------------------------------ 10 tests perf repro
H("10. Tests, performances et reproductibilité", 1)
T(["Test", "Procédure", "Résultat"], [
    ["T01 schéma", "fichier sans smart_187_raw, lignes malformées", "colonne absente → NULL ; 9 rejets tracés"],
    ["T02 doublons", "même disque/jour dans les deux ordres", "enregistrement complet gardé, dup_count 2"],
    ["T03 profilage MR1", "6 disques vs référence calculée à la main", "identiques (local et YARN)"],
    ["T04 chronologie MR2", "entrée mélangée sur deux fichiers", "fenêtres dans l'ordre, 0 violation"],
    ["T05 anti-fuite", "modifier les observations après t", "variables ≤ t inchangées"],
    ["T06 censure", "pas 7 jours futurs observables", "statuts censurés, label NULL"],
    ["T07 Lakehouse", "3 tables, chargements, append, métadonnées", "8 assertions SQL validées"],
    ["T08 ML", "split chronologique purgé + baseline", "métriques reproductibles"],
    ["T09 charge", "dev vs full", "temps, volumes, tâches mesurés"],
    ["T10 intégration", "reconstruction depuis un environnement vide", "50/50 vérifications identiques"],
], "Plan de tests (12 tests JUnit exécutés avant chaque pipeline)", size=8.5)
F("17_tests_junit.png", "Construction Maven : 12 tests JUnit réussis avant le pipeline", "sortie du conteneur builder", width=14)
T(["Mesure", "dev", "full", "ratio"], [
    ["Lignes en entrée / Mo", "176 162 / 73,0", "3 741 472 / 1 547,1", "21,2"],
    ["MR1 durée · tâches map · shuffle", "45,5 s · 42 · 14,2 Mo", "123,9 s · 90 · 302,9 Mo", "2,7 · 2,1 · 21,3"],
    ["MR2 durée · HDFS écrit", "24,1 s · 27,8 Mo", "73,6 s · 585,5 Mo", "3,1 · 21,1"],
    ["Étape Iceberg / étape ML", "28 s / 7 s", "70 s / 101 s", "2,5 / 14,4"],
], "T09 — petit vs grand jeu de données, même cluster (results/benchmark_T09.md)", size=9)
P("21 fois plus de données coûtent ≈ 3 fois plus de temps MapReduce : le petit run est dominé par les coûts fixes "
  "(soumission, une JVM par tâche). Tout partage une seule machine, donc aucune accélération n'est revendiquée. "
  "L'exécution spéculative a été désactivée (sur un seul hôte une tentative dupliquée concurrence l'originale).")
P("**T10 — reproductibilité.** Après suppression des volumes HDFS, du cache Maven, des JAR, des sous-ensembles et des "
  "modèles, la commande unique a tout reconstruit : les 90 fichiers extraits ont des SHA-256 identiques, et les 50 "
  "vérifications de données (totaux, compteurs MR1/MR2, enregistrements par reducer, audit des labels, comptes Iceberg) "
  "sont identiques (results/T10_reproducibility.md). Les métriques ML ne diffèrent qu'à cause de l'exclusion de "
  "history_days introduite entre les deux runs ; l'étape ML répétée sur le même export donne les mêmes métriques.")

# ------------------------------------------------------------------ 11 limits
H("11. Limites et perspectives", 1)
B(["Cluster pseudo-distribué sur une seule machine (réplication 1) : les mesures ne décrivent que cette configuration.",
   "Un trimestre et trois modèles Seagate : 264 pannes, 303 lignes positives de test issues de 59 disques ; "
   "intervalles larges (PR-AUC 0,049 – 0,192).",
   "Les pannes sans signal SMART ne peuvent pas être anticipées avec ces attributs.",
   "Scores non calibrés (sous-échantillonnage, poids de classes) ; seuil dépendant de la prévalence de validation.",
   "Mêmes disques en apprentissage et test ; l'évaluation à disques disjoints est plus faible (0,080).",
   "Image Spark officielle en Python 3.8 (fin de vie) : bibliothèques ML figées sur les dernières versions compatibles."])
P("**Perspectives** (dans le périmètre du sujet) : plusieurs trimestres pour augmenter le nombre de pannes, seuils "
  "par modèle de disque, calibration des scores, évaluation par événement de panne plutôt que par ligne, déploiement "
  "sur un vrai cluster multi-nœuds pour mesurer la localité des données.")

H("12. Conclusion", 1)
P("La chaîne demandée est réalisée et exécutée de bout en bout : données vérifiables, chargement HDFS immuable, deux "
  "jobs Java MapReduce significatifs sur YARN, trois tables Iceberg avec snapshots et time travel, protocole ML sans "
  "fuite avec baseline, et classement de risque reproductible. Le modèle détecte une part réelle des pannes annoncées "
  "par des compteurs d'erreur (PR-AUC 0,108 contre 0,0005), mais reste aveugle aux pannes silencieuses et produit "
  "des fausses alertes : c'est un outil de priorisation expérimental, pas un système de maintenance.")

# ------------------------------------------------------------------ annexes
page_break()
H("Annexe A — Correspondance barème → preuves", 1)
T(["Critère (points)", "Preuves dans le dépôt"], [
    ["Analyse des besoins et des données (10)", "§2–3, results/dataset/*_manifest.json, config/selection.json"],
    ["Architecture et justification Lakehouse (20)", "§4, §7, docker-compose.yml, lakehouse/sql/*.sql"],
    ["Implémentation MapReduce (30)", "§5–6, mapreduce/src (MR1, MR2, DiskDayKey, tests), logs YARN"],
    ["Pipeline et intégration (15)", "scripts/pipeline.sh, logs/<run>/pipeline.log, results/runs/<run>/"],
    ["Tests et analyse des résultats (10)", "§8, §10, ml/metrics.json, error_analysis.md, T09"],
    ["Documentation et reproductibilité (10)", "README.md, T10_reproducibility.md, demo.cmd"],
    ["Soutenance et démonstration (5)", "demo.cmd (6 étapes, ≈ 5 min), diapositives"],
], "Barème du sujet et emplacement des preuves", widths=[6, 10.5], size=9)
H("Annexe B — Reproduire", 1)
B(["Démonstration autonome : double-clic sur demo.cmd (cluster, pipeline dev, démonstration qualité, requêtes Iceberg, résultats ML).",
   "Pipeline complet : docker compose run --rm --build pipeline (PROFILE=dev pour le petit jeu).",
   "Vérification de reproductibilité : scripts/verify_reproducibility.py <run A> <run B>."])
H("Liste des figures", 1)
B(figures)
H("Liste des tableaux", 1)
B(tables)

out = os.path.join(ROOT, "docs", "report", "RAPPORT_P01.docx")
doc.save(out)
print("saved", out, "| figures", fig_no[0], "| tables", tab_no[0])
if missing:
    print("MISSING:", *missing, sep="\n  ")
