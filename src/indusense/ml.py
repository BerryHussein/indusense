"""Machine learning B5 — premier modèle de prédiction des arrêts non planifiés (régression logistique).

Plan : docs/PLAN_ML.md — choix : docs/FORMULAIRE_ML.md (rempli le 07/12/2026). Consigne :
`../b5_maintenance_ml_regression.md`.

Décisions (formulaire) :
- données : Gold du projet **gold-v1** (machine × jour), label `label` = arrêt non planifié dans les **7 jours** (M1, M2) ;
- entrée : Gold canonique + `Pipeline` complet ajusté sur le train (préprocesseur du Gold, `RobustScaler`) (M3) ;
- déséquilibre : `class_weight="balanced"`, jamais de SMOTE (M4) ;
- modèle : régression logistique L2, `C` choisi sur la validation (M5) ; référence « toujours 0 » (M10) ;
- évaluation : PR-AUC (M6), seuil qui maximise le F2 sur la validation (M7), par ligne et par arrêt (M8),
  test évalué une seule fois (M9).

Phase 1 (ce module, partie « préparation ») : lecture du Gold, contrôle de version, rôle de chaque colonne,
lignes retenues, `X` / `y` par partie du split fourni, contrôles OK / KO. Aucune écriture.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
import yaml

from indusense import gold
from indusense.db import PROJECT_ROOT

GOLD_FILE = gold.CANONICAL_FILE                      # data/gold/gold.parquet (suivi par DVC)
GOLD_POINTER = GOLD_FILE.with_name(GOLD_FILE.name + ".dvc")
SPLITS = gold.SPLITS                                 # ("train", "valid", "test")
TARGET = "label"
HORIZON = pd.Timedelta(days=gold.HORIZON_DAYS)

# Rôle de chaque colonne du Gold canonique : seules les « variable » entrent dans le modèle.
ROLE_KEY = "identifiant"
ROLE_TARGET = "label"
ROLE_LEAK = "fuite (explication du label)"
ROLE_TECH = "technique (split, usabilité)"
ROLE_FEATURE = "variable"
ROLE_KEY_FEATURE = "identifiant et variable (one-hot)"
TECHNICAL_COLUMNS = ["split", "usable", "observed_days"]
# La machine est à la fois clé et variable : one-hot décidé dans le Gold (CHOIX_GOLD #27). Ce n'est pas une fuite
# (connue à t), mais avec 15 machines et peu d'arrêts le modèle peut « apprendre la machine » : surveillé en phase 6.
KEY_AS_FEATURE = ["machine_code"]


# ---------------------------------------------------------------- lecture et version

def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gold_version(project_root: Path = PROJECT_ROOT) -> dict:
    """md5 du fichier lu comparé au pointeur DVC : garantit que le modèle est entraîné sur la version attendue."""
    pointer = yaml.safe_load((project_root / GOLD_POINTER).read_text(encoding="utf-8"))["outs"][0]
    actual = md5_file(project_root / GOLD_FILE)
    return {"file": GOLD_FILE.as_posix(), "md5_dvc": pointer["md5"], "md5_file": actual,
            "same": actual == pointer["md5"], "size": pointer["size"]}


def load_gold(project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """Gold canonique trié par machine puis par instant de prédiction (consigne : « trié par machine puis par temps »)."""
    g = pd.read_parquet(project_root / GOLD_FILE)
    return g.sort_values(["machine_code", "predicted_at"], kind="stable").reset_index(drop=True)


# ---------------------------------------------------------------- colonnes et lignes

def feature_columns() -> list[str]:
    """Variables du modèle = catalogue du Gold (une seule source de vérité, `gold.all_features`)."""
    return gold.all_features()


def column_roles(g: pd.DataFrame) -> pd.DataFrame:
    """Rôle de chaque colonne. Une colonne sans rôle connu serait une erreur (contrôle `unclassified`)."""
    features = set(feature_columns())
    rows = []
    for c in g.columns:
        if c in KEY_AS_FEATURE:
            role = ROLE_KEY_FEATURE
        elif c in gold.KEY_COLUMNS:
            role = ROLE_KEY
        elif c in gold.TARGET_COLUMNS:
            role = ROLE_TARGET
        elif c in gold.LEAKAGE_COLUMNS:
            role = ROLE_LEAK
        elif c in TECHNICAL_COLUMNS:
            role = ROLE_TECH
        elif c in features:
            role = ROLE_FEATURE
        else:
            role = "non classée"
        rows.append({"column": c, "role": role, "dtype": str(g[c].dtype)})
    return pd.DataFrame(rows)


def role_summary(roles: pd.DataFrame) -> pd.DataFrame:
    s = roles.groupby("role", sort=False)["column"].agg(["size", lambda c: ", ".join(c[:6]) + (" …" if len(c) > 6 else "")])
    s.columns = ["colonnes", "exemples"]
    return s.reset_index()


def excluded_rows(g: pd.DataFrame) -> pd.DataFrame:
    """Lignes du Gold qui n'entrent pas dans le modèle, avec leur motif (décidé dans le Gold, phases 2, 4 et 5)."""
    out = g.loc[~g["usable"], "exclusion_reason"].value_counts().rename_axis("motif").reset_index(name="lignes")
    out["part"] = (out["lignes"] / len(g)).round(3)
    return out


