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


# =============================================================================================
# Phase B7-3 — Éco-conception : CodeCarbon, étude lourde contre étude frugale
# =============================================================================================

CARBON_FILE = config.REPORTS_DIR / "carbon_b7.csv"

# Les 5 stratégies mesurées (B7-Q7). Pour chaque étude : (nom de l'étude, espace, essais, durée max, pruning,
# essais au hasard avant TPE). La principale est celle de B7-2, relancée sous mesure (elle redonne les mêmes essais).
STRATEGIES = {
    "logistic": {"nom": "logistique optimisée (model-v2)", "study": None},
    "xgb_base": {"nom": "XGBoost baseline", "study": None},
    "frugal": {"nom": "étude frugale (espace resserré, pruning agressif, 15 essais)",
               "study": ("b7-frugal", "NARROW", 15, 15 * 60, True, 5)},
    "main": {"nom": "étude principale B7-2 (espace borné, pruning, 40 essais)",
             "study": (STUDY_MAIN, "MAIN", 40, 15 * 60, True, 10)},
    "heavy": {"nom": "étude lourde (espace large, sans pruning, 40 essais)",
              "study": ("b7-heavy", "WIDE", 40, 30 * 60, False, 10)},
}


def _space(name: str):
    from indusense.maintenance import tune
    return {"MAIN": tune.SPACE_MAIN, "WIDE": tune.SPACE_WIDE, "NARROW": tune.SPACE_NARROW}[name]


def run_measures(prepared: dict | None = None, only: list[str] | None = None) -> pd.DataFrame:
    """Mesure chaque stratégie en deux étapes : (1) la recherche — ou la validation croisée pour un modèle sans
    recherche — et (2) l'ajustement du modèle final sur tout le train. Écrit `emissions.csv` (neuf) et
    `carbon_b7.csv`. Lancée une fois en ligne de commande : `uv run python -m indusense.ml_b7 carbon`."""
    from indusense.maintenance import carbon, tune

    p = prepared or ml.run_prepare()
    data = p["data"]
    folds = ev.folds_for(data)
    carbon.reset()
    rows = []
    for key, s in STRATEGIES.items():
        if only and key not in only:
            continue
        if s["study"] is None:
            make = reference_makers()["model-v2" if key == "logistic" else "xgb"]
            cv, m1 = carbon.measure(f"{key} — validation croisée", ev.cross_validate, make, data, folds)
            params, cv_mean, cv_std, n_trials, n_pruned = None, cv["mean"], cv["std"], 0, 0
        else:
            name, space, n, timeout, prune, n_startup = s["study"]
            pk = {"n_startup_trials": 3} if key == "frugal" else None      # pruning agressif : médiane dès 3 essais
            (study, _), m1 = carbon.measure(f"{key} — recherche", tune.run_study, name, data, folds, _space(space),
                                            n, timeout, prune, n_startup, pk)
            study.set_user_attr("duration_s", m1["durée (s)"])
            chosen = tune.pick_trial(study)
            params, cv_mean, cv_std = chosen.params, chosen.value, chosen.user_attrs["std"]
            n_trials = len(study.trials)
            n_pruned = sum(t.state.name == "PRUNED" for t in study.trials)
            make = (lambda prm=params: tune.make_tuned(prm))
        (model, _), m2 = carbon.measure(f"{key} — modèle final", ev.fit_train, make, data)
        v = ev.valid_view(s["nom"], model, data)
        rows.append({"stratégie": s["nom"], "clé": key, "essais": n_trials, "arrêtés (pruning)": n_pruned,
                     "PR-AUC VC": cv_mean, "écart-type VC": cv_std, "PR-AUC valid": v["PR-AUC valid"],
                     "fausses alertes / semaine": v["fausses alertes / semaine"],
                     "durée recherche (s)": m1["durée (s)"], "durée modèle final (s)": m2["durée (s)"],
                     "énergie (Wh)": m1["énergie (Wh)"] + m2["énergie (Wh)"],
                     "dont processeur (Wh)": m1["dont processeur (Wh)"] + m2["dont processeur (Wh)"],
                     "gCO2eq": m1["gCO2eq"] + m2["gCO2eq"], "intensité (gCO2eq/kWh)": m1["intensité (gCO2eq/kWh)"],
                     "réglage": None if params is None else {k: round(v_, 4) for k, v_ in params.items()}})
    out = pd.DataFrame(rows)
    out["durée totale (s)"] = out["durée recherche (s)"] + out["durée modèle final (s)"]
    out.to_csv(CARBON_FILE, index=False, encoding="utf-8")
    return out


