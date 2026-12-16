# Plan — Optimiser les hyperparamètres de façon méthodique

_Projet `indusense` — plan du 09/12/2026 ; réponses du formulaire reportées le 09/12. Suite de B5
([PLAN_ML.md](PLAN_ML.md), `model-v1`) et de la comparaison ([COMPARAISON_ML.md](COMPARAISON_ML.md)). Choix :
[FORMULAIRE_ML_OPTIMISATION.md](FORMULAIRE_ML_OPTIMISATION.md)._

## La consigne en quatre étapes

1. **Choisir une méthode** parmi Grid Search, Randomized Search et Optuna. Expliquer son principe, ses avantages et
   ses limites par rapport aux deux autres, et pourquoi elle convient à notre cas. Il faut pouvoir la présenter à
   l'oral.
2. **Définir l'espace de recherche** pour le meilleur modèle, ou pour les deux modèles alternatifs : les
   hyperparamètres influents et leurs plages de valeurs.
3. **Optimiser** avec une validation croisée sur le jeu d'entraînement **uniquement**, en précisant la métrique
   optimisée et le nombre d'essais.
4. **Analyser** :
   - comparer les performances avant et après l'optimisation sur le test ;
   - identifier les hyperparamètres les plus influents ;
   - vérifier qu'il n'y a pas de surapprentissage.

**Livrables** : le notebook complété, plus une synthèse d'une page (méthode, justification, résultats).

**Optionnel** : MLflow, pour tracer automatiquement chaque essai et comparer les runs dans son interface.

## Point de départ

| Élément | État |
|---|---|
| Données | gold-v1, 122 colonnes, split temporel train / valid / test, 16 / 3 / 5 arrêts |
| Meilleur modèle | régression logistique `model-v1` : L2, `C` = 0,001 choisi **sur la validation** (6 valeurs essayées à la main), `class_weight="balanced"`, seuil F2 0,5957 |
| Alternatives | forêt et boosting réglés par une **petite grille sur la validation** (18 et 32 combinaisons), sans validation croisée |
| Test | `model-v1` : PR-AUC 0,055 (3,6 fois le hasard) ; boosting 0,042 (non départagé) ; forêt 0,023 |
| Ce qui change | on règle par **validation croisée temporelle sur le train**, et non plus sur les 3 arrêts de la validation |

**Ce que la consigne apporte vraiment ici** : jusqu'ici, chaque choix reposait sur la validation, qui ne contient
que **3 arrêts**. Une validation croisée sur le train fait voter les 16 arrêts, ce qui donne un choix moins
dépendant du hasard. C'est le principal bénéfice attendu, plus que le nombre d'essais.

## Points d'attention propres à nos données

1. **La validation croisée doit être temporelle.** Un `KFold` mélangé ferait prédire le passé avec le futur et
   séparerait des journées voisines, quasi identiques (les fenêtres glissantes se recouvrent). Ce serait une fuite.
   - On utilise des plis par blocs de dates, en fenêtre croissante : on entraîne sur le passé et on évalue sur la
     période suivante.
   - Une **purge de 7 jours** sépare les deux, car le label regarde 7 jours en avant (même règle que le Gold).
2. **Très peu d'arrêts par pli.** Avec 16 arrêts et 4 plis, il y en a 3 ou 4 par pli d'évaluation.
   - Un contrôle exige au moins 2 arrêts dans chaque pli d'évaluation, sinon on réduit le nombre de plis.
   - Le score d'un pli est très bruité. On le dit et on en tient compte : on regarde la moyenne et l'écart-type,
     et on préfère, à score presque égal, le réglage le plus simple.
3. **Prétraitement ajusté dans chaque pli.** Le `Pipeline` (préprocesseur puis modèle) est réajusté sur la partie
   entraînement de chaque pli : la médiane et l'échelle ne voient jamais la partie évaluée.
4. **Le test reste intouché** jusqu'à l'analyse finale, et il est lu une seule fois par modèle optimisé.
   - La validation sert à choisir le seuil F2, comme dans B5.
   - Elle sert aussi de deuxième contrôle, indépendant, du réglage obtenu par validation croisée.
