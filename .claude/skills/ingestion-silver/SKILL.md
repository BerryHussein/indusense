---
name: ingestion-silver
description: Génère la couche Silver d'un pipeline médaillon dans PostgreSQL à partir du Bronze, de bout en bout, selon le guide « Du bronze au silver » : réception du Bronze (manifeste, portrait, questions au métier, bilan), dictionnaire Silver en YAML contrôlé, les 6 gestes (conversion, harmonisation, copies/conflits, qualification par les data contracts et valeurs atypiques MAD / IQR / LOF / saturation, manquants sans imputation, rapprochement), registres des lignes non retenues, graphiques, rapports, tests, documentation, journal et Git. Use when: silver, couche silver, bronze vers silver, nettoyage, qualité des données, outliers, valeurs atypiques, médaillon étape 2.
---

# Silver (exercice InduSense)

Reproduit tout l'exercice Silver du projet `indusense` : à partir des tables `bronze.*` (skill `ingestion-bronze`),
des data contracts (`contracts/*.yaml`, skill `data-contracts`) et du guide du formateur
`../14_bronze_vers_silver_guide_stagiaires-didactique.md`, produire le schéma `silver` et toute sa documentation.

Question à laquelle le Silver répond : **« que pouvons-nous utiliser, et avec quelles réserves ? »**

Suivre les phases dans l'ordre, avec une liste de tâches. Si une phase est déjà faite (fichier présent, tests OK),
la vérifier puis passer à la suivante. **Présenter le plan et attendre l'accord de l'utilisateur avant d'agir**, puis
s'arrêter après chaque phase pour un compte rendu. Référence complète : `docs/medallion/METHODO_SILVER.md`,
`docs/medallion/PLAN_SILVER.md`, `docs/medallion/CHOIX_SILVER.md`, `IA_Silver.ipynb`.

## Règles absolues

- **Le Bronze n'est jamais modifié.** Un défaut constaté dans le Bronze devient une question au métier ; le corriger
  est une décision de l'utilisateur.
- **Rien n'est supprimé sans motif** : chaque ligne Bronze a un seul statut (`retenue`, `copie`, `conflit`,
  `quarantaine`) et les lignes non retenues sont dans un registre avec leur motif.
- **Signaler, pas effacer** : une valeur atypique reçoit un drapeau, jamais une suppression ni une correction.
- **Aucune valeur inventée** : pas d'imputation par défaut ; un échec de conversion donne `NULL` + valeur d'origine +
  motif, jamais `0`.
- **Aucune décision silencieuse** : une règle inconnue devient une question (`docs/medallion/QUESTIONS_METIER.md`) avec une règle
  « sans réponse » visible. Ne jamais trancher Q03-like (conflits), Q05-like (capacité) à la place du métier.
- **Données personnelles** : colonnes `pii` toujours pseudonymisées, jamais affichées, jamais copiées dans les registres.
  Vérifier avant chaque commit qu'aucun nom ou badge réel n'est dans les fichiers versionnés.
- **Aucun secret** (mot de passe, sel) dans le code, les notebooks, la documentation ou le terminal.
- Branche dédiée (`feature/silver`), jamais `main` ; ne pas pousser sans accord.
- **Vérifier chaque chiffre** cité dans la documentation (ex. lignes distinctes ≠ somme par méthode).

## Phase 0 — Cadrage

