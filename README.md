# InduSense — Identification des fichiers sources

Projet de TP (formation IA). Un notebook Python lit les données brutes de `datas/`
(fichiers CSV et script SQL) et produit, pour chaque fichier, une **fiche d'identité Markdown** :
source, taille, encodage, volumétrie, colonnes avec type inféré et statistiques.

## Structure du projet

```
indusense/
├── datas/                         # données d'origine — NON versionnées (données personnelles) : à copier depuis le support de formation
│   ├── releves_incidents.csv
│   ├── telemetry.csv
│   └── machine.sql.txt            # script PostgreSQL (tables machine et maintenance)
├── contracts/                     # data contracts (Data Contract Specification 1.1.0)
│   ├── releves_incidents.yaml
│   ├── telemetry.yaml
│   └── machine.yaml               # modèles machine + maintenance
├── artifacts/
│   ├── ingestion/identities/
│   │   └── <AAAA-MM-JJ>/          # fiches générées, une série par exécution
│   │       ├── releves_incidents_HHMMSS.md
│   │       ├── telemetry_HHMMSS.md
│   │       └── machine_HHMMSS.md
│   ├── contracts/<AAAA-MM-JJ>/    # rapports de contrôle des contrats
│   ├── bronze/<AAAA-MM-JJ>/       # rapports d'ingestion Bronze
│   ├── silver/<AAAA-MM-JJ>/       # rapports Silver (réception…) + figures_HHMMSS/
│   └── gold/<AAAA-MM-JJ>/         # rapports Gold (réception, cible, variables, split, export, DVC)
├── src/indusense/                 # package Python du projet
│   ├── contracts.py               # validateur des data contracts
│   ├── db.py                      # connexion PostgreSQL, schémas
│   ├── bronze.py                  # ingestion Bronze
│   ├── reception.py               # Silver phase 1 : réception du Bronze
│   ├── dictionary.py              # Silver phase 2 : dictionnaire
│   ├── silver.py                  # Silver phase 3 : les 6 gestes, chargement
│   ├── visuals.py                 # Silver phase 4 : graphiques
│   ├── gold.py                    # Gold : cible, variables, manquants, split, encodage, export, versions
│   ├── config.py                  # B7 : chemins (calculés depuis le projet), graine, pays CodeCarbon, horizon
│   ├── maintenance/               # B7 : code ML par responsabilité
│   │   ├── data.py  model.py  train.py  evaluate.py  tune.py  carbon.py  explain.py
│   │   └── phases/                # déroulé de chaque exercice : b5, comparison, optimization, b7
│   ├── vision/                    # B6 : MVTec AD (dataset, augment), auto-encodeur PyTorch (model, train), anomaly, synthetic, patchcore, figures
│   ├── modelcard.py               # B8 : model card de model-v2 (template Hugging Face local, sources versionnées)
│   └── ml.py, ml_compare.py, ml_optimize.py, ml_b7.py   # réexports (compatibilité des notebooks)
├── scripts/
│   ├── run_maintenance_pipeline.py  # pipeline ML en une commande (B7)
│   ├── run_vision_pipeline.py       # B6 : pipeline DL en une commande (auto-encodeur retenu ou --method patchcore)
│   ├── download_data.py             # B6 : téléchargement de MVTec AD (--mvtec), révision figée, manifeste md5
│   └── build_model_card.py          # B8 : génère la model card de model-v2 (--check : fiche à jour ?)
├── reports/maintenance/           # rapports B7 : référence, carbone, SHAP, arbitrage, sorties du script
├── reports/vision/                # B6 : figures/, entrainement/ (étude, émissions), evaluation/ (test), pipeline/
├── tests/                         # tests pytest (contrats, bronze, réception, maintenance, pipeline, vision, model card)
├── dictionary/silver.yaml         # dictionnaire Silver (règles de transformation)
├── dictionary/gold.yaml           # dictionnaire Gold (généré depuis gold.py)
├── contracts/gold/gold.yaml       # contrat du Gold (contrôlé à l'export)
├── data/gold/                     # Gold parquet — octets suivis par DVC, seuls les *.dvc sont dans Git
├── data/mvtec/                    # B6 : images MVTec AD metal_nut — octets suivis par DVC (metal_nut.dvc dans Git)
├── data/manifests/                # B6 : manifeste md5 des images (dans Git)
├── models/                        # modèles (model.joblib + card.json) — suivis par DVC, seuls les *.dvc dans Git
├── .dvc/                          # configuration DVC (réserve locale dans .dvc/config.local, non versionné)
├── docs/                          # un dossier par TP (medallion, b5_ml, b7_…, b6_…, b8_modelcard) + MODEL_VERSIONS.md ; index : docs/README.md
├── IA_Ident_files.ipynb           # notebook d'identification des fichiers
├── IA_Contracts.ipynb             # notebook de contrôle des data contracts
├── IA_Bronze.ipynb                # notebook d'ingestion Bronze
├── IA_Silver.ipynb                # notebook Silver (réception, dictionnaire, 6 gestes, graphiques)
├── IA_Gold.ipynb                  # notebook Gold (parties 1 à 7)
├── IA_ML.ipynb                    # notebook ML B5 : premier modèle de prédiction des pannes (parties 1 à 7)
├── IA_B7_Optimisation_Explicabilite.ipynb  # B7 : Optuna, CodeCarbon, SHAP, industrialisation, synthèse (parties 1 à 8)
├── IA_B6_Vision_Donnees.ipynb     # B6 partie 1 : images MVTec AD, préparation et augmentation (parties 1 et 2)
├── IA_B6_AutoEncodeur.ipynb       # B6 partie 2 : auto-encodeur, entraînement, seuil, heatmaps, évaluation (parties 1 à 4)
├── IA_B6_PatchCore.ipynb          # B6 pour aller plus loin : PatchCore, test, comparaison avec l'auto-encodeur (parties 0 à 5)
├── IA_B8_ModelCard.ipynb          # B8 : model card de model-v2, les 4 étapes de la consigne, contrôles
├── pyproject.toml / uv.lock       # dépendances (gérées avec uv)
└── README.md
```

