"""Draw the architecture diagrams of the report (workflow, deployment, MR1 secondary sort) with matplotlib.
Content mirrors docs/REPORT.md section 3 / 4.1; no measured value is drawn here except the run facts quoted."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = os.path.join(os.path.dirname(__file__), "..", "img")
os.makedirs(OUT, exist_ok=True)
C = {"raw": "#E8EEF7", "mr": "#FDEBD3", "ice": "#DFF2E1", "ml": "#F3E5F5", "infra": "#EEEEEE", "edge": "#2F4B7C"}


def box(ax, x, y, w, h, text, color, fs=9, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=color, ec=C["edge"], lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, p, q, label="", fs=7.5, off=(0, 0.12)):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=14, lw=1.3, color=C["edge"]))
    if label:
        ax.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], label, ha="center", va="bottom",
                fontsize=fs, color="#333333", style="italic")


def workflow():
    fig, ax = plt.subplots(figsize=(14, 6.2))
    ax.set_xlim(0, 14.1); ax.set_ylim(0, 6.2); ax.axis("off")
    box(ax, 0.1, 4.4, 2.2, 1.2, "Backblaze\ndata_Q1_2025.zip\n(1,02 Go, SHA-256)", C["raw"], bold=True)
    box(ax, 3.5, 4.4, 2.5, 1.2, "Sous-ensemble\ndéterministe : 90 CSV\n+ manifeste SHA-256", C["raw"])
    box(ax, 7.2, 4.4, 2.2, 1.2, "HDFS /p01/raw\nlecture seule\n+ snapshot HDFS", C["raw"], bold=True)
    box(ax, 10.6, 4.4, 3.3, 1.2, "MR1 (Java MapReduce / YARN)\nvalidation · profilage · doublons\ncleaned · profiles · rejected", C["mr"], bold=True)
    box(ax, 10.6, 2.2, 3.3, 1.2, "MR2 (Java MapReduce / YARN)\nvariables temporelles ≤ t\nlabels (t, t+7] · censure", C["mr"], bold=True)
    box(ax, 5.6, 2.2, 3.4, 1.2, "Iceberg silver\nsilver_observations\nsilver_disk_profiles", C["ice"], bold=True)
    box(ax, 5.6, 0.25, 3.4, 1.2, "Iceberg gold\ngold_features\n(snapshot figé pour le ML)", C["ice"], bold=True)
    box(ax, 0.2, 2.2, 4.4, 1.2, "scikit-learn\nbaseline + RandomForest\nsplit chronologique + purges 7 j", C["ml"], bold=True)
    box(ax, 0.2, 0.25, 4.4, 1.2, "Métriques · figures · model.joblib\nanalyse d'erreurs · classement Top-25", C["ml"])
    arrow(ax, (2.3, 5.0), (3.5, 5.0), "prepare_dataset.py", fs=7)
    arrow(ax, (6.0, 5.0), (7.2, 5.0), "hdfs dfs -put", fs=7)
    arrow(ax, (9.4, 5.0), (10.6, 5.0), "yarn jar MR1", fs=7)
    arrow(ax, (12.25, 4.4), (12.25, 3.4), "yarn jar MR2", off=(0.55, -0.1))
    arrow(ax, (10.6, 4.6), (9.0, 3.2), "Spark SQL INSERT", off=(-0.2, 0.05))
    arrow(ax, (10.6, 2.4), (9.0, 1.1), "Spark SQL INSERT", off=(0.1, 0.05))
    arrow(ax, (5.6, 0.85), (4.6, 2.5), "export Parquet\nVERSION AS OF", off=(-0.35, -0.2))
    arrow(ax, (2.4, 2.2), (2.4, 1.45))
    ax.text(7, 6.0, "Workflow P01 : HDFS → MapReduce MR1/MR2 → Iceberg silver/gold → ML → classement de risque",
            ha="center", fontsize=12, fontweight="bold")
    fig.savefig(os.path.join(OUT, "01_workflow.png"), dpi=170, bbox_inches="tight"); plt.close(fig)


def deployment():
    fig, ax = plt.subplots(figsize=(13, 6.2))
    ax.set_xlim(0, 13); ax.set_ylim(0, 6.4); ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.1, 0.1), 12.8, 5.6, boxstyle="round,pad=0.02", fc="white", ec="#888", lw=1, ls="--"))
    ax.text(0.3, 5.45, "Hôte Docker unique (Windows 11, Docker Desktop : 16 CPU, 7,6 Gio RAM)", fontsize=10, color="#555")
    ax.add_patch(FancyBboxPatch((0.4, 2.9), 7.2, 2.3, boxstyle="round,pad=0.02", fc="#FAFAFA", ec=C["edge"], lw=1))
    ax.text(0.6, 4.95, "Cluster Hadoop 3.3.6 pseudo-distribué (Java 8)", fontsize=10, fontweight="bold")
    box(ax, 0.7, 3.8, 3.1, 0.9, "namenode  :9870\n(HDFS, métadonnées)", C["raw"])
    box(ax, 0.7, 3.05, 3.1, 0.65, "datanode (réplication 1)", C["raw"])
    box(ax, 4.2, 3.8, 3.2, 0.9, "resourcemanager  :8088\n(YARN)", C["mr"])
    box(ax, 4.2, 3.05, 3.2, 0.65, "nodemanager (4 608 Mo)", C["mr"])
    box(ax, 8.4, 3.6, 4.2, 1.5, "builder\nMaven 3.9.9 + JDK 11\nmvn package : 12 tests JUnit → 2 JAR", C["infra"])
    box(ax, 2.0, 0.5, 9.0, 1.6, "workbench (p01-workbench:1.0)\nclient Hadoop · Spark 3.5.5 local + Iceberg 1.8.1 · Python 3.8 (scikit-learn 1.3.2)\n"
        "scripts/pipeline.sh : 8 étapes [1/8] … [8/8]", C["ml"])
    arrow(ax, (10.5, 3.6), (9.0, 2.1), "JAR MR1, MR2", off=(0.6, 0))
    arrow(ax, (4.0, 2.1), (2.2, 3.05), "hdfs dfs / WebHDFS", off=(-0.6, 0))
    arrow(ax, (6.0, 2.1), (5.8, 3.05), "yarn jar", off=(0.45, -0.05))
    ax.text(6.5, 6.15, "Déploiement Docker Compose (une seule commande : docker compose run --rm --build pipeline)",
            ha="center", fontsize=11.5, fontweight="bold")
    fig.savefig(os.path.join(OUT, "02_deploiement.png"), dpi=170, bbox_inches="tight"); plt.close(fig)


def secondary_sort():
    fig, ax = plt.subplots(figsize=(13, 4.6))
    ax.set_xlim(0, 13); ax.set_ylim(0, 4.6); ax.axis("off")
    box(ax, 0.2, 2.6, 2.8, 1.4, "Mr1Mapper\n(1 split = 1 fichier jour)\nparse par nom de colonne", C["mr"], bold=True)
    box(ax, 0.2, 0.4, 2.8, 1.4, "rejected/ (TSV)\nraison · fichier · offset\n+ compteur par raison", "#FBE3E3")
    box(ax, 3.9, 2.6, 3.3, 1.4, "clé DiskDayKey\n(serial, epochDay)\nvaleur ObservationWritable\n(masque de présence → NULL ≠ 0)", C["raw"])
    box(ax, 8.0, 2.6, 2.4, 1.4, "Shuffle\npartition : hash(serial)\ntri : (serial, jour)\ngroupement : serial", C["infra"], fs=8.5)
    box(ax, 11.0, 2.6, 1.85, 1.4, "Mr1Reducer\n1 appel / disque\njours croissants", C["mr"], bold=True, fs=8.5)
    box(ax, 8.0, 0.4, 4.85, 1.4, "doublons (DuplicateResolver) · cleaned CSV · profil disque\nstatut final FAILED / ACTIVE_AT_END / DISAPPEARED\nORDER_VIOLATIONS = 0 vérifié", C["ice"], fs=8.5)
    arrow(ax, (1.6, 2.6), (1.6, 1.8), "invalide", off=(0.45, -0.1))
    arrow(ax, (3.0, 3.3), (3.9, 3.3), "valide")
    arrow(ax, (7.2, 3.3), (8.0, 3.3))
    arrow(ax, (10.4, 3.3), (11.0, 3.3))
    arrow(ax, (11.9, 2.6), (11.0, 1.8))
    ax.text(6.5, 4.4, "MR1 : tri secondaire par disque puis par jour (MR2 réutilise la même clé)", ha="center",
            fontsize=11.5, fontweight="bold")
    fig.savefig(os.path.join(OUT, "03_mr1_tri_secondaire.png"), dpi=170, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    workflow(); deployment(); secondary_sort(); print("diagrams written to", os.path.abspath(OUT))
