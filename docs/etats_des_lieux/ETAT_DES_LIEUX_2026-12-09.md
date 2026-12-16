# État des lieux — travail du 08/12 et du 09/12/2026

_Projet indusense — point arrêté le 09/12/2026, fin de journée._

## En bref

| Exercice | Jour | Branche | Statut | Résultat principal |
|---|---|---|---|---|
| Rapport des métriques d'évaluation | 08/12 | `feature/machine-learning` | ✅ terminé, poussé | 29 métriques, reliées au projet |
| Premier modèle (ML B5, phases 2 à 7) | 08/12 | `feature/machine-learning` | ✅ terminé, poussé, tag `model-v1` | Logistique, PR-AUC test 0,055 |
| Comparaison de modèles (C0 à C5) | 09/12 | `feature/ml-comparaison` | ✅ terminé, poussé | `model-v1` gardé face à la forêt et au boosting |
| Optimisation des hyperparamètres (O0 à O6) | 09/12 | `feature/ml-optimisation` | ✅ terminé, poussé, tag `model-v2` | Logistique optimisée, PR-AUC test 0,072 |
| Support pour l'oral de l'optimisation | 09/12 | `feature/ml-optimisation` | ✅ rédigé, commité, **pas encore poussé** | `docs/b5_ml/PROCEDURE_OPTIMISATION.md` |

Problème traité : prédire, pour chaque machine et chaque jour, un **arrêt non planifié dans les 7 jours**
(classification binaire très déséquilibrée, environ 3 % de positifs), à partir du Gold `gold-v1`.

Tests : **42 OK** (`uv run pytest`, vérifié le 09/12).

---

## 1. Rapport des métriques d'évaluation (08/12)

- **Consigne** : recenser les principales métriques ; pour chacune, comment elle se calcule, à quel problème elle
  s'applique, quand la privilégier ou s'en méfier.
- **Livrable** : [docs/b5_ml/METRIQUES_ML.md](../b5_ml/METRIQUES_ML.md).
  - 29 métriques : régression, classification (courbes et seuil compris), clustering, autres problèmes.
  - Bonnes pratiques (référence naïve, bootstrap, pièges) et guide de choix.
  - Section 7 : lien avec le projet, avec les valeurs réelles de `model-v1`.
- **Choix pour le projet** : PR-AUC (métrique principale, adaptée au déséquilibre), F2 pour le seuil, lecture par
  arrêt, intervalles bootstrap.

## 2. Premier modèle — ML B5 (08/12)

- **Livrables** : notebook [IA_ML.ipynb](../../IA_ML.ipynb) (parties 1 à 7), module `src/indusense/ml.py`, plan
  [docs/b5_ml/PLAN_ML.md](../b5_ml/PLAN_ML.md), fiche [docs/MODEL_VERSIONS.md](../MODEL_VERSIONS.md).
- **Démarche** :
  - phase 2, déséquilibre : piège de l'accuracy, pondération des classes ajustée sur le train ;
  - phase 3, référence « toujours 0 » puis régression logistique : sur-apprentissage constaté (train 0,635,
    validation 0,027) ;
  - phase 4, réglage de `C` sur la validation, **sans le one-hot machine** (décision M14) : `C` = 0,001 ;
  - phase 5, seuil choisi par F2 sur la validation : 0,5957 ;
  - phase 6, test lu **une seule fois**, modèle et seuil figés ;
  - phase 7, sauvegarde et versionnement DVC.
- **Résultats sur le test** :
  - PR-AUC **0,055** (3,6 fois le plancher de 0,015), ROC-AUC 0,79 ;
  - **3 arrêts annoncés sur 5** (les 2 manqués sont tronqués en fin de période), anticipation médiane 5,4 jours ;
  - 6,7 fausses alertes par semaine pour le parc.
- **Modèle** : `model-v1`, dans `models/logreg_v1/`, suivi par DVC, tag `model-v1` poussé. Entraîné entièrement en
  local, aucun modèle téléchargé.

## 3. Comparaison de modèles (09/12)

- **Consigne** : deux modèles alternatifs, mêmes métriques, recommandation (performance, interprétabilité,
  besoins réels).
- **Livrables** : rapport [docs/b5_ml/COMPARAISON_ML.md](../b5_ml/COMPARAISON_ML.md), notebook
  [IA_ML_Comparaison.ipynb](../../IA_ML_Comparaison.ipynb), module `src/indusense/ml_compare.py`.
- **Modèles comparés** : forêt aléatoire et `HistGradientBoostingClassifier`, mêmes entrées et même prétraitement
  que `model-v1`, réglés sur la validation.
- **Résultats sur le test** :

  | Modèle | PR-AUC | Fausses alertes par semaine | Entraînement |
  |---|---|---|---|
  | Logistique (`model-v1`) | **0,055** | **6,7** | 0,1 s |
  | Gradient boosting | 0,042 | 66,8 | 18,6 s |
  | Forêt aléatoire | 0,023 | 103,4 | 2,4 s |

