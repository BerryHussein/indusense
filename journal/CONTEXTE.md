# Contexte du projet indusense

_Dernière mise à jour : 2026-12-16_

## Objectif

TP de formation IA : construire un pipeline de données sur les fichiers de `datas/` (incidents, télémétrie,
référentiel machines/maintenance).

1. **Identification** (20/11) : `IA_Ident_files.ipynb` génère une fiche d'identité Markdown par fichier
   dans `artifacts/ingestion/identities/<AAAA-MM-JJ>/<nom>_HHMMSS.md`.
2. **Data contracts** (26/11) : `contracts/*.yaml` définissent ce que chaque source doit contenir ;
   `IA_Contracts.ipynb` / `src/indusense/contracts.py` les contrôlent.
3. **Médaillon** (en cours) : PostgreSQL sous Docker, couches `bronze` ✅ → `silver` ✅ → `gold` ✅ (version **gold-v1**, 07/12).

## État actuel

- Identification : fonctionnelle (3 sources, 4 tables).
- Data contracts : 3 contrats, validateur, notebook, rapports `artifacts/contracts/`, tests. Résultat : aucun contrat
  non conforme, 3 warnings (badge partagé par 2 noms, doublons télémétrie, pièces > capacité horaire).
- Docker : PostgreSQL 15.1 + pgAdmin démarrés depuis `../tools`. Schémas `bronze`, `silver`, `gold` créés.
- **Bronze terminé** : `IA_Bronze.ipynb` + `src/indusense/bronze.py`, méthodologie `docs/medallion/METHODO_BRONZE.md`.
  Tables `bronze.releves_incidents` (1 245), `bronze.telemetry` (135 626), `bronze.machine` (15),
  `bronze.maintenance` (115), journal `bronze._ingestion_log`, rapport `artifacts/bronze/`.
- **Silver terminé** (27/11) : `IA_Silver.ipynb` (réception, dictionnaire, 6 gestes, graphiques), modules
  `reception.py`, `dictionary.py`, `silver.py`, `visuals.py`, dictionnaire `dictionary/silver.yaml`, méthodologie
  `docs/medallion/METHODO_SILVER.md`, choix `docs/medallion/CHOIX_SILVER.md` (48), questions `docs/medallion/QUESTIONS_METIER.md` (Q01–Q11).
  Tables `silver.telemetry` (134 280), `silver.releves_incidents` (1 245), `silver.machine` (15),
  `silver.maintenance` (115) + registres `silver._*` ; 1 346 doubles transmissions écartées (Q03, 1re ligne gardée),
  7 233 heures atypiques signalées.
- **30/11** : réponses du formateur (rôle client) au formulaire Silver reportées et appliquées : dictionnaire 1.1.0,
  contrats `machine` / `telemetry` 1.1.0 (règle de capacité retirée, Q05), horodatages en UTC (Q07), C5 colonnes
  reprises `NULL`. G-Q3 (30/11) : `related_incident_id` incohérent (24 / 25 maintenances réactives sur une autre
  machine) → règle de contrat `equalsReference` (`warning`, contrat `machine` 1.2.0). Silver actuel : `20261130_172540`.
- **Gold terminé** (branche `feature/gold`, méthodologie `docs/medallion/METHODO_GOLD.md`, choix `docs/medallion/CHOIX_GOLD.md`, skill `gold-dvc`) : plan `docs/medallion/PLAN_GOLD.md`, module `src/indusense/gold.py`, notebook
  `IA_Gold.ipynb` (parties 1 à 6), rapports `artifacts/gold/2026-11-30/` et `2026-12-07/`, dictionnaire `dictionary/gold.yaml` +
  `docs/medallion/DICTIONNAIRE_GOLD.md` (générés depuis le code). Cible : arrêt non planifié = dernier incident de la même
  machine ≤ 24 h avant une maintenance réactive (D5, G-Q1–G-Q3) ; label à 7 jours, une ligne par machine et par jour.
  5 595 jours-machine, **5 220 utilisables, 157 positifs (3,0 %)**, 118 variables + 4 indicateurs `never_*`,
  non-fuite prouvée, 0 manquant. Split (07/12) : bornes 11/12/2025 et 06/02/2026, train 2 685 / valid 765 /
  test 1 590 lignes, 16 / 3 / 5 arrêts, purge 7 jours (180 lignes, 0 positif). Prétraitement (07/12) ajusté sur le
  train : RobustScaler + one-hot + criticité ordinale → 141 variables ; décalage saisonnier de la température.
  DVC initialisé (réserve `../dvc_gold_store`, chemin dans `.dvc/config.local`) ; atelier du document 18 dans
  `../atelier_dvc_gold`. Export parquet (07/12) : `data/gold/gold.parquet` (canonique) et `data/gold/model/`
  (train / valid / test + `preprocessing.json`), contrat `contracts/gold/gold.yaml`. **Versionnés par DVC** (07/12) :
  pointeurs `data/gold/*.dvc` dans Git, octets dans le cache et `../dvc_gold_store` ; fiche `docs/medallion/GOLD_VERSIONS.md` ;
  tag `gold-v1`. Retrouver une version : `git switch --detach gold-vN` + `uv run dvc checkout` (ou `dvc pull`).