## Étape 1 — Prérequis

- [uv](https://docs.astral.sh/uv/) (gestion de Python et des dépendances)
- [Git](https://git-scm.com/download/win)
- VS Code avec les extensions **Python** et **Jupyter**

## Étape 2 — Installer l'environnement

Depuis la racine du projet (le dossier `indusense`, pas `.venv`) :

```
uv sync
```

Cela crée `.venv/` avec Python 3.15 et les dépendances : `pandas`, `sqlglot`, `pyyaml` (+ `ipykernel` et `pytest` en développement).

## Étape 3 — Choisir le kernel dans VS Code

1. Ouvrir le dossier `indusense` avec **File → Open Folder…**
2. Ouvrir `IA_Ident_files.ipynb`
3. En haut à droite, **Select Kernel → Python Environments → `.venv`**
   (chemin : `.venv\Scripts\python.exe`)

## Étape 4 — Exécuter le notebook

Cliquer sur **Run All**. Le notebook enchaîne 7 étapes :

1. Configuration : imports, chemins, fichiers sources
2. Fonctions utilitaires : taille, encodage, séparateur
3. Inférence des types de colonnes
4. Statistiques par colonne
5. Lecture des fichiers SQL avec sqlglot
6. Construction des fiches d'identité
7. Exécution : écriture des fichiers dans `artifacts/ingestion/identities/<date du jour>/`

Pour ajouter un fichier à traiter, il suffit de l'ajouter au dictionnaire `SOURCES` de l'étape 1.

## Étape 5 — Lire les fiches générées

Chaque fiche suit le même plan :

| Section | Contenu |
| --- | --- |
| Étape 1 — Fichier source | Source, Filesize, Charset |
| Étape 2 — Traitement | ProcessBeginAt, ProcessEndAt |
| Étape 3 — Volumétrie | Rows Number, Cols Number (par table pour le SQL) |
| Étape 4 — Colonnes et types inférés | Colname, Infered Type (+ Declared Type pour le SQL) |
| Étape 5 — Statistiques | Min, Max, Mean et Median pour les colonnes numériques et dates |

Types inférés possibles : `IDENTITY`, `BOOLEAN`, `DATETIME`, `DATE`, `TIME`, `INTEGER`, `FLOAT`,
`CATEGORY`, `TEXT`, ainsi que `NO DATA` pour une colonne SQL déclarée mais jamais alimentée.

## Étape 5 bis — Data contracts

Les fiches d'identité **constatent** ce que contient chaque fichier ; les **data contracts** (`contracts/*.yaml`,
standard [Data Contract Specification 1.1.0](https://datacontract.com)) **définissent** ce qu'il doit contenir :
types, champs obligatoires, clés, valeurs autorisées, plages, clés étrangères entre fichiers et règles de qualité.

Exécuter le contrôle :

- dans VS Code : ouvrir `IA_Contracts.ipynb` puis **Run All** ;
- ou en ligne de commande : `uv run python -m indusense.contracts` (code retour 1 si un contrat est non conforme).

Un rapport est écrit par contrat dans `artifacts/contracts/<AAAA-MM-JJ>/<nom>_HHMMSS.md` avec le statut
`CONFORME`, `CONFORME AVEC AVERTISSEMENTS` (règle `warning` en défaut) ou `NON CONFORME` (règle `error` en défaut),
la liste des règles en défaut avec des exemples de lignes, puis le détail de toutes les règles.

Tests du validateur : `uv run pytest`.

## Étape 5 ter — Ingestion Bronze (PostgreSQL)

Méthodologie : [docs/medallion/METHODO_BRONZE.md](docs/medallion/METHODO_BRONZE.md).

1. Démarrer la base (dossier `../tools`) : `docker compose --env-file dock.env up -d db admin`
2. Créer les schémas : `uv run python -m indusense.db`
3. Avoir des fiches d'identité à jour (`IA_Ident_files.ipynb`)
4. Ouvrir `IA_Bronze.ipynb` puis **Run All**

Résultat : une table par table source dans le schéma `bronze` (`releves_incidents`, `telemetry`, `machine`,
`maintenance`), avec pour chaque colonne source une colonne `<col>_type`, une colonne `hash` (SHA-256 de la ligne),
des colonnes de traçabilité `_*`, les données opérateur pseudonymisées (sha256 + sel), le journal
`bronze._ingestion_log` et un rapport dans `artifacts/bronze/<AAAA-MM-JJ>/rapport_HHMMSS.md`.

## Étape 5 quater — Silver

Méthodologie : [docs/medallion/METHODO_SILVER.md](docs/medallion/METHODO_SILVER.md) — plan : [docs/medallion/PLAN_SILVER.md](docs/medallion/PLAN_SILVER.md) — choix : [docs/medallion/CHOIX_SILVER.md](docs/medallion/CHOIX_SILVER.md) —
questions au métier : [docs/medallion/QUESTIONS_METIER.md](docs/medallion/QUESTIONS_METIER.md).

Phase 1 (réception du Bronze, lecture seule) : base démarrée et Bronze chargé, puis `IA_Silver.ipynb` → **Run All**.
Produit le manifeste de lot, le portrait du Bronze (absences, complétude, formats, copies / conflits, saturations,
production vs capacité), le registre des questions et le bilan de réception dans
`artifacts/silver/<AAAA-MM-JJ>/reception_HHMMSS.md` (+ graphiques `figures_HHMMSS/`).

Phase 2 (dictionnaire Silver) : règles de transformation dans `dictionary/silver.yaml` (nom, source, conversion,
type, unité, clé, questions) ; contrôles de cohérence et documentation générée
[docs/medallion/DICTIONNAIRE_SILVER.md](docs/medallion/DICTIONNAIRE_SILVER.md) — même notebook, section phase 2.

Phase 3 (les 6 gestes) : conversion, harmonisation, copies / conflits, qualification (règles des contrats + valeurs
atypiques par machine : saturation, MAD, IQR, LOF), manquants, rapprochement. Crée les tables `silver.telemetry`,
`silver.releves_incidents`, `silver.machine`, `silver.maintenance` (lignes retenues, avec drapeaux) et les registres
`silver._conflicts`, `_copies`, `_quarantine`, `_anomalies`, `_conversion_failures`, `_transformations`, `_run_log` ;
rapport `artifacts/silver/<AAAA-MM-JJ>/silver_HHMMSS.md`.

Phase 4 (graphiques, lecture seule) : courbes par machine avec incidents et maintenances, boîtes et histogrammes par
modèle, MAD vs LOF, corrélations Pearson / Spearman, avant / après ; rapport
`artifacts/silver/<AAAA-MM-JJ>/graphiques_HHMMSS.md`.

## Étape 5 quinquies — Gold (parquet versionné avec DVC)

Méthodologie : [docs/medallion/METHODO_GOLD.md](docs/medallion/METHODO_GOLD.md) — plan : [docs/medallion/PLAN_GOLD.md](docs/medallion/PLAN_GOLD.md) — choix :
[docs/medallion/CHOIX_GOLD.md](docs/medallion/CHOIX_GOLD.md) — versions : [docs/medallion/GOLD_VERSIONS.md](docs/medallion/GOLD_VERSIONS.md) — dictionnaire :
[docs/medallion/DICTIONNAIRE_GOLD.md](docs/medallion/DICTIONNAIRE_GOLD.md).

Jeu de données de prédiction : **arrêt non planifié dans les 7 jours**, une ligne par machine et par jour. Base
démarrée et Silver chargé, puis `IA_Gold.ipynb` → **Run All** : réception du Silver, cible, 122 variables (sans fuite
temporelle, prouvé), manquants, split temporel avec purge, encodage / mise à l'échelle ajustés sur le train, export :

- `data/gold/gold.parquet` — canonique (variables brutes, label, `split`, motifs d'exclusion) ;
- `data/gold/model/{train,valid,test}.parquet` + `preprocessing.json` — prêt pour le modèle.

Versioning DVC (réserve locale `../dvc_gold_store`, à déclarer une fois par machine) :

```
uv run dvc remote add --local -d reserve_locale "<chemin absolu de ../dvc_gold_store>"
uv run dvc pull                                    # récupérer les données de la version courante
git switch --detach gold-v1 ; uv run dvc checkout  # revenir à une version
```

Publier une nouvelle version : `uv run dvc add data/gold/gold.parquet data/gold/model`, `uv run dvc push`, fiche
dans `docs/medallion/GOLD_VERSIONS.md`, commit des `.dvc`, tag `gold-vN`.

## Étape 5 sexies — Machine learning B5 (prédire la panne)

Plan et décisions : [docs/b5_ml/PLAN_ML.md](docs/b5_ml/PLAN_ML.md) — choix : [docs/b5_ml/FORMULAIRE_ML.md](docs/b5_ml/FORMULAIRE_ML.md) —
versions du modèle : [docs/MODEL_VERSIONS.md](docs/MODEL_VERSIONS.md) — références :
[docs/b5_ml/ALGORITHMES_ML.md](docs/b5_ml/ALGORITHMES_ML.md), [docs/b5_ml/METRIQUES_ML.md](docs/b5_ml/METRIQUES_ML.md).

Premier modèle sur gold-v1 : **régression logistique** pondérée (`class_weight="balanced"`), sans identité de
machine, `C` et seuil réglés sur la validation, test évalué une seule fois. Sur le test : PR-AUC 3,6 fois le hasard,
3 arrêts sur 5 annoncés (anticipation médiane 5,4 jours), environ une fausse alerte par jour pour le parc.

`uv run dvc pull` (Gold et modèle), puis `IA_ML.ipynb` → **Run All** (la base PostgreSQL n'est pas nécessaire).
Le notebook recharge le modèle versionné sans le réécrire. Utiliser le modèle :

```python
from indusense import ml
model, card = ml.load_model()                       # models/logreg_v1/ (joblib : fichiers de confiance seulement)
alerte = model.predict_proba(X)[:, 1] >= card["decision_threshold"]
```

### Comparaison de modèles

Rapport : [docs/b5_ml/COMPARAISON_ML.md](docs/b5_ml/COMPARAISON_ML.md) ; plan : [docs/b5_ml/PLAN_ML_COMPARAISON.md](docs/b5_ml/PLAN_ML_COMPARAISON.md) ;
choix : [docs/b5_ml/FORMULAIRE_ML_COMPARAISON.md](docs/b5_ml/FORMULAIRE_ML_COMPARAISON.md).

Deux modèles alternatifs sont comparés à `model-v1`, une **forêt aléatoire** et un **gradient boosting** :
- mêmes données, même préprocesseur, même découpage ;
- hyperparamètres réglés sur la validation ;
- test lu une seule fois par modèle.

Résultats sur le test :

| Modèle | PR-AUC | ROC-AUC | Fausses alertes / semaine |
|---|---|---|---|
| Régression logistique (`model-v1`) | **0,055** | **0,79** | **6,7** |
| Gradient boosting | 0,042 | 0,73 | 66,8 |
| Forêt aléatoire | 0,023 | 0,51 | 103,4 |

**Recommandation : garder `model-v1`.**
- Contre la forêt, l'écart est significatif.
- Contre le boosting, l'écart n'est pas significatif en PR-AUC, mais le boosting produit 10 fois plus de fausses
  alertes ; à écart non significatif, la règle est de garder le modèle le plus simple.
- La logistique est aussi la plus interprétable et la moins chère.

Aucun `model-v2` n'est produit à cette étape. Il viendra de l'optimisation, ci-dessous.

Pour reproduire : `uv run dvc pull`, puis ouvrir `IA_ML_Comparaison.ipynb` et lancer **Run All**. Comptez plusieurs
minutes : les grilles de réglage sont recalculées.

### Optimisation des hyperparamètres (`model-v2`)

Synthèse d'une page : [docs/b5_ml/OPTIMISATION_ML.md](docs/b5_ml/OPTIMISATION_ML.md) ; plan :
[docs/b5_ml/PLAN_ML_OPTIMISATION.md](docs/b5_ml/PLAN_ML_OPTIMISATION.md) ; choix :
[docs/b5_ml/FORMULAIRE_ML_OPTIMISATION.md](docs/b5_ml/FORMULAIRE_ML_OPTIMISATION.md).

**Méthode** :
- **Optuna** (TPE et pruning), avec une validation croisée **temporelle** sur le train uniquement : 3 plis, purge de
  7 jours, aucun arrêt coupé ;
- métrique optimisée : la PR-AUC moyenne ;
- essais : 200 pour la logistique, 60 pour le boosting.

**Résultat** : la logistique optimisée devient **`model-v2`**.
- Réglage : `C` = 0,015, presque L2, poids des arrêts 1,8.
- Sur le test : PR-AUC de 0,055 à 0,072 et fausses alertes de 6,7 à 4,7 par semaine, avec les mêmes 3 arrêts annoncés
  sur 5. Le gain n'est pas significatif, mais il va dans le même sens en validation croisée, en validation et sur le
  test.
- Le boosting optimisé n'est pas adopté : il apprend le train par cœur.

**Pour reproduire** : `uv run dvc pull`, puis ouvrir `IA_ML_Optimisation.ipynb` et lancer **Run All**.
- Les études Optuna sont relues depuis `optuna.db` (hors de Git). Si le fichier est absent, elles sont relancées :
  environ 55 min, avec des résultats identiques grâce à la graine.
- On peut aussi lancer chaque étude à part, avec `uv run python -m indusense.ml_optimize logistic` (ou `boosting`).

**Charger un modèle versionné** :

```python
from pathlib import Path
from indusense import ml
model, card = ml.load_model(model_dir=Path("models") / "logreg_v2")   # model-v2 ; sans argument : model-v1
alerte = model.predict_proba(X)[:, 1] >= card["decision_threshold"]
```

**MLflow** : le suivi est local (`mlflow.db` et `mlruns/`, hors de Git), et la télémétrie est coupée. Pour ouvrir
l'interface, dans PowerShell :

```
$env:MLFLOW_DISABLE_TELEMETRY='true'; $env:DO_NOT_TRACK='true'; uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000
```

Puis ouvrir http://127.0.0.1:5000 et l'expérience `indusense-optimisation` : 260 essais et 4 modèles finaux.

### B7 — Optimisation, éco-conception, explicabilité, industrialisation

Synthèse : [docs/b7_optimisation_explicabilite/B7_SYNTHESE.md](docs/b7_optimisation_explicabilite/B7_SYNTHESE.md) ; support pour l'oral :
[docs/b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md](docs/b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md) ; plan : [docs/b7_optimisation_explicabilite/PLAN_B7.md](docs/b7_optimisation_explicabilite/PLAN_B7.md) ; choix :
[docs/b7_optimisation_explicabilite/FORMULAIRE_B7.md](docs/b7_optimisation_explicabilite/FORMULAIRE_B7.md) ; refactor : [docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md](docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md).

- **Optimisation** : XGBoost avec Optuna (40 essais, pruning par itérations) : 0,119 en validation croisée,
  0,078 en validation, sous `model-v2` (0,135 / 0,105).
- **Éco-conception** : CodeCarbon **hors ligne** (France) ; chercher plus large coûte 3,4 fois plus de CO₂ sans gain.
- **Explicabilité** : SHAP ; impact diffus, aucune fuite.
- **Recommandation** : **`model-v2`**, décidée avant de lire le test ; sur le test (5 arrêts), aucun écart
  significatif entre modèles.

**Pipeline ML en une commande** (depuis la racine du projet) :

```bash
uv run python scripts/run_maintenance_pipeline.py --model xgboost --tune --n-trials 40
uv run python scripts/run_maintenance_pipeline.py --model logreg          # régénère model-v2 à l'identique
uv run python scripts/run_maintenance_pipeline.py --help                  # toutes les options
```

Sorties : `reports/maintenance/pipeline/<modèle>/` (tableau d'arbitrage, émissions, figures SHAP, `run.json`) et
`models/pipeline/<modèle>/` (hors Git). Relancé, le script redonne les mêmes scores et remplace son run MLflow
(expérience `indusense-pipeline`).

**Pipeline DL** : `uv run python scripts/run_vision_pipeline.py` (voir la section B6 partie 2 ci-dessous).

**Tests** : `uv run pytest -q`.

### B6 (partie 1) — Données images : MVTec AD `metal_nut`

Synthèse et justification des transformations : [docs/b6_deep_learning/B6_DONNEES.md](docs/b6_deep_learning/B6_DONNEES.md) ; fiche des données :
[docs/b6_deep_learning/DONNEES_MVTEC.md](docs/b6_deep_learning/DONNEES_MVTEC.md) ; plan : [docs/b6_deep_learning/PLAN_B6.md](docs/b6_deep_learning/PLAN_B6.md) ; choix :
[docs/b6_deep_learning/FORMULAIRE_B6.md](docs/b6_deep_learning/FORMULAIRE_B6.md).

```bash
uv run python scripts/download_data.py --mvtec           # télécharge metal_nut (166 Mo, révision figée) ou vérifie
uv run python scripts/download_data.py --mvtec --check   # vérifie le manifeste md5 sans réseau
dvc pull data/mvtec/metal_nut.dvc                         # variante : depuis la réserve DVC locale
```

Puis ouvrir `IA_B6_Vision_Donnees.ipynb` et **Run All** (environ 30 s) :

- **Préparation** : 128 × 128, [0, 1], masques binaires ; split 176 train / 44 validation (saines) / 115 test.
- **Géométrie mesurée** : pièces centrées, orientations uniformes, `flip` = image miroir.
- **Augmentation** (saines d'entraînement seulement) : rotation 0 à 360°, translation et échelle ± 5 %,
  luminosité / contraste ± 10 % ; retournements, teinte, flou, bruit et découpe écartés.
- Figures dans `reports/vision/figures/`.

Importer albumentations via `indusense.vision` : le package coupe sa vérification de version en ligne.

### B6 (partie 2) — Auto-encodeur et détection d'anomalies

Synthèse et analyse critique : [docs/b6_deep_learning/B6_AUTOENCODEUR.md](docs/b6_deep_learning/B6_AUTOENCODEUR.md) ; plan :
[docs/b6_deep_learning/PLAN_B6_AE.md](docs/b6_deep_learning/PLAN_B6_AE.md) ; choix : [docs/b6_deep_learning/FORMULAIRE_B6_AE.md](docs/b6_deep_learning/FORMULAIRE_B6_AE.md) ; modèle :
`model-ae-v1` ([docs/MODEL_VERSIONS.md](docs/MODEL_VERSIONS.md)).

- **PyTorch 2.15 (CPU)** au lieu de Keras / TensorFlow (indisponible pour Python 3.15).
- 4 auto-encodeurs (goulot large / étroit × perte MSE / SSIM), 200 époques, suivis par MLflow (`indusense-vision`)
  et CodeCarbon (0,65 gCO₂eq au total).
- Choix **avant le test**, sur des faux défauts dessinés sur la validation : goulot large, perte SSIM, carte MSE.
- **Test (lu une fois) : AUROC image 0,30**, sous le hasard ; AUROC pixel 0,72. Le modèle recopie les défauts (piège
  de l'identité) : **non utilisable** pour trier des pièces. Pistes : PatchCore / PaDiM, validation sur de vrais
  défauts.

```bash
uv run python scripts/run_vision_pipeline.py                  # combinaison retenue : ~10 min, même modèle (md5) à chaque relance
uv run python scripts/run_vision_pipeline.py --variant B --loss mse --map mse   # une autre combinaison
uv run dvc pull models/ae_v1.dvc                              # le modèle model-ae-v1 depuis la réserve DVC locale
```

Sorties : `reports/vision/pipeline/<catégorie>/<run>/` (run.json, tableaux du test, heatmaps) et
`models/vision/pipeline/` (hors Git) ; run MLflow `indusense-vision-pipeline`, remplacé à chaque relance. Puis ouvrir
`IA_B6_AutoEncodeur.ipynb` et **Run All** (les 4 modèles de l'étude sont relus, ou réentraînés s'ils manquent).

### B6 (pour aller plus loin) — PatchCore contre l'auto-encodeur

Synthèse et analyse critique : [docs/b6_deep_learning/B6_PATCHCORE.md](docs/b6_deep_learning/B6_PATCHCORE.md) ; plan :
[docs/b6_deep_learning/PLAN_B6_PATCHCORE.md](docs/b6_deep_learning/PLAN_B6_PATCHCORE.md) ; choix :
[docs/b6_deep_learning/FORMULAIRE_B6_PATCHCORE.md](docs/b6_deep_learning/FORMULAIRE_B6_PATCHCORE.md) ; modèle : `model-patchcore-v1`
([docs/MODEL_VERSIONS.md](docs/MODEL_VERSIONS.md)).

- PatchCore compare chaque zone de l'image à une mémoire de zones saines décrites par un réseau ImageNet **figé**
  (WideResNet-50-2) : rien n'est reconstruit, rien n'est entraîné.
- **Exception à la règle « aucun modèle téléchargé »** (accord Q28) : `torchvision` et les poids du réseau, une fois,
  vérifiés (SHA-256) et versionnés avec DVC (`models/backbones.dvc`) ; ensuite, tout tourne hors ligne.
- **Test (lu une fois, même seuil que l'AE) : AUROC image 0,998**, 91 défauts détectés sur 93 (auto-encodeur : 0,30,
  1 sur 93), 1 fausse alerte sur 22. **Méthode à retenir** ; limites : 3 erreurs au ras du seuil, fausses alertes
  mesurées sur 22 saines seulement, 195 Mo à déployer.

```bash
uv run dvc pull models/backbones.dvc models/patchcore_v1.dvc   # poids du réseau et banque model-patchcore-v1
uv run python scripts/run_vision_pipeline.py --method patchcore  # ~6 min, même banque (md5) à chaque relance
```

Puis ouvrir `IA_B6_PatchCore.ipynb` et **Run All** (la banque est relue, ou reconstruite en 4 min si elle manque).

### B8 — Model card de `model-v2`

La fiche : [docs/b8_modelcard/MODEL_CARD_MODEL_V2.md](docs/b8_modelcard/MODEL_CARD_MODEL_V2.md) (template officiel
Hugging Face). Support pour l'oral : [docs/b8_modelcard/SUPPORT_ORAL_B8.md](docs/b8_modelcard/SUPPORT_ORAL_B8.md) ;
plan : [docs/b8_modelcard/PLAN_B8.md](docs/b8_modelcard/PLAN_B8.md) ; choix :
[docs/b8_modelcard/FORMULAIRE_B8.md](docs/b8_modelcard/FORMULAIRE_B8.md) ; source de chaque fait :
[docs/b8_modelcard/COLLECTE_B8.md](docs/b8_modelcard/COLLECTE_B8.md).

- La fiche s'ouvre sur un encadré **« Quand faire confiance / quand se méfier »** : environ 9 alertes sur 10 sans
  panne, 2 pannes sur 5 non annoncées, jamais de décision automatique.
- Le contenu suit le template :
  - trois usages (direct, en aval, hors périmètre) ;
  - biais, risques et limites, et recommandations ;
  - évaluation détaillée par arrêt, seuil 0,1950 et sa règle ;
  - impact environnemental : mesuré par CodeCarbon, et estimé pour l'étude Optuna du 09/12 ;
  - métadonnées `model-index`.
- La fiche est **générée par le code** à partir des sources versionnées : fiche du modèle (DVC), Gold, rapports de
  B7. Elle est rangée dans `docs/`, et non à côté du modèle, pour ne pas changer l'empreinte DVC du tag `model-v2`.
- **Aucune sortie réseau** : template livré avec `huggingface_hub`, ni `validate()` ni `push_to_hub`. Aucun e-mail,
  aucun nom de compte.

```bash
uv run dvc pull models/logreg_v2.dvc data/gold/gold.parquet.dvc   # si le modèle ou le Gold manquent
uv run python scripts/build_model_card.py --check                 # la fiche versionnée est-elle à jour ?
uv run python scripts/build_model_card.py                         # régénère la fiche (identique à l'octet)
```

Puis ouvrir `IA_B8_ModelCard.ipynb` et **Run All** (les 4 étapes de la consigne, réseau coupé dans la première cellule).

## Étape 6 — Versionner avec Git

Configuration locale (ce dépôt uniquement) :

```
git config user.name "Hussein BERRY"
git config user.email "berryhussein@hotmail.fr"
```

Puis dans VS Code, panneau **Source Control** (`Ctrl+Shift+G`) :
**Commit**, puis **Publish Branch** la première fois, puis **Sync Changes** les fois suivantes.

## Dépannage

| Problème | Solution |
| --- | --- |
| `No module named 'pandas'` | Mauvais kernel : sélectionner `.venv` (étape 3). Vérifier qu'il n'existe pas de dossier `.venv\.venv` imbriqué. |
| `not a git repository` | Le terminal n'est pas dans le projet : `cd "C:\hber\6 - Formation\IA\TP\indusense"` |
| Notebook vide ou pas à jour dans VS Code | `Ctrl+Shift+P` → **File: Revert File** |
