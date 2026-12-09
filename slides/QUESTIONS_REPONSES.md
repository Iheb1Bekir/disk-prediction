# Soutenance P01 — questions probables et réponses courtes

**Pourquoi Java MapReduce et pas Spark pour le traitement ? Pourquoi Spark SQL alors ?**
Le sujet impose deux jobs Hadoop MapReduce Java : toute la préparation (validation, profils, variables, labels) est faite
par MR1 et MR2 sur YARN. Spark SQL sert uniquement à écrire et interroger les tables Iceberg (rôle d'intégration).

**Comment marche le tri secondaire ? Pourquoi 4 reducers ?**
Clé composite (serial, jour) ; partitionneur et comparateur de groupement sur le serial seul, tri sur (serial, jour) :
un appel reduce() reçoit tous les jours d'un disque dans l'ordre. Compteur ORDER_VIOLATIONS = 0 le prouve.
4 reducers : charge équilibrée (926 675 … 941 164 enregistrements, écart ≤ 1,6 %) sur une machine.

**Que prouvent les compteurs ?** Cohérence de bout en bout : VALID = CLEANED = lignes silver (3 741 472) ;
FEATURE_ROWS = lignes gold (3 741 208) ; ces égalités sont des assertions SQL qui arrêtent le pipeline si elles échouent.

**Pourquoi seulement 3 modèles Seagate ?** SMART 187/188 sont absents à 100 % chez Toshiba, HGST et WDC ; les mélanger
reviendrait à confondre « non mesuré » et « zéro ». Règle : ≥ 2 000 disques et ≥ 99 % de valeurs pour les 7 attributs.

**Comment évitez-vous la fuite de données ?** Variables calculées uniquement sur les dates ≤ t (test T05), label sur
(t, t+7] ; failure jamais en entrée ; split chronologique avec purges de 7 jours ; imputation et échantillonnage
ajustés sur la seule période d'apprentissage ; history_days exclue car elle code la date.

**PR-AUC 0,108, c'est faible ?** La prévalence est 0,052 % : la baseline a 0,0005, le modèle ≈ 200 fois plus. Au seuil
choisi, une alerte sur 6,6 est une vraie panne sous 7 jours, et 19 des 59 disques en panne sont alertés. L'intervalle
bootstrap par disque est large (0,049 – 0,192) car il n'y a que 59 disques en panne au test.

**Pourquoi pas l'accuracy ?** La baseline « jamais de panne » aurait 99,95 % d'accuracy et ne détecte rien.

**Pourquoi censurer les disques qui disparaissent ?** Sur la fenêtre dev, 7 des 9 « disparus » sont revenus et 2 sont
tombés en panne plus tard : ni « panne » ni « non-panne » n'est juste, donc label NULL.

**Qu'apporte Iceberg par rapport à des dossiers Parquet ?** Schéma imposé, commits atomiques, historique de snapshots
(append prouvé par le parent du snapshot), time travel (VERSION AS OF), métadonnées interrogeables, export ML figé
sur un snapshot précis.

**Comment prouvez-vous la reproductibilité ?** T10 : tout supprimé sauf l'archive, reconstruction en une commande ;
SHA-256 des 90 fichiers identiques, 50/50 vérifications de données identiques.

**Qu'est-ce qui changerait sur un vrai cluster ?** Réplication 3, localité des données (maps data-local au lieu de
rack-local), exécution spéculative utile, temps réellement parallélisés ; la logique des jobs reste la même.

**Pourquoi le modèle rate-t-il certaines pannes ?** Pannes silencieuses : sans compteur d'erreur > 0 avant la panne,
ces 7 attributs ne contiennent aucun signal (rappel 0 % sur ces lignes).
