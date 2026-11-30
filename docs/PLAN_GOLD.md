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
| Taux de positifs attendu | **25 maintenances réactives** (90 proactives) pour 15 machines : avec une prédiction par heure et un horizon de 24 h, ≈ 0,5 % de positifs et 3 ou 4 événements dans le test → déséquilibre très fort (G-Q1) |
| Délai incident → maintenance réactive | 40 h minimum, **36 jours en médiane**, 103 jours au maximum (UTC) : l'instant de l'arrêt est à préciser (G-Q2) |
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
| G1 | Cible | **Révisé 30/11 (D5)** : binaire — au moins une **maintenance réactive** (arrêt non planifié) sur la même machine dans l'horizon. Instant de l'arrêt (incident lié ou maintenance) à confirmer (G-Q2) | Tout incident (ancienne proposition, écartée par D5) ; par type d'incident |
| G2 | Horizon et fenêtres | **Horizon 24 h** ; variables sur fenêtres **6 h et 24 h** (le document cite 24 h et une consolidation de 48 h) | Horizon 48 h ; fenêtres 1 h / 12 h / 72 h |
| G3 | Instant de prédiction | **Chaque heure de télémétrie de chaque machine** (≈ 130 000 lignes) | Une prédiction par jour et par machine |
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
| Plan | `docs/PLAN_GOLD.md` (ce document) |
| Méthodologie | `docs/METHODO_GOLD.md` |
| Registre des choix (colonne « Avis ») | `docs/CHOIX_GOLD.md` |
| Dictionnaire Gold (une colonne = une formule = une fenêtre) | `dictionary/gold.yaml` |
| Contrat Gold (schéma, clé, labels 0 / 1) | `contracts/gold.yaml` |
| Module | `src/indusense/gold.py` |
| Notebook | `IA_Gold.ipynb` |
| Tests | `tests/test_gold.py` |
| Rapport + graphiques | `artifacts/gold/<AAAA-MM-JJ>/` |
| Fiche de chaque version | `docs/GOLD_VERSIONS.md` |
| Données Gold (suivies par DVC, ignorées par Git) | `data/gold/gold.parquet`, `data/gold/model/` |
| Pointeurs DVC (suivis par Git) | `data/gold/gold.parquet.dvc`, `data/gold/model.dvc` |

## Phase 0 — Cadrage

- [ ] Branche `feature/gold` (depuis `feature/silver`)
- [ ] Installation `pyarrow` et `dvc` ; vérifications : `uv pip check`, versions de pandas / pyarrow / dvc, `dvc version`
- [ ] **Atelier du document 18** dans `../atelier_dvc_gold` (hors du projet) : v1 (3 lignes), v2 (4 lignes), retour
      à v1 puis à v2 avec `git switch` + `dvc checkout`, test de `dvc pull` depuis la réserve
- [ ] `dvc init` dans indusense, réserve locale `../dvc_gold_store` (`dvc remote add --local -d`)

## Phase 1 — Réception du Silver

- [ ] Manifeste Silver → Gold : identifiant d'exécution Silver (`silver._run_log`), volumes par table
- [ ] Périmètre : lignes **retenues** uniquement ; conflits (Q03) et quarantaines exclus, avec comptes
- [ ] Réponses du 30/11 prises en compte : doublons résolus (Q03), UTC (Q07), cadence nominale (Q05), trous à combler
      (Q02), faible production ≠ panne (Q10), aucune donnée opérateur (Q06)

## Phase 2 — Définir la cible

- [ ] Instant de prédiction `t` = chaque heure de télémétrie par machine (G3)
- [ ] Label = 1 si au moins une **maintenance réactive** (arrêt non planifié) sur la même machine dans `]t ; t + horizon]`,
      0 si l'absence est observée (G1, G2) ; les maintenances proactives (arrêts planifiés) ne sont **pas** des positifs
- [ ] Avant de figer G2 / G3 : nombre de positifs par horizon (24 h, 48 h, 7 jours) et par grain (heure, jour) —
      seulement 25 événements (G-Q1)
- [ ] **Maturité** : les heures dont l'horizon n'est pas entièrement observé (fin des données, trous) sont **exclues
      avec motif, jamais forcées à 0**
- [ ] Comptes de labels par classe, par machine et par mois

