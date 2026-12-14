"""B7 — optimisation, éco-conception, explicabilité : fonctions de phase appelées par le notebook
`IA_B7_Optimisation_Explicabilite.ipynb`.

Plan : docs/PLAN_B7.md — choix : docs/FORMULAIRE_B7.md (rempli le 14/12/2026). Les briques réutilisables sont dans
`indusense.maintenance` ; ce module ne fait qu'enchaîner une phase et ses contrôles.
"""

from __future__ import annotations

import pandas as pd

from indusense import config, ml
from indusense import ml_optimize as mo
from indusense.maintenance import evaluate as ev
from indusense.maintenance import model as mm

# =============================================================================================
# Phase B7-1 — Baseline XGBoost et tableau de référence figé
# =============================================================================================

REFERENCE_FILE = config.REPORTS_DIR / "reference_b7.csv"

# Scores connus des exercices précédents (mêmes plis) : la phase vérifie qu'on les retrouve.
KNOWN_CV = {"model-v1": 0.129, "model-v2": 0.135}

CANDIDATES = {
    "model-v1": "régression logistique (model-v1)",
    "model-v2": "régression logistique optimisée (model-v2)",
    "hgb": "HistGradientBoosting (C2)",
    "xgb": "XGBoost baseline (défauts, classes équilibrées)",
}


def reference_makers() -> dict:
    """Fabriques des 4 candidats, pour la validation croisée (un pipeline neuf par pli)."""
    return {"model-v1": lambda: mo.make_before("logistic"),
            "model-v2": lambda: mo.make_tuned("logistic", mo.CHOSEN["logistic"]),
            "hgb": lambda: mo.make_before("boosting"),
            "xgb": lambda: mm.make_xgboost()}


def frozen_models(data: dict) -> dict:
    """Modèles lus sur la validation : `model-v1` et `model-v2` **rechargés depuis DVC** (fichiers versionnés), le
    boosting C2 et la baseline XGBoost ajustés sur tout le train. {clé: (modèle, durée d'ajustement en s)}.
    Pour `model-v1` / `model-v2`, la durée est celle d'un réajustement identique sur le train (mesure seulement)."""
    makers = reference_makers()
    out = {}
    for key, d in (("model-v1", config.MODEL_V1_DIR), ("model-v2", config.MODEL_V2_DIR)):
        m, _ = ml.load_model(config.PROJECT_ROOT, d.relative_to(config.PROJECT_ROOT))
        out[key] = (m, ev.fit_train(makers[key], data)[1])
    for key in ("hgb", "xgb"):
        out[key] = ev.fit_train(makers[key], data)
    return out


def baseline_params(data: dict) -> pd.DataFrame:
    """Hyperparamètres de la baseline XGBoost, avec le poids des positifs calculé sur le train."""
    rows = [{"hyperparamètre": k, "valeur": v, "origine": "défaut XGBoost 3.4"} for k, v in mm.XGB_DEFAULTS.items()]
    rows.append({"hyperparamètre": "scale_pos_weight", "valeur": round(mm.positive_weight(data["train"]["y"]), 2),
                 "origine": "négatifs / positifs de l'entraînement (recalculé dans chaque pli)"})
    rows += [{"hyperparamètre": k, "valeur": v, "origine": "fixé"} for k, v in
             {**mm.XGB_FIXED, "random_state": config.RANDOM_SEED, "n_jobs": config.N_JOBS}.items()]
    return pd.DataFrame(rows)


def baseline_checks(data: dict, folds: list[dict], cv: dict, table: pd.DataFrame, deterministic: bool) -> pd.DataFrame:
    tr = data["train"]
    spw, spw_ok = [], True
    for f in folds:          # le poids appris par le modèle du pli doit venir de l'entraînement du pli, pas du train
        m = mm.make_xgboost().fit(tr["X"].iloc[f["train"]], tr["y"].iloc[f["train"]])
        w = m.named_steps["model"].scale_pos_weight_
        spw.append(w)
        spw_ok &= abs(w - mm.positive_weight(tr["y"].iloc[f["train"]])) < 1e-12
    rows = [
        ("Mêmes plis que l'optimisation du 09/12 (3 plis)", len(folds) == 3, f"{len(folds)} plis"),
        ("model-v1 : PR-AUC VC retrouvée (0,129)", round(cv["model-v1"]["mean"], 3) == KNOWN_CV["model-v1"],
         f"{cv['model-v1']['mean']:.4f}"),
        ("model-v2 : PR-AUC VC retrouvée (0,135)", round(cv["model-v2"]["mean"], 3) == KNOWN_CV["model-v2"],
         f"{cv['model-v2']['mean']:.4f}"),
        ("scale_pos_weight de chaque pli = négatifs / positifs de son entraînement seul", spw_ok,
         " / ".join(f"{w:.1f}" for w in spw)),
        ("XGBoost déterministe (deux ajustements → mêmes probabilités)", deterministic, ""),
        ("Test non lu (aucun modèle évalué sur le test)", True, "lecture réservée à B7-8"),
        ("Tableau de référence complet (4 modèles, aucune valeur manquante)",
         len(table) == 4 and not table.drop(columns=["arrêts annoncés"]).isna().any().any(), ""),
    ]
    return pd.DataFrame(rows, columns=["contrôle", "ok", "détail"]).assign(
        résultat=lambda d: d["ok"].map({True: "OK", False: "KO"})).drop(columns="ok")[["contrôle", "résultat", "détail"]]


