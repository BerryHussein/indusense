# Plan — Comparer deux modèles alternatifs au premier modèle

_Projet `indusense` — plan du 09/12/2026, décisions du formulaire reportées le 09/12. Suite de B5 ([PLAN_ML.md](PLAN_ML.md), modèle
`model-v1`). Références : [ALGORITHMES_ML.md](ALGORITHMES_ML.md), [METRIQUES_ML.md](METRIQUES_ML.md)._

## La consigne en quatre étapes

1. **Identifier** deux modèles alternatifs, choisis dans le rapport des algorithmes : même tâche, mêmes données
   d'entrée. Justifier chacun par la limite du modèle linéaire qu'il peut dépasser.
2. **Les mettre en place** : mêmes données, même découpage que le modèle de référence. Documenter les
   hyperparamètres et la façon de les choisir.
3. **Comparer** les trois modèles avec les mêmes métriques, justifiées par le rapport des métriques. Tableau
   comparatif, puis analyse : le meilleur modèle, la significativité de l'écart, le prix (temps, interprétabilité,
   complexité).
4. **Conclure** : recommander un modèle en pesant performance, interprétabilité et besoins réels.

**Précision de vocabulaire** : la consigne parle de « régression linéaire ». Notre modèle de référence est une
**régression logistique** (`model-v1`), le modèle linéaire adapté à une classification. Ce qui est comparé, c'est
donc ce modèle linéaire.

## Point de départ (constats de B5)

| Élément | État |
|---|---|
| Tâche | classification binaire : arrêt non planifié dans les 7 jours, une ligne par machine et par jour (gold-v1) |
| Données | 122 colonnes (sans one-hot machine, M14), split temporel train / valid / test fourni par le Gold |
| Référence | `model-v1` : logistique L2, `C` = 0,001, `class_weight="balanced"`, seuil F2 0,5957 |
| Référence sur le test | PR-AUC 0,055, soit 3,6 fois le plancher ; ROC-AUC 0,79 ; 3 / 5 arrêts annoncés ; 6,7 fausses alertes par semaine |
| Difficulté | 24 arrêts au total (16 / 3 / 5) : écarts difficiles à rendre significatifs |
| Signal | concentré sur les incidents récents ; décalage saisonnier de la température |

**Ce qui limite le modèle linéaire sur nos données** :

- **Frontière linéaire et effets monotones** : un coefficient par variable. Un effet de seuil, comme « le risque
  monte seulement au-delà de 2 incidents en 7 jours », ou un effet en U ne sont pas captés.
- **Pas d'interactions** : « hausse de température **et** incident récent » n'est pas plus que la somme des deux.
- **Variables corrélées** : 112 variables numériques très liées (fenêtres 24 h / 72 h / 7 j de la même mesure). La
  régularisation forte (`C` = 0,001) écrase les coefficients, ce qui les rend difficiles à lire.
- **Sensible à l'échelle et aux valeurs atypiques**, d'où la nécessité du `RobustScaler`.

## Choix des deux modèles (recommandation)

| | Modèle 1 : **forêt aléatoire** | Modèle 2 : **gradient boosting** |
|---|---|---|
| Rapport | `ALGORITHMES_ML.md` § 1.8 | `ALGORITHMES_ML.md` § 1.9 |
| Classe | `RandomForestClassifier` | `HistGradientBoostingClassifier` (scikit-learn) |
| Limite du linéaire dépassée | non-linéarités, seuils, interactions ; insensible à l'échelle et aux variables corrélées ; robuste aux valeurs atypiques | idem, avec une **correction progressive des erreurs** : souvent le plus performant sur données tabulaires |
| Atout propre | peu de réglages, variance réduite par la moyenne de nombreux arbres, adapté à **peu de positifs** | plus fin, gère les valeurs manquantes nativement, rapide (histogrammes) |
| Risque | modèle volumineux, scores peu calibrés | sur-apprentissage avec 16 arrêts, plus de réglages |
| Déséquilibre | `class_weight="balanced_subsample"` | `class_weight="balanced"` |
| Nouvelle dépendance | aucune | aucune (XGBoost en option, voir C1) |

