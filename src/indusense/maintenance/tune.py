"""Optimisation bornée de XGBoost avec Optuna (B7-2) : espace, objectif, étude, choix du réglage.

- Objectif : PR-AUC moyenne sur les 3 plis temporels du train (jamais la validation ni le test).
- Étude : TPE (graine fixée), `MedianPruner`, budget double (nombre d'essais **et** durée).
- Pruning **par itérations XGBoost** (B7-Q3) : dans les plis 2 et 3, la PR-AUC du pli est relevée tous les
  `REPORT_EVERY` arbres ; un essai sous la médiane des essais précédents, au même pli et au même nombre d'arbres,
  est arrêté. Le pli 1 (2 arrêts seulement) ne sert jamais à arrêter un essai, comme le 09/12.
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd

from indusense import config
from indusense.maintenance import model as mm

# ------------------------------------------------------------------ espaces de recherche
# (nom, type, bas, haut, log). Plages plausibles pour 2 685 lignes et 16 arrêts : arbres peu profonds, régularisation.
SPACE_MAIN = [
    ("n_estimators", "int", 50, 600, True),
    ("max_depth", "int", 2, 6, False),
    ("learning_rate", "float", 0.01, 0.3, True),
    ("subsample", "float", 0.5, 1.0, False),
    ("colsample_bytree", "float", 0.3, 1.0, False),
    ("min_child_weight", "float", 1.0, 100.0, True),
    ("reg_lambda", "float", 0.1, 100.0, True),
    ("reg_alpha", "float", 1e-3, 10.0, True),
    ("scale_pos_weight", "float", 1.0, 40.0, True),
]

# B7-3 — étude lourde : espace large (plages « ouvertes en grand »), sans pruning
SPACE_WIDE = [
    ("n_estimators", "int", 50, 2000, True),
    ("max_depth", "int", 2, 12, False),
    ("learning_rate", "float", 0.001, 1.0, True),
    ("subsample", "float", 0.3, 1.0, False),
    ("colsample_bytree", "float", 0.1, 1.0, False),
    ("min_child_weight", "float", 0.01, 200.0, True),
    ("reg_lambda", "float", 1e-3, 1000.0, True),
    ("reg_alpha", "float", 1e-4, 100.0, True),
    ("scale_pos_weight", "float", 0.5, 100.0, True),
]

# B7-3 — étude frugale : espace resserré (arbres simples et feuilles larges, la piste ouverte par B7-2), pruning
# agressif, 15 essais
SPACE_NARROW = [
    ("n_estimators", "int", 50, 300, True),
    ("max_depth", "int", 2, 4, False),
    ("learning_rate", "float", 0.05, 0.3, True),
    ("subsample", "float", 0.7, 1.0, False),
    ("colsample_bytree", "float", 0.3, 0.7, False),
    ("min_child_weight", "float", 20.0, 100.0, True),
    ("reg_lambda", "float", 0.5, 10.0, True),
    ("reg_alpha", "float", 1e-3, 1.0, True),
    ("scale_pos_weight", "float", 3.0, 20.0, True),
]

SPACE_WHY = {
    "n_estimators": "nombre d'arbres ; au-delà de 600, le gain est nul avec si peu de données",
    "max_depth": "profondeur ; la baseline (6) apprend par cœur, on autorise des arbres plus simples",
    "learning_rate": "pas d'apprentissage ; petit = plus d'arbres nécessaires, plus régulier",
    "subsample": "part des lignes tirée pour chaque arbre ; < 1 réduit le par cœur",
    "colsample_bytree": "part des 126 variables tirée pour chaque arbre",
    "min_child_weight": "poids minimal d'une feuille ; grand = pas de feuille pour une poignée de journées",
    "reg_lambda": "pénalité L2 sur les valeurs des feuilles",
    "reg_alpha": "pénalité L1 sur les valeurs des feuilles",
    "scale_pos_weight": "poids des positifs ; 1 = aucun, ≈ 20 = classes équilibrées",
}

N_TRIALS = 40               # B7-Q4
TIMEOUT_S = 15 * 60         # B7-Q4 : le premier des deux atteint arrête l'étude
N_STARTUP = 10              # essais tirés au hasard avant que TPE ne prenne la main
REPORT_EVERY = 25           # relevé de la PR-AUC du pli tous les 25 arbres
PRUNE_FROM_FOLD = 2         # jamais d'arrêt sur le seul pli 1
WARMUP_TREES = 50           # pas d'arrêt avant 50 arbres dans un pli
TIE_TOLERANCE = 0.002       # à 0,002 près du meilleur essai, on retient le réglage le plus simple
STEP_STRIDE = 10_000        # numéro d'étape Optuna = pli × 10 000 + nombre d'arbres


def space_table(space=SPACE_MAIN) -> pd.DataFrame:
    return pd.DataFrame([{"hyperparamètre": n, "type": t, "bas": lo, "haut": hi, "échelle": "log" if log else "linéaire",
                          "pourquoi cette plage": SPACE_WHY.get(n, "")} for n, t, lo, hi, log in space])


def suggest(trial, space=SPACE_MAIN) -> dict:
    out = {}
    for n, t, lo, hi, log in space:
        out[n] = (trial.suggest_int if t == "int" else trial.suggest_float)(n, lo, hi, log=log)
    return out


def split_params(params: dict) -> tuple[dict, float | str]:
    """Sépare `scale_pos_weight` (paramètre de `XGBoostModel`) des autres hyperparamètres XGBoost."""
    p = dict(params)
    return p, p.pop("scale_pos_weight", "auto")


def make_tuned(params: dict, callbacks=None):
    p, spw = split_params(params)
    return mm.make_xgboost(p, scale_pos_weight=spw, callbacks=callbacks)


def simplicity(params: dict) -> float:
    """Taille du modèle : nombre d'arbres × feuilles possibles par arbre. Plus petit = plus simple."""
    return float(params.get("n_estimators", 100) * 2 ** params.get("max_depth", 6))


