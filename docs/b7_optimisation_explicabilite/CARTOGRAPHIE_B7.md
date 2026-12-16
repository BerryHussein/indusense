# Cartographie du code des notebooks (B7, étape 10)

_Générée le 14/12/2026 après le refactor B7-5. Pour chaque cellule de code : sa responsabilité et le module de `src/` qui porte la logique. L'**affichage** (tableaux commentés, `plt`, figures SHAP) reste au notebook ; tout le reste est dans `src/indusense/maintenance/`._

## Règle des trois couches

| Couche | Où | Rôle |
|---|---|---|
| Notebook | `IA_*.ipynb` | explorer, raconter, afficher : il **importe** la logique |
| Briques | `src/indusense/maintenance/{data,model,train,evaluate,tune,carbon,explain}.py` | logique réutilisable par responsabilité, fonctions qui **renvoient** des valeurs |
| Phases | `src/indusense/maintenance/phases/{b5,comparison,optimization,b7}.py` | enchaînement d'une phase d'exercice + contrôles OK / KO, appelé par le notebook |
| Pipelines | `scripts/run_*_pipeline.py` (B7-6) | une commande rejoue tout, avec options |

Les anciens modules `ml.py`, `ml_compare.py`, `ml_optimize.py`, `ml_b7.py` sont des **façades** : ils réexportent les mêmes noms, si bien que les notebooks et commandes existants fonctionnent sans modification.

## IA_ML.ipynb — 40 cellules de code

| # | Début du code | Responsabilité | Module `src/` |
|---|---|---|---|
| 1 | `import pandas as pd` | chargement / split des données + affichage | maintenance.data |
| 2 | `pd.Series(r["version"])` | affichage / figures | — (reste au notebook) |
| 3 | `r["role_summary"]` | affichage / figures | — (reste au notebook) |
| 4 | `r["excluded"]` | affichage / figures | — (reste au notebook) |
| 5 | `r["split_summary"]` | affichage / figures | — (reste au notebook) |
| 6 | `train = r["data"]["train"]` | affichage / figures | — (reste au notebook) |
| 7 | `print("Décision :", r["decision"])` | affichage / figures | — (reste au notebook) |
| 8 | `r2 = ml.run_imbalance(prepared=r)` | évaluation (déséquilibre) | maintenance.phases.b5 |
| 9 | `r2["imbalance"]` | affichage / figures | — (reste au notebook) |
| 10 | `r2["stops_by_machine"]` | affichage / figures | — (reste au notebook) |
| 11 | `r2["trap"]` | affichage / figures | — (reste au notebook) |
| 12 | `pd.Series(r2["weights"])` | affichage / figures | — (reste au notebook) |
| 13 | `print("Décision :", r2["decision"])` | affichage / figures | — (reste au notebook) |
| 14 | `r3 = ml.run_train(prepared=r)` | entraînement | maintenance.phases.b5 |
| 15 | `r3["scores"]` | affichage / figures | — (reste au notebook) |
| 16 | `r3["overfitting"].T` | affichage / figures | — (reste au notebook) |
| 17 | `r3["coefficients"]` | affichage / figures | — (reste au notebook) |
| 18 | `r3["valid_stops"]` | affichage / figures | — (reste au notebook) |
| 19 | `print("Décision :", r3["decision"])` | affichage / figures | — (reste au notebook) |
| 20 | `r4 = ml.run_tune(prepared=r)` | optimisation + affichage | maintenance.phases.b5 |
| 21 | `r4["grid"][["C", "PR-AUC valid", "ROC-AUC valid"]].merge(r4["with_mach…` | affichage / figures | — (reste au notebook) |
| 22 | `r4["valid_stops"]` | affichage / figures | — (reste au notebook) |
| 23 | `r4["coefficients"]` | affichage / figures | — (reste au notebook) |
| 24 | `print("Décision :", r4["decision"])` | affichage / figures | — (reste au notebook) |
| 25 | `r5 = ml.run_threshold(prepared=r, tuned=r4)` | évaluation (seuil) + affichage | maintenance.phases.b5 |
| 26 | `r5["confusion"]` | affichage / figures | — (reste au notebook) |
| 27 | `r5["per_stop"]` | affichage / figures | — (reste au notebook) |
| 28 | `pd.Series(r5["events"])` | affichage / figures | — (reste au notebook) |
| 29 | `r5["alternatives"]` | affichage / figures | — (reste au notebook) |
| 30 | `print("Décision :", r5["decision"])` | affichage / figures | — (reste au notebook) |
| 31 | `r6 = ml.run_test(prepared=r, frozen=r5)` | évaluation (test) | maintenance.phases.b5 |
| 32 | `r6["confusion"]` | affichage / figures | — (reste au notebook) |
| 33 | `r6["per_stop"]` | affichage / figures | — (reste au notebook) |
| 34 | `pd.DataFrame({"validation": r6["valid_events"], "test": r6["events"]})` | affichage / figures | — (reste au notebook) |
| 35 | `r6["coefficients"]` | affichage / figures | — (reste au notebook) |
| 36 | `r6["drift"]` | affichage / figures | — (reste au notebook) |
| 37 | `print("Décision :", r6["decision"])` | affichage / figures | — (reste au notebook) |
| 38 | `r7 = ml.run_check_saved(prepared=r, frozen=r5)` | entraînement / sauvegarde | maintenance.phases.b5 |
| 39 | `pd.DataFrame(card["metrics"]).loc[["PR-AUC", "plancher", "ROC-AUC", "a…` | affichage / figures | — (reste au notebook) |
| 40 | `print("Décision :", r7["decision"])` | affichage / figures | — (reste au notebook) |