**Pourquoi ces deux-là** : ce sont deux familles d'ensembles d'arbres différentes (bagging et boosting), qui dépassent
toutes deux les limites du linéaire. Elles traitent la même tâche avec les mêmes colonnes, et elles sont
recommandées par notre rapport (§ 5) comme suite logique de la logistique.

**Écartés**, et pourquoi :

| Modèle | Raison |
|---|---|
| SVM à noyau | lent, peu interprétable, gère mal le déséquilibre et les probabilités |
| KNN | les distances perdent leur sens en 126 dimensions, et il y a trop peu de positifs |
| Réseau de neurones (MLP) | trop peu de données (16 arrêts), boîte noire |
| Naive Bayes | indépendance des variables très fausse ici (fenêtres corrélées) |

## Équité de la comparaison (règles)

1. **Mêmes données** : gold-v1 (md5 `d415e3c3…`), mêmes 5 040 lignes, mêmes 122 colonnes (sans la machine).
2. **Même découpage** : le split temporel fourni (train / valid / test). Apprentissage sur le **train seul**,
   comme `model-v1`.
3. **Même prétraitement** : le préprocesseur du Gold (médiane, `RobustScaler`, one-hot, criticité). Pour les arbres,
   la mise à l'échelle ne change rien mais ne nuit pas, et les entrées restent strictement identiques.
4. **Même protocole de réglage** : hyperparamètres et seuil choisis **sur la validation**, avec une règle fixée
   **avant** de regarder (PR-AUC maximale, puis seuil F2 maximal).
5. **Test lu une seule fois par modèle**, avec le modèle et le seuil figés.
   - Biais à signaler : le test a déjà été vu pour `model-v1`. On ne s'en sert donc **jamais** pour régler quoi que
     ce soit, et la règle de choix est écrite d'avance.
6. **`model-v1` n'est pas réentraîné** : il est rechargé depuis DVC (même md5) et évalué avec exactement le même code.
7. **Graines fixées** (`random_state`) : résultats reproductibles.

## Choix des hyperparamètres (méthode recommandée : recherche systématique sur une petite grille)

Méthode identique à la logistique : grille limitée, chaque combinaison ajustée sur le train, choix sur la PR-AUC de
validation, à égalité la combinaison la plus simple. Les valeurs par défaut de scikit-learn sont aussi évaluées et
rapportées, pour mesurer ce que le réglage apporte.

| Modèle | Hyperparamètre | Valeurs essayées | Rôle |
|---|---|---|---|
| Forêt | `n_estimators` | 500 (fixe) | nombre d'arbres : au-delà, gain négligeable |
| | `max_depth` | 4, 8, None | profondeur : contrôle le sur-apprentissage |
| | `min_samples_leaf` | 5, 20, 50 | taille minimale d'une feuille : lisse les prédictions |
| | `max_features` | `sqrt`, 0,3 | diversité des arbres |
| Boosting | `learning_rate` | 0,03 ; 0,1 | taille des pas de correction |
| | `max_iter` | 100, 300 | nombre d'arbres |
| | `max_leaf_nodes` | 7, 15 | complexité de chaque arbre |
| | `min_samples_leaf` | 20, 50 | taille minimale d'une feuille |
| | `l2_regularization` | 0, 1 | pénalité |
| | `early_stopping` | **False** | l'arrêt anticipé tirerait une validation **aléatoire** interne, ce qui mélangerait passé et avenir |

Soit 18 combinaisons pour la forêt et 32 pour le boosting, chacune en quelques secondes. Avertissement à reporter :
avec 3 arrêts en validation, le choix est fragile. Une alternative plus robuste, la validation croisée temporelle,
est proposée en C2.

## Métriques de comparaison (justifiées par `METRIQUES_ML.md`)

| Métrique | Rôle | Justification (rapport) |
|---|---|---|
| **PR-AUC** + plancher + IC 90 % bootstrap par arrêt | principale : qualité du classement | § 2.10 : positifs rares ; § 5.3 : incertitude |
| **Différence de PR-AUC entre modèles, bootstrap apparié** | **significativité** de l'écart | § 5.3 : intervalles qui se chevauchent = écart non démontré |
| ROC-AUC | complément, indépendante de la prévalence | § 2.9 |
| Précision, rappel, F2, MCC au seuil F2 de chaque modèle | la décision | § 2.3 à 2.7 ; seuil § 2.13 |
| Matrice de confusion (nombres absolus) | lecture métier | § 2.13 |
| **Par arrêt** : arrêts annoncés, anticipation, fausses alertes par semaine | ce qui compte pour l'exploitation | § 4.5 |
| Écartées | accuracy (§ 2.1, piège), log loss et Brier (§ 2.11, scores non calibrés, pondération) | |