- **Recommandation** : **garder `model-v1`**. La forêt est significativement moins bonne ; le boosting n'est pas
  départagé, mais il produit 10 fois plus de fausses alertes et il est moins explicable. Les arbres apprennent le
  train par cœur.

## 4. Optimisation des hyperparamètres (09/12)

- **Consigne** : méthode au choix (Grid Search, Randomized Search, Optuna), espace de recherche, validation croisée
  sur le train, analyse avant / après, hyperparamètres influents, surapprentissage ; MLflow en option.
- **Livrables** :
  - notebook [IA_ML_Optimisation.ipynb](../../IA_ML_Optimisation.ipynb) (parties 1 à 5 et conclusion) ;
  - synthèse d'une page [docs/b5_ml/OPTIMISATION_ML.md](../b5_ml/OPTIMISATION_ML.md) ;
  - support pour l'oral [docs/b5_ml/PROCEDURE_OPTIMISATION.md](../b5_ml/PROCEDURE_OPTIMISATION.md) ;
  - module `src/indusense/ml_optimize.py`, plan et formulaire.
- **Méthode** : Optuna (TPE, graine 0), avec du pruning pour le boosting.
  - Validation croisée **temporelle** sur le train : 3 plis (4 auraient coupé un arrêt), purge de 7 jours.
  - Métrique : PR-AUC moyenne sur les plis.
  - Budget : 200 essais pour la logistique, 60 pour le boosting.
- **Résultats de la logistique**, avant (`model-v1`) → après :

  | | Validation croisée | Validation | Test | Fausses alertes par semaine |
  |---|---|---|---|---|
  | `model-v1` | 0,129 | 0,095 | 0,055 | 6,7 |
  | `model-v2` | **0,135** | **0,105** | **0,072** | **4,7** |

  - Mêmes 3 arrêts annoncés sur 5. Gain non significatif (bootstrap : +0,018, intervalle −0,004 à +0,051), mais
    favorable dans 93 % des tirages.
  - Hyperparamètres influents : `l1_ratio` et `C` ; le poids des arrêts compte peu.
  - Pas de surapprentissage nuisible.
- **Boosting optimisé** : non adopté. Il apprend toujours le train par cœur (1,00) et reste sous `model-v1` en
  validation croisée et sur la validation.
- **Décision** : `model-v2` = logistique optimisée (`C` = 0,0148, `l1_ratio` = 0,01, poids des arrêts 1,8,
  seuil 0,195). Dans `models/logreg_v2/`, suivi par DVC, tag `model-v2` poussé.
- **MLflow** (local, télémétrie coupée) : 260 essais, 4 modèles finaux, registre `indusense-arret-7j` (versions 1
  et 2).

---

## 5. Où se trouvent les modèles

| Emplacement | Contenu | Dans Git ? |
|---|---|---|
| `models/logreg_v1/`, `models/logreg_v2/` | `model.joblib` + fiche `card.json` | non (DVC) |
| `models/logreg_v1.dvc`, `models/logreg_v2.dvc` | pointeurs DVC (md5) | oui |
| `../dvc_gold_store` | réserve DVC locale (sauvegarde des octets) | non |
| `mlruns/`, `mlflow.db` | copies MLflow (skops), métriques, registre | non |
| `optuna.db` | historique des essais Optuna | non |

Recharger un modèle : `ml.load_model()` (`model-v1`) ou `ml.load_model(model_dir=Path("models") / "logreg_v2")`.

## 6. État de Git

| Branche | Créée depuis | Sur GitHub |
|---|---|---|
| `feature/machine-learning` | `feature/gold` | à jour |
| `feature/ml-comparaison` | `feature/machine-learning` | à jour |
| `feature/ml-optimisation` | `feature/ml-comparaison` | **1 commit non poussé** (`d4fb084`, support pour l'oral) |

- Tags poussés : `gold-v1`, `model-v1`, `model-v2`.
- Modifications non commitées : `README.md` et `docs/b5_ml/PROCEDURE_OPTIMISATION.md` (« pruning » au lieu
  d'« élagage », commande MLflow lancée depuis la racine du projet), et ce fichier.
- Aucune PR ouverte : elles attendent la validation du formateur.

## 7. Reste à faire

1. Commiter les modifications en cours et pousser `feature/ml-optimisation`.
2. Après validation du formateur, ouvrir les PR :
   - `feature/machine-learning` ;
   - `feature/ml-comparaison` → `feature/machine-learning` ;
   - `feature/ml-optimisation` → `feature/ml-comparaison`.
3. (Facultatif) Harmoniser « élagage » → « pruning » dans la synthèse, le notebook et le code.
4. Pistes d'amélioration notées : calibration des probabilités, variables relatives à la machine ou à la saison
   (gold-v2), plus d'arrêts dans les données pour rendre les écarts significatifs.