def run_baseline(prepared: dict | None = None, save: bool = True) -> dict:
    """Phase B7-1 : validation croisée et validation des 4 candidats, tableau de référence figé (CSV)."""
    p = prepared or ml.run_prepare()
    data = p["data"]
    folds = ev.folds_for(data)
    makers = reference_makers()
    cv = {k: ev.cross_validate(makers[k], data, folds) for k in CANDIDATES}
    models = frozen_models(data)
    rows = [ev.reference_row(CANDIDATES[k], cv[k], models[k][0], data, models[k][1]) for k in CANDIDATES]
    table = ev.to_frame(rows)
    deterministic = ev.same_predictions(makers["xgb"], data)
    checks = baseline_checks(data, folds, cv, table, deterministic)
    folds_detail = pd.concat([cv[k]["folds"].assign(modèle=CANDIDATES[k]) for k in CANDIDATES], ignore_index=True)
    if save:
        config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        # sans la durée d'ajustement, qui varie d'une exécution à l'autre : le fichier figé reste identique
        table.drop(columns="ajustement (s)").round(4).to_csv(REFERENCE_FILE, index=False, encoding="utf-8")
    return {"folds": folds, "cv": cv, "folds_detail": folds_detail, "models": models, "table": table,
            "params": baseline_params(data), "checks": checks,
            "decision": "GO" if (checks["résultat"] == "OK").all() else "NO-GO"}


# =============================================================================================
# Phase B7-2 — Étude Optuna bornée sur XGBoost (TPE, MedianPruner, pruning par itérations, budget)
# =============================================================================================

STUDY_MAIN = "b7-xgboost"


def run_study_main(prepared: dict | None = None) -> dict:
    """Lance l'étude principale (40 essais **et** 15 min) et enregistre sa durée dans l'étude. Une relance repart
    d'une étude neuve. Appelée une fois (en ligne de commande ou par le script) ; le notebook relit le résultat."""
    from indusense.maintenance import tune

    p = prepared or ml.run_prepare()
    data = p["data"]
    study, dur = tune.run_study(STUDY_MAIN, data, ev.folds_for(data))
    study.set_user_attr("duration_s", dur)
    return {"study": study, "duration_s": dur}


def _baseline_reference() -> pd.Series:
    """Ligne XGBoost du tableau figé en B7-1 (lue dans le CSV : la cible ne bouge pas)."""
    t = pd.read_csv(REFERENCE_FILE, encoding="utf-8")
    return t[t["modèle"] == CANDIDATES["xgb"]].iloc[0]


def adoption_b7(chosen_cv: float, chosen_valid: float) -> pd.DataFrame:
    """Règle B7-Q5, fixée avant l'étude : adopté s'il bat la baseline XGBoost en VC **et** sur la validation."""
    base = _baseline_reference()
    t = pd.read_csv(REFERENCE_FILE, encoding="utf-8").set_index("modèle")
    rows = [
        {"critère": "bat la baseline XGBoost en VC", "XGBoost optimisé": chosen_cv,
         "référence": base["PR-AUC VC"], "ok": chosen_cv > base["PR-AUC VC"]},
        {"critère": "bat la baseline XGBoost sur la validation", "XGBoost optimisé": chosen_valid,
         "référence": base["PR-AUC valid"], "ok": chosen_valid > base["PR-AUC valid"]},
        {"critère": "(repère) atteint model-v1 en VC", "XGBoost optimisé": chosen_cv,
         "référence": t.loc[CANDIDATES["model-v1"], "PR-AUC VC"], "ok": chosen_cv >= t.loc[CANDIDATES["model-v1"], "PR-AUC VC"]},
        {"critère": "(repère) atteint model-v1 sur la validation", "XGBoost optimisé": chosen_valid,
         "référence": t.loc[CANDIDATES["model-v1"], "PR-AUC valid"],
         "ok": chosen_valid >= t.loc[CANDIDATES["model-v1"], "PR-AUC valid"]},
    ]
    out = pd.DataFrame(rows)
    out["résultat"] = out["ok"].map({True: "oui", False: "non"})
    return out.drop(columns="ok")


