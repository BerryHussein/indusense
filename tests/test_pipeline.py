"""Tests du script `scripts/run_maintenance_pipeline.py` (B7-6) : options, horizon refusé, idempotence.

Exécution rapide : XGBoost au réglage figé, sans MLflow, CodeCarbon ni SHAP, dans un dossier temporaire.
"""

from __future__ import annotations

import importlib.util
import json

import pytest

from indusense import config
from indusense.maintenance import model as mm

SCRIPT = config.PROJECT_ROOT / "scripts" / "run_maintenance_pipeline.py"
FAST = ["--model", "xgboost", "--no-mlflow", "--no-carbon", "--no-shap"]


@pytest.fixture(scope="module")
def pipeline():
    spec = importlib.util.spec_from_file_location("run_maintenance_pipeline", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_options_par_defaut(pipeline):
    a = pipeline.parse_args([])
    assert (a.horizon, a.model, a.tune, a.n_trials, a.seed) == (7, "xgboost", False, 40, config.RANDOM_SEED)
    assert set(mm.RECIPES) == {"logreg", "xgboost"}


def test_horizon_autre_que_7_refuse(pipeline, capsys):
    with pytest.raises(SystemExit) as e:
        pipeline.parse_args(["--horizon", "24"])
    assert e.value.code == 2
    assert "gold-v1" in capsys.readouterr().err


def test_idempotence_deux_executions(pipeline, tmp_path):
    """Deux exécutions identiques : mêmes résultats, mêmes fichiers, même modèle (à l'octet)."""
    runs, models = [], []
    for _ in range(2):
        run = pipeline.main(FAST + ["--out-dir", str(tmp_path)])
        runs.append(run)
        models.append((tmp_path / "model" / "model.joblib").read_bytes())
        on_disk = json.loads((tmp_path / "reports" / "run.json").read_text(encoding="utf-8"))
        assert on_disk["résultats"]["PR-AUC VC"] == run["résultats"]["PR-AUC VC"]
    assert runs[0]["résultats"] == runs[1]["résultats"]
    assert runs[0]["fichiers"] == runs[1]["fichiers"]
    assert models[0] == models[1]
    r = runs[0]["résultats"]
    assert round(r["PR-AUC VC"], 3) == 0.119 and round(r["PR-AUC valid"], 3) == 0.078      # B7-2
    assert round(r["référence PR-AUC valid"], 4) == 0.1052                                  # model-v2 (DVC)
    assert "garder la référence" in r["décision"]


def test_graine_changee_change_le_modele(pipeline, tmp_path):
    """`--seed` est bien transmis : une autre graine donne d'autres probabilités (sous-échantillonnage XGBoost)."""
    a = pipeline.main(FAST + ["--out-dir", str(tmp_path / "a")])
    b = pipeline.main(FAST + ["--out-dir", str(tmp_path / "b"), "--seed", "1"])
    config.set_seed(0)
    assert a["résultats"]["md5 des probabilités valid"] != b["résultats"]["md5 des probabilités valid"]