5. **Coût du boosting** : environ 20 s par ajustement avec `class_weight="balanced"`. 60 essais sur 4 plis
   prendraient environ 80 min. Pour réduire ce temps : un budget limité, et l'**élagage** des essais (pruning
   Optuna) qui arrête un essai mauvais dès les premiers plis.

## Les trois méthodes (base de l'explication orale)

| | Grid Search | Randomized Search | Optuna (TPE) |
|---|---|---|---|
| **Principe** | essaie **toutes** les combinaisons d'une grille fixée | tire **au hasard** N combinaisons dans des lois (uniforme, log-uniforme) | **apprend des essais passés** : un modèle probabiliste (TPE) propose les zones prometteuses ; élague les mauvais essais |
| **Avantages** | exhaustif, reproductible, simple à expliquer | budget fixé d'avance ; explore mieux qu'une grille quand peu d'hyperparamètres comptent ; plages continues | trouve un bon réglage en moins d'essais ; espaces conditionnels (si `l1_ratio`…), élagage, analyse d'importance intégrée |
| **Limites** | coût exponentiel avec le nombre d'hyperparamètres ; valeurs discrètes seulement ; gaspille des essais sur des paramètres sans effet | ne tire pas parti des essais passés ; résultats variables d'un tirage à l'autre | dépendance en plus ; plus difficile à expliquer ; peut s'acharner sur un score bruité (sur-optimiser la validation croisée) |
| **Quand l'utiliser** | 1 ou 2 hyperparamètres, essais rapides | 3 à 6 hyperparamètres, budget moyen | plusieurs hyperparamètres, essais coûteux, espace conditionnel |

**Recommandation : Optuna** pour les deux modèles optimisés.

- Il couvre un espace continu et conditionnel : `C` et `l1_ratio` pour la logistique, 6 hyperparamètres pour le
  boosting.
- L'élagage rend le boosting abordable, ce qui compte avec des essais à 20 s.
- Il fournit l'importance des hyperparamètres, que la consigne demande explicitement.
- Il s'intègre à MLflow.

**Garde-fou face à un score bruité** : 

- La validation croisée est répétée sur les mêmes plis pour chaque essai.
- L'importance des hyperparamètres est confrontée aux courbes.
- À score proche, on retient la solution la plus simple, comme le veut la règle C7.

**La grille reste une référence** pour la logistique : si Optuna ne fait pas mieux qu'une grille fine sur `C`,
c'est une information en soi.

## Espaces de recherche proposés

**Régression logistique (modèle principal)**. Le préprocesseur est inchangé, pour que les entrées restent celles de
`model-v1`.

| Hyperparamètre | Plage | Pourquoi |
|---|---|---|
| `C` | log-uniforme [1e-5 ; 10] | régularisation : l'hyperparamètre le plus influent ; `model-v1` est à 1e-3 |
| `l1_ratio` | [0 ; 1] (`solver="saga"`) | 0 = L2 (actuel), 1 = L1 (sélection de variables). Utile avec 112 variables très corrélées |
| Poids des positifs | `balanced` (≈ 23) ou log-uniforme [1 ; 50] | `balanced` n'est qu'un choix parmi d'autres ; le poids déplace le compromis précision / rappel |

**Gradient boosting (alternative non départagée)** : `class_weight="balanced"`, `early_stopping=False`, comme en C2.

| Hyperparamètre | Plage |
|---|---|
| `learning_rate` | log-uniforme [0,01 ; 0,3] |
| `max_iter` | entier [50 ; 500] |
| `max_leaf_nodes` | entier [4 ; 31] |
| `min_samples_leaf` | entier log [10 ; 300] |
| `l2_regularization` | log-uniforme [1e-3 ; 10] |
| `max_features` | [0,2 ; 1,0] (tirage de variables par nœud, contre le sur-apprentissage) |

**La forêt** est en option : elle est significativement moins bonne et ne serait optimisée que si tu le demandes.

## Métrique, essais, décision

