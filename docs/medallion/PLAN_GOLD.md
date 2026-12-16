# Plan d'action — Gold (parquet versionné avec DVC)

_Projet `indusense` — 30/11/2026 — rédigé sur `feature/silver`, réalisation prévue sur `feature/gold`_

Références :

- Consigne : « À partir des données Silver, comblées, standardisées, normalisées, vous allez vous poser les bonnes
  questions pour générer le gold dataset : encodage, scaling (si nécessaire), feature engineering, … L'ensemble doit
  être comme d'habitude documenté, vous préparerez le split avant d'exporter vos données vers un fichier au format
  parquet. En outre, vous allez vous aider du document joint pour gérer le versioning du Gold dataset via DVC. »
- Document du formateur : `../18_DVC_GOLD_PARQUET_VERSIONING_LOCAL.md` (atelier DVC local, Python 3.15).
- Couche précédente : [PLAN_SILVER.md](PLAN_SILVER.md), [METHODO_SILVER.md](METHODO_SILVER.md).
- Questions en attente : [QUESTIONS_OUVERTES_BRONZE.md](QUESTIONS_OUVERTES_BRONZE.md),
  [QUESTIONS_OUVERTES_SILVER.md](QUESTIONS_OUVERTES_SILVER.md).

## Objectif

Produire un **jeu de données Gold prêt pour l'apprentissage** (prédire un incident machine), à partir du Silver :
variables calculées sans fuite temporelle, labels confirmés, split préparé, export **parquet** typé, chaque version
**versionnée avec DVC** et documentée.

## Constats de départ (30/11)

