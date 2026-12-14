"""Pipeline ML de maintenance prédictive en une commande (B7-6, étape 12).

    charger le Gold → construire → [option] Optuna → entraîner (validation croisée + train) → évaluer
    → tableau d'arbitrage → SHAP → sauvegarder le modèle et les rapports → MLflow

Chaque étape est mesurée par CodeCarbon hors ligne (France). Le script **enchaîne** les briques de
`src/indusense/maintenance/` : il ne calcule rien lui-même, et tous les chemins viennent de `indusense.config`.

Exemples (depuis la racine du projet) :

    uv run python scripts/run_maintenance_pipeline.py                                   # XGBoost, réglage B7-2
    uv run python scripts/run_maintenance_pipeline.py --model xgboost --tune --n-trials 40
    uv run python scripts/run_maintenance_pipeline.py --model logreg --no-mlflow --no-shap

Idempotence : une relance avec les mêmes options écrase les mêmes fichiers, remplace le run MLflow du même nom et
redonne les mêmes scores (graine et nombre de threads fixés). Seules les durées et les émissions changent.

Sorties (par famille de modèle) :
    reports/maintenance/pipeline/<modèle>/  run.json, arbitrage.csv, cv_folds.csv, emissions.csv,
                                            shap_importance.csv, optuna_trials.csv (--tune), figures/*.png
    models/pipeline/<modèle>/               model.joblib, card.json   (ignorés par Git)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from indusense import config
from indusense.maintenance import carbon, data, tune
from indusense.maintenance import evaluate as ev
from indusense.maintenance import explain as ex
from indusense.maintenance import model as mm
from indusense.maintenance import train

REFERENCE = "model-v2"


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Pipeline ML de maintenance prédictive (B7).",
                                formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument("--horizon", type=int, default=config.HORIZON_DAYS,
                   help="horizon de prédiction en jours (gold-v1 : 7 seulement)")
    p.add_argument("--model", choices=sorted(mm.RECIPES), default="xgboost", help="famille de modèle")
    p.add_argument("--tune", action="store_true", help="relancer une étude Optuna au lieu du réglage figé")
    p.add_argument("--n-trials", type=int, default=tune.N_TRIALS, help="nombre d'essais Optuna (avec --tune)")
    p.add_argument("--timeout", type=float, default=tune.TIMEOUT_S, help="durée maximale de l'étude en secondes")
    p.add_argument("--seed", type=int, default=config.RANDOM_SEED, help="graine (modèles et Optuna)")
    p.add_argument("--no-mlflow", action="store_true", help="ne pas journaliser dans MLflow")
    p.add_argument("--no-carbon", action="store_true", help="ne pas mesurer avec CodeCarbon (durées seules)")
    p.add_argument("--no-shap", action="store_true", help="ne pas calculer les valeurs SHAP")
    p.add_argument("--out-dir", type=Path, default=None,
                   help="dossier de sortie (rapports et modèle) ; par défaut reports/ et models/ du projet")
    args = p.parse_args(argv)
    if args.horizon != config.HORIZON_DAYS:
        p.error(f"--horizon {args.horizon} : le Gold versionné (gold-v1) ne contient que le label à "
                f"{config.HORIZON_DAYS} jours (décision B7-Q1). Un autre horizon demande un nouveau Gold (gold-v2).")
    if args.n_trials < 1:
        p.error("--n-trials doit valoir au moins 1")
    return args


def step(n: int, text: str) -> None:
    print(f"[{n}/8] {text}", flush=True)


def proba_md5(model, X) -> str:
    return hashlib.md5(np.round(model.predict_proba(X)[:, 1], 12).tobytes()).hexdigest()


def main(argv=None) -> dict:
    args = parse_args(argv)
    config.set_seed(args.seed)
    kind, recipe = args.model, mm.RECIPES[args.model]
    reports = (args.out_dir / "reports") if args.out_dir else config.REPORTS_DIR / "pipeline" / kind
    model_dir = (args.out_dir / "model") if args.out_dir else config.MODELS_DIR / "pipeline" / kind
    shutil.rmtree(reports, ignore_errors=True)          # le dossier ne contient que la dernière exécution
    reports.mkdir(parents=True)
    on = not args.no_carbon
    measures = []

    def measured(name, fn, *a, **kw):
        result, m = carbon.measure(name, fn, *a, output_dir=reports, enabled=on, **kw)
        measures.append(m)
        return result

    step(1, "chargement du Gold et contrôles")
    prepared = data.run_prepare()
    if prepared["decision"] != "GO":
        print(prepared["checks"].to_string(index=False))
        sys.exit("NO-GO : contrôles du Gold en échec")
    d = prepared["data"]
    folds = ev.folds_for(d)
    print(f"      gold-v1 md5 {prepared['version']['md5_file'][:8]}… ; {len(folds)} plis temporels ; graine {args.seed}")

    step(2, f"construction : {recipe['nom']}")
    params, tuned = dict(recipe["params"]), None
    if args.tune:
        print(f"      étude Optuna pipeline-{kind} : {args.n_trials} essais, {args.timeout:.0f} s au plus")
        res = measured("optuna", tune.tune_recipe, kind, d, folds, args.n_trials, args.timeout)
        params = res["params"]
        tuned = {"study": f"pipeline-{kind}", "n_trials": len(res["study"].trials), "trial": res["trial"],
                 "cv_pr_auc": res["cv"]}
        tune.trials_table(res["study"]).to_csv(reports / "optuna_trials.csv", index=False)
        print(f"      essai retenu {res['trial']} (PR-AUC VC {res['cv']:.4f}) sur {len(res['study'].trials)}")
    else:
        print("      réglage figé (pas de --tune)")

    def make():
        return mm.make_recipe(kind, params)

    step(3, "entraînement : validation croisée puis train complet")
    cv = measured("validation croisée", ev.cross_validate, make, d, folds)
    model, _ = measured("entraînement", ev.fit_train, make, d)
    cv["folds"].drop(columns=["ajustement (s)"]).to_csv(reports / "cv_folds.csv", index=False)   # sans durée : stable

    step(4, f"évaluation sur la validation et référence {REFERENCE}")
    view = ev.frozen_view(recipe["nom"], model, d)
    ref_model, _ = train.load_model(config.PROJECT_ROOT, config.MODEL_V2_DIR.relative_to(config.PROJECT_ROOT))
    ref_cv = measured("référence — validation croisée", ev.cross_validate, lambda: mm.make_recipe("logreg"), d, folds)
    ref_view = ev.frozen_view(REFERENCE, ref_model, d)
    Xv = d["valid"]["X"]
    same = proba_md5(model, Xv) == proba_md5(ref_model, Xv)
    decision = ev.decide(cv["mean"], view["PR-AUC valid"], ref_cv["mean"], ref_view["PR-AUC valid"], same)

    step(5, "explicabilité SHAP" + (" (ignorée : --no-shap)" if args.no_shap else ""))
    shap_c = shap_r = None
    if not args.no_shap:
        shap_c = measured("SHAP", ex.summarize, model, d, recipe["shap"], view["_threshold"])
        shap_r = shap_c if same else ex.summarize(ref_model, d, "linear", ref_view["_threshold"])
        ex.save_figures(shap_c, reports / "figures")
        shap_c["importance"].to_csv(reports / "shap_importance.csv", index=False)

    step(6, "tableau d'arbitrage")
    m = pd.DataFrame(measures).set_index("étape")
    cand_steps = [s for s in ("optuna", "validation croisée", "entraînement") if s in m.index]
    table = pd.DataFrame([
        ev.arbitration_row(recipe["nom"], cv, view, m.loc[cand_steps, "gCO2eq"].sum(min_count=1),
                           shap_c["text"] if shap_c else "non calculé", decision),
        ev.arbitration_row(REFERENCE + " (référence, DVC)", ref_cv, ref_view,
                           m.loc["référence — validation croisée", "gCO2eq"],
                           shap_r["text"] if shap_r else "non calculé", "référence"),
    ])[ev.ARBITRATION_COLUMNS]
    table.to_csv(reports / "arbitrage.csv", index=False)

    step(7, "sauvegarde du modèle et des rapports")
    card = train.pipeline_card(kind, recipe["nom"], params, prepared, cv, view, decision, tuned)
    saved = train.save_pipeline_model(model, card, model_dir)
    results = {  # ce qui doit être identique d'une relance à l'autre (contrôle d'idempotence)
        "PR-AUC VC": round(cv["mean"], 10), "PR-AUC VC par pli": [round(x, 10) for x in cv["folds"]["PR-AUC"]],
        "PR-AUC valid": round(float(view["PR-AUC valid"]), 10), "ROC-AUC valid": round(float(view["ROC-AUC valid"]), 10),
        "seuil F2": round(float(view["_threshold"]), 10), "arrêts annoncés": view["arrêts annoncés"],
        "fausses alertes / semaine": view["fausses alertes / semaine"], "md5 des probabilités valid": proba_md5(model, Xv),
        "référence PR-AUC VC": round(ref_cv["mean"], 10), "référence PR-AUC valid": round(float(ref_view["PR-AUC valid"]), 10),
        "décision": decision, "SHAP": shap_c["text"] if shap_c else None, "params": params,
    }
    run = {"configuration": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()},
           "code_commit": card["code_commit"], "gold_md5": prepared["version"]["md5_file"], "résultats": results,
           "mesures": m.reset_index().to_dict(orient="records"),
           "fichiers": sorted(p.relative_to(reports).as_posix() for p in reports.rglob("*") if p.is_file())
           + ["run.json"]}
    (reports / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2, default=str) + "\n",
                                      encoding="utf-8")

    step(8, "MLflow" + (" (ignoré : --no-mlflow)" if args.no_mlflow else ""))
    run_name = f"pipeline-{kind}-h{args.horizon}-seed{args.seed}" + (f"-tune{args.n_trials}" if args.tune else "")
    if not args.no_mlflow:
        run_id = train.log_pipeline_run(
            run_name, params={"model": kind, "horizon_days": args.horizon, "seed": args.seed, "tune": args.tune,
                              "n_trials": args.n_trials if args.tune else None, **params},
            metrics={"cv_pr_auc": cv["mean"], "cv_std": cv["std"], "valid_pr_auc": view["PR-AUC valid"],
                     "valid_roc_auc": view["ROC-AUC valid"], "threshold": view["_threshold"],
                     "gco2eq_total": m["gCO2eq"].sum(min_count=1)},
            tags={"git_commit": card["code_commit"], "gold_md5": prepared["version"]["md5_file"],
                  "decision": decision},
            artifacts=[p for p in reports.rglob("*") if p.is_file()] + [saved["card"]])
        print(f"      run « {run_name} » ({run_id[:8]}…) dans l'expérience {train.PIPELINE_EXPERIMENT}")

    print("\nRésumé")
    print(table.drop(columns=["IC 90 % valid"]).to_string(index=False))
    total = m["gCO2eq"].sum(min_count=1)
    print(f"\nDurée totale mesurée {m['durée (s)'].sum():.1f} s ; émissions "
          + ("non mesurées" if np.isnan(total) else f"{total:.4f} gCO2eq"))
    print(f"Rapports : {reports}\nModèle   : {saved['model']}")
    return run


if __name__ == "__main__":
    main()