- Tests : 42 OK (`uv run pytest`).
- Git : `feature/bronze`, `feature/silver`, `feature/gold` poussées ; tag `gold-v1` poussé (`813e43d`).
  Branche courante : **`feature/machine-learning`** (créée depuis `feature/gold`, poussée) — rapport de référence
  `docs/b5_ml/ALGORITHMES_ML.md` (24 algorithmes : fonctionnement, type de problème, famille).
- **ML B5 terminé** (08/12, branche `feature/machine-learning`) : plan `docs/b5_ml/PLAN_ML.md`, formulaire
  `docs/b5_ml/FORMULAIRE_ML.md` (M1–M15), module `src/indusense/ml.py`, notebook `IA_ML.ipynb` (parties 1 à 7), rapport
  `docs/b5_ml/METRIQUES_ML.md` (29 métriques). Régression logistique pondérée sans one-hot machine (M14), `C` = 0,001,
  seuil F2 0,5957 ; test : PR-AUC 0,055 (3,6 fois le plancher), ROC-AUC 0,79, 3 / 5 arrêts annoncés (2 tronqués par la
  maturité), anticipation médiane 5,4 j, 6,7 fausses alertes / semaine. Modèle `models/logreg_v1/` (joblib + fiche
  JSON) suivi par DVC, fiche `docs/MODEL_VERSIONS.md`, tag `model-v1` (poussé avec la branche, 08/12). M13 : notebook seul (pas de
  `METHODO_ML.md` / `CHOIX_ML.md` / `tests/test_ml.py`).
  Pas de PR (après validation du formateur).
- **Comparaison de modèles terminée** (09/12, branche `feature/ml-comparaison`, créée depuis `feature/machine-learning`).
  - Documents : plan `docs/b5_ml/PLAN_ML_COMPARAISON.md`, formulaire `docs/b5_ml/FORMULAIRE_ML_COMPARAISON.md` (C1–C7),
    rapport `docs/b5_ml/COMPARAISON_ML.md`.
  - Code : module `src/indusense/ml_compare.py`, notebook `IA_ML_Comparaison.ipynb` (parties 1 à 4).
  - Modèles comparés : forêt aléatoire (500 arbres, `balanced_subsample`) et `HistGradientBoosting` (`balanced`, sans
    arrêt anticipé). Même préprocesseur que `model-v1`, grilles réglées sur la validation.
  - Résultats sur le test (PR-AUC) : logistique 0,055, boosting 0,042, forêt 0,023.
  - Bootstrap apparié : la forêt est significativement moins bonne ; le boosting n'est pas départagé, mais il fait
    10 fois plus de fausses alertes.
  - **Recommandation : garder `model-v1`.** Pas de `model-v2`. Pas de `tests/test_ml.py` (C5).