- **Métrique optimisée** : la PR-AUC (`average_precision`) moyenne sur les plis de la validation croisée temporelle,
  celle du rapport des métriques.
  - On suit aussi l'écart-type entre plis et la ROC-AUC.
  - Variante possible, au formulaire : la PR-AUC calculée sur les prédictions hors pli regroupées.
- **Nombre d'essais** :
  - logistique : 200 (environ 0,5 s par essai) ;
  - boosting : 60, avec élagage (environ 1 h au plus).
  - Graine fixée, et la grille de référence est jouée une fois.
- **Modèle final** : réentraîné sur **tout le train** avec les meilleurs hyperparamètres, comme `model-v1`.
  - Le seuil F2 est choisi sur la validation.
  - Le test est lu une seule fois.
- **Règle d'adoption, fixée avant le test** : le modèle optimisé ne remplace `model-v1` (et devient `model-v2`) que
  s'il bat `model-v1` **en validation croisée et sur la validation**. Le test ne fait que rendre compte. Si l'écart
  n'est pas significatif, on garde le plus simple.

## Analyse prévue

1. **Avant et après, sur le test** : `model-v1` contre la logistique optimisée, et le boosting C2 contre le
   boosting optimisé.
   - Métriques : PR-AUC et son intervalle, ROC-AUC, arrêts annoncés, fausses alertes par semaine.
   - Bootstrap apparié par arrêt, comme en C3.
2. **Hyperparamètres les plus influents** :
   - importance Optuna (fANOVA) ;
   - courbes score / valeur (slice plots) et historique des essais, en graphiques matplotlib ;
   - lecture : quel réglage compte, et lequel est sans effet.
3. **Surapprentissage**, quatre vérifications :
   - les PR-AUC train, validation croisée, validation et test, avec les écarts entre elles ;
   - l'écart-type entre plis ;
   - pour la logistique, la courbe de validation sur `C` ;
   - le sur-ajustement de la recherche elle-même : on compare le meilleur score en validation croisée au score
     obtenu sur la validation.

## Phases (une à la fois, commit avec accord)

### Phase O0 — Cadrage — ✅ 09/12
- [x] Formulaire rempli, décisions reportées dans ce plan
- [x] Branche (formulaire) ; dépendances `optuna`, et `mlflow` si demandé, avec vérification de l'installation
      sous Python 3.15
- [x] Vérifier l'API de scikit-learn 1.9 (`penalty` est déprécié au profit de `l1_ratio`)

> **Résultat phase O0 (09/12)** :
>
> - **Branche** : `feature/ml-optimisation`, créée depuis `feature/ml-comparaison`.
> - **Dépendances** : `optuna` 5.1.0 et `mlflow` 3.18.1 sont installés sous Python 3.15.2. Aucun paquet existant
>   n'a changé de version (pandas, scikit-learn, pyarrow, dvc, numpy, scipy, matplotlib, joblib).
> - **Essai à blanc, tout est OK** :
>   - Optuna : TPE avec graine, élagage `MedianPruner`, importance fANOVA, graphiques matplotlib (historique,
>     courbes, importance) ;
>   - MLflow en local : base `sqlite:///mlflow.db`, runs imbriqués (un run parent par étude, un run enfant par essai),
>     enregistrement d'un modèle scikit-learn.
> - **scikit-learn 1.9** : `penalty` est déprécié et sera retiré en 1.10. On n'utilise que `l1_ratio` (0 = L2,
>   1 = L1), avec le solveur `saga`, sans avertissement.
> - **Constat sur le coût de `saga`**, mesuré sur le train (2 685 lignes, 112 positifs, 16 arrêts) :
>   - avec la tolérance par défaut (1e-4), un entraînement prend de 0,1 s (`C` = 1e-4) à 28 s (`C` = 10), contre
>     0,1 à 0,6 s pour `lbfgs` ;
>   - avec **`tol=1e-3`**, il descend à 3,7 s au plus, et la PR-AUC de validation change de moins de 0,01 ;
>   - décision : **`tol=1e-3` fixé pour la recherche**, le budget de 200 essais reste tenable (environ 10 à 20 min).
> - **`.gitignore`** : `mlflow.db`, `mlruns/`, `mlartifacts/`, `optuna.db`.