def prepare(g: pd.DataFrame) -> dict[str, dict]:
    """{partie: {"X", "y", "meta"}} sur les lignes utilisables du split fourni. `meta` garde clé et explication du
    label (évaluation par arrêt, phase 5) ; elle n'est jamais donnée au modèle."""
    feats = feature_columns()
    kept = g[g["usable"] & g[TARGET].notna()]
    out = {}
    for s in SPLITS:
        p = kept[kept["split"] == s]
        out[s] = {"X": p[feats].copy(),
                  "y": p[TARGET].astype("int8").rename("y"),
                  "meta": p[[*gold.KEY_COLUMNS, *gold.LEAKAGE_COLUMNS]].copy()}
    return out


def split_summary(data: dict) -> pd.DataFrame:
    rows = []
    for s, d in data.items():
        m, y = d["meta"], d["y"]
        rows.append({"partie": s, "lignes": len(y), "positifs": int(y.sum()), "taux": round(float(y.mean()), 4),
                     "arrêts": m.loc[y == 1, "next_stop_incident_id"].nunique(),
                     "machines": m["machine_code"].nunique(),
                     "début": m["predicted_at"].min().date(), "fin": m["predicted_at"].max().date()})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- contrôles

def prepare_checks(g: pd.DataFrame, roles: pd.DataFrame, data: dict, version: dict) -> pd.DataFrame:
    feats = feature_columns()
    forbidden = (set(gold.KEY_COLUMNS) - set(KEY_AS_FEATURE)) | set(gold.TARGET_COLUMNS) | set(gold.LEAKAGE_COLUMNS) | set(TECHNICAL_COLUMNS)
    X = {s: d["X"] for s, d in data.items()}
    M = {s: d["meta"] for s, d in data.items()}
    Y = {s: d["y"] for s, d in data.items()}
    keys = pd.concat([M[s][["machine_code", "day"]] for s in SPLITS])
    stops = {s: set(M[s].loc[Y[s] == 1, "next_stop_incident_id"]) for s in SPLITS}
    order = all(M[a]["predicted_at"].max() + HORIZON <= M[b]["predicted_at"].min()
                for a, b in zip(SPLITS, SPLITS[1:]))
    n_used = sum(len(y) for y in Y.values())
    rows = [
        ("Gold lu = version DVC (md5 du fichier = pointeur)", version["same"], version["md5_file"][:8]),
        ("Toutes les colonnes ont un rôle", (roles["role"] == "non classée").sum() == 0,
         f"{(roles['role'] == 'non classée').sum()} non classée(s)"),
        ("Aucune colonne interdite (clé temporelle, label, fuite, technique) parmi les variables", not (set(feats) & forbidden),
         f"{len(set(feats) & forbidden)} trouvée(s)"),
        ("Toutes les variables existent dans le Gold", set(feats) <= set(g.columns), f"{len(feats)} variables"),
        ("Mêmes colonnes, même ordre dans les 3 parties", all(list(X[s].columns) == feats for s in SPLITS), ""),
        ("Label connu et binaire (0 / 1) sur les lignes retenues",
         all(Y[s].isin([0, 1]).all() for s in SPLITS), ""),
        ("Lignes retenues = lignes utilisables du Gold", n_used == int(g["usable"].sum()),
         f"{n_used} / {int(g['usable'].sum())}"),
        ("Split fourni respecté : train < valid < test, fenêtre de label (7 j) sans chevauchement", order, ""),
        ("Aucune ligne (machine, jour) dans deux parties", not keys.duplicated().any(), ""),
        ("Chaque arrêt dans une seule partie",
         not (stops["train"] & stops["valid"] or stops["train"] & stops["test"] or stops["valid"] & stops["test"]),
         " / ".join(f"{s} {len(stops[s])}" for s in SPLITS)),
        ("Au moins un positif dans chaque partie", all(Y[s].sum() > 0 for s in SPLITS), ""),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


# ---------------------------------------------------------------- phase 1

def run_prepare(project_root: Path = PROJECT_ROOT) -> dict:
    """Phase 1 : lecture, version, rôles des colonnes, lignes retenues, X / y par partie, contrôles."""
    version = gold_version(project_root)
    g = load_gold(project_root)
    roles = column_roles(g)
    data = prepare(g)
    chk = prepare_checks(g, roles, data, version)
    return {"version": version, "gold_shape": g.shape, "roles": roles, "role_summary": role_summary(roles),
            "excluded": excluded_rows(g), "data": data, "split_summary": split_summary(data), "checks": chk,
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}
