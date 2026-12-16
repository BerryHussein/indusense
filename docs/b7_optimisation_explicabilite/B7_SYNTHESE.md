# B7 — Optimisation, éco-conception, explicabilité, industrialisation : synthèse

_Projet `indusense`, 14/12/2026, branche `feature/b7-optimisation-explicabilite`. Plan : `docs/b7_optimisation_explicabilite/PLAN_B7.md` ; choix :
`docs/b7_optimisation_explicabilite/FORMULAIRE_B7.md` (Q1–Q16) ; notebook : `IA_B7_Optimisation_Explicabilite.ipynb` (parties 1 à 8) ;
cartographie du refactor : `docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md` ; support pour l'oral : `docs/b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md`._

## Le problème

Prédire un **arrêt non planifié dans les 7 jours**, une prédiction par machine et par jour (Gold `gold-v1`). Peu
d'événements : **24 arrêts** (16 train, 3 validation, 5 test). Métrique : **PR-AUC** (plancher du hasard ≈ 0,03 en
validation, 0,015 sur le test). Point de départ : `model-v2`, logistique optimisée le 09/12.

## Recommandation

> **`model-v2` (régression logistique optimisée)** est le candidat v1 de la note d'arbitrage et de la model card
> B8. Il est le meilleur en validation croisée **et** en validation (règle fixée avant le test), coûte le moins de
> CO₂ parmi les modèles optimisés, reste lisible, et se **régénère à l'identique** par
> `uv run python scripts/run_maintenance_pipeline.py --model logreg`.

## Tableau d'arbitrage (`reports/maintenance/arbitrage_b7.csv`)

| Modèle | PR-AUC VC | PR-AUC valid | PR-AUC test (IC 90 %) | Arrêts annoncés (test) | Fausses alertes / sem. (test) | gCO₂eq | Interprétabilité | Décision |
|---|---|---|---|---|---|---|---|---|
| **`model-v2`** (logistique) | **0,135** | **0,105** | 0,072 [0,033 ; 0,137] | 3 / 5 | **4,7** | 0,0033 | coefficients + SHAP exact ; diffus (top 5 = 19 %) | **recommandé** |
| XGBoost baseline | 0,084 | 0,037 | 0,142 [0,009 ; 0,475] | 5 / 5 | 97,4 | 0,0015 | SHAP ; diffus (top 5 = 24 %) | écarté : train appris par cœur, alerte presque tout le temps |
| XGBoost optimisé (B7-2) | 0,119 | 0,078 | 0,103 [0,017 ; 0,262] | 4 / 5 | 42,9 | 0,087 | SHAP ; diffus (top 5 = 28 %) | écarté : sous `model-v2` en VC et en validation, 26 × plus de CO₂ |

gCO₂eq : recherche + modèle final, mesurés par CodeCarbon hors ligne (France, 41 gCO₂/kWh) en B7-3.

**Le test (lu une seule fois, après la décision)** inverse le classement en PR-AUC, mais **aucun écart n'est
significatif** (bootstrap apparié par arrêt) : XGBoost optimisé − `model-v2` = +0,030, IC 90 % [−0,048 ; +0,151] ;
baseline − `model-v2` = +0,070, IC [−0,070 ; +0,365]. Avec 5 arrêts, le test ne départage pas ces modèles. Le 5 / 5
de la baseline vient d'un seuil ≈ 0 (alerte permanente). Les 2 arrêts manqués par `model-v2` sont tronqués (1 et 2
jours observés). `model-v2` redonne exactement sa PR-AUC test du 09/12 (0,0724).

## Ce que chaque partie a montré