- **Optimisation des hyperparamètres terminée** (09/12, branche `feature/ml-optimisation`, créée depuis
  `feature/ml-comparaison`).
  - Documents : plan `docs/b5_ml/PLAN_ML_OPTIMISATION.md`, formulaire `docs/b5_ml/FORMULAIRE_ML_OPTIMISATION.md` (O1–O11),
    synthèse d'une page `docs/b5_ml/OPTIMISATION_ML.md`, support pour l'oral `docs/b5_ml/PROCEDURE_OPTIMISATION.md`.
  - Code : module `src/indusense/ml_optimize.py`, notebook `IA_ML_Optimisation.ipynb` (parties 1 à 5).
  - Méthode : Optuna (TPE, graine 0), avec une validation croisée temporelle sur le train (**3 plis** : 4 auraient
    coupé un arrêt), une purge de 7 jours et la PR-AUC moyenne comme métrique.
  - Recherches : logistique 200 essais (`saga`, `tol=1e-3`), boosting 60 essais (élagage après le pli 2). Elles sont
    enregistrées dans `optuna.db`, hors de Git.
  - **`model-v2`** = logistique optimisée : `C` = 0,0148, `l1_ratio` 0,01, poids des arrêts 1,8, seuil 0,195.
    - Validation croisée 0,135, validation 0,105, test 0,072 (contre 0,055 pour `model-v1`) ; 4,7 fausses alertes par
      semaine ; non significatif.
    - Dossier `models/logreg_v2/` suivi par DVC ; tag `model-v2` poussé ; fiche dans
      `docs/MODEL_VERSIONS.md`.
    - `ml.load_model(model_dir=…)` charge l'une ou l'autre version.
  - Boosting optimisé non adopté (il apprend le train par cœur).
  - MLflow local (`mlflow.db`, `mlruns/`, hors de Git) : 260 essais, 4 modèles finaux, registre
    `indusense-arret-7j` (versions 1 et 2). **Télémétrie de MLflow coupée** dans le code.

- **B7 fait** (14/12, branche `feature/b7-optimisation-explicabilite`, créée depuis `feature/ml-optimisation`) :
  optimisation (Optuna sur XGBoost), éco-conception (CodeCarbon), explicabilité (SHAP), industrialisation
  (`src/indusense/maintenance/`, `config.py`, `scripts/run_maintenance_pipeline.py`).
  - Plan `docs/b7_optimisation_explicabilite/PLAN_B7.md`, formulaire `docs/b7_optimisation_explicabilite/FORMULAIRE_B7.md` (Q1–Q16, toutes les recommandations).
  - B7-0 fait : groupe `ml` (xgboost 3.4.1, shap 0.54.1, codecarbon 3.3.3) ; CodeCarbon **hors ligne** (`FRA`),
    aucune connexion réseau constatée.
  - DL (B6) reporté : B6 pas fait ; TensorFlow indisponible pour Python 3.15.
  - B7-1 à B7-4 faits (baseline XGBoost, Optuna, CodeCarbon, SHAP) : XGBoost optimisé (0,119 VC / 0,078 valid)
    reste sous `model-v2` (0,135 / 0,105) ; décision SHAP proposée (accepter `model-v2`, gold-v2 ensuite) non confirmée.
  - B7-5 fait : code ML découpé en briques `src/indusense/maintenance/` (data, model, train, evaluate, tune,
    carbon, explain) et phases `maintenance/phases/` (b5, comparison, optimization, b7) ; `ml*.py` = réexports ;
    non-régression 21 / 21 ; 60 tests.
  - B7-6 fait : `scripts/run_maintenance_pipeline.py` (idempotent, `logreg` régénère `model-v2`, `--tune` reproductible),
    sorties `reports/maintenance/pipeline/` et `models/pipeline/` (hors Git) ; 64 tests.
  - B7-7 fait : squelette `vision/` (dataset et anomaly codés, le reste « à écrire avec B6 »),
    `scripts/run_vision_pipeline.py` (arrêt propre, code 3, tant que B6 manque) ; 74 tests.
  - B7-8 fait : recommandation **`model-v2`** (fixée avant le test) ; test lu une fois : XGBoost devant en PR-AUC mais
    écarts non significatifs ; `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`, `docs/b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md`, README ; 75 tests. Branche poussée le 14/12 (`bffef8c`).