## IA_ML_Comparaison.ipynb — 19 cellules de code

| # | Début du code | Responsabilité | Module `src/` |
|---|---|---|---|
| 1 | `import pandas as pd` | chargement / split des données ; construction du modèle + affichage | maintenance.data, maintenance.phases.comparison |
| 2 | `c1["sheets"]` | affichage / figures | — (reste au notebook) |
| 3 | `print(c1["grid_size"])` | affichage / figures | — (reste au notebook) |
| 4 | `c1["timing"]` | affichage / figures | — (reste au notebook) |
| 5 | `print("Décision :", c1["decision"])` | affichage / figures | — (reste au notebook) |
| 6 | `c2 = mc.run_tune(prepared=p)` | optimisation + affichage | maintenance.phases.comparison |
| 7 | `c2["results"]["forest"]["grid"].sort_values("PR-AUC valid", ascending=…` | affichage / figures | — (reste au notebook) |
| 8 | `c2["results"]["boosting"]["grid"].sort_values("PR-AUC valid", ascendin…` | affichage / figures | — (reste au notebook) |
| 9 | `c2["defaults_vs_tuned"]` | affichage / figures | — (reste au notebook) |
| 10 | `c2["valid_table"]` | affichage / figures | — (reste au notebook) |
| 11 | `for k, f in c2["frozen"].items():` | affichage / figures | — (reste au notebook) |
| 12 | `print("Décision :", c2["decision"])` | affichage / figures | — (reste au notebook) |
| 13 | `c3 = mc.run_compare(prepared=p, tuned=c2)` | évaluation (comparaison) | maintenance.phases.comparison |
| 14 | `c3["per_stop"]` | affichage / figures | — (reste au notebook) |
| 15 | `c3["significance"]` | affichage / figures | — (reste au notebook) |
| 16 | `c3["cost"]` | affichage / figures | — (reste au notebook) |
| 17 | `c3["importances"].pivot(index="rang", columns="modèle", values="variab…` | affichage / figures | — (reste au notebook) |
| 18 | `print("Décision :", c3["decision"])` | affichage / figures | — (reste au notebook) |
| 19 | `t = c3["test_table"].set_index("modèle")` | affichage / figures | — (reste au notebook) |

## IA_ML_Optimisation.ipynb — 35 cellules de code