| Partie | Résultat principal |
|---|---|
| **A. Optimisation** (B7-1, B7-2) | Baseline XGBoost : 0,084 VC / 0,037 valid, train 1,00 (sur-apprentissage). Étude Optuna bornée (TPE graine 0, pruning par itérations tous les 25 arbres, 40 essais, 3,9 min, 14 arrêtés) : **0,119 / 0,078**, adoptée contre la baseline mais **sous la logistique**. `min_child_weight` domine (régularisation). Le réglage retenu est un pic sur le pli 2 (0,047 / 0,251 / 0,057). |
| **B. Éco-conception** (B7-3) | Frugale 0,026 g, principale 0,087 g, lourde 0,299 g de CO₂ pour 0,120 / 0,119 / 0,127 en VC… et **0,044 / 0,078 / 0,042 en validation**. Coût par point de PR-AUC VC : 6,6 → 24,4 → 69,2 mg. Chercher plus large coûte 3,4 × plus sans gain hors des plis : **parcimonie**. |
| **C. Explicabilité** (B7-4) | Impact **diffus** pour les deux modèles (top 5 : 28 % XGBoost, 19 % logistique), **aucune fuite**, familles « identité machine » ≈ 5 %. La logistique lit des contrastes récents (24 h contre 7 j). Vrai positif plausible (MACH-11, séquence de surchauffe) ; fausses alertes MACH-14 et MACH-15. Décision **proposée** : garder `model-v2`, puis des variables relatives à chaque machine (gold-v2) — **confirmée le 16/12 (B8-Q2)**. |
| **D. Industrialisation** (B7-5 à B7-7) | Code ML réparti par responsabilité (`maintenance/` : data, model, train, tune, carbon, explain, evaluate ; phases par exercice), anciens modules en réexports, **non-régression 21 / 21**. `config.py` sans chemin en dur. `scripts/run_maintenance_pipeline.py` **idempotent** (scores et modèle identiques à l'octet, un run MLflow par configuration). `scripts/run_vision_pipeline.py` : squelette symétrique (B6 pas fait). **75 tests**. |

## Points de réflexion de la consigne

- **Budget Optuna** : 40 essais et 15 min, le premier atteint arrête ; graine fixe ; pruning médian après 50 arbres
  et seulement à partir du pli 2 (jamais sur le seul pli 1, 2 arrêts).
- **Coût marginal** : au-delà de l'étude frugale, chaque point de VC coûte 4 à 10 fois plus, et ne se retrouve pas
  en validation.
- **Concentré ou diffus** : diffus ; il n'y a pas de variable dominante à surveiller, mais il n'y a pas non plus de
  signal fort : le plafond vient des données (24 arrêts), pas du modèle.
- **Idempotence** : dossier de rapports réécrit, étude Optuna recréée, run MLflow du même nom remplacé ; graine et
  threads fixés ; seules durées et émissions changent.
- **ML contre DL** : même structure, configuration, CLI, MLflow et mesure carbone ; changent les données (images), le
  matériel (GPU), la taille des artefacts, la durée et la façon d'expliquer (heatmaps au lieu de SHAP).

## Limites

- 5 arrêts sur le test, 3 en validation : intervalles très larges ; aucune différence entre modèles n'est
  démontrée.
- Réglage XGBoost retenu = pic d'un pli ; le réglage figé `XGB_B7` diffère de l'essai 37 actuel à la 7e décimale
  (étude relancée en B7-3), sans effet sur les scores.
- Pipeline DL non exécutable tant que B6 (auto-encodeur, données MVTec AD) n'est pas fait.

## Suite proposée

1. ~~Confirmer la décision SHAP~~ (confirmée le 16/12, B8-Q2) ; rédiger la note d'arbitrage et la model card B8 à partir de `model-v2`.
2. gold-v2 : variables relatives à chaque machine (écart à sa propre normale), puis rejouer le script ML
   (`--model logreg` et `--model xgboost --tune`) pour revérifier le rappel du XGBoost avec moins de fausses alertes.
3. B6 : auto-encodeur (PyTorch, disponible pour Python 3.15), puis compléter `vision/`.

## Reproduire

```bash
uv sync                      # groupes dev et ml (xgboost, shap, codecarbon)
uv run dvc pull              # Gold et modèles versionnés
uv run python scripts/run_maintenance_pipeline.py --model xgboost --tune --n-trials 40
uv run python scripts/run_maintenance_pipeline.py --model logreg
uv run pytest -q
```

Puis ouvrir `IA_B7_Optimisation_Explicabilite.ipynb` et lancer **Run All**. Le notebook relit l'étude Optuna
`b7-xgboost` dans `optuna.db` (hors Git) et les mesures de `reports/maintenance/carbon_b7.csv`. Sur un poste neuf,
lancer d'abord `uv run python -m indusense.ml_b7 study` (environ 4 min) ; `uv run python -m indusense.ml_b7 carbon`
(environ 20 min) remesure les stratégies de la partie B.
