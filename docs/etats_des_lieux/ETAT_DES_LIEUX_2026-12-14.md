# État des lieux — travail du 14/12/2026

_Projet indusense — point arrêté le 14/12/2026, fin de journée. Module traité : **B7 — optimisation, éco-conception,
explicabilité, industrialisation** (consigne `b7_optimisation_explicabilite.md`)._

## En bref

| Phase | Contenu | Statut | Commit |
|---|---|---|---|
| Plan, formulaire, B7-0 | Plan d'action, 16 questions, installation (xgboost, shap, codecarbon) | ✅ | `333f849` |
| B7-1 | Baseline XGBoost, tableau de référence figé | ✅ | `ab830b9` |
| B7-2 | Étude Optuna bornée sur XGBoost | ✅ | `1f5a142` |
| B7-3 | Éco-conception : CodeCarbon sur 3 stratégies de recherche | ✅ | `c33958d` |
| B7-4 | Explicabilité : SHAP sur XGBoost et `model-v2` | ✅ | `4a78be4` |
| B7-5 | Refactor du code ML par responsabilité, tests | ✅ | `0c037ab` |
| B7-6 | Pipeline ML en une commande | ✅ | `aefe95c` |
| B7-7 | Squelette de la pipeline DL (vision) | ✅ | `18320c9` |
| B7-8 | Synthèse, arbitrage, lecture unique du test | ✅ | `bffef8c` |

- **Recommandation** : garder **`model-v2`** (logistique optimisée du 09/12). Aucun nouveau modèle versionné.
- **Branche** `feature/b7-optimisation-explicabilite`, créée depuis `feature/ml-optimisation`, **poussée** et à jour
  (dernier commit `145143f`).
- **Tests** : **75 OK** (`uv run pytest -q`), contre 42 le 09/12.
- **Notebook** `IA_B7_Optimisation_Explicabilite.ipynb` : parties 1 à 8, 81 cellules, exécuté sans erreur.

Problème inchangé : prédire, pour chaque machine et chaque jour, un **arrêt non planifié dans les 7 jours**, à
partir de `gold-v1`. Seulement 24 arrêts (16 en entraînement, 3 en validation, 5 en test) : tous les scores sont
bruités.

---

## 1. Cadrage (plan, formulaire, B7-0)

- **Livrables** : plan [docs/b7_optimisation_explicabilite/PLAN_B7.md](../b7_optimisation_explicabilite/PLAN_B7.md), formulaire [docs/b7_optimisation_explicabilite/FORMULAIRE_B7.md](../b7_optimisation_explicabilite/FORMULAIRE_B7.md) (Q1 à
  Q16, toutes les recommandations retenues).
- **Écarts avec la consigne**, décidés dans le formulaire :
  - horizon 7 jours seulement (le Gold n'a pas d'autre label) ;
  - pas de « meilleur XGBoost de B5 » : une baseline XGBoost est construite ;
  - pipeline DL réduite à un squelette, car B6 n'est pas fait et TensorFlow n'existe pas pour Python 3.15.
- **Environnement** : groupe de dépendances `ml` (xgboost 3.4.1, shap 0.54.1, codecarbon 3.3.3).
- **CodeCarbon hors ligne** (pays : France), sans aucun appel réseau, vérifié avec le réseau bloqué.

## 2. Partie A — Optimisation (B7-1, B7-2)

- **Baseline XGBoost** (réglages par défaut, classes équilibrées dans chaque pli) :
  - 0,084 en validation croisée et 0,037 en validation ;
  - elle apprend le train par cœur (PR-AUC 1,00) et donne 98 fausses alertes par semaine.
- **Étude Optuna** :
  - **Réglages** : 40 essais ou 15 min au plus, TPE avec la graine 0.
  - **Pruning par itérations** : la PR-AUC est relevée tous les 25 arbres, à partir du pli 2 et après 50 arbres.
  - **Déroulé** : 3,9 min, 14 essais arrêtés par le pruning, étude reproductible.

| | Validation croisée | Validation |
|---|---|---|
| XGBoost baseline | 0,084 | 0,037 |
| XGBoost optimisé | 0,119 | 0,078 |
| `model-v2` (référence) | **0,135** | **0,105** |

- L'optimisation est **adoptée face à la baseline**, mais elle reste **sous la logistique**.
- `min_child_weight` (régularisation) est l'hyperparamètre qui compte le plus.
- Le réglage retenu doit beaucoup à un seul pli (0,047 / 0,251 / 0,057).

## 3. Partie B — Éco-conception (B7-3)

Trois stratégies de recherche, mesurées par CodeCarbon :

| Stratégie | gCO₂eq | Validation croisée | Validation |
|---|---|---|---|
| Logistique (`model-v2`) | 0,0033 | 0,135 | 0,105 |
| Frugale (15 essais, espace resserré) | 0,026 | 0,120 | 0,044 |
| Principale (40 essais, B7-2) | 0,087 | 0,119 | 0,078 |
| Lourde (40 essais, espace large, sans pruning) | 0,299 | 0,127 | 0,042 |

- **Coût par point de PR-AUC gagné** en validation croisée : 6,6, puis 24,4, puis 69,2 mgCO₂.
- **Conclusion : parcimonie.** La recherche lourde coûte 3,4 fois plus que la principale, sans gain en validation.

## 4. Partie C — Explicabilité (B7-4)

- **Méthode** : SHAP sur XGBoost (`TreeExplainer`) et sur `model-v2` (`LinearExplainer`), sur la validation.
  L'additivité est contrôlée : écart inférieur à 1e-5.