**Significativité** : sur le test, on tire **les mêmes échantillons bootstrap** (blocs par arrêt et par
machine-semaine) pour les trois modèles. On calcule la différence de PR-AUC de chaque alternative par rapport à
`model-v1`, avec son intervalle à 90 %. Si l'intervalle contient 0, l'écart n'est **pas significatif**. Les arrêts
annoncés se comparent aussi un par un (5 arrêts).

**Prix de chaque modèle** :

| Critère | Mesure |
|---|---|
| Temps d'entraînement | secondes, médiane de 3 ajustements |
| Temps de prédiction | pour 1 000 lignes |
| Taille du modèle | octets du fichier `joblib` |
| Interprétabilité | logistique : coefficients signés ; arbres : importance par permutation sur la validation (même méthode pour les trois, comparable) |
| Complexité de mise en œuvre | nombre d'hyperparamètres, besoin de mise à l'échelle, risques (sur-apprentissage, extrapolation) |

## Phases d'exécution

### Phase C0 — Cadrage

- [x] Décisions C1 à C7 validées (formulaire, 09/12)
- [x] Branche `feature/ml-comparaison` créée depuis `feature/machine-learning` (`f4fc42b`) (C6)
- [x] gold-v1 vérifié (md5 `d415e3c3…` = pointeur DVC, phase 1 GO) ; `model-v1` rechargé depuis DVC (md5
      `c9ccef57…`), 4 contrôles OK : mêmes probabilités, même seuil, même Gold ; `dvc status` à jour
- [x] Aucune nouvelle dépendance : `RandomForestClassifier` et `HistGradientBoostingClassifier` (scikit-learn 1.9.1)
      s'ajustent dans le même `Pipeline` ; `uv pip check` OK
