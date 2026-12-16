# Optimisation des hyperparamètres — synthèse

_Projet `indusense`, 09/12/2026. Prédire un **arrêt non planifié dans les 7 jours**, une prédiction par machine et
par jour (gold-v1). Détails : notebook `IA_ML_Optimisation.ipynb` et plan `docs/b5_ml/PLAN_ML_OPTIMISATION.md`._

## Méthode : Optuna (TPE et élagage)

| | Grid Search | Randomized Search | **Optuna (retenue)** |
|---|---|---|---|
| Principe | essaie toutes les combinaisons d'une grille | tire N combinaisons au hasard | apprend des essais passés : un modèle des bons et des mauvais réglages (TPE) propose les zones prometteuses |
| Atout | exhaustif, simple | budget fixe, plages continues | moins d'essais pour un bon réglage ; plages conditionnelles ; élagage ; importance des hyperparamètres |
| Limite | coût exponentiel | n'apprend rien des essais passés | dépendance en plus ; peut sur-optimiser un score bruité |

**Pourquoi Optuna ici** :

- **Des essais coûteux** : environ 50 s par essai pour le boosting. L'élagage arrête les essais mauvais après 2 plis
  sur 3, et en a arrêté 25 sur 60.
- **Des plages de recherche continues et conditionnelles** : `C` sur 6 ordres de grandeur, et un poids des arrêts
  tiré seulement si l'essai choisit un poids « libre ».
- **L'importance des hyperparamètres** est fournie directement (fANOVA).

**Parades au bruit** :

- à 0,002 près du meilleur score, on retient le réglage le plus simple ;
- une grille de référence sur `C` sert de point de comparaison ;
- la validation, jamais vue par la recherche, sert de contrôle.

## Protocole

- **Validation croisée temporelle sur le train uniquement** (16 arrêts) :
  - plis en fenêtre croissante, purge de 7 jours (l'horizon du label) ;
  - bornes placées sans couper aucun arrêt ;
  - **3 plis**, qui évaluent 2, 7 et 3 arrêts. 4 plis auraient obligé à couper un arrêt ;
  - le prétraitement est réajusté dans chaque pli.
- **Métrique optimisée** : PR-AUC moyenne sur les plis. Avec 1,5 à 4 % de jours positifs, l'accuracy et la ROC-AUC
  sont trompeuses.
- **Essais** : 200 pour la logistique, 60 pour le boosting, avec la graine 0.
- **Plages de recherche** :
  - logistique : `C` [1e-5 ; 10] en log, `l1_ratio` [0 ; 1], poids des arrêts `balanced` ou libre [1 ; 50] ;
  - boosting : `learning_rate`, `max_iter`, `max_leaf_nodes`, `min_samples_leaf`, `l2_regularization`,
    `max_features`.
- **Modèle final** : réentraîné sur tout le train ; seuil F2 sur la validation ; règle d'adoption décidée **avant**
  de lire le test ; test lu une seule fois.

## Résultats

| | Logistique, avant → après | Boosting, avant → après |
|---|---|---|
| Validation croisée (PR-AUC) | 0,129 → **0,135** | 0,079 → 0,105 |
| Validation | 0,095 → **0,105** | 0,034 → 0,036 |
| **Test**, PR-AUC (plancher 0,015) | 0,055 → **0,072** | 0,042 → 0,126 (intervalle 0,01 à 0,45) |
| Test : arrêts annoncés, fausses alertes / semaine | 3/5, 6,7 → 3/5, **4,7** | 4/5, 66,8 → 4/5, 67,3 |
| PR-AUC train | 0,23 → 0,34 | 1,00 → 1,00 |

- **Logistique** :
  - réglage retenu : `C` = 0,015, `l1_ratio` = 0,01 (pratiquement L2), poids des arrêts 1,8 au lieu d'environ 23 ;
  - elle progresse **dans le même sens sur trois lectures indépendantes**, avec 30 % de fausses alertes en moins ;
  - l'écart n'est **pas significatif** (bootstrap apparié : +0,018, intervalle de −0,004 à +0,051), mais 93 % des
    tirages lui sont favorables.
- **Boosting** : il progresse sur son « avant », mais reste au niveau du hasard sur la validation et **apprend le
  train par cœur**. Sa PR-AUC de test élevée, très incertaine, montre pourquoi on ne choisit jamais sur le test.
- **Hyperparamètres influents** (fANOVA) :
  - logistique : `l1_ratio` (58 %) et `C` (39 %). L1 dégrade le score, car il garde une variable au hasard parmi des
    variables corrélées. Le poids des arrêts compte peu (2,5 %), car la PR-AUC mesure un classement ;
  - boosting : `max_leaf_nodes`, `max_features` et `learning_rate`, environ 27 % chacun ; `max_iter` est sans effet.
- **Surapprentissage** :
  - logistique : non. Son ajustement supplémentaire au train se retrouve hors du train, et l'écart entre validation
    croisée et validation est inchangé (0,030 contre 0,034) ;
  - boosting : oui. Le train reste à 1,00, et l'écart entre validation croisée et validation grandit.
- **La grille sur `C` seul** retrouve `C` = 0,001, la valeur de `model-v1`. Le choix fait sur 3 arrêts est confirmé
  sur 16. Avec `balanced`, un `C` plus grand n'aidait pas. Le gain d'Optuna semble venir de la combinaison d'un `C`
  plus grand et d'un poids des arrêts faible, une zone qu'une grille sur `C` seul ne pouvait pas explorer.

## Conclusion

- **`model-v2` = la logistique optimisée** :
  - la règle fixée avant le test est remplie (meilleure en validation croisée et sur la validation) ;
  - il est versionné avec DVC et le tag `model-v2`, et inscrit au registre MLflow ;
  - complexité, coût et lisibilité inchangés.
- **Le gain est modeste et non significatif** avec 5 arrêts dans le test. L'optimisation ne remplace pas des
  données : le vrai levier reste **plus d'arrêts** et de meilleures variables.
- **MLflow, en local** : 260 essais et 4 modèles finaux tracés, comparables dans l'interface. La télémétrie de MLflow
  est désactivée.