# ------------------------------------------------------------------ pruning par itérations
class _Watch:
    """Rappel XGBoost : relève la PR-AUC du pli évalué tous les `REPORT_EVERY` arbres, la transmet à Optuna, et
    arrête l'entraînement si Optuna demande d'élaguer. L'exception est levée après le `fit` (pas dans XGBoost)."""

    def __new__(cls, trial, fold: int):
        import xgboost as xgb

        class Watch(xgb.callback.TrainingCallback):
            def __init__(self):
                self.pruned_at = None
                self.value = None

            def after_iteration(self, model, epoch, evals_log):
                n = epoch + 1
                if n % REPORT_EVERY or n < WARMUP_TREES or fold < PRUNE_FROM_FOLD:
                    return False
                self.value = float(evals_log["validation_0"]["aucpr"][-1])
                trial.report(self.value, fold * STEP_STRIDE + n)
                if trial.should_prune():
                    self.pruned_at = n
                    return True          # arrête XGBoost proprement
                return False

        return Watch()


def cross_validate_trial(params: dict, data: dict, folds: list[dict], trial=None, prune: bool = True) -> dict:
    """Validation croisée d'un réglage XGBoost. Le préprocesseur est réajusté dans chaque pli ; le pli évalué sert de
    jeu de suivi pour le pruning (jamais la validation ni le test). Lève `optuna.TrialPruned` si l'essai est arrêté."""
    import optuna
    from sklearn.base import clone
    from sklearn.metrics import average_precision_score, roc_auc_score

    X, y = data["train"]["X"], data["train"]["y"]
    rows = []
    for f in folds:
        pipe = make_tuned(params)
        prep = clone(pipe.named_steps["prep"])
        Xtr = prep.fit_transform(X.iloc[f["train"]], y.iloc[f["train"]])
        Xev = prep.transform(X.iloc[f["eval"]])
        watch = _Watch(trial, f["fold"]) if (trial is not None and prune) else None
        est = pipe.named_steps["model"].set_params(callbacks=[watch] if watch else None)
        t0 = time.perf_counter()
        est.fit(Xtr, y.iloc[f["train"]], eval_set=[(Xev, y.iloc[f["eval"]])])
        fit_s = time.perf_counter() - t0
        if watch is not None and watch.pruned_at is not None:
            trial.set_user_attr("pruned_fold", f["fold"])
            trial.set_user_attr("pruned_trees", watch.pruned_at)
            trial.set_user_attr("pruned_value", watch.value)
            raise optuna.TrialPruned()
        p = est.predict_proba(Xev)[:, 1]
        rows.append({"pli": f["fold"], "PR-AUC": average_precision_score(y.iloc[f["eval"]], p),
                     "ROC-AUC": roc_auc_score(y.iloc[f["eval"]], p),
                     "PR-AUC train du pli": average_precision_score(y.iloc[f["train"]], est.predict_proba(Xtr)[:, 1]),
                     "ajustement (s)": fit_s})
    t = pd.DataFrame(rows)
    return {"folds": t, "mean": float(t["PR-AUC"].mean()), "std": float(t["PR-AUC"].std(ddof=1)),
            "roc_mean": float(t["ROC-AUC"].mean()), "train_mean": float(t["PR-AUC train du pli"].mean()),
            "fit_s": float(t["ajustement (s)"].sum())}