| Point | Situation |
|---|---|
| `pyarrow` | Absent du projet (nécessaire pour écrire / relire le parquet) |
| `dvc` | Non installé |
| Python 3.15 | DVC ne le cite pas encore explicitement (signalé par le document 18) : principal risque d'installation |
| Commandes du document | Écrites pour macOS / Linux : à adapter à Windows + uv (`uv add`, Git Bash) |
| Lieu de l'atelier | Le document travaille dans un **dossier séparé** et n'initialise pas DVC dans indusense ; la consigne demande de versionner **notre** Gold |
| Cible (réponse D5 du 30/11) | « On veut inférer les **arrêts non planifiés** : seules les **maintenances réactives** doivent être utilisées » |
| Lien incident ↔ maintenance (G-Q3) | `related_incident_id` de la source incohérent (24 / 25 maintenances réactives sur une autre machine que l'incident lié). **Décision** : arrêt = **dernier incident de la même machine au plus 24 h avant** la maintenance réactive ; incohérence signalée dans le Silver (contrat `machine` 1.2.0, `warning`) |
| Taux de positifs attendu | **25 arrêts non planifiés** (90 maintenances proactives), 13 machines. Horizon 7 jours, une prédiction par jour (G-Q1) : **157 jours-machine positifs sur 5 325 mûrs, soit 2,9 %** |
| Délai incident → maintenance réactive | 0,1 à 3,9 h (médiane 2,7 h) avec le lien retenu ; l'arrêt est daté par **l'incident** (G-Q2) |
| Maturité des labels | Maintenance connue jusqu'au 30/05/2026 22:00 ; règle G-Q3 (24 h) → limite **29/05/2026 22:00** ; 270 jours-machine exclus (label non mûr) |
| Répartition des arrêts | 2025-06 : 3, 07 : 3, 08 : 1, 09 : 3, 10 : 3, 11 : 3, 12 : 2, 2026-01 : 1, 02 : 0, 03 : 0, 04 : 3, 05 : 3 — des arrêts sur toute la période |
| Avant G-Q3 (pour mémoire) | Avec `related_incident_id` : délais 2 à 103 jours, limite 17/02/2026, 3 810 jours mûrs, 0 arrêt dans un test 70 / 15 / 15 — **écarté** |
| Questions Silver | Toutes décidées le 30/11 (formateur, rôle client) : Silver régénéré (`20261130_160807`) — doublons Q03 résolus, horodatages en UTC (Q07), capacité = cadence nominale (Q05) |

## Une contradiction à arbitrer : consigne et document 18

- **La consigne** demande encodage, scaling et feature engineering, puis le split avant l'export.
- **Le document 18 (§ 8.5)** : pas de SMOTE dans le Gold canonique ; encodeurs, scalers et rééquilibrage
  s'ajustent **uniquement sur le train**. Sinon, des statistiques du test fuient dans le train.

Réponse retenue (recommandation G5) : **deux niveaux**, tous deux versionnés par DVC.

| Niveau | Fichier | Contenu |
|---|---|---|
| Canonique | `data/gold/gold.parquet` | Clé, instant de prédiction, variables **brutes** (non transformées), label, colonne `split` (train / valid / test), lien vers le Silver |
| Prêt pour le modèle | `data/gold/model/{train,valid,test}.parquet` | Encodage, imputation et scaling **ajustés sur le train** puis appliqués aux trois parties ; paramètres ajustés exportés (`data/gold/model/preprocessing.json`) |

## Décisions (recommandations retenues, modifiables)

| # | Décision | Recommandation retenue | Alternatives |
|---|---|---|---|
| G1 | Cible | **Décidé 30/11 (D5, G-Q1, G-Q2, G-Q3)** : binaire — au moins un **arrêt non planifié** sur la machine dans l'horizon ; arrêt = **dernier incident de la même machine au plus 24 h avant une maintenance réactive**, daté par l'**incident** (`occurred_at`). Cible gardée malgré 25 arrêts ; évaluation aussi **par arrêt** | Tout incident ; incidents graves ; lien `related_incident_id` (écartés par le client) |
| G2 | Horizon et fenêtres | **Décidé 30/11 (G-Q1)** : horizon **7 jours** ; variables sur fenêtres **24 h, 72 h et 7 jours** (agrégats des mesures horaires) | 24 h / 48 h (écartés) |
| G3 | Instant de prédiction | **Décidé 30/11 (G-Q1)** : **une prédiction par jour et par machine**, en fin de journée (00:00 UTC du lendemain) — ≈ 3 800 lignes mûres | Une par heure (écartée) |
| G4 | Atelier DVC | D'abord dans un **dossier séparé** `../atelier_dvc_gold` (comme le demande le document), puis DVC dans indusense pour le vrai Gold | Directement dans indusense |
| G5 | Niveaux de Gold | **Canonique + prêt pour le modèle** (voir ci-dessus) | Canonique seul ; transformé seul (déconseillé) |
| G6 | Copie dans PostgreSQL (`gold`) | **Optionnelle** : le parquet est le livrable ; une copie en base sert à la consultation dans pgAdmin | Obligatoire / aucune |
| G7 | Fuseau (Q07) | **Réglé le 30/11** : tout est en UTC dans le Silver, rapprochements exacts | — |

## Outils à installer

| Outil | Rôle | Installation |
|---|---|---|
| `pyarrow` | Écrire / relire le parquet | `uv add pyarrow` |
| `dvc` | Versionner le parquet | `uv add dvc` ; en cas d'échec sous Python 3.15 : `uv tool install dvc --python 3.13` (DVC hors de l'environnement du projet, sans contourner l'incompatibilité) |
| Réserve locale DVC | Conserver les octets de chaque version | `../dvc_gold_store/`, hors du dépôt, configurée avec `--local` (chemin non versionné) |

Déjà présents et suffisants : `scikit-learn` (encodeurs, scalers), `pandas`, `matplotlib`, `seaborn`.
Les versions réellement obtenues sont consignées (`uv.lock`, rapport de phase 0).

## Organisation des fichiers

| Rôle | Fichier |
|---|---|
| Plan | `docs/medallion/PLAN_GOLD.md` (ce document) |
| Méthodologie | `docs/medallion/METHODO_GOLD.md` |
| Registre des choix (colonne « Avis ») | `docs/medallion/CHOIX_GOLD.md` |
| Dictionnaire Gold (une colonne = une formule = une fenêtre) | `dictionary/gold.yaml` |
| Contrat Gold (schéma, clé, labels 0 / 1) | `contracts/gold/gold.yaml` |
| Module | `src/indusense/gold.py` |
| Notebook | `IA_Gold.ipynb` |
| Tests | `tests/test_gold.py` |
| Rapport + graphiques | `artifacts/gold/<AAAA-MM-JJ>/` |
| Fiche de chaque version | `docs/medallion/GOLD_VERSIONS.md` |
| Données Gold (suivies par DVC, ignorées par Git) | `data/gold/gold.parquet`, `data/gold/model/` |
| Pointeurs DVC (suivis par Git) | `data/gold/gold.parquet.dvc`, `data/gold/model.dvc` |

## Phase 0 — Cadrage

- [x] Branche `feature/gold` (depuis `feature/silver`)
- [x] Installation `pyarrow` et `dvc` ; vérifications : `uv pip check`, versions de pandas / pyarrow / dvc, `dvc version`
- [x] **Atelier du document 18** dans `../atelier_dvc_gold` (hors du projet) : v1 (3 lignes), v2 (4 lignes), retour
      à v1 puis à v2 avec `git switch` + `dvc checkout`, test de `dvc pull` depuis la réserve
- [x] `dvc init` dans indusense, réserve locale `../dvc_gold_store` (`dvc remote add --local -d`)

> **Résultat phase 0 (30/11)** — rapport `artifacts/gold/2026-11-30/phase0_cadrage.md` :
> Python 3.15.2, pandas 3.1.1, **pyarrow 26.0.1**, **dvc 3.67.1** — `uv pip check` OK, `dvc version` OK : DVC
> fonctionne sous Python 3.15 (plan de secours Python 3.13 inutile). Atelier réussi : v1 = 3 lignes, v2 = 4 lignes,
> retour par `dvc checkout` (cache) et par `dvc pull` (réserve, cache et fichier supprimés). DVC initialisé dans
> indusense ; chemin de la réserve dans `.dvc/config.local` (ignoré par Git). 29 tests OK.

## Phase 1 — Réception du Silver

- [x] Manifeste Silver → Gold : identifiant d'exécution Silver (`silver._run_log`), volumes par table
- [x] Périmètre : lignes **retenues** uniquement ; conflits (Q03) et quarantaines exclus, avec comptes
- [x] Réponses du 30/11 prises en compte : doublons résolus (Q03), UTC (Q07), cadence nominale (Q05), trous à combler
      (Q02), faible production ≠ panne (Q10), aucune donnée opérateur (Q06)
- [x] Événements cibles, maturité des labels, couverture de la télémétrie, aperçu des labels

> **Résultat phase 1 après G-Q3 (30/11)** — **GO GOLD**, rapport `artifacts/gold/2026-11-30/reception_172634.md`, Silver régénéré `20261130_172540` (rapport `silver_172539.md`)
> (règle de contrat `equalsReference` : 24 maintenances signalées) : lien retenu = dernier incident de la même machine
> ≤ 24 h ; 25 arrêts, limite de maturité 29/05/2026 22:00, **5 325 jours-machine mûrs, 157 positifs (2,9 %)** ;
> 270 jours exclus (label non mûr) ; 34 tests OK.
>
> **Première exécution (30/11)** — EN ATTENTE (G-Q3), rapport `artifacts/gold/2026-11-30/reception_165438.md`, notebook `IA_Gold.ipynb` (partie 1),
> module `src/indusense/gold.py`, tests `tests/test_gold.py` (4) :
> Silver conforme (exécution `20261130_160807`, 134 280 heures retenues, 0 conflit, UTC, couverture 100 %,
> ≈ 2 % d'heures incomplètes par machine). **Constat bloquant** : avec `related_incident_id`, 24 / 25 maintenances
> réactives sont sur une autre machine que l'incident lié (délai 2 → 103 jours, croissant avec le n° de maintenance) ;
> chaque maintenance réactive suit un incident de la même machine de 0,1 à 3,9 h. Selon le lien : limite de maturité
> 17/02/2026 (3 810 jours-machine mûrs, 154 positifs) ou 30/05/2026 (5 340, 159). Question G-Q3 posée ; la réponse
> G-Q2 (délai « normal ») est à confirmer.

## Phase 2 — Définir la cible

- [x] Instant de prédiction `t` = fin de chaque journée (00:00 UTC du lendemain), par machine (G3)
- [x] Label = 1 si au moins un **arrêt non planifié** (dernier incident de la même machine au plus 24 h avant une
      maintenance réactive, G-Q3) survient sur la machine dans `]t ; t + 7 jours]` (G1, G2) ; 0 si l'absence est
      observée ; les maintenances proactives (arrêts planifiés) ne sont **pas** des positifs
- [x] **Maturité** : label connu seulement si `t + 7 jours` ≤ fin de la maintenance − 24 h (délai maximal de la règle
      G-Q3) = **29/05/2026 22:00** ; au-delà, lignes exclues avec motif « label non mûr » (borne recalculée à chaque
      version)
- [x] **Maturité** : les jours dont l'horizon n'est pas entièrement observé sont gardés avec un label **inconnu** (NA)
      et un motif (`exclusion_reason`), jamais forcés à 0 ; ils sont exclus de l'apprentissage
- [x] Comptes de labels par classe, par machine et par mois
- [x] Colonnes d'explication `next_stop_incident_id`, `next_stop_at`, `hours_to_next_stop` (évaluation par arrêt) —
      **interdites comme variables** (elles regardent le futur)

> **Résultat phase 2 (30/11)** — statut **OK** (6 / 6 contrôles), rapport `artifacts/gold/2026-11-30/cible_173244.md`,
> `IA_Gold.ipynb` (partie 2), `gold.target_table` (5 tests Gold, 35 au total) : **5 595 jours-machine**, dont
> **5 325 mûrs** (5 168 label 0, **157 label 1**, 2,9 %) et 270 inconnus (fin mai / juin 2026). 24 arrêts couverts
> (le 25ᵉ, le 30/05/2026, est après la limite). 13 machines avec au moins un arrêt (MACH-13 et MACH-14 : aucun).
> **Aucun positif en février et mars 2026** : à prendre en compte pour les bornes du split (phase 5).

## Phase 3 — Feature engineering (passé uniquement, ≤ t)

| Famille | Variables (118 au total) |
|---|---|
| Mesures glissantes (75) | Moyenne, écart-type, min, max, pente sur 24 h, 72 h et 7 jours : température, pression, tension, rotation, pièces |
| Variations (5) | Moyenne du jour − moyenne des 7 jours précédents, par mesure |
| Qualité Silver (10) | Heures avec mesure absente, heures atypiques, heures à une limite physique (Q04) par fenêtre ; jours d'historique |
| Production (2) | Production horaire moyenne / cadence nominale sur 24 h et 7 jours (Q05 : peut dépasser 1) |
| Maintenance (5) | Jours depuis la dernière maintenance (toutes, proactive, réactive) ; nombre et durée sur 30 jours |
| Incidents (13) | Incidents sur 7 et 30 jours, sévérité maximale sur 7 jours, jours depuis le dernier incident, nombre par type sur 7 jours |
| Calendrier (2) | Jour de la semaine en sin / cos (grain journalier : pas d'heure) |
| Machine (6) | Âge, cadence nominale ; catégories brutes `machine_code`, `model`, `production_line`, `criticality` (encodées en phase 6) |

- [x] Chaque variable décrite dans `dictionary/gold.yaml` et `docs/medallion/DICTIONNAIRE_GOLD.md` (générés depuis le code :
      formule, fenêtre, source Silver, unité ; rôles clé / cible / explication interdite)
- [x] Aucune variable issue des pseudonymes d'opérateurs
- [x] **Preuve de non-fuite** : variables recalculées avec les seules données antérieures à `t` (3 dates) = identiques

> **Résultat phase 3 (30/11)** — statut **OK** (5 / 5 contrôles), rapport `artifacts/gold/2026-11-30/variables_174907.md`,
> `IA_Gold.ipynb` (partie 3), 37 tests OK (dont non-fuite et fenêtres) : 5 595 lignes × 118 variables. Non-fuite :
> 0 valeur différente sur 3 dates × 15 machines × 114 variables numériques. Valeurs manquantes à traiter en phase 4 :
> `days_since_reactive` 40,8 % (aucune maintenance réactive antérieure), `days_since_maintenance` /
> `days_since_proactive` 3,8 %, `days_since_incident` 2,9 %, fenêtres incomplètes en début de série (90 à 105 lignes).
> Lecture descriptive (aucune sélection) : heures atypiques du jour (+0,62 écart-type avant un arrêt), température
> maximale et sa hausse, incidents « surchauffe » et « défaut qualité » récents.

## Phase 4 — Combler les manquants

Le Silver est volontairement sans imputation (choix Silver) : on comble ici, de façon documentée.

- [x] Les fenêtres absorbent les trous ; le nombre de mesures manquantes devient une variable (`missing_hours_*`)
- [x] Début de série (< 8 jours observés : fenêtres 7 jours et variation incomplètes) : ligne **non utilisable**, avec
      motif — rien n'est estimé
- [x] « Jours depuis le dernier … » vide (événement jamais survenu depuis le début de l'observation) : borne basse
      (jours depuis le début de l'observation) + indicateur `never_*` — **aucune statistique apprise**, donc aucun
      besoin du split et aucune fuite possible
- [x] Report de la dernière valeur / médiane : **inutile** (0 autre manquant) ; si une version future en a besoin,
      médiane **ajustée sur le train** + indicateur, en phase 6
- [x] Registre d'imputation : colonne, méthode, indicateur, nombre de valeurs comblées

> **Résultat phase 4 (30/11)** — statut **OK** (6 / 6 contrôles), rapport `artifacts/gold/2026-11-30/manquants_175433.md`,
> `IA_Gold.ipynb` (partie 4), 38 tests OK : **5 220 lignes utilisables** (157 positifs, 3,0 %), 270 label non mûr,
> 105 historique < 8 jours (aucun positif perdu). Registre : `days_since_reactive` 2 138 valeurs comblées sur les
> lignes utilisables (machine sans maintenance réactive antérieure), `days_since_incident` 86, `days_since_maintenance`
> et `days_since_proactive` 105. **0 valeur manquante** restante. Colonnes ajoutées : `never_*` (4 variables),
> `usable` et `observed_days` (filtre, pas des variables). Dictionnaire Gold 1.1.0.

## Phase 5 — Split

- [x] **Split temporel** sur les lignes utilisables (09/06/2025 → 22/05/2026), commun à toutes les machines
- [x] **Borne autorisée** : aucun arrêt à moins de 7 jours de part et d'autre (les jours positifs d'un arrêt restent
      dans une seule partie) ; choix : au moins 3 arrêts par partie, puis parts de lignes les plus proches de
      70 / 15 / 15 (`choose_split`, déterministe)
- [x] **Purge de 7 jours** (horizon) avant chaque borne : jours dont la fenêtre de label déborderait sur la partie
      suivante, retirés avec motif (ce sont des négatifs par construction)
- [x] Pas de split aléatoire (autocorrélation journalière → fuite)
- [x] Preuves : dates de chaque partie, lignes et labels par partie, arrêts par partie, 7 contrôles, figure G07

> **Résultat phase 5 (07/12)** — statut **OK** (7 / 7 contrôles), rapport `artifacts/gold/2026-12-07/split_092353.md`,
> `IA_Gold.ipynb` (partie 5), 39 tests OK. Bornes : **b1 = 11/12/2025**, **b2 = 06/02/2026** (00:00 UTC).
>
> | Partie | Période (t) | Lignes | Positifs | Arrêts |
> |--------|-------------|--------|----------|--------|
> | train | 09/06/2025 → 04/12/2025 | 2 685 (53,3 %) | 112 (4,2 %) | 16 |
> | valid | 11/12/2025 → 30/01/2026 | 765 (15,2 %) | 21 (2,7 %) | 3 |
> | test | 06/02/2026 → 22/05/2026 | 1 590 (31,5 %) | 24 (1,5 %) | 5 |
>
> 180 lignes purgées (0 positif). Les parts s'écartent de 70 / 15 / 15 à cause des données : 3 arrêts en valid
> imposent de finir le train avant décembre, et le test contient février–mars sans arrêt. Peu d'arrêts en valid / test :
> métriques à lire **par arrêt** autant que par ligne.

## Phase 6 — Encodage et scaling (ajustés sur le train)

- [x] One-hot de `machine_code`, `model`, `production_line` (catégories du train, inconnu → 0) ; `criticality` ordinale
      LOW < MEDIUM < HIGH (ordre métier, non appris)
- [x] Scaling robuste (médiane / IQR, cohérent avec le Silver) sur les 112 variables numériques, après une imputation
      médiane de sécurité (0 valeur dans cette version) — niveau « prêt pour le modèle » uniquement ; indicateurs
      `never_*` et `dow_sin` / `dow_cos` inchangés
- [x] Ajustement **sur le train seulement** (`ColumnTransformer.fit`), application aux trois parties ; réglages
      exportés en clair (`preprocessing_params` → `preprocessing.json` en phase 7)
- [x] **Aucun rééquilibrage (SMOTE) dans le Gold** ; rapport négatifs / positifs du train donné pour information

> **Résultat phase 6 (07/12)** — statut **OK** (8 / 8 contrôles), rapport
> `artifacts/gold/2026-12-07/pretraitement_101417.md`, `IA_Gold.ipynb` (partie 6), 40 tests OK : 141 variables de
> sortie (112 numériques mises à l'échelle, 22 one-hot, criticité, 4 indicateurs, 2 calendrier) + clé et label ;
> train 2 685, valid 765, test 1 590 lignes ; 0 valeur manquante, 0 catégorie inconnue. Rapport négatifs / positifs
> du train : 23,0. **Décalage saisonnier** : la température médiane baisse de 0,5 IQR en valid et de 0,9 IQR en test
> (train = été-automne, test = hiver-printemps) ; pression, tension, rotation et production stables. À garder en tête
> pour l'évaluation.

## Phase 7 — Export parquet

- [x] Types explicites, ordre stable (`predicted_at`, `machine_code`), clé unique, `index=False`, `engine="pyarrow"`
- [x] Relecture contrôlée (forme, colonnes, types, valeurs) ; contrat **`contracts/gold/gold.yaml`** contrôlé
      (`check_gold_contract`, 33 règles) — sous-dossier pour ne pas être lu par le validateur des sources
- [x] Reproductibilité : deux écritures de la même table → même md5 (une nouvelle version DVC n'apparaît que si les
      données changent)
- [x] Rapports et graphiques : labels par partie (phase 5, G07), distributions train / valid / test (phase 6, G08),
      lecture variables / label (phase 3, G06)

> **Résultat phase 7 (07/12)** — statut **OK**, rapport `artifacts/gold/2026-12-07/export_105326.md`,
> `IA_Gold.ipynb` (partie 7), 41 tests OK.
>
> | Fichier | Lignes | Colonnes | Taille |
> |---------|--------|----------|--------|
> | `data/gold/gold.parquet` (canonique) | 5 595 | 133 | 3,0 Mo |
> | `data/gold/model/train.parquet` | 2 685 | 145 | 1,7 Mo |
> | `data/gold/model/valid.parquet` | 765 | 145 | 0,6 Mo |
> | `data/gold/model/test.parquet` | 1 590 | 145 | 1,0 Mo |
> | `data/gold/model/preprocessing.json` | — | 141 | 23 Ko |
>
> md5 du canonique `d415e3c3…` identique sur deux exécutions. Fichiers **hors Git** : versionnés par DVC en phase 8.

## Phase 8 — Versionner avec DVC

- [x] `dvc add data/gold/gold.parquet data/gold/model` → `dvc push` vers `../dvc_gold_store` (6 fichiers)
- [x] Commit des pointeurs `.dvc`, de `data/gold/.gitignore`, du code ; tag `gold-v1` (local)
- [x] Fiche de version `docs/medallion/GOLD_VERSIONS.md`, **générée depuis les fichiers** (`gold.version_card`) : dates
      couvertes, lignes, labels par classe et par partie, commit du code, exécution Silver, versions des
      dictionnaires et contrats, décisions intégrées, limites
- [x] Restauration testée : fichiers supprimés → `dvc checkout` ; cache **et** fichiers supprimés → `dvc pull` ;
      md5 identiques. Le retour v1 ↔ v2 par `git switch --detach` a été démontré dans l'atelier (phase 0) et sera
      rejoué à la première `gold-v2`
- [ ] À chaque nouvelle décision (plages physiques Q04, nouvelle donnée…) : reconstruction, `gold-v2` avec la raison
      du changement

> **Résultat phase 8 (07/12)** — statut **OK**, rapport `artifacts/gold/2026-12-07/dvc_versioning.md`, 42 tests OK.
> md5 DVC : `gold.parquet` `d415e3c3…`, `model/` `f0361b0e….dir` ; `dvc status` et `dvc status -c` à jour ;
> fiche `docs/medallion/GOLD_VERSIONS.md` (GOLD-V1).

## Phase 9 — Documentation et sauvegarde

- [x] `docs/medallion/METHODO_GOLD.md`, `docs/medallion/CHOIX_GOLD.md` (36 choix, colonne Avis), rapports des phases 0 à 8
- [x] Tests `tests/test_gold.py` (13, 42 au total) : non-fuite temporelle, maturité des labels, split sans
      chevauchement, ajustement sur le train uniquement, clé unique, relecture du parquet, fiche de version
- [x] Journal de bord, `CONTEXTE.md`, README (étape 5 quinquies), `PLAN_MEDALLION.md` (étape 4)
- [x] Commit sur `feature/gold` (branche et tag `gold-v1` poussés le 07/12) ; skill `gold-dvc`

> **Résultat phase 9 (07/12)** — documentation complète ; Gold **terminé en version gold-v1**.

## Règles du process

1. **Aucune fuite temporelle** : une variable à l'instant `t` n'utilise que des données ≤ `t` (testé).
2. **Aucun label inventé** : label inconnu ou horizon non observé → ligne exclue avec motif.
3. **Tout ajustement sur le train** : encodeur, scaler, imputation, rééquilibrage.
4. **Silver et Bronze en lecture seule** ; chaque ligne Gold garde son lien vers le Silver.
5. **Aucune donnée personnelle dans le Gold**.
6. **Le parquet n'entre jamais dans Git** (pas de `git add -f`) : Git garde le `.dvc`, DVC garde les octets.
7. **Chaque version** = `dvc add` → `dvc push` → commit → tag → fiche de version.
8. **Pas de push Git, de push de tags ni de PR sans accord** ; aucun secret dans la configuration DVC
   (`.dvc/config.local` reste ignoré).