### Phase O1 — Validation croisée temporelle sur le train — ✅ 09/12
- [x] Plis par blocs de dates en fenêtre croissante, purge de 7 jours
- [x] Contrôles :
  - aucun recouvrement ;
  - au moins 2 arrêts par pli d'évaluation ;
  - préprocesseur réajusté dans chaque pli ;
  - test et validation jamais lus.
- [x] Score « avant » : `model-v1` et le boosting C2 évalués avec les **mêmes plis** (la référence de la recherche)

> **Résultat phase O1 (09/12)** — GO, 10 contrôles OK.
>
> - **3 plis au lieu de 4 (repli prévu par le plan).** Les bornes sont placées entre deux arrêts, à une date
>   autorisée : aucun arrêt à moins de 7 jours, comme dans le split du Gold. Aucun arrêt n'est coupé et aucune
>   journée positive n'est purgée. Avec des bornes en jours entiers, seuls 3 intervalles entre arrêts admettent
>   une borne (11/07 → 27/07, 28/07 → 21/08, 09/10 → 15/11) : 4 plis auraient obligé à couper un arrêt.
> - **Les plis** : évaluation du 20/07 au 09/08, du 10/08 au 27/10 et du 28/10 au 04/12, avec **2, 7 et 3 arrêts**.
>   Les entraînements portent sur 4, 6 et 13 arrêts. 2 070 lignes du train sur 2 685 sont évaluées une fois.
> - **Prétraitement** : réajusté dans chaque pli. Les médianes sont celles du pli, et 72 à 83 variables ont une
>   médiane différente de celle de tout le train.
> - **Score « avant »** (PR-AUC moyenne sur les plis) :
>   - logistique `model-v1` : **0,129** ± 0,008, soit 3,2 fois le plancher ; PR-AUC train des plis de 0,26 à 0,53 ;
>   - boosting C2 : **0,079** ± 0,041, soit 1,9 fois le plancher ; PR-AUC train de **1,00** dans tous les plis.
> - **Constat** : la ROC-AUC de la logistique en validation croisée est proche de 0,5 (0,47 à 0,62).
>   - Dans presque chaque arrêt, une ou deux journées sont classées tout en haut (rang 0,97 à 1,00), et les autres
>     sont classées au milieu.
>   - Le modèle prévient surtout juste avant l'arrêt. La PR-AUC, métrique optimisée (O4), récompense ces premières
>     places.

### Phase O2 — Méthode et espace de recherche — ✅ 09/12
- [x] Méthode justifiée (tableau ci-dessus, dans le notebook et la synthèse)
- [x] Espaces de recherche codés, budgets, graine ; grille de référence sur `C`

> **Résultat phase O2 (09/12)** — GO, 6 contrôles OK.
>
> - **Méthode** : Optuna, TPE avec graine 0.
>   - Les premiers essais sont tirés au hasard : 20 pour la logistique, 10 pour le boosting.
>   - Élagage médian pour le boosting seulement, **après le pli 2** (9 arrêts), jamais sur le seul pli 1 (2 arrêts).
> - **Règle de choix fixée d'avance** : meilleure PR-AUC moyenne ; à 0,002 près, le réglage le plus simple (plus
>   petit `C`, ou moins d'arbres × feuilles).
> - **Plages de recherche codées** :
>   - logistique : `C`, `l1_ratio`, et un poids `balanced` ou libre (espace conditionnel) ;
>   - boosting : 6 hyperparamètres.
> - **Grille de référence** : 15 valeurs de `C`, de 1e-6 à 10 par demi-décade (le pas de 0,001 est inclus).
>   **`C` = 0,001, la valeur de `model-v1`, est aussi le meilleur `C` en validation croisée** : 0,129, avec le plus
>   petit écart-type (0,008).
>   - Au-delà, la PR-AUC train monte jusqu'à 0,93, mais la validation croisée baisse à 0,11 et devient instable :
>     c'est le sur-apprentissage.
>   - En dessous de 1e-4, le modèle est bridé (0,09).
> - **Essai à blanc** : 3,5 s par essai pour la logistique, soit environ 12 min pour 200 essais ; 50 s par essai
>   pour le boosting, soit environ 54 min pour 60 essais sans élagage.

