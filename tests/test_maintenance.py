"""Tests des briques ML (`indusense.maintenance`, B7-5) : configuration sans chemin en dur, plis sans fuite,
métriques, modèles, façades de compatibilité, non-régression de model-v1 / model-v2.

Les tests qui lisent le Gold ou les modèles versionnés sont sautés si les fichiers DVC ne sont pas présents
(`uv run dvc pull`)."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import pytest

from indusense import config
from indusense.maintenance import carbon, data, evaluate, model, train, tune

HAS_GOLD = config.GOLD_FILE.exists()
HAS_MODELS = (config.MODEL_V1_DIR / "model.joblib").exists() and (config.MODEL_V2_DIR / "model.joblib").exists()
needs_gold = pytest.mark.skipif(not HAS_GOLD, reason="Gold absent : uv run dvc pull")
needs_models = pytest.mark.skipif(not (HAS_GOLD and HAS_MODELS), reason="modèles absents : uv run dvc pull")


@pytest.fixture(scope="module")
def prepared():
    return data.run_prepare()


# ---------------------------------------------------------------- configuration

def test_config_paths_are_relative_to_project():
    assert (config.PROJECT_ROOT / "pyproject.toml").exists()
    for p in (config.GOLD_FILE, config.MODELS_DIR, config.REPORTS_DIR, config.MLFLOW_DB, config.OPTUNA_DB):
        assert p.is_relative_to(config.PROJECT_ROOT)


def test_no_hard_coded_absolute_path_in_ml_code():
    """Aucun chemin absolu (C:\\..., /Users/..., /home/...) dans le code ML ni dans les scripts."""
    pattern = re.compile(r"""["'](?:[A-Za-z]:[\\/]|/Users/|/home/)""")
    files = list((config.PROJECT_ROOT / "src" / "indusense" / "maintenance").rglob("*.py"))
    files += [config.PROJECT_ROOT / "src" / "indusense" / "config.py"]
    files += list((config.PROJECT_ROOT / "scripts").glob("*.py")) if (config.PROJECT_ROOT / "scripts").exists() else []
    offenders = [f.name for f in files if pattern.search(f.read_text(encoding="utf-8"))]
    assert not offenders, offenders


def test_seed_and_country():
    assert config.RANDOM_SEED == 0 and config.COUNTRY_ISO_CODE == "FRA" and config.HORIZON_DAYS == 7


# ---------------------------------------------------------------- évaluation (données synthétiques)

def test_threshold_rule_prefers_highest_threshold_on_ties():
    y = pd.Series([0, 0, 1, 1])
    p = np.array([0.1, 0.2, 0.8, 0.9])
    curve = evaluate.threshold_curve(y, p)
    assert evaluate.choose_threshold(curve) == pytest.approx(0.8)     # F2 = 1 à 0,8 ; plus haut seuil gardé


def test_confusion_counts():
    c = evaluate.confusion(pd.Series([0, 1, 1, 0]), np.array([0.9, 0.8, 0.1, 0.2]), 0.5)
    assert (c["VP"], c["FP"], c["FN"], c["VN"]) == (1, 1, 1, 1)


def test_positive_weight():
    assert model.positive_weight([0, 0, 0, 1]) == 3.0
    assert model.positive_weight([0, 0]) == 2.0          # aucun positif : pas de division par zéro


def test_cost_per_point():
    assert carbon.cost_per_point(0.2, 0.04) == pytest.approx(0.05)    # 0,2 g pour 4 points
    assert carbon.cost_per_point(0.2, 0.0) == float("inf")


def test_simplicity_orders_models_by_size():
    assert tune.simplicity({"n_estimators": 50, "max_depth": 2}) < tune.simplicity({"n_estimators": 50, "max_depth": 6})


# ---------------------------------------------------------------- données réelles (gold-v1)

@needs_gold
def test_prepare_is_go_and_excludes_forbidden_columns(prepared):
    from indusense import gold
    assert prepared["decision"] == "GO"
    cols = set(prepared["data"]["train"]["X"].columns)
    assert not cols & (set(gold.TARGET_COLUMNS) | set(gold.LEAKAGE_COLUMNS))


@needs_gold
def test_folds_are_temporal_purged_and_disjoint(prepared):
    tr = prepared["data"]["train"]
    folds = data.make_folds(tr["meta"], tr["y"])
    t = tr["meta"]["predicted_at"]
    assert len(folds) == 3
    for f in folds:
        assert t.iloc[f["train"]].max() <= f["boundary"] - data.HORIZON          # purge de 7 jours
        assert t.iloc[f["eval"]].min() >= f["boundary"]                          # évaluation après la borne
        assert not set(f["train"]) & set(f["eval"])
        assert tr["y"].iloc[f["eval"]].sum() >= data.MIN_STOPS_PER_FOLD          # des positifs dans chaque pli


@needs_gold
def test_xgboost_weight_is_learned_on_fit_data_only(prepared):
    tr = prepared["data"]["train"]
    idx = np.arange(1000)
    m = model.make_xgboost({"n_estimators": 5}).fit(tr["X"].iloc[idx], tr["y"].iloc[idx])
    assert m.named_steps["model"].scale_pos_weight_ == pytest.approx(model.positive_weight(tr["y"].iloc[idx]))


@needs_gold
def test_xgboost_is_deterministic(prepared):
    d = prepared["data"]
    make = lambda: model.make_xgboost({"n_estimators": 20})
    assert evaluate.same_predictions(make, d)


# ---------------------------------------------------------------- non-régression des modèles versionnés

@needs_models
@pytest.mark.parametrize("model_dir,pr_auc_valid", [(config.MODEL_V1_DIR, 0.0950), (config.MODEL_V2_DIR, 0.1052)])
def test_saved_models_give_same_validation_score(prepared, model_dir, pr_auc_valid):
    from sklearn.metrics import average_precision_score
    m, card = train.load_model(config.PROJECT_ROOT, model_dir.relative_to(config.PROJECT_ROOT))
    va = prepared["data"]["valid"]
    assert average_precision_score(va["y"], m.predict_proba(va["X"])[:, 1]) == pytest.approx(pr_auc_valid, abs=5e-5)
    assert card["gold"]["md5"] == data.gold_version()["md5_file"]


# ---------------------------------------------------------------- façades de compatibilité

@pytest.mark.parametrize("facade,phase", [("ml", "b5"), ("ml_compare", "comparison"),
                                          ("ml_optimize", "optimization"), ("ml_b7", "b7")])
def test_facades_expose_the_same_objects(facade, phase):
    import importlib
    f = importlib.import_module(f"indusense.{facade}")
    p = importlib.import_module(f"indusense.maintenance.phases.{phase}")
    for name in f.__all__:
        assert getattr(f, name) is getattr(p, name), name


def test_bootstrap_apparie_meme_modele_ecart_nul():
    """Deux fois le même score : écart nul, intervalle [0 ; 0], « non départagés » (B7-8)."""
    from indusense.maintenance import data, evaluate

    va = data.run_prepare()["data"]["valid"]
    s = np.linspace(0, 1, len(va["y"]))
    t = evaluate.paired_bootstrap_by_stop(va["y"], {"a": s, "b": s.copy()}, va["meta"], [("a", "b")], n_boot=50)
    r = t.iloc[0]
    assert r["écart de PR-AUC"] == 0 and r["IC 90 % bas"] == 0 and r["IC 90 % haut"] == 0
    assert r["sens"] == "non départagés"
