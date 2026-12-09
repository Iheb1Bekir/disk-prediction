# LinkedIn post — P01 video

**Upload:** `docs/video/P01_LinkedIn.mp4` (1080×1350, 77 s, H.264/AAC, ~17 MB, natural voice-over; key words are on screen, so it also works muted).
**Captions:** when uploading, add `docs/video/P01_LinkedIn.srt` as the caption file (LinkedIn → video settings → captions).
Thumbnail: `docs/video/poster.jpg`. Post it as a native video (not a link), then put the link in the text.
Tag your partner by typing `@` and choosing his profile; tag ISIMA and your supervisor the same way if you wish.

## English (recommended — wider reach)

Hard drives fail every day. Can we see it coming 7 days before? 💽

For our Big Data project at ISIMA, Med Abderrahmen ESSAFI and I built a one-command pipeline that turns
3.7 million raw SMART records into a ranked list of the drives to inspect first:

▸ HDFS + 2 Java MapReduce jobs on YARN — validation, secondary sort, leakage-free 7-day labels, 12 JUnit tests
▸ Apache Iceberg lakehouse — snapshots, time travel, every row checked against MapReduce
▸ RandomForest tested on unseen weeks — PR-AUC 0.108 vs 0.0005 for the baseline (206×)
▸ Reproducible — 2 full runs, 50 checks, 0 differences

The lesson: with 0.05 % positives, accuracy means nothing. PR-AUC, precision of the top alerts and honest limits
(some failures are silent) matter more.

🎥 75-second video below (sound on 🔊)
🔗 Code, report, slides and the live Risk Console: https://iheb1bekir.github.io/disk-prediction/
💻 GitHub: https://github.com/Iheb1Bekir/disk-prediction

Data: Backblaze Drive Stats (Q1 2025).

#BigData #Hadoop #MapReduce #ApacheIceberg #MachineLearning #DataEngineering #PredictiveMaintenance #ISIMA

## Français

Chaque jour, des disques durs tombent en panne. Peut-on le voir venir 7 jours avant ? 💽

Pour notre projet Big Data à l'ISIMA, Med Abderrahmen ESSAFI et moi avons construit un pipeline lancé en une
seule commande, qui transforme 3,7 millions de mesures SMART brutes en une liste des disques à inspecter en priorité :

▸ HDFS + 2 jobs MapReduce en Java sur YARN — validation, tri secondaire, étiquettes à 7 jours sans fuite, 12 tests JUnit
▸ Lakehouse Apache Iceberg — snapshots, time travel, chaque ligne contrôlée par rapport à MapReduce
▸ RandomForest testé sur des semaines jamais vues — PR-AUC 0,108 contre 0,0005 pour la référence (×206)
▸ Reproductible — 2 exécutions complètes, 50 contrôles, 0 différence

La leçon : avec 0,05 % de positifs, l'exactitude ne veut rien dire. La PR-AUC, la précision des premières alertes
et des limites assumées (certaines pannes sont silencieuses) comptent davantage.

🎥 Vidéo de 75 secondes ci-dessous (avec le son 🔊)
🔗 Code, rapport, slides et la Risk Console : https://iheb1bekir.github.io/disk-prediction/
💻 GitHub : https://github.com/Iheb1Bekir/disk-prediction

Données : Backblaze Drive Stats (T1 2025).

#BigData #Hadoop #MapReduce #ApacheIceberg #MachineLearning #DataEngineering #MaintenancePredictive #ISIMA

## Posting tips
- Post Tuesday–Thursday, 8–10 a.m. local time; answer every comment in the first hour.
- First comment: the GitHub link again (`https://github.com/Iheb1Bekir/disk-prediction`).