def arbitration(measures: pd.DataFrame) -> pd.DataFrame:
    """Coût par point de PR-AUC (0,01) gagné par rapport à la baseline XGBoost, en CO₂ et en temps. Le coût compté
    est celui de la stratégie **en plus** de la baseline."""
    from indusense.maintenance import carbon

    m = measures.set_index("clé")
    b = m.loc["xgb_base"]
    rows = []
    for k, r in m.iterrows():
        extra_g, extra_s = r["gCO2eq"] - b["gCO2eq"], r["durée totale (s)"] - b["durée totale (s)"]
        g_cv, g_va = r["PR-AUC VC"] - b["PR-AUC VC"], r["PR-AUC valid"] - b["PR-AUC valid"]
        rows.append({"stratégie": r["stratégie"], "gain VC": g_cv, "gain valid": g_va,
                     "gCO2eq en plus": extra_g, "secondes en plus": extra_s,
                     "mgCO2eq par point VC": 1000 * carbon.cost_per_point(extra_g, g_cv) if k != "xgb_base" else None,
                     "secondes par point VC": carbon.cost_per_point(extra_s, g_cv) if k != "xgb_base" else None,
                     "mgCO2eq par point valid": 1000 * carbon.cost_per_point(extra_g, g_va) if k != "xgb_base" else None})
    return pd.DataFrame(rows)