### Phase O3 — Optimisation — ✅ 09/12
- [x] Étude Optuna, logistique (200 essais)
- [x] Étude Optuna, boosting (60 essais, élagage), lancée en arrière-plan
- [x] Études enregistrées hors de Git ; meilleurs réglages figés dans le code (comme `CHOSEN` en C2)

> **Résultat phase O3 (09/12)** — GO, 6 contrôles OK. Études dans `optuna.db` (hors de Git), réglages figés dans
> `ml_optimize.CHOSEN`.
>
> | Modèle | Essais | Durée | Avant (VC) | Retenu (VC) | Écart-type | PR-AUC train |
> |---|---|---|---|---|---|---|
> | Logistique | 200 terminés | 9 min | 0,129 | **0,135** (essai 31) | 0,029 | 0,53 |
> | Boosting | 35 terminés + 25 élagués | 43 min | 0,079 | **0,105** (essai 38) | 0,091 | 1,00 |
>
> - **Logistique** : l'essai retenu est un **pic isolé**.
>   - Les 169 essais suivants plafonnent autour de 0,13, le niveau de `model-v1`.
>   - Le gain (+0,006) est plus petit que l'écart-type, qui est 3,5 fois celui de `model-v1`.
>   - Réglage : `C` = 0,015, `l1_ratio` ≈ 0,01 (pratiquement L2), poids des arrêts **1,8 au lieu d'environ 23**.
>   - La sélection L1 n'aide pas.
> - **Boosting** : il progresse, mais reste sous la logistique.
>   - Le gain est instable (plis 0,05 / 0,21 / 0,05) et le modèle apprend toujours par cœur (train 1,00).
>   - L'élagage a arrêté 25 essais sur 60.
> - La règle fixée d'avance retient les deux meilleurs essais. Leur adoption se décidera en O4, sur la validation
>   (règle O8).

### Phase O4 — Analyse — ✅ 09/12
- [x] Modèles finaux réentraînés sur le train ; seuil F2 sur la validation ; test lu une fois par modèle
- [x] Avant et après, sur le test, avec bootstrap apparié
- [x] Importance des hyperparamètres ; vérifications du surapprentissage
- [x] Décision d'adoption selon la règle fixée d'avance

> **Résultat phase O4 (09/12)** — 7 contrôles OK. Ordre respecté : seuils et décision sur la validation, puis test.
>
> | | Logistique (avant → après) | Boosting (avant → après) |
> |---|---|---|
> | Validation croisée | 0,129 → 0,135 | 0,079 → 0,105 |
> | Validation | 0,095 → 0,105 | 0,034 → 0,036 |
> | Test, PR-AUC | 0,055 → **0,072** (4,8 fois le plancher) | 0,042 → 0,126 (intervalle 0,01-0,45, ROC 0,66) |
> | Test, arrêts annoncés / fausses alertes par semaine | 3/5, 6,7 → 3/5, **4,7** | 4/5, 66,8 → 4/5, 67,3 |
> | Bootstrap apparié (après − avant) | +0,018 (−0,004 ; +0,051), non significatif, 93 % des tirages favorables | non départagés |
> | PR-AUC train | 0,23 → 0,34 | 1,00 → 1,00 |
>
> - **Règle O8** : la logistique optimisée bat `model-v1` en validation croisée **et** sur la validation. Elle est
>   **désignée `model-v2`**.
>   - Le test confirme la direction : PR-AUC plus haute, 30 % de fausses alertes en moins, mêmes arrêts annoncés.
>     L'écart n'est pas significatif.
>   - Sa complexité est inchangée : même famille, mêmes variables, même coût.
>   - La sauvegarde (DVC et tag) se fera en O6, avec accord.
> - **Le boosting n'est pas adopté.** Il reste sous `model-v1` en validation croisée et sur la validation, et il
>   mémorise (train 1,00). Sa PR-AUC de test élevée, très incertaine, montre pourquoi on ne choisit jamais sur le
>   test.
> - **Hyperparamètres influents** (fANOVA) :
>   - logistique : `l1_ratio` 58 % et `C` 39 % ; le poids des arrêts compte pour 2,5 %. Les meilleurs essais sont en
>     L2, avec `C` entre 1e-3 et 2e-2 ;
>   - boosting : `max_leaf_nodes`, `max_features` et `learning_rate`, environ 27 % chacun ; `max_iter` 1,5 %.
> - **Surapprentissage** :
>   - logistique : le supplément d'ajustement (train 0,34) se généralise. L'écart entre validation croisée et
>     validation est inchangé (0,030 contre 0,034) : la recherche n'a pas sur-ajusté les plis ;
>   - boosting : il mémorise toujours, et cet écart grandit (de 0,045 à 0,069).

