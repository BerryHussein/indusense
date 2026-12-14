"""Entraînement et persistance : ajustement, sauvegarde / rechargement (joblib + fiche JSON, DVC),
documentation de version, MLflow local (télémétrie coupée).

Brique B7-5 : reprise sans changement de logique de ml.py / ml_compare.py / ml_optimize.py.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from indusense import config, gold
from indusense.config import PROJECT_ROOT
from indusense.maintenance.data import (  # noqa: F401
    md5_file,
)


def fit_model(model, data: dict):
    """Ajuste sur le train seul et capture les avertissements de convergence."""
    import warnings
    from sklearn.exceptions import ConvergenceWarning

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(data["train"]["X"], data["train"]["y"])
    model.convergence_warnings_ = [str(x.message) for x in w if issubclass(x.category, ConvergenceWarning)]
    return model


MODEL_VERSION = "model-v1"


MODEL_DIR = Path("models") / "logreg_v1"          # dossier suivi par DVC (M12) : model.joblib + card.json


MODEL_FILE = MODEL_DIR / "model.joblib"


CARD_FILE = MODEL_DIR / "card.json"


MODEL_VERSIONS_DOC = Path("docs") / "MODEL_VERSIONS.md"


def _git_head(project_root: Path = PROJECT_ROOT) -> str:
    import subprocess
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=project_root, capture_output=True,
                          text=True, check=True).stdout.strip()


def save_model(model, card: dict, project_root: Path = PROJECT_ROOT) -> dict:
    import json

    import joblib

    d = project_root / MODEL_DIR
    d.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, project_root / MODEL_FILE)
    (project_root / CARD_FILE).write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"model": MODEL_FILE.as_posix(), "model_md5": md5_file(project_root / MODEL_FILE),
            "model_size": (project_root / MODEL_FILE).stat().st_size, "card": CARD_FILE.as_posix()}


def model_version_doc(card: dict, decision: str, project_root: Path = PROJECT_ROOT,
                      model_dir: Path = MODEL_DIR) -> Path:
    """Fiche lisible dans `docs/MODEL_VERSIONS.md` (version la plus récente en tête), depuis la fiche JSON et le
    pointeur DVC. `model_dir` : dossier versionné (par défaut celui de model-v1)."""
    import yaml

    dvc = yaml.safe_load((project_root / model_dir.with_suffix(".dvc")).read_text(encoding="utf-8"))["outs"][0]
    pl = card["pipeline"]
    kind = (f"régression logistique elastic net (`l1_ratio` = {pl['l1_ratio']:.4f}, solveur `{pl['solver']}`)"
            if "l1_ratio" in pl else "régression logistique L2")
    mv, mt = card["metrics"]["valid"], card["metrics"]["test"]
    f = lambda x, n=3: f"{x:.{n}f}".replace(".", ",")  # noqa: E731
    lines = [
        f"## {card['version'].upper()} — {pd.Timestamp.now():%d/%m/%Y}", "",
        f"**Décision** : {decision}", "",
        "| Élément | Valeur |", "|---|---|",
        f"| Tag Git | `{card['version']}` |",
        f"| Code (commit qui a produit le modèle) | `{card['code_commit']}` |",
        f"| `{model_dir.as_posix()}/` (DVC md5) | `{dvc['md5']}` |",
        f"| Gold d'entraînement | `{card['gold']['tag']}` (md5 `{card['gold']['md5']}`) |",
        f"| Tâche | {card['task']} |",
        f"| Modèle | {kind}, `C` = {card['pipeline']['C']}, `class_weight` = "
        f"`{card['pipeline']['class_weight']}`, sans one-hot machine |",
        f"| Entrées | {len(card['input_columns'])} colonnes du Gold canonique → "
        f"{card['features_after_preprocessing']} après prétraitement (appris sur {card['training']['rows']} lignes de "
        f"train, {card['training']['positives']} positives) |",
        f"| Seuil de décision | {f(card['decision_threshold'], 4)} ({card['threshold_rule']}) |",
        f"| Environnement | Python {card['environment']['python']}, scikit-learn {card['environment']['scikit-learn']} |",
        "",
        "| Mesure | Validation | Test |", "|---|---|---|",
        f"| PR-AUC (IC 90 %) | {f(mv['PR-AUC'])} ({f(mv['IC 90 % bas'])} – {f(mv['IC 90 % haut'])}) | "
        f"{f(mt['PR-AUC'])} ({f(mt['IC 90 % bas'])} – {f(mt['IC 90 % haut'])}) |",
        f"| Plancher (taux de positifs) | {f(mv['plancher'])} | {f(mt['plancher'])} |",
        f"| ROC-AUC | {f(mv['ROC-AUC'], 2)} | {f(mt['ROC-AUC'], 2)} |",
        f"| Précision / rappel (lignes) | {f(mv['précision'])} / {f(mv['rappel'])} | {f(mt['précision'])} / "
        f"{f(mt['rappel'])} |",
        f"| Arrêts annoncés | {int(mv['arrêts détectés'])} / {int(mv['arrêts'])} | {int(mt['arrêts détectés'])} / "
        f"{int(mt['arrêts'])} |",
        f"| Anticipation médiane | {f(mv['anticipation médiane (j)'], 1)} j | {f(mt['anticipation médiane (j)'], 1)} j |",
        f"| Fausses alertes par semaine (parc) | {f(mv['fausses alertes par semaine (parc)'], 1)} | "
        f"{f(mt['fausses alertes par semaine (parc)'], 1)} |", "",
        "**Limites connues** : " + " ; ".join(card["limits"]) + ".", "",
        f"**Utilisation** : {card['usage']}", "",
        f"**Retrouver cette version** : `git switch --detach {card['version']}` puis `uv run dvc checkout` (ou "
        f"`uv run dvc pull` si le cache est vide) ; `joblib.load(\"{model_dir.as_posix()}/model.joblib\")`.", "",
    ]
    path = project_root / MODEL_VERSIONS_DOC
    head = ("# Versions du modèle\n\n_Une section par version, la plus récente en premier. Chaque version = un commit Git "
            "avec le pointeur `models/*.dvc` + un tag `model-vN` ; les octets (modèle + fiche JSON) sont dans le cache "
            "DVC et la réserve `../dvc_gold_store`. Fiches générées par `ml.model_version_doc`._\n\n")
    old = path.read_text(encoding="utf-8")[len(head):] if path.exists() else ""
    path.write_text(head + "\n".join(lines) + ("\n" + old if old else ""), encoding="utf-8")
    return path


def load_model(project_root: Path = PROJECT_ROOT, model_dir: Path = MODEL_DIR) -> tuple[object, dict]:
    """Recharge le modèle versionné et sa fiche (fichiers de confiance seulement : joblib = pickle). Par défaut
    model-v1 ; `model_dir=Path("models") / "logreg_v2"` pour model-v2."""
    import json

    import joblib
    return (joblib.load(project_root / model_dir / MODEL_FILE.name),
            json.loads((project_root / model_dir / CARD_FILE.name).read_text(encoding="utf-8")))


def fit_timed(model, data: dict):
    t = time.perf_counter()
    model.fit(data["train"]["X"], data["train"]["y"])
    model.fit_seconds_ = time.perf_counter() - t
    return model


MLFLOW_DB = "mlflow.db"              # ignorés par Git (O0)


MLFLOW_ARTIFACTS = "mlruns"


EXPERIMENT = "indusense-optimisation"


REGISTERED_MODEL = "indusense-arret-7j"


def mlflow_setup(project_root=None, experiment: str = EXPERIMENT):
    """Suivi local : base sqlite `mlflow.db` et fichiers dans `mlruns/`, à la racine du projet."""
    import os

    import mlflow
    from indusense.config import PROJECT_ROOT

    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"      # rien ne sort de la machine (statistiques d'usage)
    os.environ["DO_NOT_TRACK"] = "true"
    from mlflow.telemetry import set_telemetry_client
    set_telemetry_client()                               # le client créé à l'import est remplacé par « aucun »
    root = Path(project_root or PROJECT_ROOT)
    mlflow.set_tracking_uri(f"sqlite:///{(root / MLFLOW_DB).as_posix()}")
    client = mlflow.MlflowClient()
    exp = client.get_experiment_by_name(experiment)
    if exp is None:
        client.create_experiment(experiment, artifact_location=(root / MLFLOW_ARTIFACTS).as_uri())
    mlflow.set_experiment(experiment)
    return client


# ---------------------------------------------------------------- script de pipeline (B7-6)

PIPELINE_EXPERIMENT = "indusense-pipeline"          # séparée de l'expérience de l'exercice O


def save_pipeline_model(model, card: dict, model_dir: Path) -> dict:
    """Écrit `model.joblib` + `card.json` dans `model_dir` (écrasés à chaque relance : idempotence)."""
    import json

    import joblib

    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    f, c = model_dir / "model.joblib", model_dir / "card.json"
    joblib.dump(model, f)
    c.write_text(json.dumps(card, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return {"model": f, "card": c, "model_md5": md5_file(f), "model_size": f.stat().st_size}


def log_pipeline_run(run_name: str, params: dict, metrics: dict, tags: dict, artifacts: list[Path],
                     project_root=None) -> str:
    """Un run MLflow par configuration : le nom est déterministe et un run précédent du même nom est supprimé avant
    d'écrire le nouveau. Relancer le script remplace donc le run au lieu d'en accumuler. Renvoie l'id du run."""
    import math
    import os

    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"      # avant l'import : rien ne sort de la machine
    os.environ["DO_NOT_TRACK"] = "true"
    import mlflow

    client = mlflow_setup(project_root, PIPELINE_EXPERIMENT)
    exp = client.get_experiment_by_name(PIPELINE_EXPERIMENT)
    for old in client.search_runs([exp.experiment_id], filter_string=f"attributes.run_name = '{run_name}'"):
        client.delete_run(old.info.run_id)
    with mlflow.start_run(run_name=run_name) as run:
        mlflow.set_tags(tags)
        mlflow.log_params({k: v for k, v in params.items() if v is not None})
        mlflow.log_metrics({k: float(v) for k, v in metrics.items() if v is not None and not math.isnan(float(v))})
        for a in artifacts:
            mlflow.log_artifact(str(a))
    return run.info.run_id