- **Impact diffus** : les 5 premières variables pèsent 28 % de l'impact (XGBoost) et 19 % (logistique).
- **Aucune fuite.** Les variables qui identifient la machine pèsent environ 5 %.
- **Cas locaux** :
  - vrai positif plausible : MACH-11 le 14/01/2026, séquence de surchauffe ;
  - fausses alertes : MACH-14 (logistique) et MACH-15 (XGBoost).
- **Décision proposée, à confirmer** : garder `model-v2`, puis ajouter des variables relatives à chaque machine
  (gold-v2).

## 5. Partie D — Industrialisation (B7-5 à B7-7)

- **Refactor** :
  - code ML réparti par responsabilité dans `src/indusense/maintenance/` : data, model, train, evaluate, tune,
    carbon, explain ;
  - une « phase » par exercice dans `maintenance/phases/` : b5, comparison, optimization, b7 ;
  - les anciens modules (`ml.py`, `ml_compare.py`, `ml_optimize.py`, `ml_b7.py`) ne font plus que réexporter : les
    anciens notebooks tournent sans modification ;
  - `config.py` sans aucun chemin en dur ;
  - **non-régression vérifiée** : les résultats de 21 fonctions sont identiques avant et après.
  - Cartographie : [docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md](../b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md).
- **Pipeline ML** `scripts/run_maintenance_pipeline.py` :
  - il enchaîne Gold, Optuna (en option), entraînement, évaluation, SHAP, arbitrage, sauvegarde et MLflow, avec une
    mesure carbone à chaque étape ;
  - **il est idempotent** : relancé, il donne les mêmes scores, le même modèle à l'octet et un seul run MLflow ;
  - `--model logreg` régénère `model-v2` **à l'identique** ;
  - `--tune` refait les 40 essais de B7-2 à l'identique.
- **Pipeline DL** `scripts/run_vision_pipeline.py` (squelette) :
  - même structure que la pipeline ML ;
  - inventaire MVTec et score d'anomalie codés et testés ;
  - l'auto-encodeur reste « à écrire avec B6 » ;
  - aujourd'hui, le script s'arrête proprement en listant ce qui manque.

## 6. Partie E — Synthèse et décision (B7-8)

La recommandation a été fixée **avant** la lecture du test, à partir de la validation croisée et de la validation.
Le test a ensuite été lu une seule fois :

| Modèle | Test (IC 90 %) | Arrêts annoncés | Fausses alertes / semaine | Décision |
|---|---|---|---|---|
| **`model-v2`** | 0,072 [0,033 ; 0,137] | 3 / 5 | **4,7** | **recommandé** |
| XGBoost baseline | 0,142 [0,009 ; 0,475] | 5 / 5 | 97,4 | écarté |
| XGBoost optimisé | 0,103 [0,017 ; 0,262] | 4 / 5 | 42,9 | écarté |

- **Le test inverse le classement, mais aucun écart n'est significatif.** XGBoost optimisé moins `model-v2` donne
  +0,030, avec un intervalle de −0,048 à +0,151. Avec 5 arrêts, le test ne départage pas les modèles.
- **La baseline alerte presque en permanence** : son seuil est d'environ 0.
- **Les deux arrêts manqués par `model-v2` sont tronqués** : seuls 1 et 2 jours ont été observés avant l'arrêt.
- **Livrables** :
  - synthèse [docs/b7_optimisation_explicabilite/B7_SYNTHESE.md](../b7_optimisation_explicabilite/B7_SYNTHESE.md) ;
  - support pour l'oral [docs/b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md](../b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md) ;
  - section B7 du README ;
  - tableau [reports/maintenance/arbitrage_b7.csv](../../reports/maintenance/arbitrage_b7.csv).

---

## 7. Où se trouvent les modèles et les résultats

| Emplacement | Contenu | Dans Git ? |
|---|---|---|
| `models/logreg_v1/`, `models/logreg_v2/` | modèles versionnés (`model-v1`, `model-v2`) | non (DVC) |
| `models/pipeline/<modèle>/` | modèle et fiche produits par le script ML | non |
| `reports/maintenance/` | référence, carbone, SHAP, arbitrage, test, sorties du script | oui |
| `optuna.db` | études `b7-xgboost`, `b7-frugal`, `b7-heavy`, `pipeline-*` | non |
| `mlflow.db`, `mlruns/` | expériences `indusense-optimisation` et `indusense-pipeline` | non |

## 8. État de Git

| Branche | Créée depuis | Sur GitHub |
|---|---|---|
| `feature/b7-optimisation-explicabilite` | `feature/ml-optimisation` | **à jour** (`145143f`) |
| `feature/ml-optimisation` | `feature/ml-comparaison` | à jour (le commit du 09/12 a été poussé) |

- Lien pour le formateur : https://github.com/BerryHussein/indusense/tree/feature/b7-optimisation-explicabilite
- Tags : `gold-v1`, `model-v1`, `model-v2` (aucun nouveau tag : pas de `model-v3`).
- Aucune PR ouverte : elles attendent la validation du formateur.
- Ce fichier est commité et poussé avec la branche.

## 9. Reste à faire

1. Confirmer la décision SHAP : garder `model-v2`, puis créer gold-v2 avec des variables relatives à chaque machine.
2. Après validation du formateur, ouvrir la PR `feature/b7-optimisation-explicabilite` → `feature/ml-optimisation`,
   ainsi que les PR en attente des branches précédentes.
3. B8 : note d'arbitrage et model card, à partir de `model-v2`.
4. gold-v2, puis relancer le script ML (`--model logreg` et `--model xgboost --tune`) pour revérifier XGBoost avec
   moins de fausses alertes.
5. B6 : auto-encodeur (PyTorch, disponible pour Python 3.15), puis compléter `vision/` et la pipeline DL.