- **B6 partie 1 faite** (15/12, branche `feature/b6-vision-donnees`, créée depuis `feature/b7-optimisation-explicabilite`) :
  préparation des images MVTec AD `metal_nut` (128 × 128, 20 % des saines en validation, augmentation
  Albumentations). Plan `docs/b6_deep_learning/PLAN_B6.md`, formulaire `docs/b6_deep_learning/FORMULAIRE_B6.md` (Q1–Q12, toutes les recommandations).
  - B6-0 fait : groupe `dl` (albumentations **1.4.18**, scikit-image **0.27.0rc1** : seules versions précompilées
    pour Python 3.15 sous Windows ; opencv, pillow, huggingface_hub) ; vérification de version d'albumentations
    (pypi.org) et télémétrie Hugging Face **coupées** dans `indusense.vision` ; 76 tests.
  - B6-1 fait : `scripts/download_data.py --mvtec` (miroir Hugging Face, révision `8db7371c…` figée, manifeste md5
    `data/manifests/mvtec_metal_nut.csv`, idempotent) ; 335 images RVB 700 × 700 + 93 masques ; DVC
    `data/mvtec/metal_nut.dvc` (réserve locale), tag `mvtec-metal-nut-v1` ; licence **CC BY-NC-SA 4.0** (le « MIT » du
    miroir est erroné) ; fiche `docs/b6_deep_learning/DONNEES_MVTEC.md` ; 79 tests.
  - B6-2 fait : chargement 128 × 128 float32 [0, 1], masques binaires, split 176 / 44 / 115, notebook
    `IA_B6_Vision_Donnees.ipynb` partie 1 ; écrous centrés, orientations **uniformes** (symétrie au quart de tour),
    `flip` = image miroir ; la rotation ± 10° de Q8 est à revoir (décision demandée) ; 83 tests.
  - B6-3 fait : `vision/augment.py` (rotation 0–360° décidée le 15/12, translation / échelle ± 5 %, luminosité /
    contraste ± 10 % ; écartés : retournements, teinte, flou, bruit, découpe), figures, justification ; 86 tests.
  - B6-4 fait : synthèse `docs/b6_deep_learning/B6_DONNEES.md` (justification des transformations, objet / texture), README,
    message du pipeline DL ; 86 tests, notebook ré-exécuté (26 cellules).
  - Partie 2 (auto-encodeur) prévue en **PyTorch** (TensorFlow indisponible pour Python 3.15).