### Phase O5 — MLflow (optionnel) — ✅ 09/12
- [x] Suivi local (`mlruns/` ou `mlflow.db`, ignorés par Git) : un run par essai (hyperparamètres, métriques), et le
      modèle final enregistré
- [x] Lancement de `mlflow ui` (vérifié : page servie sur 127.0.0.1:5000) ; la comparaison des runs est guidée dans
      le notebook. Les captures d'écran sont à faire par l'utilisateur.

> **Résultat phase O5 (09/12)** — GO, 8 contrôles OK.
>
> - **Expérience `indusense-optimisation`** :
>   - un run parent par étude, et un run enfant par essai (200 et 60). Chaque essai porte ses hyperparamètres, la
>     PR-AUC moyenne, son écart-type, la ROC-AUC, la PR-AUC train, la PR-AUC par pli et son état ;
>   - 4 runs finaux (avant / après) avec leurs mesures en validation croisée, en validation et sur le test, et le
>     modèle.
> - **Registre** : `indusense-arret-7j`, version 1 = `model-v1`, version 2 = `model-v2`. Les versions de référence
>   restent sous DVC.
> - **Callback Optuna** `mlflow_callback` : il trace chaque essai dès sa fin. Ici, il rejoue les études depuis
>   `optuna.db`, et la phase peut être rejouée.
> - **Sécurité** :
>   - **la télémétrie de MLflow est désactivée** (`MLFLOW_DISABLE_TELEMETRY`, `DO_NOT_TRACK`, et réinitialisation du
>     client créé à l'import) ;
>   - les types acceptés par skops sont limités à `numpy.dtype`, plus `TreePredictor` pour le boosting : ce sont nos
>     propres modèles.
> - **Constat** : la télémétrie était encore active pendant l'essai à blanc de O0 et pendant une première tentative
>   de O5. MLflow a pu envoyer des statistiques d'usage anonymes (type d'événement, type de modèle), sans données ni
>   modèles. Elle est désormais coupée par le code.

### Phase O6 — Synthèse et livraison — ✅ 09/12
- [x] `docs/b5_ml/OPTIMISATION_ML.md` : **une page** (méthode, justification, espace, résultats, conclusion), prête pour
      l'oral
- [x] Notebook, README, `CONTEXTE.md`, journal
- [x] `model-v2` (DVC et tag) seulement si la règle d'adoption le décide. **Fait le 09/12, sur décision de
      l'utilisateur après O4** :
  - `models/logreg_v2/` (modèle et fiche JSON) suivi par DVC et poussé dans la réserve locale ;
  - fiche MODEL-V2 dans `docs/MODEL_VERSIONS.md` ; tag local `model-v2` ;
  - 7 contrôles OK : rechargement identique, écriture reproductible, réglage figé, gold-v1, aucune colonne
    interdite, `model-v1` intact ;
  - `ml.load_model(model_dir=…)` charge l'une ou l'autre version.
- [x] Commit ; push et tag avec accord (tag `model-v2` posé en local ; push à faire avec accord)

## Décisions (formulaire [FORMULAIRE_ML_OPTIMISATION.md](FORMULAIRE_ML_OPTIMISATION.md) rempli le 09/12/2026)

Toutes les recommandations sont retenues, sans commentaire.