| # | Début du code | Responsabilité | Module `src/` |
|---|---|---|---|
| 1 | `import matplotlib.pyplot as plt` | chargement / split des données ; chargement / split des données (plis) + affichage | maintenance.data, maintenance.phases.optimization |
| 2 | `o1["stops"]` | affichage / figures | — (reste au notebook) |
| 3 | `o1["cuts"]` | affichage / figures | — (reste au notebook) |
| 4 | `o1["fold_table"]` | affichage / figures | — (reste au notebook) |
| 5 | `fig = mo.plot_folds(o1["folds"], p["data"]["train"]["meta"], p["data"]…` | enchaînement d'une phase + affichage | maintenance.phases.optimization |
| 6 | `o1["checks"]` | affichage / figures | — (reste au notebook) |
| 7 | `o1["preprocessing"]` | affichage / figures | — (reste au notebook) |
| 8 | `o1["before"]` | affichage / figures | — (reste au notebook) |
| 9 | `for k, r_ in o1["before_detail"].items():` | affichage / figures | — (reste au notebook) |
| 10 | `o2 = mo.run_space(prepared=p, folds=o1["folds"])` | optimisation + affichage | maintenance.phases.optimization |
| 11 | `o2["methods"]` | affichage / figures | — (reste au notebook) |
| 12 | `display(o2["spaces"]["logistic"])` | affichage / figures | — (reste au notebook) |
| 13 | `o2["budget"]` | affichage / figures | — (reste au notebook) |
| 14 | `o2["grid"].style.format({"C": "{:.0e}", "PR-AUC moyenne (VC)": "{:.4f}…` | affichage / figures | — (reste au notebook) |
| 15 | `g = o2["grid"]` | affichage / figures | — (reste au notebook) |
| 16 | `o2["dry_run"]` | affichage / figures | — (reste au notebook) |
| 17 | `o2["checks"]` | affichage / figures | — (reste au notebook) |
| 18 | `o3 = mo.run_search(prepared=p, before=o1["before_detail"])` | optimisation + affichage | maintenance.phases.optimization |
| 19 | `fig = mo.plot_history(o3, o1["before_detail"])` | enchaînement d'une phase + affichage | maintenance.phases.optimization |
| 20 | `o3["trials"]["logistic"].sort_values("PR-AUC moyenne (VC)", ascending=…` | affichage / figures | — (reste au notebook) |
| 21 | `b = o3["trials"]["boosting"]` | affichage / figures | — (reste au notebook) |
| 22 | `for k, v in mo.CHOSEN.items():` | affichage / figures | — (reste au notebook) |
| 23 | `o4 = mo.run_analysis(prepared=p, before=o1["before_detail"])` | évaluation (avant / après) | maintenance.phases.optimization |
| 24 | `o4["valid"]` | affichage / figures | — (reste au notebook) |
| 25 | `o4["adoption"]` | affichage / figures | — (reste au notebook) |
| 26 | `o4["test"]` | affichage / figures | — (reste au notebook) |
| 27 | `o4["per_stop"]` | affichage / figures | — (reste au notebook) |
| 28 | `o4["significance"]` | affichage / figures | — (reste au notebook) |
| 29 | `o4["importances"]` | affichage / figures | — (reste au notebook) |
| 30 | `fig = mo.plot_slices(o3, {"logistic": ["C", "l1_ratio", "w_pos"],` | enchaînement d'une phase + affichage | maintenance.phases.optimization |
| 31 | `o4["overfitting"]` | affichage / figures | — (reste au notebook) |
| 32 | `o5 = mo.run_mlflow(o4, prepared=p)` | entraînement (suivi MLflow) + affichage | maintenance.phases.optimization |
| 33 | `o5["comparison"]` | affichage / figures | — (reste au notebook) |
| 34 | `o5["checks"]` | affichage / figures | — (reste au notebook) |
| 35 | `print(o5["ui"])` | affichage / figures | — (reste au notebook) |

## IA_B7_Optimisation_Explicabilite.ipynb — 46 cellules de code