def objective(data: dict, folds: list[dict], space=SPACE_MAIN, prune: bool = True):
    def f(trial):
        params = suggest(trial, space)
        r = cross_validate_trial(params, data, folds, trial, prune)
        for _, row in r["folds"].iterrows():
            trial.set_user_attr(f"pr_auc_fold{int(row['pli'])}", float(row["PR-AUC"]))
        trial.set_user_attr("std", r["std"])
        trial.set_user_attr("train_mean", r["train_mean"])
        trial.set_user_attr("fit_s", r["fit_s"])
        return r["mean"]
    return f


# ------------------------------------------------------------------ étude
def storage_url() -> str:
    return f"sqlite:///{config.OPTUNA_DB.as_posix()}"


def make_study(name: str, n_startup: int = N_STARTUP, prune: bool = True, storage: str | None = None,
               fresh: bool = True, pruner_kwargs: dict | None = None):
    """Étude TPE (graine fixée) + `MedianPruner`. `fresh=True` supprime une étude du même nom : relancer donne une
    étude neuve, pas une étude rallongée (idempotence)."""
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    storage = storage or storage_url()
    if fresh:
        try:
            optuna.delete_study(study_name=name, storage=storage)
        except KeyError:
            pass
    pruner = (optuna.pruners.MedianPruner(**{"n_startup_trials": n_startup, "n_warmup_steps": 0, **(pruner_kwargs or {})})
              if prune else optuna.pruners.NopPruner())
    return optuna.create_study(study_name=name, storage=storage, direction="maximize", pruner=pruner,
                               sampler=optuna.samplers.TPESampler(seed=config.RANDOM_SEED, n_startup_trials=n_startup))


def run_study(name: str, data: dict, folds: list[dict], space=SPACE_MAIN, n_trials: int = N_TRIALS,
              timeout: float | None = TIMEOUT_S, prune: bool = True, n_startup: int = N_STARTUP,
              pruner_kwargs: dict | None = None):
    """Crée et lance une étude ; renvoie (étude, durée en s)."""
    study = make_study(name, n_startup=n_startup, prune=prune, pruner_kwargs=pruner_kwargs)
    t0 = time.perf_counter()
    study.optimize(objective(data, folds, space, prune), n_trials=n_trials, timeout=timeout,
                   gc_after_trial=True)
    return study, time.perf_counter() - t0


def load_study(name: str):
    import optuna
    return optuna.load_study(study_name=name, storage=storage_url())


def trials_table(study) -> pd.DataFrame:
    rows = []
    for t in study.trials:
        done = t.state.name == "COMPLETE"
        r = {"essai": t.number, "état": t.state.name, "PR-AUC VC": t.value if done else None,
             "PR-AUC du pli à l'arrêt": t.user_attrs.get("pruned_value"),
             **{f"pli {k}": t.user_attrs.get(f"pr_auc_fold{k}") for k in (1, 2, 3)},
             "écart-type": t.user_attrs.get("std"), "PR-AUC train": t.user_attrs.get("train_mean"),
             "arrêté au pli": t.user_attrs.get("pruned_fold"), "après (arbres)": t.user_attrs.get("pruned_trees"),
             "durée (s)": t.duration.total_seconds() if t.duration else None, **t.params}
        rows.append(r)
    return pd.DataFrame(rows)


def pick_trial(study):
    """Meilleur essai, ou à `TIE_TOLERANCE` près le réglage le plus simple (moins d'arbres × feuilles)."""
    import optuna
    done = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
    best = max(t.value for t in done)
    close = [t for t in done if t.value >= best - TIE_TOLERANCE]
    return min(close, key=lambda t: (simplicity(t.params), -t.value))