| # | Sujet | Décision |
|---|---|---|
| O1 | Méthode | **Optuna** (TPE et élagage) ; plus une **grille de référence de 15 valeurs de `C`** (log) pour la logistique |
| O2 | Modèles optimisés | **logistique (`model-v1`) et gradient boosting** ; pas la forêt |
| O3 | Validation croisée | **4 plis temporels** en fenêtre croissante sur le train, **purge de 7 jours**, au moins 2 arrêts par pli d'évaluation. **Appliqué en O1 : 3 plis**, car 4 auraient obligé à couper un arrêt (repli prévu par le plan) |
| O4 | Métrique optimisée | **PR-AUC moyenne sur les plis** ; écart-type entre plis et ROC-AUC suivis |
| O5 | Budget | **200 essais** pour la logistique, **60 avec élagage** pour le boosting |
| O6 | Espaces | poids des arrêts **cherché** (`balanced` ou poids libre de 1 à 50, en log) ; logistique : **`C` et `l1_ratio`** (`saga`) ; boosting : **plages du plan** |
| O7 | Modèle final | **réentraîné sur tout le train**, seuil F2 sur la validation, test lu une fois |
| O8 | `model-v2` | **seulement si meilleur que `model-v1` en validation croisée et sur la validation** ; test en simple constat ; à écart non significatif, le plus simple ; DVC et tag avec accord |
| O9 | MLflow | **oui, suivi local** (`mlflow.db`, `mlruns/` ignorés par Git), si l'installation fonctionne sous Python 3.15 |
| O10 | Livrables | nouveau notebook **`IA_ML_Optimisation.ipynb`**, module **`src/indusense/ml_optimize.py`**, synthèse d'une page **`docs/b5_ml/OPTIMISATION_ML.md`** ; **pas de tests** automatiques |
| O11 | Branche | **nouvelle branche `feature/ml-optimisation`**, créée depuis `feature/ml-comparaison` |

## Questions posées dans le formulaire

| # | Question | Recommandation |
|---|---|---|
| O1 | Méthode | Optuna (TPE et élagage) ; Randomized Search ou Grid Search en option |
| O2 | Modèles optimisés | logistique et boosting ; logistique seule ; les trois |
| O3 | Validation croisée | 4 plis temporels en fenêtre croissante, purge de 7 jours ; 3 ou 5 plis en option |
| O4 | Métrique optimisée | PR-AUC moyenne sur les plis ; variante : PR-AUC hors pli regroupée |
| O5 | Budget | 200 essais pour la logistique, 60 avec élagage pour le boosting |
| O6 | Poids des classes dans l'espace | oui, `balanced` ou poids libre ; non, `balanced` fixé |
| O7 | Modèle final et seuil | réentraîné sur le train, seuil F2 sur la validation |
| O8 | Adoption de `model-v2` | si meilleur en validation croisée **et** sur la validation, test en simple constat |
| O9 | MLflow | oui, suivi local, si l'installation fonctionne sous Python 3.15 ; non |
| O10 | Livrables | nouveau notebook `IA_ML_Optimisation.ipynb` et synthèse `docs/b5_ml/OPTIMISATION_ML.md` ; ou compléter `IA_ML_Comparaison.ipynb` |
| O11 | Branche | nouvelle branche `feature/ml-optimisation` depuis `feature/ml-comparaison` |

## Règles du process (inchangées)

1. Une phase à la fois : contrôles OK / KO, notebook, journal, commit avec accord.
2. Le test est lu une fois par modèle, à la fin. Les réglages viennent de la validation croisée sur le train, la
   validation sert au seuil et au contrôle.
3. Aucun prétraitement ni poids ajusté hors de la partie entraînement de chaque pli. Pas de SMOTE, pas d'arrêt
   anticipé aléatoire.
4. Aucun modèle téléchargé : tout est entraîné en local sur gold-v1.
5. Aucun secret ni donnée personnelle. Modèles, études et runs MLflow hors de Git (DVC pour un éventuel `model-v2`).
6. Pas de push, de tag poussé ni de PR sans accord.