| # | Début du code | Responsabilité | Module `src/` |
|---|---|---|---|
| 1 | `import matplotlib.pyplot as plt` | évaluation (référence) + affichage | maintenance.phases.b7 |
| 2 | `b1["params"]` | affichage / figures | — (reste au notebook) |
| 3 | `b1["table"].round(3)` | affichage / figures | — (reste au notebook) |
| 4 | `b1["folds_detail"][["modèle", "pli", "PR-AUC", "ROC-AUC", "plancher", …` | affichage / figures | — (reste au notebook) |
| 5 | `t = b1["table"]` | affichage / figures | — (reste au notebook) |
| 6 | `from indusense.maintenance import tune` | optimisation + affichage | maintenance.phases.b7 |
| 7 | `b2["space"]` | affichage / figures | — (reste au notebook) |
| 8 | `pd.Series(b2["summary"]).to_frame("étude b7-xgboost")` | affichage / figures | — (reste au notebook) |
| 9 | `h = b2["history"]` | affichage / figures | — (reste au notebook) |
| 10 | `b2["chosen_params"]` | affichage / figures | — (reste au notebook) |
| 11 | `b2["compare"].round(3)` | affichage / figures | — (reste au notebook) |
| 12 | `b2["adoption"].round(3)` | affichage / figures | — (reste au notebook) |
| 13 | `imp = b2["importances"]` | affichage / figures | — (reste au notebook) |
| 14 | `top3 = list(imp.index[:3])` | optimisation + affichage | maintenance.tune |
| 15 | `st = b2["stability"]` | affichage / figures | — (reste au notebook) |
| 16 | `b3 = ml_b7.run_carbon()` | mesure carbone + affichage | maintenance.phases.b7 |
| 17 | `b3["emissions"].round(6)` | affichage / figures | — (reste au notebook) |
| 18 | `b3["measures"].drop(columns=["clé", "réglage"]).round(4)` | affichage / figures | — (reste au notebook) |
| 19 | `b3["arbitration"].round(3)` | affichage / figures | — (reste au notebook) |
| 20 | `m = b3["measures"]` | affichage / figures | — (reste au notebook) |
| 21 | `import shap` | explicabilité + affichage | maintenance.phases.b7 |
| 22 | `b4["carbon"][["modèle", "durée (s)", "énergie (Wh)", "gCO2eq"]].round(…` | affichage / figures | — (reste au notebook) |
| 23 | `xg = b4["models"]["xgb"]` | affichage / figures | — (reste au notebook) |
| 24 | `shap.plots.bar(xg["explanation"], max_display=15, show=False)` | affichage / figures | — (reste au notebook) |
| 25 | `cols = ["rang", "variable", "famille", "¦SHAP¦ moyen", "part de l'impa…` | affichage / figures | — (reste au notebook) |
| 26 | `lr = b4["models"]["v2"]` | affichage / figures | — (reste au notebook) |
| 27 | `fam = pd.concat({"XGBoost optimisé": xg["families"]["part de l'impact"…` | affichage / figures | — (reste au notebook) |
| 28 | `for key in ("xgb", "v2"):` | affichage / figures | — (reste au notebook) |
| 29 | `for case in ("vrai positif", "fausse alerte"):` | affichage / figures | — (reste au notebook) |
| 30 | `for case in ("vrai positif", "fausse alerte"):` | affichage / figures | — (reste au notebook) |
| 31 | `for v in xg["importance"]["variable"].head(3):` | affichage / figures | — (reste au notebook) |
| 32 | `b4["concentration"].round(3)` | affichage / figures | — (reste au notebook) |
| 33 | `fig, ax = plt.subplots(figsize=(8, 3.8))` | affichage / figures | — (reste au notebook) |
| 34 | `import ast` | affichage / figures | — (reste au notebook) |
| 35 | `from indusense import ml, ml_optimize` | chargement / split des données ; évaluation + affichage | maintenance.data, maintenance.evaluate |
| 36 | `import json` | affichage / figures | — (reste au notebook) |
| 37 | `pd.DataFrame(run["mesures"])[["étape", "durée (s)", "énergie (Wh)", "g…` | affichage / figures | — (reste au notebook) |
| 38 | `img = plt.imread(out / "figures" / "shap_summary.png")` | affichage / figures | — (reste au notebook) |
| 39 | `from indusense.vision import train as vtrain, anomaly` | affichage / figures | — (reste au notebook) |
| 40 | `rng = np.random.default_rng(0)` | affichage / figures | — (reste au notebook) |
| 41 | `syn = ml_b7.run_synthesis(p)          # écrit reports/maintenance/arbi…` | enchaînement d'une phase + affichage | maintenance.phases.b7 |
| 42 | `pd.set_option("display.max_colwidth", 120)` | affichage / figures | — (reste au notebook) |
| 43 | `syn["test"]` | affichage / figures | — (reste au notebook) |
| 44 | `syn["paired"]` | affichage / figures | — (reste au notebook) |
| 45 | `syn["per_stop"][["modèle", "arrêt", "machine", "jours observés avant",…` | affichage / figures | — (reste au notebook) |
| 46 | `fig, ax = plt.subplots(figsize=(7, 4))` | affichage / figures | — (reste au notebook) |

## Où est passé le code des anciens modules

| Ancien module | Briques (par responsabilité) | Phases |
|---|---|---|
| `ml.py` | `data` (11), `evaluate` (8), `explain` (1), `model` (3), `train` (5) | `phases.b5` (25) |
| `ml_compare.py` | `evaluate` (2), `model` (3), `train` (1) | `phases.comparison` (19) |
| `ml_optimize.py` | `data` (4), `evaluate` (1), `model` (1), `train` (1) | `phases.optimization` (48) |
| `ml_b7.py` | — | `phases.b7` (23) |

_(nombre de fonctions et classes ; les constantes suivent leurs fonctions.)_