## Phase 3 — Feature engineering (passé uniquement, ≤ t)

| Famille | Variables |
|---|---|
| Mesures glissantes | Moyenne, écart-type, min, max, pente sur 6 h et 24 h : température, pression, tension, rotation, pièces |
| Variations | Écart à l'heure précédente, écart à la moyenne 24 h |
| Production | Rapport production / capacité horaire (sens à confirmer : Q05) |
| Qualité Silver | Nombre de drapeaux atypiques et de saturations dans la fenêtre ; nombre de mesures manquantes |
| Maintenance | Temps depuis la dernière maintenance, type (proactive / réactive) |
| Historique d'incidents | Nombre d'incidents sur les 7 derniers jours, temps depuis le dernier incident |
| Calendrier | Heure et jour de la semaine en sin / cos |
| Machine | Code machine, modèle (encodés en phase 6) |

- [ ] Chaque variable décrite dans `dictionary/gold.yaml` (formule, fenêtre, source Silver, unité)
- [ ] Aucune variable issue des pseudonymes d'opérateurs

## Phase 4 — Combler les manquants

Le Silver est volontairement sans imputation (choix Silver) : on comble ici, de façon documentée.

- [ ] Les fenêtres absorbent les trous ; le nombre de mesures manquantes devient une variable
- [ ] Le reste : report de la dernière valeur connue limité à N heures, ou médiane de la machine **calculée sur le train**
- [ ] Registre d'imputation : colonne, méthode, nombre de valeurs comblées par partie

## Phase 5 — Split

- [ ] **Split temporel** ≈ 70 / 15 / 15 (train / valid / test), commun à toutes les machines
- [ ] **Écart de purge égal à l'horizon (24 h)** entre les parties : retrait des heures dont la fenêtre de label
      chevaucherait la partie suivante
- [ ] Pas de split aléatoire (autocorrélation horaire → fuite)
- [ ] Preuves : dates de chaque partie, lignes et labels par partie, tests de non-chevauchement

## Phase 6 — Encodage et scaling (ajustés sur le train)

- [ ] One-hot du code machine et du modèle
- [ ] Scaling robuste (médiane / IQR, cohérent avec le Silver) — utile pour les modèles linéaires et les réseaux de
      neurones, inutile pour les arbres : appliqué uniquement au niveau « prêt pour le modèle »
- [ ] Ajustement **sur le train seulement**, application aux trois parties ; paramètres exportés
- [ ] **Aucun rééquilibrage (SMOTE) dans le Gold** : à faire au moment de l'entraînement, sur le train

## Phase 7 — Export parquet

- [ ] Types explicites, ordre stable (`predicted_at`, `machine_code`), clé unique, `index=False`, `engine="pyarrow"`
- [ ] Relecture contrôlée (forme, colonnes, types) ; contrat `contracts/gold.yaml` contrôlé
- [ ] Rapport de contrôles et graphiques (labels par partie, distributions train / test, corrélations variables / label)

## Phase 8 — Versionner avec DVC

- [ ] `dvc add data/gold/gold.parquet` et `dvc add data/gold/model` → `dvc push` vers `../dvc_gold_store`
- [ ] Commit des pointeurs `.dvc`, des `.gitignore`, du code ; tag `gold-v1`
- [ ] Fiche de version dans `docs/GOLD_VERSIONS.md` : dates couvertes, lignes, labels par classe et par partie,
      commit du code, version du Silver, état des questions ouvertes, décision
- [ ] Test de retour à `gold-v1` (`git switch --detach gold-v1` + `dvc checkout`)
- [ ] À chaque nouvelle réponse (G-Q1, G-Q2, plages physiques Q04…) : reconstruction, `gold-v2` avec la raison du changement

## Phase 9 — Documentation et sauvegarde

- [ ] `docs/METHODO_GOLD.md`, `docs/CHOIX_GOLD.md`, rapports
- [ ] Tests `tests/test_gold.py` : non-fuite temporelle, maturité des labels, split sans chevauchement, ajustement sur
      le train uniquement, clé unique, relecture du parquet
- [ ] Journal de bord, `CONTEXTE.md`, README, `PLAN_MEDALLION.md` (étape 4)
- [ ] Commit sur `feature/gold` (push et tags avec accord) ; skill `gold-dvc`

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