- **B6 partie 2 faite** (15/12, branche `feature/b6-auto-encodeur`, créée depuis `feature/b6-vision-donnees`) :
  auto-encodeur, score d'anomalie, seuil, heatmaps, AUROC. Plan `docs/b6_deep_learning/PLAN_B6_AE.md`, formulaire
  `docs/b6_deep_learning/FORMULAIRE_B6_AE.md` (Q13–Q26, toutes les recommandations) : 2 goulots (ratio 1,5 et 24) × MSE / SSIM,
  choix sur faux défauts de validation, test lu une fois, DVC `model-ae-v1`, notebook `IA_B6_AutoEncodeur.ipynb`.
  - B6-5 fait : torch **2.15.0 CPU** (groupe `dl`), aucune sortie réseau, `model.setup_torch` (graines,
    déterminisme, 6 threads) ; 88 tests.
  - B6-6 fait : `vision/model.py` (auto-encodeur 3 conv / 3 déconv, variantes A 186 371 param. ratio 1,5 et
    B 48 011 param. ratio 24, `summary`, SSIM identique à scikit-image), notebook `IA_B6_AutoEncodeur.ipynb`
    partie 1, figure `b6_ae_goulot.png` ; 94 tests.
  - B6-7 fait : `vision/train.py` (fit, MLflow `indusense-vision`, CodeCarbon, sauvegarde), étude 2 × 2 en
    **200 époques** (Q17 révisée : 30 ne convergeait pas) ; MSE validation A-MSE 0,00087, A-SSIM 0,00071,
    B-MSE 0,00148, B-SSIM 0,00141 ; 29 min, 0,65 gCO₂eq ; modèles dans `models/vision/` (hors Git) ; 97 tests.
  - B6-8 fait : faux défauts sur la validation (`vision/synthetic.py`), 8 combinaisons modèle × carte (carte SSIM
    piégée par le fond, accord de l'utilisateur) ; **retenu avant le test : A-SSIM noté en carte MSE** (AUROC
    validation 0,798), seuil 0,0210 ; `model.CHOSEN` ; goulot large meilleur que l'étroit ; 101 tests.
  - B6-9 fait : test lu une fois ; **AUROC image 0,30** (IC 90 % 0,18–0,43, sous le hasard), pixel 0,72 ;
    1 défaut sur 93 détecté. Le modèle recopie les défauts (identité), le score suit la luminosité ; artefact de
    bord de la perte SSIM (secondaire) ; faux défauts trompeurs. Analyse critique et pistes (PatchCore…) ; 104 tests.
  - B6-10 fait : `scripts/run_vision_pipeline.py` de bout en bout et idempotent (même md5 de poids que l'étude),
    MLflow `indusense-vision-pipeline` ; `models/ae_v1` en DVC, fiche « NON utilisable », tag local `model-ae-v1` ;
    synthèse `docs/b6_deep_learning/B6_AUTOENCODEUR.md`, README ; 105 tests. Branche et tag poussés le 15/12.
  - État des lieux de fin de journée `docs/etats_des_lieux/ETAT_DES_LIEUX_2026-12-15.md` (parties 1 et 2), poussé (`aa3b0e7`).

- **B6 PatchCore en préparation** (16/12, « pour aller plus loin » de la consigne) : plan `docs/b6_deep_learning/PLAN_B6_PATCHCORE.md`,
  formulaire `docs/b6_deep_learning/FORMULAIRE_B6_PATCHCORE.md` (Q27–Q38, toutes les recommandations). Branche prévue
  `feature/b6-patchcore` ; **exception à la règle « aucun modèle téléchargé »** : `torchvision` et les poids de
  WideResNet-50-2, une fois, versionnés avec DVC, puis hors ligne. Implémentation dans le projet (pas d'anomalib),
  réglages de l'article figés, test lu une fois, tag `model-patchcore-v1`. Phases B6-11 à B6-14.
  - B6-11 fait : branche `feature/b6-patchcore` ; torchvision **0.29.2** (roue `py3-none`, seul ajout au verrou) ;
    poids WideResNet-50-2 (131,8 Mo, SHA-256 `95faca4d…`) dans `models/backbones/` en DVC, chargés hors ligne par
    `vision/patchcore.backbone()` ; 107 tests.
  - B6-12 fait : `vision/patchcore.py` complet (caractéristiques, coreset 10 %, score, `build`) ; banque 13 798 patchs
    (56,5 Mo, hors Git), 216 s, 0,08 gCO₂eq ; faux défauts : AUROC 0,994 (contrôle seulement, AE 0,80) ; notebook
    `IA_B6_PatchCore.ipynb` parties 0 à 3 ; banque reproductible (même md5) ; 110 tests ; test pas encore lu.
  - B6-13 fait : test lu une fois, seuil 1,712 pris sur la validation ; **PatchCore AUROC image 0,998** (IC 0,994 –
    1,00), pixel 0,990, **91 défauts sur 93**, 1 fausse alerte sur 22 (AE : 0,300, 1 sur 93) ; 3 erreurs au ras du
    seuil ; 195 Mo à déployer ; PatchCore à retenir, AE baseline pédagogique ; 111 tests.
  - B6-14 fait : `run_vision_pipeline.py --method patchcore` (même md5 de banque, mêmes résultats) ;
    `models/patchcore_v1` en DVC, tag local `model-patchcore-v1` ; synthèse `docs/b6_deep_learning/B6_PATCHCORE.md`, README ;
    112 tests. Branche `feature/b6-patchcore` et tag `model-patchcore-v1` poussés le 16/12 ; PR après validation du formateur.
- **B8 en cours** (16/12, branche `feature/b8-modelcard`, créée depuis `feature/b6-patchcore`) : model card de `model-v2`
  au format Hugging Face. Plan `docs/b8_modelcard/PLAN_B8.md`, formulaire `FORMULAIRE_B8.md` (B8-Q1–Q10, toutes les
  recommandations + notebook + support oral). **Décision SHAP de B7 confirmée** (`model-v2` reste la référence,
  gold-v2 en piste). Fiche dans `docs/b8_modelcard/MODEL_CARD_MODEL_V2.md` (tag DVC `model-v2` intact), licence
  `other`, auteur « équipe projet indusense », contact issues GitHub, aucun e-mail.
  - B8-0 fait : template HF local (hors ligne), `model-v2` relu (PR-AUC test 0,0724), fiche de collecte
    `docs/b8_modelcard/COLLECTE_B8.md`. Choix : contact « issues du dépôt GitHub » **sans URL** ; CO₂ de l'étude
    Optuna du 09/12 = **estimation étiquetée**.
  - B8-1 fait : `src/indusense/modelcard.py`, `scripts/build_model_card.py` (`--check`), fiche
    `docs/b8_modelcard/MODEL_CARD_MODEL_V2.md` (sections factuelles ; régénération identique, hors ligne) ;
    122 tests.
  - B8-2 fait : encadré de confiance, 3 usages, limites (techniques, SHAP, socio-techniques), 7 recommandations.
  - B8-3 fait : évaluation (par arrêt), examen SHAP, impact (mesuré 0,0033 g + estimé ≈ 0,19 g pour l'étude du
    09/12), `model-index` ; seuls Funded by / Paper / Demo restent vides.
  - B8-4 fait : notebook `IA_B8_ModelCard.ipynb`, support `docs/b8_modelcard/SUPPORT_ORAL_B8.md`, liens
    (MODEL_VERSIONS, README, index) ; 125 tests. **B8 terminé** ; branche poussée le 16/12 ; PR après validation du formateur.

## Règles et décisions en vigueur

- **`docs/` rangé par TP** (16/12, branche `feature/b6-patchcore`) : `medallion/`, `b5_ml/`, `b7_optimisation_explicabilite/`,
  `b6_deep_learning/`, `etats_des_lieux/` ; `MODEL_VERSIONS.md` à la racine ; index `docs/README.md`. Les branches plus
  anciennes gardent `docs/` à plat. Nouveaux documents : les ranger dans le dossier de leur TP.
- `datas/` n'est **pas versionné** (noms et badges opérateurs) ; aucun nom ni badge réel dans les fichiers versionnés. Les colonnes personnelles sont marquées `pii: true` dans les contrats et masquées dans les rapports.
- Fiches d'identité : voir skill `identification-fichiers-sources` (étapes 1 à 5, types IDENTITY, BOOLEAN, DATETIME,
  DATE, TIME, INTEGER, FLOAT, CATEGORY, TEXT, NO DATA ; ASCII déclaré UTF-8 ; même HHMMSS par exécution).
- Data contracts : Data Contract Specification 1.1.0 ; règles `error` (bloquant → rejet en Silver) / `warning`
  (tracé) ; bornes métier plausibles. Ne rien assouplir sans accord de l'utilisateur.
- Bronze :
  - une table par table source ; colonnes sources à l'identique en `TEXT`, chacune suivie de `<col>_type`
    (type de la fiche d'identité, `SHA256` si pseudonymisée) ; puis `hash`, `_source_file`, `_source_line`,
    `_batch_id`, `_ingested_at` ;
  - `operator_name` et `operator_badge` pseudonymisés : `sha256(ANONYMISATION_SALT + valeur)` ;
  - `hash = sha256(json([valeurs sources après anonymisation]))` ;
  - Bronze = brut, aucun filtrage ; rechargement complet rejouable.
- Aucun secret dans le code, les notebooks ni le journal (identifiants et sel lus dans `../tools/dock.env`).
- Décision du 26/11 : **ne rien corriger pour l'instant** dans les contrats ni dans la fiche d'identité.
- Silver (27/11) : Bronze laissé en l'état malgré `'nan'` / hash NaN (Q01, Q09) ; conflits Q03 en statu quo
  (résolus le 30/11 : doubles transmissions, 1re ligne gardée) ;
  statuts exclusifs retenue / copie / conflit / quarantaine ; valeurs atypiques = drapeaux (saturation, MAD 3,5,
  IQR 1,5, LOF 20 / 1,5, par machine) ; aucune imputation ; règles dans `dictionary/silver.yaml` + contrats.
- Le guide du formateur pour le Silver est `../14_bronze_vers_silver_guide_stagiaires-didactique.md`.
- Gold : document du formateur `../18_DVC_GOLD_PARQUET_VERSIONING_LOCAL.md` ; règles du plan (aucune fuite temporelle,
  aucun label inventé — inconnu ≠ 0, tout réglage appris sur le train, pas de SMOTE dans le Gold, aucune donnée
  opérateur, le parquet jamais dans Git) ; colonnes `next_stop_*` / `hours_to_next_stop` interdites comme variables ;
  le formateur joue aussi le rôle du client (formulaires `docs/FORMULAIRE_*.md`).

## Environnement

- Windows, VS Code, projet uv, Python 3.15. Kernel : `.venv\Scripts\python.exe`.
- Dépendances : pandas, sqlglot, pyyaml, sqlalchemy, psycopg[binary], python-dotenv, matplotlib, seaborn, scipy,
  scikit-learn, pyarrow 26.0.1, dvc 3.67.1, optuna 5.1.0, mlflow 3.18.1 (+ ipykernel, pytest en dev ; xgboost, shap,
  codecarbon dans le groupe `ml`, installé par défaut).
  CodeCarbon : toujours `OfflineEmissionsTracker(country_iso_code="FRA")` (aucun appel réseau).
  MLflow : toujours couper la télémétrie (`MLFLOW_DISABLE_TELEMETRY=true`, `DO_NOT_TRACK=true`).
- Docker Desktop ; infra de la formation dans `C:\hber\6 - Formation\IA\TP\tools` (`docker-compose.yml`, `dock.env`) :
  `docker compose --env-file dock.env up -d db admin`.
- PostgreSQL : `127.0.0.1:5434`, base `indusense_db`, utilisateur `indusense_user`.
  pgAdmin : http://localhost:8081 (hôte `db`, port 5432 pour enregistrer le serveur).
- Dépôt : https://github.com/BerryHussein/indusense (branche `main` + `feature/bronze`).

## Problèmes rencontrés et solutions

- Notebook pas à jour dans VS Code → `File: Revert File`.
- pandas introuvable → mauvais kernel / `.venv\.venv` imbriqué.
- « not a git repository » → `cd` dans le projet, `git init` ou `safe.directory`.
- Fichiers absents de Source Control → `Developer: Reload Window`, ouvrir le dossier `indusense`.
- Docker « cannot connect to the Docker API » → lancer Docker Desktop.
- Variables du compose non lues → le fichier s'appelle `dock.env` : `--env-file dock.env`.
- Port 5432 occupé par un PostgreSQL local → base exposée sur 5434.
- `datas/` disparu après un changement de branche (fichiers retirés de Git) → restaurer avec `git show <commit>:datas/…`
  puis rétablir les fins de ligne CRLF (comparer le SHA-256 avec `bronze._ingestion_log`).
- Heredoc Bash contenant des apostrophes qui échoue → écrire le script dans un fichier puis l'exécuter.
- Docker Desktop arrêté (requête qui ne répond pas) → le démarrer, attendre `tools-db-1 (healthy)`.
- `dvc pull` refuse d'écraser un fichier absent du cache (« unsaved files ») → protection normale ; ne pas forcer sans
  savoir ce qu'on écrase.

## Prochaines étapes

- PR `feature/machine-learning` après validation du formateur.
- PR `feature/ml-comparaison` → `feature/machine-learning` après validation du formateur (branche poussée le 09/12).
- PR `feature/ml-optimisation` → `feature/ml-comparaison` après validation du formateur (branche et tag `model-v2` poussés le 09/12).
- B7 : décision SHAP confirmée le 16/12 (B8-Q2) ; PR `feature/b7-optimisation-explicabilite` → `feature/ml-optimisation` après validation du formateur.
- B8 : model card de `model-v2` faite (B8-0 à B8-4, branche `feature/b8-modelcard`, poussée le 16/12) ; PR après validation du formateur ; note d'arbitrage à prévoir si demandée.
- B6 : branche `feature/b6-vision-donnees` et tag `mvtec-metal-nut-v1` poussés le 15/12 ; PR après validation du formateur ; partie 2 faite sur `feature/b6-auto-encodeur` (tag `model-ae-v1`), poussés le 15/12 ; PR après validation du formateur ; l'auto-encodeur ne détecte pas (AUROC 0,30) : pistes PatchCore / PaDiM.
- B7 (optimisation) : arbres / XGBoost (`scale_pos_weight`), calibration, grille de `C` élargie, validation croisée
  temporelle, variables relatives à la machine ou à la saison (gold-v2). B8 : documentation.

- Relire `docs/medallion/CHOIX_GOLD.md` (colonne Avis) ; PR `feature/gold` → `main` après validation du formateur.
- (si souhaité) indicateurs métier D5 (incidents par mois, télémétrie journalière, taux d'utilisation) → gold-v2.
- README : adresse e-mail personnelle dans « Étape 6 — Versionner avec Git » (antérieure) — décision de l'utilisateur.
- Pousser `feature/gold` (avec accord) ; PR après validation du formateur.
- Relire `docs/medallion/CHOIX_BRONZE.md` et `docs/medallion/CHOIX_SILVER.md` (colonne Avis) ; Bronze : A5 non répondue.
- Corriger le bug de la fiche d'identité (`maintenance_at` max) quand l'utilisateur le décidera.

## Index du journal

- [2026-11-20](2026-11-20.md) — création du notebook d'identification (CSV + SQL), README, Git, journal de bord, skill d'automatisation.
- [2026-11-26](2026-11-26.md) — plan médaillon, data contracts, Docker/PostgreSQL, ingestion Bronze (méthodologie, notebook, anonymisation, hash).
- [2026-11-27](2026-11-27.md) — choix Bronze, retrait des données personnelles, Silver complet (plan, réception, dictionnaire, 6 gestes, graphiques, méthodologie, skill ingestion-silver).
- [2026-11-30](2026-11-30.md) — formulaires de questions, réponses du formateur appliquées au Silver (Q03, Q05, Q07, C5, G-Q3), plan Gold (DVC), Gold phases 0 à 4.
- [2026-12-07](2026-12-07.md) — Gold phases 5 (split temporel, purge 7 jours), 6 (encodage / mise à l'échelle ajustés sur le train) 7 (export parquet, contrat Gold), 8 (DVC, gold-v1) et 9 (documentation : méthodologie, choix, skill gold-dvc) ; rapport des algorithmes de ML (branche `feature/machine-learning`).
- [2026-12-08](2026-12-08.md) — rapport des métriques d'évaluation ; ML B5 phases 1 à 7 (préparation, déséquilibre, logistique, réglage sans machine, seuil F2, test, modèle `model-v1` versionné par DVC).
- [2026-12-09](2026-12-09.md) — comparaison de modèles : plan, formulaire (C1–C7), branche `feature/ml-comparaison`, phases C0 à C5 (forêt aléatoire et gradient boosting contre `model-v1`, rapport `docs/b5_ml/COMPARAISON_ML.md`, `model-v1` gardé) ; optimisation des hyperparamètres : plan, formulaire (O1–O11), branche `feature/ml-optimisation`, phases O0 à O6 (Optuna, validation croisée temporelle, `model-v2`, MLflow, synthèse `docs/b5_ml/OPTIMISATION_ML.md`).
- [2026-12-14](2026-12-14.md) — B7 : plan, formulaire (Q1–Q16), branche `feature/b7-optimisation-explicabilite`, phase B7-0 (xgboost, shap, codecarbon hors ligne, essai à blanc réseau bloqué), B7-1 à B7-4 (baseline XGBoost, Optuna, CodeCarbon, SHAP), B7-5 (refactor `maintenance/`, 60 tests), B7-6 (pipeline ML en une commande), B7-7 (squelette DL), B7-8 (synthèse : `model-v2` recommandé, test lu une fois).
- [2026-12-15](2026-12-15.md) — B6 partie 1 : plan, formulaire (Q1–Q12), branche `feature/b6-vision-donnees`, phase B6-0 (groupe `dl`, albumentations 1.4.18, sorties réseau cachées coupées), B6-1 (téléchargement `metal_nut`, manifeste, DVC), B6-2 (chargement, split, géométrie des pièces), B6-3 (augmentation, rotation 0–360°), B6-4 (synthèse `docs/b6_deep_learning/B6_DONNEES.md`, README) ; B6 partie 2 : plan, formulaire (Q13–Q26), branche `feature/b6-auto-encodeur`, B6-5 (torch CPU, reproductibilité), B6-6 (auto-encodeur, summary, SSIM), B6-7 (entraînement 2 × 2, 200 époques), B6-8 (faux défauts, choix A-SSIM / carte MSE avant le test), B6-9 (test : AUROC 0,30, analyse critique), B6-10 (pipeline DL idempotent, DVC `model-ae-v1`, synthèse `docs/b6_deep_learning/B6_AUTOENCODEUR.md`), push de la branche et du tag `model-ae-v1`, état des lieux de fin de journée.
- [2026-12-16](2026-12-16.md) — B6 PatchCore : plan, formulaire (Q27–Q38) et report des réponses (téléchargement de torchvision et de WideResNet-50-2 autorisé), B6-11 (torchvision 0.29.2, poids en DVC, chargement hors ligne), B6-12 (banque PatchCore, contrôle sur faux défauts 0,994), B6-13 (test : PatchCore 0,998 contre AE 0,30), B6-14 (pipeline `--method patchcore`, DVC `model-patchcore-v1`, synthèse `docs/b6_deep_learning/B6_PATCHCORE.md`), push, rangement de `docs/` par TP, état des lieux `docs/etats_des_lieux/ETAT_DES_LIEUX_2026-12-16.md` ; B8 : plan, formulaire (B8-Q1–Q10), branche `feature/b8-modelcard`, B8-0 (collecte, décision SHAP confirmée), B8-1 (module et script de la model card), B8-2 (usages, limites, encadré de confiance), B8-3 (évaluation, SHAP, impact environnemental), B8-4 (notebook, support pour l'oral, liens).