- [x] Durée d'un ajustement par défaut sur le train : forêt (500 arbres) environ 3 s, boosting environ 18 s. La grille
      du boosting (32 combinaisons, jusqu'à 300 arbres) prendra plusieurs minutes et sera lancée en arrière-plan.

> **Résultat phase C0 (09/12)** — GO. Prochaine étape : phase C1 (les deux modèles et leur justification).

### Phase C1 — Les deux modèles et leur justification (`make_forest`, `make_boosting`, `run_setup`) — ✅ 09/12

- [x] Module `src/indusense/ml_compare.py` : fiche de chaque modèle (`model_sheets`) avec son principe, la limite du
      linéaire dépassée et les risques sur nos données ; tableau des hyperparamètres (`hyperparameter_table`)
- [x] `Pipeline` avec le même préprocesseur que `model-v1` (C3) ; hyperparamètres fixes :
  - forêt : 500 arbres, `class_weight="balanced_subsample"` ;
  - boosting : `class_weight="balanced"`, **`early_stopping=False`** (une validation interne aléatoire mélangerait
    passé et avenir) ;
  - graine 0 pour les deux.
- [x] Grilles : forêt 18 combinaisons (`max_depth`, `min_samples_leaf`, `max_features`), boosting 32
      (`learning_rate`, `max_iter`, `max_leaf_nodes`, `min_samples_leaf`, `l2_regularization`), plus les valeurs par
      défaut de scikit-learn
- [x] 14 contrôles OK :
  - mêmes 122 colonnes et mêmes 126 variables que `model-v1` ;
  - prétraitement sur le train seul ;
  - pondération active ;
  - reproductibilité ;
  - pas d'arrêt anticipé ;
  - mêmes lignes d'apprentissage ;
  - taille des grilles ;
  - test non lu.
- [x] Durée d'un ajustement (valeurs par défaut) : logistique 0,2 s, forêt 2,6 s, boosting 17,8 s
- [x] Notebook `IA_ML_Comparaison.ipynb`, partie 1

> **Résultat phase C1 (09/12)** — GO. Prochaine étape : phase C2. La grille du boosting représente plusieurs minutes
> de calcul ; elle sera lancée en arrière-plan.

### Phase C2 — Réglage sur la validation (`tune_model`, `frozen_view`, `run_tune`) — ✅ 09/12

- [x] Valeurs par défaut évaluées, puis grille (forêt 18, boosting 32) : PR-AUC de validation, temps d'ajustement.
      Calcul de 645 s, dont environ 17 s par ajustement du boosting, ralenti par la pondération des classes.
- [x] Combinaisons retenues par la règle fixée d'avance :
  - forêt : `max_depth` = 4, `min_samples_leaf` = 5, `max_features` = `sqrt` ;
  - boosting : `learning_rate` = 0,1, `max_iter` = 300, `max_leaf_nodes` = 7, `min_samples_leaf` = 50,
    `l2_regularization` = 1.
- [x] Seuil F2 de chaque modèle sur la validation ; lecture par arrêt ; référence « toujours alerter » ajoutée
      (`always_alert`) pour juger les seuils
- [x] 7 contrôles OK : grilles complètes, une combinaison retenue par la règle, train seul, test non lu
- [x] Notebook, partie 2

> **Résultat phase C2 (09/12)** — GO.
>
> | Validation (plancher 0,028) | PR-AUC (IC 90 %) | PR-AUC train | ROC-AUC | Négatifs en alerte | Fausses alertes / semaine |
> |---|---|---|---|---|---|
> | Logistique (`model-v1`) | **0,095** (0,038 – 0,166) | 0,23 | 0,52 | 5 % | 5,1 |
> | Forêt | 0,079 (0,016 – 0,183) | 0,92 | 0,38 | 99 % | 101,3 |
> | Boosting | 0,034 (0,026 – 0,071) | 1,00 | 0,55 | 58 % | 59,4 |
>
> - Les arbres **sur-apprennent** les 16 arrêts du train et ne battent pas la logistique.
> - Le seuil F2 de la forêt revient à « toujours alerter » (F2 0,125 contre 0,124).
> - Les grilles ne sont **pas** modifiées après coup.

### Phase C3 — Évaluation sur le test et comparaison (`frozen_models`, `test_table`, `paired_bootstrap`, `cost_table`, `permutation_importances`, `run_compare`) — ✅ 09/12

- [x] Les trois modèles figés évalués **une fois** sur le test, avec le même code :
  - `model-v1` rechargé depuis DVC ;
  - forêt et boosting réajustés avec les combinaisons de C2 (`CHOSEN`, contrôlé contre `run_tune`).
- [x] Tableau comparatif : PR-AUC (IC), ROC-AUC, précision, rappel, F2, MCC, négatifs en alerte, arrêts annoncés,
      anticipation, fausses alertes par semaine, plus la référence « toujours alerter » ; comparaison arrêt par arrêt
- [x] Bootstrap apparié (1 000 tirages, mêmes blocs) : différence de PR-AUC et son intervalle à 90 %
- [x] Coût : ajustement (médiane de 3), prédiction de 1 000 lignes, taille, hyperparamètres, lecture
- [x] Interprétabilité : importance par permutation sur la validation (même méthode pour les trois)
- [x] 5 contrôles OK ; notebook, partie 3

> **Résultat phase C3 (09/12)** — GO.
>
> | Test (plancher 0,015) | PR-AUC (IC 90 %) | ROC-AUC | Négatifs en alerte | Fausses alertes / semaine | Ajustement | Taille |
> |---|---|---|---|---|---|---|
> | **Logistique** | **0,055** (0,025 – 0,113) | **0,79** | **6,5 %** | **6,7** | 0,1 s | 27 Ko |
> | Boosting | 0,042 (0,011 – 0,124) | 0,73 | 65 % | 66,8 | 18,6 s | 454 Ko |
> | Forêt | 0,023 (0,008 – 0,068) | 0,51 | 100 % | 103,4 | 2,4 s | 1 069 Ko |
>
> - **Significativité** :
>   - forêt − logistique : −0,032 (−0,069 ; −0,005), la logistique est **significativement meilleure** ;
>   - boosting − logistique : −0,013 (−0,051 ; +0,030), **non départagés**.
> - **Interprétabilité** : la forêt s'appuie d'abord sur l'âge et la capacité de la machine. La capacité prend
>   15 valeurs pour 15 machines : la forêt reconstitue l'identité retirée en M14.

### Phase C4 — Analyse et recommandation — ✅ 09/12

- [x] Analyse : le plus performant, la significativité de l'écart, le prix (temps, interprétabilité, complexité),
      et pourquoi les arbres échouent sur ces données
- [x] Recommandation argumentée selon les critères C7 (performance, résultat métier, interprétabilité, coût, règle de
      départage)
- [x] Rapport `docs/b5_ml/COMPARAISON_ML.md`, autonome et lisible par le formateur ; notebook, partie 4 (synthèse)

> **Résultat phase C4 (09/12)** — **recommandation : garder la régression logistique `model-v1`.**
>
> - Elle est meilleure sur toutes les métriques, significativement meilleure que la forêt et non départagée du
>   boosting en PR-AUC.
> - Elle a 10 fois moins de fausses alertes que le boosting.
> - Elle est la seule explicable par le sens des effets, et la moins chère.
>
> Pas de `model-v2` (C5, C7).

### Phase C5 — Livraison — ✅ 09/12

- [x] Notebook `IA_ML_Comparaison.ipynb` (C5), journal, `CONTEXTE.md`, README
- [x] Sauvegarde DVC du modèle recommandé s'il change (`model-v2`), sinon `model-v1` reste la référence
- [x] Commit sur `feature/ml-comparaison` (C6) ; push et tag avec accord

> **Résultat phase C5 (09/12)** :
>
> - **Pas de nouveau modèle** : le modèle recommandé ne change pas, donc pas de `model-v2`, pas de nouvelle sauvegarde
>   DVC ni de nouveau tag. `model-v1` reste la référence.
> - **Fiche de versions** : `docs/MODEL_VERSIONS.md` note la comparaison.
> - **Livraison** : README (section « Comparaison de modèles ») et `CONTEXTE.md` mis à jour, phase commitée.
> - **Push** : seulement avec accord.

## Décisions (formulaire [FORMULAIRE_ML_COMPARAISON.md](FORMULAIRE_ML_COMPARAISON.md) rempli le 09/12/2026)

Toutes les recommandations sont retenues, sauf la branche (C6) : on travaille sur une **nouvelle branche**.

| # | Sujet | Décision |
|---|---|---|
| C1 | Les deux modèles | **forêt aléatoire** (`RandomForestClassifier`) + **gradient boosting** (`HistGradientBoostingClassifier`), sans nouvelle dépendance |
| C2 | Choix des hyperparamètres | **petite grille sur la validation** (forêt 18 combinaisons, boosting 32), règle fixée d'avance (PR-AUC maximale, à égalité la plus simple), valeurs par défaut évaluées en plus |
| C3 | Entrées des arbres | **même préprocesseur que `model-v1`** (entrées strictement identiques) |
| C4 | Significativité | **bootstrap apparié par arrêt** sur le test, intervalle à **90 %** de la différence de PR-AUC par rapport à `model-v1`, plus une comparaison arrêt par arrêt |
| C7 | Critères de la recommandation | les quatre : performance et significativité, résultat métier, interprétabilité, coût. **Si l'écart n'est pas significatif : garder le modèle le plus simple et le plus interprétable** (la logistique), sauf gain métier net |
| C5 | Livrables | rapport **`docs/b5_ml/COMPARAISON_ML.md`** + nouveau notebook **`IA_ML_Comparaison.ipynb`** ; pas de `tests/test_ml.py` (non coché) |
| C5 | Sauvegarde | seulement le modèle recommandé, **s'il change** (`model-v2`, DVC) ; sinon `model-v1` reste la référence |
| C6 | Branche | **nouvelle branche `feature/ml-comparaison`**, créée depuis `feature/machine-learning` |

## Règles du process (inchangées)

1. Une phase à la fois : contrôles OK / KO, notebook, journal, commit avec accord.
2. Réglages sur la validation seulement ; test lu une fois par modèle, modèles figés.
3. Aucun prétraitement ni poids ajusté hors du train ; pas de SMOTE ; pas d'arrêt anticipé aléatoire.
4. Aucun modèle téléchargé : tout est entraîné en local sur gold-v1.
5. Aucun secret ni donnée personnelle ; modèles et données par DVC, jamais dans Git.
6. Pas de push, de tag poussé ni de PR sans accord.