1. Lire le guide du formateur, `docs/medallion/PLAN_MEDALLION.md`, `journal/CONTEXTE.md`, les contrats.
2. Vérifier : Docker lancé, `bronze._ingestion_log` présent, `datas/` présent (non versionné).
3. Dépendances : `uv add matplotlib seaborn scipy scikit-learn` ; tester LOF + MAD + un graphique (Python récent :
   vérifier que scikit-learn s'installe).
4. Créer `docs/medallion/PLAN_SILVER.md` (6 phases) et `docs/medallion/CHOIX_SILVER.md` (tableau des choix avec colonne **Avis** vide :
   statut Guide / Interprété / Ajouté / Technique). Expliquer le choix des bibliothèques.

## Phase 1 — Réception du Bronze (lecture seule) — `src/indusense/reception.py`

Les 4 artefacts du guide, sans aucune écriture en base :

| Artefact | Contenu |
|----------|---------|
| Manifeste de lot | lot, table, attendu (fiche d'identité) / lu / chargé / en base, colonnes, SHA-256 du fichier source comparé au fichier actuel, règle de hash |
| Portrait | absences (`NULL` **et** textes d'absence `''`, `'nan'`, `'NA'`…) par colonne, machine, mois ; indice de complétude (hors colonnes `NO DATA`) ; type inféré vs contrat ; hash répétés ; clés répétées (copie / conflit) ; couverture horaire ; valeurs extrêmes répétées (saturation) ; production vs capacité |
| Questions au métier | générées depuis les constats chiffrés → `docs/medallion/QUESTIONS_METIER.md` (Id, constat, question, « sans réponse », réponse, décision, statut) |
| Bilan | attendu vs reçu, colonnes manquantes / inattendues, source inchangée → `GO SILVER AVEC RÉSERVES` ou `LOT À ÉTUDIER` |

Graphiques : absences par colonne, heatmap machine × mois, distribution de la complétude, production vs capacité,
exemple de plafond avec incidents. Rapport `artifacts/silver/<date>/reception_HHMMSS.md`.

Pièges connus : pandas 3 stocke les vides en `'nan'` (texte) ; `itertuples` renomme les colonnes avec espaces
(utiliser `to_dict("records")`) ; fichiers restaurés depuis Git → fins de ligne CRLF (comparer les SHA-256).

## Phase 2 — Dictionnaire Silver — `dictionary/silver.yaml` + `src/indusense/dictionary.py`

- YAML versionné (`version`, `changelog`) **hors** de `contracts/` : par table `source`, `contract`, `grain`, `key`,
  `key_status`, `key_questions`, `excluded` (motif) ; par colonne `source` (ou liste), `convert`, `format`, `type`,
  `unit`, `meaning`, `questions`, `pii`. Plus `absent_texts`, `conversions`, `common_columns`.
- Ne **pas** recopier les contraintes des contrats : les relire pour la documentation.
- Contrôles (12 par table) : chaque colonne Bronze reprise ou exclue avec motif, sources existantes (Bronze, contrat),
  conversion connue, format des dates, type, noms sans `_`, clé composée de colonnes Silver, `pii` contrat = `pii`
  dictionnaire + conversion `pseudonym`, questions existantes dans le registre.
- Documentation générée `docs/medallion/DICTIONNAIRE_SILVER.md` (ne pas l'éditer à la main).

## Phase 3 — Les 6 gestes — `src/indusense/silver.py`

| Geste | Implémentation | Preuve |
|-------|----------------|--------|
| 1. Convertir | `convert_values` selon le dictionnaire ; échec = NULL + valeur + motif | `_conversion_failures`, `_transformations` |
| 2. Harmoniser | renommages, colonnes exclues | `_transformations` |
| 3. Copies / conflits | même clé + même hash = copie (1re ligne gardée) ; contenu différent = règle `duplicate_rule` du dictionnaire si le métier l'a fixée (telemetry : 1re ligne gardée, Q03), sinon conflit (groupe entier, colonnes qui diffèrent) | `_copies`, `_conflicts` |
| 4. Qualifier | règles des contrats sur valeurs typées (`error` → quarantaine, `warning` → drapeau) ; valeurs atypiques par machine | `_quarantine`, `_anomalies`, `_quality_flags` |
| 5. Manquants | aucune imputation, `_missing` | `_transformations` |
| 6. Contrôler | rapprochement exclusif par lot, clés uniques, pseudonymes, chargement `DROP`/`CREATE`/`COPY`, `PRIMARY KEY` | rapport, `_run_log` |

Valeurs atypiques (lignes retenues, par machine) : saturation (extrême répété ≥ 10), MAD (`|0,6745 (x − méd) / MAD| > 3,5`),
IQR (× 1,5), LOF (20 voisins, facteur > 1,5, mesures mises à l'échelle médiane / IQR, lignes complètes). Mettre en
regard avec les incidents des 24 h suivantes (taux par méthode vs toutes lignes). Paramètres dans `_run_log`.

Rapport `silver_HHMMSS.md` (une section par geste) + figures rapprochement, anomalies méthode × colonne, contexte incidents.

## Phase 4 — Graphiques (lecture seule) — `src/indusense/visuals.py`

Une question du guide (§4) par graphique, lecture chiffrée et usage dans `graphiques_HHMMSS.md` :
courbes annuelles d'une machine (médiane + min–max, incidents graves, maintenances, heures atypiques) et zoom horaire
autour d'un incident (marqueur par méthode) — **machine et incident choisis par calcul** ; boîtes par machine
regroupées par modèle (+ production / capacité) ; histogrammes par modèle ; MAD vs LOF (nuage + combinaisons) ;
corrélations Pearson **et** Spearman avec couples présents ; avant / après (quantiles Bronze vs Silver) ; écarts
dans les groupes en conflit. Relire chaque PNG (`Read`) et corriger les défauts d'affichage.

## Phase 5 — Notebook `IA_Silver.ipynb`

Une section par phase, une cellule par étape / geste, markdown explicatif (question, règle, preuve). Générer le
notebook par un script (scratchpad) qui copie les métadonnées de `IA_Bronze.ipynb` et exécute les cellules
(`ast` pour afficher la dernière expression) ; permettre de n'exécuter qu'une phase pour ne pas dupliquer les rapports.

## Phase 6 — Tests, documentation, journal, Git

- Tests pytest sans base (données synthétiques) : conversions (jamais de valeur inventée), concaténation date + heure,
  copies vs conflits, MAD / IQR / LOF signalent sans supprimer, quarantaine vs drapeau, rapprochement exclusif,
  cohérence du dictionnaire, calculs des graphiques.
- `docs/medallion/METHODO_SILVER.md` (objectif, principes, déroulé, formules, structure, résultats, requêtes SQL de
  vérification, limites), `CHOIX_SILVER.md` complété à chaque phase, `QUESTIONS_METIER.md` à jour, `PLAN_SILVER.md`
  coché, `README.md`, `docs/medallion/PLAN_MEDALLION.md`.
- Journal (skill `journal-de-bord`) ; commit par phase sur `feature/silver` après scan des secrets et des données
  personnelles.

## Choix d'interprétation à soumettre à l'utilisateur

Sévérité des avertissements des contrats ; clé et traitement des conflits ; seuils de détection ; niveau de
comparaison (machine / modèle) ; imputation ; fuseau horaire ; correction éventuelle du Bronze.