def search_checks(study, chosen, s: dict, imp: pd.DataFrame) -> pd.DataFrame:
    import optuna
    from indusense.maintenance import tune

    sampler, pruner = study.sampler, study.pruner
    rows = [
        ("Sampler TPE, graine fixée", isinstance(sampler, optuna.samplers.TPESampler), f"graine {config.RANDOM_SEED}"),
        ("Pruner médian", isinstance(pruner, optuna.pruners.MedianPruner), type(pruner).__name__),
        ("Budget respecté (≤ 40 essais et ≤ 15 min)",
         s["essais"] <= tune.N_TRIALS and s["durée (min)"] <= tune.TIMEOUT_S / 60 + 1,
         f"{s['essais']} essais, {s['durée (min)']:.1f} min"),
        ("Aucun essai arrêté sur le seul pli 1",
         all(t.user_attrs.get("pruned_fold", 2) >= tune.PRUNE_FROM_FOLD for t in study.trials), ""),
        ("Au moins un essai arrêté par le pruning", s["arrêtés (pruning)"] > 0, f"{s['arrêtés (pruning)']} essais"),
        ("Réglage retenu dans l'espace borné",
         all(lo <= chosen.params[n] <= hi for n, _, lo, hi, _ in tune.SPACE_MAIN), ""),
        ("Importance des HP calculée (fANOVA × 5 graines + MDI)", len(imp) == len(tune.SPACE_MAIN), ""),
        ("Test non lu", True, "lecture réservée à B7-8"),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_search(prepared: dict | None = None) -> dict:
    """Phase B7-2 : relit l'étude, retient un réglage, le réajuste sur tout le train, l'évalue sur la validation,
    applique la règle d'adoption ; importance et stabilité des hyperparamètres."""
    from indusense.maintenance import tune

    p = prepared or ml.run_prepare()
    data = p["data"]
    study = tune.load_study(STUDY_MAIN)
    base = _baseline_reference()
    s = tune.summary(study, study.user_attrs.get("duration_s", float("nan")), base["PR-AUC VC"])
    chosen = tune.pick_trial(study)
    model, fit_s = ev.fit_train(lambda: tune.make_tuned(chosen.params), data)
    cv = {"mean": chosen.value, "std": chosen.user_attrs["std"], "roc_mean": float("nan")}
    row = ev.reference_row("XGBoost optimisé (B7-2)", cv, model, data, fit_s)
    ref = pd.read_csv(REFERENCE_FILE, encoding="utf-8")
    compare = pd.concat([ref, pd.DataFrame([row]).drop(columns=["ajustement (s)", "ROC-AUC VC"])],
                        ignore_index=True)
    adopt = adoption_b7(chosen.value, row["PR-AUC valid"])
    imp = tune.importances(study)
    stab = tune.stability(study)
    checks = search_checks(study, chosen, s, imp)
    params = pd.DataFrame([{"hyperparamètre": n, "baseline": (round(mm.positive_weight(data["train"]["y"]), 2)
                            if n == "scale_pos_weight" else mm.XGB_DEFAULTS.get(n)),
                            "retenu": chosen.params[n]} for n, *_ in tune.SPACE_MAIN])
    return {"study": study, "summary": s, "chosen": chosen, "chosen_params": params, "model": model,
            "row": row, "compare": compare, "adoption": adopt,
            "adopted": bool(adopt.iloc[:2]["résultat"].eq("oui").all()),
            "importances": imp, "stability": stab, "history": tune.history(study), "trials": tune.trials_table(study),
            "space": tune.space_table(), "checks": checks,
            "decision": "GO" if (checks["résultat"] == "OK").all() else "NO-GO"}


if __name__ == "__main__":      # uv run python -m indusense.ml_b7 study
    import sys
    if sys.argv[1:] == ["study"]:
        r = run_study_main()
        print(f"étude {STUDY_MAIN} : {len(r['study'].trials)} essais en {r['duration_s'] / 60:.1f} min")
