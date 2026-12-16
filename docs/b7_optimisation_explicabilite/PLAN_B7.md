# Plan — B7 : optimisation, éco-conception, explicabilité et industrialisation

_Consigne : `../b7_optimisation_explicabilite.md` (lue le 14/12/2026). Ce plan s'appuie sur ce qui existe déjà
dans le projet (B5, comparaison, optimisation du 09/12)._

## 1. La consigne en clair

Le Product Owner pose deux problèmes :

1. **Analyser le modèle de panne sous trois angles** (chantier 1) :
   - **Optimiser** avec Optuna, mais dans un budget borné (nombre d'essais + durée) ;
   - **Mesurer** le coût énergétique et carbone avec CodeCarbon, et raisonner en « coût par point de PR-AUC » ;
   - **Expliquer** les décisions avec SHAP (global, local, dépendances) et vérifier la cohérence métier.
2. **Industrialiser** (chantier 2) : sortir la logique des notebooks vers des fichiers `.py` rangés par
   responsabilité (`src/`), et écrire des **pipelines exécutables en une commande** (`scripts/`), pour le ML
   (maintenance) **et** le Deep Learning (anomalies).

**La règle des trois couches**, fil rouge de tout le B7 :

| Couche | Rôle | Ce qu'elle ne fait pas |
|---|---|---|
| Notebook | explorer, raconter, afficher les figures | contenir la logique |
| `src/indusense/` | la logique : fonctions qui **renvoient** des valeurs, testables | `print` décoratifs, chemins en dur |
| `scripts/` | enchaîner les briques de `src/` en une commande, avec des options | calculer quoi que ce soit lui-même |

**Livrables attendus** : notebook d'optimisation et d'explicabilité, tableau baseline → tuné, historique et
importance Optuna, comparatif éco (tableau + graphe perf vs CO₂), SHAP (summary + waterfall commentés + diagnostic),
code dans `src/indusense/{maintenance,vision}/` sans chemin en dur, deux pipelines `scripts/run_*_pipeline.py`,
tableau d'arbitrage avec une recommandation.

## 2. Écarts entre la consigne et notre projet

La consigne est écrite pour un projet « type ». Le nôtre diffère sur plusieurs points ; il faut les assumer et
les expliquer à l'oral plutôt que de les masquer.

| Consigne | Notre projet | Conséquence |
|---|---|---|
| Gold **horaire**, labels multi-horizons (`label_failure_next_24h`, 6 h, 48 h) | Gold **journalier**, un seul label : arrêt non planifié **dans les 7 jours** | L'option `--horizon` n'accepte que 7 ; changer d'horizon = nouveau Gold (gold-v2), hors B7 |
| Fichier `indusense_gold.parquet` | `data/gold/gold.parquet` (gold-v1, suivi par DVC) | Chemin pris dans `config.py` |
| Modèle de départ : le meilleur **XGBoost** de B5 | Pas de XGBoost : logistique (`model-v1`, `model-v2`), forêt et `HistGradientBoosting` | Construire une **baseline XGBoost** (phase B7-1) avec le même protocole |
| CV temporelle (`TimeSeriesSplit`) | Déjà fait : **3 plis** à fenêtre croissante, purge de 7 jours, bornes qui ne coupent aucun arrêt | On réutilise nos plis, plus honnêtes que `TimeSeriesSplit` |
| Optuna TPE + pruning | Déjà fait le 09/12 (logistique et boosting) | On réutilise le code ; nouveauté : XGBoost, budget en temps, pruning par itérations |
| Suivi MLflow | Déjà en place (local, télémétrie coupée, registre `indusense-arret-7j`) | Réutilisé tel quel |
| Notebooks `01_maintenance_ml.ipynb`, `04_deep_learning_anomalies.ipynb` | `IA_ML.ipynb`, `IA_ML_Comparaison.ipynb`, `IA_ML_Optimisation.ipynb` ; **pas de notebook DL** | Cartographie sur nos notebooks |
| Auto-encodeur MVTec AD (B6) | **B6 pas encore fait** (ni consigne, ni données MVTec, ni modèle) | La pipeline DL ne peut pas « repartir » d'un modèle existant (voir B7-7) |
| `uv sync --group dl` avec **TensorFlow** | Python **3.15** : TensorFlow n'a **aucune** version installable (vérifié) ; PyTorch 2.15 l'est | Choix à faire pour le DL : PyTorch, ou un environnement Python 3.12 séparé |
| Notebooks qui contiennent la logique | Nos notebooks **importent déjà** `src/` (`run_*`) | Le refactor est une **réorganisation par responsabilité**, pas une extraction depuis zéro |
| `config.py`, `MODELS_DIR`, `RANDOM_SEED`… | Pas de `config.py` ; chaque module a ses constantes (`PROJECT_ROOT` dans `db.py`) | À créer (B7-5) |

Paquets à ajouter, disponibles pour Python 3.15 (vérifié) : `xgboost` 3.4.1, `shap` 0.54.1, `codecarbon` 3.3.3.

## 3. Ce qu'on garde des exercices précédents

- **Gold gold-v1** et son split temporel : train 2 685 / validation 765 / test 1 590 lignes ; le **test reste
  intouché** jusqu'à la synthèse.
- **Plis de validation croisée** de `ml_optimize.make_folds` (3 plis, purge 7 jours) et la **PR-AUC moyenne**.
- **Règles de prudence** : réglage figé avant le test, règle d'adoption décidée d'avance, bootstrap apparié par
  arrêt, « à quasi-égalité, le plus simple ».
- **Références à battre** : `model-v1` (CV 0,129, validation 0,095) et `model-v2` (CV 0,135, validation 0,105).

## 4. Les phases

Chaque phase suit le rythme habituel : code dans `src/`, appel dans le notebook, contrôles OK / KO, journal, commit
avec accord.

### Phase B7-0 — Cadrage et environnement — ✅ 14/12

- Branche `feature/b7-optimisation-explicabilite`, créée depuis `feature/ml-optimisation`.
- Groupe de dépendances `ml` dans `pyproject.toml` (`xgboost`, `shap`, `codecarbon`), comme le demande la consigne
  (`uv sync --group ml`).
- Essai à blanc : XGBoost entraîné sur le train, `TreeExplainer` SHAP, tracker CodeCarbon.
- **Vérifier que CodeCarbon n'envoie rien sur internet** : utiliser `OfflineEmissionsTracker(country_iso_code="FRA")`
  (pas de géolocalisation par IP, pas d'API), et contrôler qu'il n'y a pas de télémétrie, comme pour MLflow.

> **Pourquoi** : on vérifie que tout s'installe et fonctionne avant de construire, et on évite qu'un outil de mesure
> communique à notre insu.

**Résultats (14/12)** :
- Branche `feature/b7-optimisation-explicabilite` créée depuis `feature/ml-optimisation` (`42e7733`).
- `uv add --group ml` : `xgboost` 3.4.1, `shap` 0.54.1, `codecarbon` 3.3.3 (+ 13 dépendances). **Aucune version de
  paquet existant n'a changé** (comparaison de `uv.lock`). `[tool.uv] default-groups = ["dev", "ml"]` : un simple
  `uv sync` ne retire pas le groupe `ml`.
- Essai à blanc, **avec toute connexion réseau bloquée** dans le processus : **0 tentative de connexion**.
  - CodeCarbon : le client de télémétrie existe dans le paquet mais n'est appelé nulle part ;
    `OfflineEmissionsTracker(country_iso_code="FRA")` ne géolocalise pas et n'utilise pas l'API.
  - **Mesure réelle du processeur** : CodeCarbon lit le compteur d'énergie de Windows (« Windows EMI », équivalent
    RAPL) sur l'AMD Ryzen 5 PRO 5650U ; la mémoire vive, elle, est **estimée** (20 W constants). Pas de GPU.
  - XGBoost par défaut (`scale_pos_weight` = 23,0, `tree_method="hist"`, graine 0) : ajustement 1,5 s, 0,012 Wh,
    0,0005 gCO₂eq. PR-AUC validation **0,037** (ROC-AUC 0,41), train **1,00** : par défaut, XGBoost apprend le train
    par cœur, comme les arbres du 09/12.
  - Deux ajustements identiques : probabilités **exactement égales** (déterminisme).
  - SHAP `TreeExplainer` : 765 × 126 valeurs en 0,1 s ; `LinearExplainer` sur `model-v2` : OK. Le prétraitement
    produit **126 variables** (sans le one-hot machine, M14).
  - Callback XGBoost lu tous les 25 arbres : OK (base du pruning par itérations).
- 42 tests OK.
- À noter pour la suite : `save_to_file` est déprécié dans CodeCarbon 3.3 (utiliser `output_methods`).

### Phase B7-1 — Baseline XGBoost et métrique de référence figée (étape 1) — ✅ 14/12

- `XGBClassifier` avec les réglages par défaut, `scale_pos_weight` = négatifs / positifs du train, même
  prétraitement que `model-v1`, graine fixée, `tree_method="hist"`.
- Évaluation : PR-AUC moyenne en CV temporelle (3 plis), puis PR-AUC et ROC-AUC sur la validation.
- **Tableau de référence figé** : `model-v1`, `model-v2`, `HistGradientBoosting` (C2), XGBoost baseline →
  PR-AUC CV, PR-AUC validation, ROC-AUC validation.

> **Pourquoi figer avant de tuner** : si on choisit le critère de succès après avoir vu les résultats, on finit
> toujours par trouver une métrique qui « montre » un progrès (biais de confirmation). La référence est écrite avant
> la première recherche.

**Résultats (14/12)** — tableau figé dans `reports/maintenance/reference_b7.csv` (identique d'une exécution à
l'autre) :

| Modèle | PR-AUC VC (± é.-t.) | PR-AUC train | PR-AUC valid (IC 90 %) | ROC-AUC valid | Fausses alertes / sem. | Ajustement |
|---|---|---|---|---|---|---|
| `model-v1` | 0,129 ± 0,008 | 0,23 | 0,095 (0,038–0,166) | 0,52 | 5,1 | 0,2 s |
| `model-v2` | **0,135** ± 0,029 | 0,34 | **0,105** (0,050–0,176) | 0,53 | 4,3 | 3,5 s |
| HistGradientBoosting (C2) | 0,079 ± 0,041 | 1,00 | 0,034 (0,026–0,071) | 0,55 | 59,4 | 20,9 s |
| **XGBoost baseline** | **0,084** ± 0,066 | 1,00 | **0,037** (0,020–0,114) | 0,41 | 98,0 | 1,1 s |

- 7 contrôles OK : mêmes 3 plis, scores VC de `model-v1` / `model-v2` retrouvés, `scale_pos_weight` appris dans
  chaque pli (17,8 / 19,0 / 21,3 ; 23,0 sur tout le train), déterminisme, test non lu.
- La baseline XGBoost apprend le train par cœur et varie beaucoup d'un pli à l'autre (0,035 / 0,159 / 0,057).
- **Objectif figé pour B7-2** : battre 0,084 en VC **et** 0,037 en validation (règle B7-Q5). Repères métier :
  `model-v1` et `model-v2`.
- Code : `src/indusense/config.py` (créé dès B7-1 pour que le nouveau code n'ait aucun chemin en dur),
  `maintenance/model.py` (`XGBoostModel` : `scale_pos_weight="auto"` calculé au `fit`, défauts XGBoost écrits
  explicitement), `maintenance/evaluate.py`, `ml_b7.py` (`run_baseline`). Notebook
  `IA_B7_Optimisation_Explicabilite.ipynb`, partie 1.

### Phase B7-2 — Étude Optuna bornée sur XGBoost (étapes 2 à 4) — ✅ 14/12

- **Espace borné** pour les 9 hyperparamètres de la consigne (`n_estimators`, `max_depth`, `learning_rate`,
  `subsample`, `colsample_bytree`, `min_child_weight`, `reg_lambda`, `reg_alpha`, `scale_pos_weight`), avec des
  plages plausibles pour 2 685 lignes et 16 arrêts (arbres peu profonds, forte régularisation).
- `objective(trial)` : PR-AUC moyenne sur les 3 plis, **jamais** sur le test.
- Étude : TPE (graine 0), `MedianPruner`, **budget double** : 40 essais **et** un `timeout` (ex. 15 min).
- **Pruning par itérations XGBoost** : sur chaque pli, la PR-AUC est rapportée tous les N arbres ; un essai sous la
  médiane au même stade est arrêté.
- Analyse : historique, importance des hyperparamètres (`optuna.importance`), slice plots des 2-3 dominants,
  **stabilité** (écart-type entre plis, dispersion des essais proches du meilleur).
- Règle d'adoption décidée d'avance (comme O8) : le XGBoost tuné doit battre sa baseline en CV **et** sur la
  validation.

> **Pourquoi borner** : un espace immense coûte cher et tombe souvent sur des optima fragiles (un pic chanceux sur un
> pli). Avec 16 arrêts dans le train, le risque de « tuner le bruit » est réel : on l'a observé le 09/12 sur le
> boosting (plis 0,05 / 0,21 / 0,05).

**Résultats (14/12)** — étude `b7-xgboost` dans `optuna.db` :
- **40 essais en 3,9 min** (arrêt par le nombre d'essais, bien avant 15 min) ; **14 arrêtés par le pruning**, tous
  au pli 2, dont 10 dès 50 arbres. **Reproductible** : une seconde étude donne les 40 mêmes essais.
- Réglage retenu (essai 37) : 76 arbres, profondeur 4, `learning_rate` 0,23, `subsample` 0,90,
  `colsample_bytree` 0,33, `min_child_weight` 56,9, `reg_lambda` 1,65, `reg_alpha` 0,02, `scale_pos_weight` 6,9.
- **Avant → après** : VC 0,084 → **0,119** ; validation 0,037 → **0,078** (IC 0,023–0,157) ; fausses alertes
  98 → 38 par semaine ; train 1,00 → 0,99. **Adopté** selon B7-Q5, mais **sous `model-v1` et `model-v2`**.
- **Importance** (fANOVA, 5 graines, stable) : `min_child_weight` 0,34, `colsample_bytree` 0,17,
  `scale_pos_weight` 0,16, `learning_rate` 0,11. MDI confirme le premier, mais classe `reg_lambda` plus haut.
- **Stabilité** : l'essai retenu est un pic porté par le pli 2 (0,047 / 0,251 / 0,057, écart-type 0,115) ; les
  suivants (0,106–0,109) sont plus réguliers. Signe d'un tuning qui exploite le bruit d'un pli.
- Code : `maintenance/tune.py` (espace, rappel XGBoost de pruning, étude, choix, importance, stabilité) ;
  `ml_b7.run_study_main` / `run_search` ; `uv run python -m indusense.ml_b7 study`. Notebook, partie 2.

### Phase B7-3 — Éco-conception avec CodeCarbon (étapes 5 et 6) — ✅ 14/12

- Fonction `measure(étape, fonction)` qui enveloppe un calcul dans un tracker et renvoie durée, kWh, gCO₂eq ;
  `emissions.csv` écrit dans `reports/maintenance/`.
- Mesures : entraînement de la logistique, baseline XGBoost, **étude lourde** (espace large, 40 essais, sans
  pruning), **étude frugale** (espace resserré, pruning agressif, 15 essais).
- **Coût par point de PR-AUC** = gCO₂eq dépensé / gain de PR-AUC par rapport à la baseline.
- Graphe **performance vs CO₂** (et vs temps) : baseline, frugal, lourd, et la logistique comme repère.

> **Pourquoi** : sur un signal faible, le tuning apporte souvent peu. La question « green AI » est de savoir si le
> gain justifie la dépense. Limite à dire à l'oral : sur ce PC, la consommation du **processeur est mesurée**
> (compteur Windows EMI, vérifié en B7-0), mais celle de la **mémoire est estimée** (20 W constants) et le CO₂ vient
> d'un facteur moyen du mix français. Les valeurs sont des ordres de grandeur, utiles surtout pour **comparer** les
> stratégies entre elles.

**Résultats (14/12)** — `reports/maintenance/emissions.csv` (10 lignes) et `carbon_b7.csv`, mesurés en 20 min :

| Stratégie | Essais (arrêtés) | PR-AUC VC | PR-AUC valid | Durée | Énergie | gCO₂eq | mgCO₂eq / point VC |
|---|---|---|---|---|---|---|---|
| Logistique (`model-v2`) | — | **0,135** | **0,105** | 10 s | 0,08 Wh | 0,0033 | — (repère) |
| XGBoost baseline | — | 0,084 | 0,037 | 4 s | 0,04 Wh | 0,0015 | (référence) |
| Étude frugale | 15 (7) | 0,120 | 0,044 | 71 s | 0,62 Wh | 0,026 | **6,6** |
| Étude principale (B7-2) | 40 (14) | 0,119 | 0,078 | 243 s | 2,10 Wh | 0,087 | 24,4 |
| Étude lourde | 40 (0) | 0,127 | 0,042 | 878 s | 7,23 Wh | 0,299 | 69,2 |

- L'étude lourde coûte 3,6 fois la principale et 12 fois la frugale ; meilleure en VC, elle ne fait pas mieux que la
  baseline sur la validation (567 arbres de profondeur 11) : **gain non proportionné au coût**.
- La frugale égale la principale en VC pour 3,4 fois moins de calcul.
- La logistique reste la meilleure pour 90 fois moins de CO₂ que l'étude lourde : **parcimonie**.
- Mémoire estimée ≈ deux tiers de l'énergie ; le processeur mesuré suit les mêmes rapports.
- 8 contrôles OK (dont : étude principale relancée = même réglage qu'en B7-2).
- Code : `maintenance/carbon.py` (tracker hors ligne, `measure`, `reset`, `read_emissions`, `cost_per_point`),
  `tune.SPACE_WIDE` / `SPACE_NARROW`, `ml_b7.run_measures` (`uv run python -m indusense.ml_b7 carbon`),
  `arbitration`, `run_carbon`. Notebook, partie 3.

### Phase B7-4 — Explicabilité avec SHAP (étapes 7 à 9) — ✅ 14/12

- `TreeExplainer` sur le XGBoost retenu, valeurs SHAP sur la validation (765 lignes), avec les **noms des 126
  variables** après prétraitement.
- **Global** : summary plot (beeswarm) et barres (moyenne des |SHAP|), **top 10** avec le sens de l'effet.
- **Local** : waterfall d'une journée-machine alertée (un vrai positif, et si utile un faux positif), commentée
  « plausible / surprenant ».
- **Dépendances** : 2-3 dependence plots sur le top.
- **Diagnostic** : impact concentré ou diffus ; contrôle de **fuite** si une variable domine (lien avec les
  contrôles anti-fuite du Gold).
- Recommandé : `LinearExplainer` sur `model-v2` pour comparer ce qu'ont appris le linéaire et les arbres (la
  forêt du 09/12 reconstituait l'identité de la machine par l'âge et la capacité).
- **Décision** parmi les trois suites de la consigne : feature engineering, autre horizon, ou accepter un modèle
  modeste mais honnête.

> **Pourquoi** : SHAP dit **ce que le modèle utilise**, pas ce qui **cause** les pannes. Une importance est une
> corrélation apprise ; elle se vérifie avec le métier.

**Résultats (14/12)** — validation, valeurs en log-odds, 12 contrôles OK (additivité < 1e-5, pas de fuite) :

| | XGBoost optimisé (`TreeExplainer`) | `model-v2` (`LinearExplainer`) |
|---|---|---|
| 1re variable (part de l'impact) | `pressure_bar_max_7d` (7,4 %) | `rotation_mean_rpm_min_7d` (5,5 %) |
| Top 5 / top 10 | 28 % / 45 % | 19 % / 32 % |
| Variables pour 50 % / 80 % | 12 / 30 | 23 / 55 |
| Familles « machine » | ≈ 5 % | ≈ 5 % |
| Diagnostic | **diffus** | **diffus** |
| Calcul SHAP | 0,8 s, 0,0003 gCO₂eq | 0,1 s, 0,00004 gCO₂eq |

- **Pas de fuite** : aucune variable au-dessus de 30 % ; aucune colonne cible ou « futur » du Gold.
- Les deux modèles se ressemblent peu (3 variables communes au top 10, corrélation de rang 0,36). La logistique
  apprend des **contrastes** 24 h contre 7 jours (heures atypiques, température maximale) : un détecteur de
  changement récent.
- **Vrai positif** (les deux modèles) : MACH-11, 14/01/2026 — 4 incidents de surchauffe en 7 jours, +10 °C,
  12 heures atypiques : plausible. **Fausses alertes** : MACH-14, 30/12/2025 (logistique, même signature de
  surchauffe sans arrêt) ; MACH-15, 02/01/2026 (XGBoost, niveaux de capteurs hauts sans incident : surprenant).
- **Décision proposée** : (3) accepter `model-v2`, modeste mais honnête, dès maintenant ; (1) feature engineering
  relatif à chaque machine en prochaine étape (gold-v2) ; (2) changer d'horizon : non pour l'instant.
- Code : `maintenance/explain.py` (familles, `explain`, additivité, importance globale et par famille,
  concentration, contrôle de fuite, cas locaux, comparaison) ; `ml_b7.run_explain` (`XGB_CHOSEN` figé). Notebook,
  partie 4 (beeswarm, barres, familles, 4 waterfalls, 3 dependence plots, concentration).

### Phase B7-5 — Refactor : cartographie puis `src/` par responsabilité (étapes 10 et 11) — ✅ 14/12

- **Cartographie** : pour chaque cellule de `IA_ML.ipynb`, `IA_ML_Comparaison.ipynb`, `IA_ML_Optimisation.ipynb`,
  sa responsabilité et son module cible (tableau `docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md`).
- **`src/indusense/config.py`** : `PROJECT_ROOT` (calculé depuis l'emplacement du fichier), `GOLD_FILE`,
  `MODELS_DIR`, `REPORTS_DIR`, `FIGURES_DIR`, `MLFLOW_DB`, `RANDOM_SEED = 0`, `COUNTRY_ISO_CODE = "FRA"`,
  `HORIZON_DAYS = 7`.
- **`src/indusense/maintenance/`** :

  | Module | Contenu | Repris de |
  |---|---|---|
  | `data.py` | chargement du Gold, version DVC, X / y par partie, plis de CV | `ml.py`, `ml_optimize.py` |
  | `model.py` | fabriques : logistique, forêt, HistGB, XGBoost | `ml.py`, `ml_compare.py`, `ml_optimize.py` |
  | `train.py` | ajustement, sauvegarde / rechargement, MLflow | `ml.py`, `ml_optimize.py` |
  | `tune.py` | espaces, `objective`, étude Optuna | `ml_optimize.py`, B7-2 |
  | `carbon.py` | tracker hors ligne, agrégation de `emissions.csv` | B7-3 |
  | `explain.py` | SHAP : valeurs, top, données des figures | B7-4 |
  | `evaluate.py` | PR-AUC, ROC-AUC, CV, seuil F2, lecture par arrêt, bootstrap, tableau d'arbitrage | `ml.py`, `ml_compare.py`, `ml_optimize.py` |

- Les anciens modules `ml.py`, `ml_compare.py`, `ml_optimize.py` deviennent de simples **réexports** vers
  `maintenance/`, pour que les notebooks B5 et du 09/12 tournent encore sans modification.
- **Non-régression** : les probabilités de `model-v1` et `model-v2` rechargés doivent être identiques, et les
  notebooks réexécutés doivent redonner les mêmes chiffres.
- **Tests pytest** sur `maintenance/` (plis sans fuite, split, métriques, config sans chemin absolu).

> **Pourquoi aucun chemin en dur** : le code doit tourner sur la machine du formateur et en CI, quel que soit le
> dossier de lancement. Notre erreur MLflow du 09/12 (« program not found » depuis `system32`) en est un exemple
> concret.

**Résultats (14/12)** :

- **Cartographie** `docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md` (générée) : chaque cellule de code des 4 notebooks ML → sa
  responsabilité → son module cible, plus un tableau « où est passé le code » (ancien module → nouveau).
- **Briques** `src/indusense/maintenance/` : `data.py`, `model.py`, `train.py`, `evaluate.py`, `tune.py`,
  `carbon.py`, `explain.py` (une responsabilité chacune ; `HORIZON` dédoublonné ; `cross_validate` à un seul endroit).
- **Phases** `src/indusense/maintenance/phases/` : `b5.py`, `comparison.py`, `optimization.py`, `b7.py` — le
  déroulé de chaque exercice (contrôles GO / NO GO), qui assemble les briques.
- **Façades** : `ml.py`, `ml_compare.py`, `ml_optimize.py`, `ml_b7.py` ne font plus que réexporter (7 à 16
  lignes) ; les notebooks B5 et du 09/12 tournent sans modification.
- **Non-régression** : empreinte (hachage des résultats, durées exclues) des **21 fonctions de phase** avant et
  après → **21 / 21 identiques**. La seule différence brute (`run_baseline`) venait des durées d'ajustement
  rangées dans les tuples `(modèle, durée)` ; sans elles, empreinte identique avec l'ancien et le nouveau code.
- **Tests** `tests/test_maintenance.py` (18) : config sans chemin absolu, seuil F2, matrice de confusion, poids
  XGBoost appris sur le train seul, plis purgés et disjoints, déterminisme, `model-v1` / `model-v2` rechargés
  (0,0950 / 0,1052 avec le md5 du Gold), façades fidèles. Suite complète : **60 passed**.
- Notebook B7, partie 5 (industrialisation) : 63 cellules exécutées sans erreur.
- Erreur rattrapée par les tests : `import warnings` perdu dans `evaluate.py` lors de la fusion.

### Phase B7-6 — Pipeline ML en une commande (étape 12) — ✅ 14/12

- `scripts/run_maintenance_pipeline.py` : charger → construire → entraîner + MLflow → [option] Optuna → CodeCarbon →
  évaluer + tableau d'arbitrage → SHAP → sauvegarder modèle (`models/`) et rapports (`reports/maintenance/`).
- Options `argparse` : `--horizon 7` (seule valeur acceptée, message clair sinon), `--model {logreg,xgboost}`,
  `--tune`, `--n-trials 40`, `--timeout`, `--seed`, `--no-mlflow`, `--no-carbon`, `--no-shap`.
- **Idempotence** : relancé deux fois, le script écrase les mêmes fichiers, nomme le run MLflow de façon
  déterministe (avec le commit Git en tag) et donne **le même score** (graine fixée, nombre de threads fixé). Un
  contrôle compare deux exécutions.
- Le script n'affiche que l'avancement et un résumé ; aucune logique métier dedans.

```bash
uv run python scripts/run_maintenance_pipeline.py --horizon 7 --model xgboost --tune --n-trials 40
```

**Résultats (14/12)** — `scripts/run_maintenance_pipeline.py` (aucune logique : il appelle les briques) :

- Étapes : Gold et contrôles → construction → [`--tune`] Optuna → VC + train → validation avec `model-v2` (DVC) en
  référence → SHAP (summary, barres, 2 waterfalls) → tableau d'arbitrage → modèle + fiche → MLflow. Chaque étape
  mesurée par CodeCarbon hors ligne.
- Sorties : `reports/maintenance/pipeline/<modèle>/` (`run.json`, `arbitrage.csv`, `cv_folds.csv`,
  `emissions.csv`, `shap_importance.csv`, `optuna_trials.csv`, `figures/`) ; `models/pipeline/<modèle>/`
  (`model.joblib`, `card.json`, ignorés par Git). La fiche dit `published_version: null` : pas de model-v3 automatique.
- Briques ajoutées : `model.RECIPES` / `make_recipe` (recettes figées `LOGISTIC_V2`, `XGB_B7`, reprises par les
  phases), `tune.tune_recipe`, `evaluate.decide` / `arbitration_row`, `explain.summarize` / `save_figures`,
  `train.save_pipeline_model` / `pipeline_card` / `log_pipeline_run`, `carbon.measure(enabled=…)`,
  `config.set_seed` (la graine est lue au moment de construire les modèles). Option en plus : `--out-dir` (tests).
- **Idempotence** : deux exécutions → `run.json` identique (scores, md5 des probabilités, décision), `model.joblib` et
  `card.json` identiques à l'octet, un seul run MLflow actif (`pipeline-xgboost-h7-seed0`, l'ancien du même nom est
  supprimé ; commit Git et md5 du Gold en tags). Seules les durées et les émissions changent.
- `--model xgboost` : 0,119 VC / 0,078 valid (= B7-2), 0,0011 gCO₂eq ; décision « garder la référence ».
- `--model logreg` : **mêmes probabilités que `model-v2`** versionné : le modèle en production est régénérable.
- `--tune --n-trials 40` : 4 min, 0,087 gCO₂eq ; **40 essais identiques** à l'étude `b7-xgboost` ; essai 37 retenu.
  Le réglage figé `XGB_B7` (copié au premier lancement de B7-2) en diffère à la 7e décimale (l'étude a été relancée
  en B7-3) : PR-AUC identiques à 4 décimales, on garde le réglage figé.
- `--horizon 24` refusé (code 2) avec l'explication gold-v1.
- `tests/test_pipeline.py` (4 tests) ; suite complète : **64 passed**. Notebook B7, partie 6 : 68 cellules OK.

### Phase B7-7 — Pipeline DL (étape 13) : **squelette seulement (décision B7-Q13 : option a)** — ✅ 14/12

Deux obstacles :
1. **B6 n'est pas fait** : pas d'auto-encodeur, pas de données MVTec AD, pas de notebook DL à refactorer.
2. **TensorFlow** n'existe pas pour Python 3.15.

Options étudiées (retenue : **a**) :
- (a) **Reporter** la pipeline DL après B6, en préparant seulement le squelette `vision/` et le script (les mêmes
  conventions que le ML : `config.py`, argparse, MLflow, CodeCarbon) ;
- (b) faire B6 et la pipeline DL **avec PyTorch** (disponible pour Python 3.15) ;
- (c) un environnement séparé en Python 3.12 pour TensorFlow.

**Résultats (14/12)** — squelette symétrique de la pipeline ML, sans framework ni données installés :

- `src/indusense/vision/` : `dataset.py` (inventaire MVTec AD, contrôles GO / NO GO, split saines train / valid à
  graine fixe, test saines + défauts), `anomaly.py` (carte d'erreur, score = moyenne du 1 % des pixels les plus mal
  reconstruits, seuil = 99e centile des saines de validation, AUROC, heatmap) : **codés et testés** ;
  `augment.py`, `model.py` (architecture décrite), `train.py` (`fit`, `reconstruct`, `save`) : interfaces qui lèvent
  `NotImplementedError` « à écrire avec B6 » ; `train.prerequisites` codé.
- `config.py` : `MVTEC_DIR`, `MVTEC_CATEGORY` (à choisir en B6), `VISION_MODELS_DIR`, `VISION_REPORTS_DIR`,
  `IMG_SIZE = 128`, `EPOCHS = 30`, `BATCH_SIZE = 32`. `.gitignore` : `data/mvtec/`, `models/vision/`.
- `scripts/run_vision_pipeline.py` : `--category --epochs --img-size --batch-size --loss --seed --no-mlflow
  --no-carbon --data-dir --out-dir` ; étapes de la consigne dans l'ordre, MLflow et CodeCarbon **repris de
  `maintenance`**. Aujourd'hui : contrôle des prérequis (catégorie, données, framework, auto-encodeur) puis arrêt
  propre, code 3, avec ce qui manque.
- `tests/test_vision.py` (10 tests) ; suite complète : **74 passed**. Notebook B7, partie 7 (prérequis, exemple
  synthétique du score d'anomalie, tableau ML / DL : ce qui change et ce qui reste identique).

### Phase B7-8 — Synthèse et livraison (partie E) — ✅ 14/12

- **Tableau d'arbitrage** : `modèle | PR-AUC (CV, validation, test) | gCO₂eq | interprétabilité | décision`.
- **Test lu une seule fois**, pour les modèles candidats figés.
- Recommandation d'**un** modèle candidat, point de départ de la model card B8, régénérable par le script.
- Notebook `IA_B7_Optimisation_Explicabilite.ipynb` (équivalent de `02_optimisation_explicabilite.ipynb`), qui
  importe `maintenance/` et ne contient que des appels et des figures.
- Synthèse `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`, README, `CONTEXTE.md`, journal, push avec accord.

**Résultats (14/12)** — `ml_b7.run_synthesis` ; recommandation fixée sur VC + validation **avant** le test :

| Modèle | VC | valid | test (IC 90 %) | arrêts (test) | fausses alertes / sem. | gCO₂eq | décision |
|---|---|---|---|---|---|---|---|
| `model-v2` | 0,135 | 0,105 | 0,072 [0,033 ; 0,137] | 3 / 5 | 4,7 | 0,0033 | **recommandé** |
| XGBoost baseline | 0,084 | 0,037 | 0,142 [0,009 ; 0,475] | 5 / 5 | 97,4 | 0,0015 | écarté |
| XGBoost optimisé | 0,119 | 0,078 | 0,103 [0,017 ; 0,262] | 4 / 5 | 42,9 | 0,087 | écarté |

- Test lu une fois : classement inversé en PR-AUC mais **aucun écart significatif** (bootstrap apparié par arrêt :
  XGBoost optimisé − `model-v2` +0,030, IC [−0,048 ; +0,151]) ; baseline à seuil ≈ 0 (alerte permanente) ; arrêts
  manqués par `model-v2` tronqués ; `model-v2` = 0,0724 comme le 09/12. 4 contrôles OK.
- Fichiers : `reports/maintenance/arbitrage_b7.csv`, `test_b7.csv`, `test_b7_apparie.csv`. Briques :
  `evaluate.test_view`, `evaluate.paired_bootstrap_by_stop`.
- Livrables : notebook partie 8 (81 cellules OK), `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`, `docs/b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md`, README.
  Tests : **75 passed**. Pas de model-v3 (B7-Q15).

## 5. Décisions (formulaire rempli le 14/12/2026)

Réponses de [FORMULAIRE_B7.md](FORMULAIRE_B7.md), reportées le 14/12/2026. **Toutes les recommandations sont
retenues** ; aucun commentaire libre.

| # | Sujet | Décision |
|---|---|---|
| B7-Q1 | Horizon | **7 jours (gold-v1)** ; `--horizon` n'accepte que 7 et le dit clairement |
| B7-Q2 | Modèle de départ | **Baseline XGBoost** (défauts, `scale_pos_weight`, même prétraitement, mêmes plis), comparée à `model-v1`, `model-v2` et `HistGradientBoosting` dans un tableau figé |
| B7-Q3 | Pruning | **Par itérations XGBoost** (PR-AUC du pli tous les 25 arbres), **`MedianPruner`** |
| B7-Q4 | Budget | Étude principale : **40 essais et 15 min** (le premier atteint arrête). Lourde : espace large, 40 essais, sans pruning ; frugale : espace resserré, pruning agressif, 15 essais |
| B7-Q5 | Adoption | XGBoost optimisé adopté s'il bat la baseline XGBoost **en CV et sur la validation** ; à 0,002 près, le réglage le plus simple |
| B7-Q6 | CodeCarbon | **Hors ligne, pays `FRA`** (`OfflineEmissionsTracker`) |
| B7-Q7 | Mesures | Logistique, baseline XGBoost, études lourde et frugale, calcul SHAP, pipeline complète |
| B7-Q8 | SHAP, modèles | **XGBoost retenu (`TreeExplainer`) et `model-v2` (`LinearExplainer`)** |
| B7-Q9 | SHAP, données | **Validation** (765 lignes) ; waterfalls : un **vrai positif** et une **fausse alerte** (pas d'arrêt manqué) |
| B7-Q10 | Refactor | Logique déplacée dans `maintenance/{data,model,train,tune,carbon,explain,evaluate}.py` ; `ml.py`, `ml_compare.py`, `ml_optimize.py` gardés en **réexports** ; `config.py` pour tout le code ML (Bronze / Silver / Gold inchangés) |
| B7-Q11 | Tests | **pytest sur `maintenance/`** : plis sans fuite, split, métriques, absence de chemin absolu, non-régression `model-v1` / `model-v2` |
| B7-Q12 | Options du script | `--horizon`, `--tune`, `--n-trials`, `--no-mlflow`, `--model {logreg,xgboost}`, `--timeout`, `--seed`, `--no-carbon`, `--no-shap`. **Pas** de commande courte `[project.scripts]` |
| B7-Q13 | Deep Learning | **(a) Reporté après B6** : squelette `vision/` et `scripts/run_vision_pipeline.py` seulement, sans modèle entraîné |
| B7-Q14 | Test | Lu **une seule fois**, à la synthèse (B7-8), pour les candidats figés |
| B7-Q15 | Livrables | Notebook `IA_B7_Optimisation_Explicabilite.ipynb`, synthèse `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`, cartographie `docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md`, support pour l'oral. **Pas de `model-v3`** versionné, même si un modèle est adopté (à reposer le cas échéant) |
| B7-Q16 | Branche | Nouvelle branche **`feature/b7-optimisation-explicabilite`**, créée depuis `feature/ml-optimisation` |

**Conséquences pour les phases** :
- B7-4 : deux waterfalls par modèle expliqué (vrai positif, fausse alerte).
- B7-6 : pas d'entrée `[project.scripts]` ; lancement par `uv run python scripts/run_maintenance_pipeline.py`.
- B7-7 : squelette DL seulement.
- B7-8 : le modèle recommandé n'est pas versionné en `model-v3` ; si le XGBoost optimisé l'emporte, la question
  sera reposée avant toute sauvegarde.

## 6. Durées et risques

| Élément | Estimation | Risque |
|---|---|---|
| XGBoost sur 2 685 lignes | environ 1 s par ajustement | faible |
| Étude 40 essais × 3 plis | quelques minutes | faible |
| Étude lourde sans pruning | 2 à 3 fois l'étude frugale | faible |
| SHAP `TreeExplainer` | quelques secondes | faible |
| Refactor de 2 700 lignes (`ml*.py`) | le plus long du B7 | **régression** : couvert par la non-régression et les tests |
| Mesure CodeCarbon sous Windows | — | processeur mesuré (Windows EMI), mémoire **estimée** : à dire comme limite |
| Pipeline DL | — | **bloquée** sans B6 et sans TensorFlow pour Python 3.15 |
| Gain du tuning XGBoost | — | probablement petit, voire nul : la consigne dit que **les deux cas sont instructifs** |

## 7. Ordre proposé

B7-0 → B7-1 → B7-2 → B7-3 → B7-4 → B7-5 → B7-6 → B7-7 (squelette DL) → B7-8.

Variante possible : faire le refactor (B7-5) **avant** les phases 1 à 4, pour écrire directement le nouveau code
dans `maintenance/`. Recommandé plutôt **après** : on refactore du code qui fonctionne et dont on connaît les
résultats, ce qui rend la non-régression vérifiable.