def importances(study, seeds=(0, 1, 2, 3, 4)) -> pd.DataFrame:
    """Importance des hyperparamètres (fANOVA) répétée avec plusieurs graines, plus MDI (forêt) pour recouper.
    Une importance qui change beaucoup d'une graine à l'autre est **erratique** : signe d'un tuning qui ajuste le
    bruit."""
    import optuna
    from optuna.importance import FanovaImportanceEvaluator, MeanDecreaseImpurityImportanceEvaluator

    runs = {f"fANOVA graine {s}": optuna.importance.get_param_importances(study, evaluator=FanovaImportanceEvaluator(seed=s))
            for s in seeds}
    runs["MDI"] = optuna.importance.get_param_importances(study, evaluator=MeanDecreaseImpurityImportanceEvaluator(seed=0))
    t = pd.DataFrame(runs).fillna(0.0)
    fan = t[[c for c in t.columns if c.startswith("fANOVA")]]
    t.insert(0, "fANOVA moyenne", fan.mean(axis=1))
    t.insert(1, "fANOVA écart-type", fan.std(axis=1, ddof=1))
    return t.sort_values("fANOVA moyenne", ascending=False)


def stability(study, top: int = 10) -> dict:
    """Stabilité : dispersion des `top` meilleurs essais et écart entre leurs plis."""
    tt = trials_table(study)
    done = tt[tt["état"] == "COMPLETE"].sort_values("PR-AUC VC", ascending=False).head(top)
    return {"top": done, "écart entre essais (é.-t. des PR-AUC VC)": float(done["PR-AUC VC"].std(ddof=1)),
            "écart-type moyen entre plis": float(done["écart-type"].mean()),
            "étendue des PR-AUC VC": float(done["PR-AUC VC"].max() - done["PR-AUC VC"].min())}


def history(study) -> pd.DataFrame:
    """Historique : valeur de chaque essai terminé et meilleur score atteint jusque-là."""
    tt = trials_table(study)
    tt["meilleur jusqu'ici"] = tt["PR-AUC VC"].where(tt["état"] == "COMPLETE").cummax()
    return tt[["essai", "état", "PR-AUC VC", "meilleur jusqu'ici", "arrêté au pli", "après (arbres)"]]


def pruned_value_at(study) -> pd.Series:
    """Valeur relevée au moment de l'arrêt (pour situer les essais élagués sur l'historique)."""
    return pd.Series({t.number: t.user_attrs.get("pruned_value") for t in study.trials if "pruned_value" in t.user_attrs})


def summary(study, duration_s: float, baseline_cv: float, n_trials: int = N_TRIALS) -> dict:
    import optuna
    states = pd.Series([t.state.name for t in study.trials]).value_counts()
    chosen = pick_trial(study)
    return {"essais": len(study.trials), "terminés": int(states.get("COMPLETE", 0)),
            "arrêtés (pruning)": int(states.get("PRUNED", 0)), "durée (min)": duration_s / 60,
            "meilleur essai": study.best_trial.number, "meilleure PR-AUC VC": study.best_value,
            "essai retenu": chosen.number, "PR-AUC VC retenue": chosen.value,
            "gain vs baseline (VC)": chosen.value - baseline_cv,
            "arrêt par": "durée" if len(study.trials) < n_trials else "nombre d'essais",
            "graine": config.RANDOM_SEED, "version optuna": optuna.__version__}


# ------------------------------------------------------------------ recherche du script de pipeline (B7-6)
def tune_recipe(kind: str, data: dict, folds: list[dict], n_trials: int = N_TRIALS, timeout: float | None = TIMEOUT_S):
    """Étude Optuna neuve (même nom à chaque relance : `pipeline-<famille>`) pour une famille du script.
    - `xgboost` : espace borné et pruning par itérations de B7-2 ;
    - `logreg` : espace et objectif de l'exercice O (model-v2), sans pruning (un ajustement saga ne se coupe pas).
    Renvoie {"study", "params" (essai retenu), "trial", "duration_s"}."""
    name = f"pipeline-{kind}"
    t0 = time.perf_counter()
    if kind == "xgboost":
        study, _ = run_study(name, data, folds, SPACE_MAIN, n_trials=n_trials, timeout=timeout)
        best = pick_trial(study)
    else:
        from indusense.maintenance.phases import optimization as mo   # espace de l'exercice O, non dupliqué

        study = make_study(name, n_startup=mo.N_STARTUP["logistic"], prune=False)
        study.optimize(mo.objective("logistic", data, folds, prune=False), n_trials=n_trials, timeout=timeout,
                       gc_after_trial=True)
        best = mo.pick_trial(study, "logistic")
    return {"study": study, "params": dict(best.params), "trial": best.number, "cv": float(best.value),
            "duration_s": time.perf_counter() - t0}