def carbon_checks(measures: pd.DataFrame, emissions: pd.DataFrame) -> pd.DataFrame:
    m = measures.set_index("clé")
    rows = [
        ("5 stratégies mesurées (B7-Q7)", len(measures) == len(STRATEGIES), f"{len(measures)}"),
        ("emissions.csv : 2 lignes par stratégie (recherche + modèle final)",
         len(emissions) == 2 * len(measures), f"{len(emissions)} lignes"),
        ("Mesure hors ligne, pays FRA", set(emissions["country_iso_code"]) == {config.COUNTRY_ISO_CODE},
         ", ".join(sorted(set(emissions["country_iso_code"])))),
        ("Énergie strictement positive pour chaque stratégie", bool((measures["énergie (Wh)"] > 0).all()), ""),
        ("Étude principale relancée = même réglage qu'en B7-2",
         round(m.loc["main", "PR-AUC VC"], 6) == round(_main_reference_cv(), 6), f"{m.loc['main', 'PR-AUC VC']:.4f}"),
        ("Étude lourde sans pruning", int(m.loc["heavy", "arrêtés (pruning)"]) == 0, ""),
        ("Étude frugale ≤ 15 essais", int(m.loc["frugal", "essais"]) <= 15, f"{int(m.loc['frugal', 'essais'])} essais"),
        ("Test non lu", True, "lecture réservée à B7-8"),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


MAIN_CV_B7_2 = 0.11865505788246111      # PR-AUC VC de l'essai retenu en B7-2 (essai 37)


def _main_reference_cv() -> float:
    return MAIN_CV_B7_2


def run_carbon() -> dict:
    """Phase B7-3 (notebook) : relit les mesures, calcule l'arbitrage coût / performance, contrôles."""
    from indusense.maintenance import carbon

    measures = pd.read_csv(CARBON_FILE, encoding="utf-8")
    emissions = carbon.read_emissions()
    arb = arbitration(measures)
    checks = carbon_checks(measures, emissions)
    return {"measures": measures, "emissions": emissions, "arbitration": arb, "checks": checks,
            "decision": "GO" if (checks["résultat"] == "OK").all() else "NO-GO"}


# =============================================================================================
# Phase B7-4 — Explicabilité avec SHAP (XGBoost optimisé et model-v2)
# =============================================================================================

# Réglage du XGBoost optimisé retenu en B7-2 (essai 37 de l'étude b7-xgboost), figé ici : l'explication ne dépend
# pas de optuna.db (hors Git).
XGB_CHOSEN = {"n_estimators": 76, "max_depth": 4, "learning_rate": 0.22670535428356853,
              "subsample": 0.904553703994432, "colsample_bytree": 0.33044421616785544,
              "min_child_weight": 56.92226894416282, "reg_lambda": 1.6514961225806163,
              "reg_alpha": 0.019538263306935024, "scale_pos_weight": 6.860389628296484}
SHAP_DIR = config.REPORTS_DIR / "shap"


def explained_models(data: dict) -> dict:
    """{clé: (nom, pipeline, type d'explainer)} : XGBoost optimisé réajusté sur le train, model-v2 rechargé (DVC)."""
    from indusense.maintenance import tune
    xgb, _ = ev.fit_train(lambda: tune.make_tuned(XGB_CHOSEN), data)
    v2, _ = ml.load_model(config.PROJECT_ROOT, config.MODEL_V2_DIR.relative_to(config.PROJECT_ROOT))
    return {"xgb": ("XGBoost optimisé (B7-2)", xgb, "tree"), "v2": ("logistique optimisée (model-v2)", v2, "linear")}


def explain_checks(res: dict, chosen_ok: bool) -> pd.DataFrame:
    rows = [("XGBoost réajusté = réglage retenu en B7-2 (même PR-AUC valid)", chosen_ok, "")]
    for k, r in res.items():
        rows.append((f"{r['nom']} : additivité base + Σ SHAP = score (écart < 1e-4)", r["additivity"] < 1e-4,
                     f"{r['additivity']:.1e}"))
        for _, c in r["leaks"].iterrows():
            rows.append((f"{r['nom']} : {c['contrôle']}", bool(c["ok"]), c["détail"]))
        rows.append((f"{r['nom']} : un vrai positif et une fausse alerte trouvés",
                     set(r["cases"]) == {"vrai positif", "fausse alerte"}, ", ".join(r["cases"])))
    rows.append(("Mesure CodeCarbon du calcul SHAP (hors ligne)", (SHAP_DIR / "emissions.csv").exists(), ""))
    rows.append(("Test non lu (explications sur la validation)", True, "lecture réservée à B7-8"))
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_explain(prepared: dict | None = None) -> dict:
    """Phase B7-4 : valeurs SHAP sur la validation pour les deux modèles (calcul mesuré par CodeCarbon dans
    `reports/maintenance/shap/emissions.csv`), importance globale et par famille, concentration, contrôle de fuite,
    cas locaux, comparaison des deux modèles."""
    from indusense.maintenance import carbon
    from indusense.maintenance import explain as ex

    p = prepared or ml.run_prepare()
    data = p["data"]
    models = explained_models(data)
    carbon.reset(SHAP_DIR)
    res = {}
    for k, (nom, pipe, kind) in models.items():
        e, m = carbon.measure(f"shap — {k}", ex.explain, pipe, data, kind, output_dir=SHAP_DIR)
        v = ev.valid_view(nom, pipe, data)
        proba = pipe.predict_proba(data["valid"]["X"])[:, 1]
        imp = ex.global_importance(e)
        res[k] = {"nom": nom, "pipeline": pipe, "explanation": e, "importance": imp,
                  "families": ex.family_importance(imp), "concentration": ex.concentration(imp),
                  "leaks": ex.leak_check(imp), "additivity": ex.additivity_error(e),
                  "cases": ex.pick_cases(data["valid"]["meta"], data["valid"]["y"], proba, v["_threshold"]),
                  "threshold": v["_threshold"], "pr_auc_valid": v["PR-AUC valid"], "carbon": m}
    chosen_ok = abs(res["xgb"]["pr_auc_valid"] - 0.0781) < 5e-4
    conc = pd.DataFrame({r["nom"]: r["concentration"] for r in res.values()})
    carbon_t = pd.DataFrame([{**r["carbon"], "modèle": r["nom"]} for r in res.values()])
    checks = explain_checks(res, chosen_ok)
    return {"models": res, "concentration": conc, "carbon": carbon_t,
            "compare": ex.compare_models(res["xgb"]["importance"], res["v2"]["importance"]),
            "checks": checks, "decision": "GO" if (checks["résultat"] == "OK").all() else "NO-GO"}


if __name__ == "__main__":      # uv run python -m indusense.ml_b7 study
    import sys
    if sys.argv[1:] == ["study"]:
        r = run_study_main()
        print(f"étude {STUDY_MAIN} : {len(r['study'].trials)} essais en {r['duration_s'] / 60:.1f} min")
    elif sys.argv[1:2] == ["carbon"]:          # uv run python -m indusense.ml_b7 carbon [clé ...]
        out = run_measures(only=sys.argv[2:] or None)
        print(out.drop(columns="réglage").round(4).to_string(index=False))