def pipeline_card(kind: str, name: str, params: dict, prepared: dict, cv: dict, view: dict, decision: str,
                  tuned: dict | None, project_root: Path = PROJECT_ROOT) -> dict:
    """Fiche du modèle produit par le script : de quoi le refaire (code, données, graine, réglage) et ce qu'il vaut.
    Ce n'est **pas** une version publiée : seul un humain crée model-v3 (B7-Q5)."""
    import platform

    import sklearn

    return {
        "produced_by": "scripts/run_maintenance_pipeline.py", "family": kind, "name": name,
        "published_version": None,
        "task": f"arrêt non planifié dans les {config.HORIZON_DAYS} jours, une prédiction par machine et par jour",
        "code_commit": _git_head(project_root), "gold": {"tag": "gold-v1", "md5": prepared["version"]["md5_file"]},
        "seed": config.RANDOM_SEED, "n_jobs": config.N_JOBS, "params": params,
        "tuning": tuned, "fitted_on": "train",
        "decision_threshold": float(view["_threshold"]),
        "threshold_rule": "F2 maximal sur la validation, à égalité le seuil le plus haut",
        "metrics": {"cv_pr_auc": cv["mean"], "cv_std": cv["std"], "valid_pr_auc": float(view["PR-AUC valid"]),
                    "valid_roc_auc": float(view["ROC-AUC valid"]), "valid_stops_announced": view["arrêts annoncés"],
                    "valid_false_alerts_per_week": view["fausses alertes / semaine"]},
        "test": "non lu (réservé à B7-8)", "decision": decision,
        "environment": {"python": platform.python_version(), "scikit-learn": sklearn.__version__},
    }
