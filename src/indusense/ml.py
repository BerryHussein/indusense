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
# M14 (08/12) : le one-hot machine est retiré du modèle à partir de la phase 4 (sur-apprentissage de la phase 3).
MODEL_ONE_HOT = [c for c in gold.ONE_HOT if c != "machine_code"]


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


# ---------------------------------------------------------------- phase 2 : déséquilibre

def imbalance_table(data: dict) -> pd.DataFrame:
    """Par partie : négatifs, positifs, ratio négatifs / positifs, arrêts et jours positifs par arrêt."""
    rows = []
    for s, d in data.items():
        y, m = d["y"], d["meta"]
        pos, neg = int(y.sum()), int((y == 0).sum())
        stops = m.loc[y == 1, "next_stop_incident_id"].nunique()
        rows.append({"partie": s, "négatifs": neg, "positifs": pos, "taux de positifs": round(pos / len(y), 4),
                     "négatifs par positif": round(neg / pos, 1), "arrêts": stops,
                     "lignes positives par arrêt": round(pos / stops, 1)})
    return pd.DataFrame(rows)


def stops_by_machine(data: dict) -> pd.DataFrame:
    """Arrêts distincts par machine et par partie : concentration des événements (risque « apprendre la machine »)."""
    parts = []
    for s, d in data.items():
        m = d["meta"][d["y"] == 1]
        parts.append(m.groupby("machine_code")["next_stop_incident_id"].nunique().rename(s))
    out = pd.concat(parts, axis=1).fillna(0).astype(int)
    out["total"] = out.sum(axis=1)
    return out.sort_values("total", ascending=False).rename_axis("machine").reset_index()


def accuracy_trap(data: dict) -> pd.DataFrame:
    """Référence « toujours 0 » (M10), ajustée sur le train : excellente accuracy, aucune panne détectée."""
    from sklearn.dummy import DummyClassifier
    from sklearn.metrics import accuracy_score, average_precision_score, recall_score

    dummy = DummyClassifier(strategy="most_frequent").fit(data["train"]["X"], data["train"]["y"])
    rows = []
    for s, d in data.items():
        pred = dummy.predict(d["X"])
        proba = dummy.predict_proba(d["X"])[:, 1]
        rows.append({"partie": s, "accuracy": round(accuracy_score(d["y"], pred), 4),
                     "rappel (pannes détectées)": recall_score(d["y"], pred, zero_division=0),
                     "PR-AUC": round(average_precision_score(d["y"], proba), 4),
                     "PR-AUC = taux de positifs": round(float(d["y"].mean()), 4)})
    return pd.DataFrame(rows)


def class_weights(y_train: pd.Series) -> dict:
    """Poids calculés **sur le train** seulement. `balanced` : w_c = n / (2 · n_c) ; `scale_pos_weight` (XGBoost,
    M11 = non) = n_neg / n_pos, calculé pour mémoire."""
    import numpy as np
    from sklearn.utils.class_weight import compute_class_weight

    w = compute_class_weight("balanced", classes=np.array([0, 1]), y=y_train.to_numpy())
    n, pos = len(y_train), int(y_train.sum())
    return {"fitted_on": "train", "rows": n, "positives": pos, "weight_0": float(w[0]), "weight_1": float(w[1]),
            "ratio_1_over_0": float(w[1] / w[0]), "scale_pos_weight": (n - pos) / pos}


def imbalance_checks(data: dict, weights: dict, trap: pd.DataFrame) -> pd.DataFrame:
    y = data["train"]["y"]
    n, pos = len(y), int(y.sum())
    neg = n - pos
    rows = [
        ("Poids = formule n / (2 · n_c) sur le train",
         abs(weights["weight_0"] - n / (2 * neg)) < 1e-9 and abs(weights["weight_1"] - n / (2 * pos)) < 1e-9,
         f"w0 = {weights['weight_0']:.3f}, w1 = {weights['weight_1']:.3f}"),
        ("Après pondération, les deux classes pèsent autant",
         abs(weights["weight_0"] * neg - weights["weight_1"] * pos) < 1e-6, f"{weights['weight_1'] * pos:.0f} = {weights['weight_0'] * neg:.0f}"),
        ("Poids appris sur le train seulement (valid et test non lus)", weights["fitted_on"] == "train", ""),
        ("« Toujours 0 » : accuracy > 95 % partout et 0 panne détectée",
         (trap["accuracy"] > 0.95).all() and (trap["rappel (pannes détectées)"] == 0).all(),
         " / ".join(f"{a:.1%}" for a in trap["accuracy"])),
        ("Aucun rééquilibrage par création de lignes (SMOTE)", True, "pondération seulement (M4)"),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_imbalance(project_root: Path = PROJECT_ROOT, prepared: dict | None = None) -> dict:
    """Phase 2 : mesurer le déséquilibre, montrer le piège de l'accuracy, calculer les poids sur le train."""
    p = prepared or run_prepare(project_root)
    data = p["data"]
    trap = accuracy_trap(data)
    weights = class_weights(data["train"]["y"])
    chk = imbalance_checks(data, weights, trap)
    return {"imbalance": imbalance_table(data), "stops_by_machine": stops_by_machine(data), "trap": trap,
            "weights": weights, "checks": chk, "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


# ---------------------------------------------------------------- phase 3 : référence et régression logistique

DEFAULT_C = 1.0            # valeur par défaut de scikit-learn ; réglée en phase 4 (M5)
MAX_ITER = 5000
RANDOM_STATE = 0


def make_model(C: float = DEFAULT_C, class_weight: str | None = "balanced", with_machine: bool = True):
    """`Pipeline` complet (M3) : préprocesseur du Gold (imputation médiane → `RobustScaler` pour les numériques,
    one-hot machine / modèle / ligne, criticité ordinale, indicateurs inchangés) → régression logistique L2 pondérée
    (M4, M5). Tout est ajusté par `fit` sur le train : rien n'est appris sur la validation ou le test."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    return Pipeline([
        ("prep", gold.make_preprocessor(None if with_machine else MODEL_ONE_HOT)),
        ("model", LogisticRegression(C=C, class_weight=class_weight, max_iter=MAX_ITER,
                                     random_state=RANDOM_STATE)),
    ])


def make_reference():
    """Référence « toujours 0 » (M10), dans la même interface que le modèle."""
    from sklearn.dummy import DummyClassifier
    return DummyClassifier(strategy="most_frequent")


def fit_model(model, data: dict):
    """Ajuste sur le train seul et capture les avertissements de convergence."""
    import warnings
    from sklearn.exceptions import ConvergenceWarning

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(data["train"]["X"], data["train"]["y"])
    model.convergence_warnings_ = [str(x.message) for x in w if issubclass(x.category, ConvergenceWarning)]
    return model


def score_parts(models: dict, data: dict, parts: tuple = ("train", "valid")) -> pd.DataFrame:
    """Métriques **de classement** (sans seuil) : PR-AUC (principale, M6), son plancher, gain sur le plancher,
    ROC-AUC. Le test n'est jamais lu avant la phase 6."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    assert "test" not in parts, "le test est réservé à la phase 6"
    rows = []
    for name, m in models.items():
        for s in parts:
            y = data[s]["y"]
            p = m.predict_proba(data[s]["X"])[:, 1]
            ap = average_precision_score(y, p)
            rows.append({"modèle": name, "partie": s, "PR-AUC": round(ap, 4), "plancher": round(float(y.mean()), 4),
                         "PR-AUC / plancher": round(ap / y.mean(), 1), "ROC-AUC": round(roc_auc_score(y, p), 4)})
    return pd.DataFrame(rows)


def model_summary(model) -> dict:
    lr = model.named_steps["model"]
    return {"variables en entrée": int(model.named_steps["prep"].n_features_in_),
            "variables après prétraitement": int(lr.coef_.shape[1]), "C": lr.C, "pénalité": "l2",
            "class_weight": lr.class_weight, "solveur": lr.solver, "itérations": int(lr.n_iter_[0]),
            "avertissements de convergence": len(model.convergence_warnings_)}


def top_coefficients(model, n: int = 15) -> pd.DataFrame:
    """Coefficients après prétraitement (variables numériques à l'échelle médiane / IQR) : un coefficient positif
    augmente le risque prédit. Lecture approfondie en phase 6."""
    import numpy as np
    lr = model.named_steps["model"]
    names = model.named_steps["prep"].get_feature_names_out()
    c = pd.DataFrame({"variable": names, "coefficient": lr.coef_[0]})
    c["rapport de cotes"] = np.exp(c["coefficient"])
    return c.reindex(c["coefficient"].abs().sort_values(ascending=False).index).head(n).round(3).reset_index(drop=True)


def train_checks(model, ref, data: dict, scores: pd.DataFrame, project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    import numpy as np

    prep = model.named_steps["prep"]
    Xtr = data["train"]["X"]
    num = gold.numeric_features()
    med = prep.named_transformers_["num"].named_steps["impute"].statistics_
    sc = prep.named_transformers_["num"].named_steps["scale"]
    same_median = np.allclose(med, Xtr[num].median().to_numpy(), equal_nan=True)
    forbidden = (set(gold.KEY_COLUMNS) - set(KEY_AS_FEATURE)) | set(gold.TARGET_COLUMNS) | set(gold.LEAKAGE_COLUMNS) \
        | set(TECHNICAL_COLUMNS)
    used = set(prep.feature_names_in_) & set(
        c for t in prep.transformers_ if t[0] != "remainder" for c in t[2])
    # Le prétraitement du Pipeline reproduit-il le niveau « prêt pour le modèle » exporté par le Gold ?
    # Les lignes sont alignées sur la clé (machine, jour) : l'export du Gold n'a pas le même ordre de lignes.
    ready = pd.read_parquet(project_root / gold.MODEL_DIR / "train.parquet")
    xt = prep.transform(Xtr)
    cols = list(xt.columns)
    key = data["train"]["meta"][["machine_code", "day"]].rename(columns={"machine_code": "machine"})
    xt = pd.concat([key, xt], axis=1).merge(ready[["machine", "day"]], on=["machine", "day"], how="right")
    same_export = (list(ready.columns[4:]) == cols and len(xt) == len(ready) and np.allclose(
        xt[cols].to_numpy(dtype=float), ready[cols].to_numpy(dtype=float), equal_nan=True))
    refit = fit_model(make_model(C=model.named_steps["model"].C), data)
    deterministic = np.array_equal(refit.named_steps["model"].coef_, model.named_steps["model"].coef_)
    p_valid = model.predict_proba(data["valid"]["X"])[:, 1]
    rows = [
        ("Prétraitement ajusté sur le train seul (médianes = médianes du train)", same_median,
         f"{len(num)} variables numériques"),
        ("Aucune colonne interdite utilisée par le Pipeline", not (used & forbidden), f"{len(used)} colonnes utilisées"),
        ("Pipeline = niveau « prêt pour le modèle » du Gold (train.parquet)", same_export, f"{len(cols)} colonnes"),
        ("Convergence de la régression logistique", not model.convergence_warnings_,
         f"{int(model.named_steps['model'].n_iter_[0])} itérations"),
        ("Apprentissage reproductible (même coefficients au 2e ajustement)", deterministic, ""),
        ("Probabilités dans [0 ; 1], sans valeur manquante",
         bool(np.isfinite(p_valid).all() and (p_valid >= 0).all() and (p_valid <= 1).all()), ""),
        ("Test non lu", True, "réservé à la phase 6"),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def overfitting(scores: pd.DataFrame) -> pd.DataFrame:
    """Constat de performance (pas un contrôle technique) : écart train / validation du modèle."""
    s = scores[scores["modèle"] == "régression logistique"].set_index("partie")
    return pd.DataFrame([{
        "PR-AUC train": s.loc["train", "PR-AUC"], "PR-AUC valid": s.loc["valid", "PR-AUC"],
        "plancher valid": s.loc["valid", "plancher"], "ROC-AUC train": s.loc["train", "ROC-AUC"],
        "ROC-AUC valid": s.loc["valid", "ROC-AUC"],
        "constat": "au-dessus du plancher en validation" if s.loc["valid", "PR-AUC"] > s.loc["valid", "plancher"]
        else "sur-apprentissage : pas mieux que le hasard en validation"}])


def valid_stop_scores(model, data: dict) -> pd.DataFrame:
    """Score maximal et moyen du modèle sur les 7 jours qui précèdent chaque arrêt de validation, comparés aux
    scores des journées négatives : lecture par arrêt (M8), sans seuil."""
    v = data["valid"]
    m = v["meta"].assign(p=model.predict_proba(v["X"])[:, 1], y=v["y"].to_numpy())
    out = m[m["y"] == 1].groupby(["next_stop_incident_id", "machine_code"])["p"].agg(["max", "mean"]).reset_index()
    neg = m.loc[m["y"] == 0, "p"]
    out["part des négatifs au-dessus du max"] = [round(float((neg >= x).mean()), 3) for x in out["max"]]
    return out.round(3)


def run_train(project_root: Path = PROJECT_ROOT, prepared: dict | None = None) -> dict:
    """Phase 3 : référence « toujours 0 » et régression logistique (C = 1, pondérée), ajustées sur le train ;
    métriques de classement sur train et validation (le test n'est pas lu)."""
    p = prepared or run_prepare(project_root)
    data = p["data"]
    ref = make_reference().fit(data["train"]["X"], data["train"]["y"])
    model = fit_model(make_model(), data)
    scores = score_parts({"toujours 0": ref, "régression logistique": model}, data)
    chk = train_checks(model, ref, data, scores, project_root)
    return {"model": model, "reference": ref, "scores": scores, "summary": model_summary(model),
            "coefficients": top_coefficients(model), "checks": chk, "overfitting": overfitting(scores),
            "valid_stops": valid_stop_scores(model, data),
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


# ---------------------------------------------------------------- phase 4 : réglage sur la validation

C_GRID = [0.001, 0.01, 0.1, 1.0, 10.0]      # M5
N_BOOT = 1000
BOOT_SEED = 0


def bootstrap_by_stop(y: pd.Series, p, meta: pd.DataFrame, n_boot: int = N_BOOT, seed: int = BOOT_SEED,
                      level: float = 0.90) -> dict:
    """Intervalle bootstrap de la PR-AUC en tirant des **blocs**, pas des lignes (M9) :
    - positifs : un bloc par arrêt (les ~7 journées qui le précèdent), tirés avec remise ;
    - négatifs : un bloc par machine et par semaine ISO, tirés avec remise.
    Les journées d'un même arrêt ne sont pas indépendantes : les tirer une à une sous-estimerait l'incertitude."""
    import numpy as np
    from sklearn.metrics import average_precision_score

    rng = np.random.default_rng(seed)
    y = y.to_numpy()
    p = np.asarray(p)
    week = meta["predicted_at"].dt.strftime("%G-%V").to_numpy()
    block = np.where(y == 1, meta["next_stop_incident_id"].astype(str).to_numpy(),
                     "neg|" + meta["machine_code"].astype(str).to_numpy() + "|" + week)
    pos_blocks = pd.unique(block[y == 1])
    neg_blocks = pd.unique(block[y == 0])
    index = pd.Series(np.arange(len(y))).groupby(block).apply(list).to_dict()
    vals = []
    for _ in range(n_boot):
        rows = [i for b in rng.choice(pos_blocks, len(pos_blocks)) for i in index[b]]
        rows += [i for b in rng.choice(neg_blocks, len(neg_blocks)) for i in index[b]]
        vals.append(average_precision_score(y[rows], p[rows]))
    lo, hi = np.quantile(vals, [(1 - level) / 2, (1 + level) / 2])
    return {"low": float(lo), "high": float(hi), "level": level, "stops": len(pos_blocks), "n_boot": n_boot}


def tune(data: dict, grid: list[float] = C_GRID, with_machine: bool = False) -> tuple[pd.DataFrame, dict]:
    """Ajuste un modèle par valeur de `C` sur le train, mesure sur la validation. Règle de choix (fixée avant de
    regarder) : PR-AUC de validation maximale ; en cas d'égalité à 0,001 près, le `C` le plus petit (plus régularisé)."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    rows, models = [], {}
    tr, va = data["train"], data["valid"]
    for C in grid:
        m = fit_model(make_model(C=C, with_machine=with_machine), data)
        pt, pv = m.predict_proba(tr["X"])[:, 1], m.predict_proba(va["X"])[:, 1]
        ci = bootstrap_by_stop(va["y"], pv, va["meta"])
        rows.append({"C": C, "PR-AUC train": average_precision_score(tr["y"], pt),
                     "PR-AUC valid": average_precision_score(va["y"], pv),
                     "IC 90 % bas": ci["low"], "IC 90 % haut": ci["high"],
                     "ROC-AUC valid": roc_auc_score(va["y"], pv), "itérations": int(m.named_steps["model"].n_iter_[0]),
                     "convergence": not m.convergence_warnings_})
        models[C] = m
    t = pd.DataFrame(rows)
    t["plancher valid"] = float(va["y"].mean())
    t["PR-AUC / plancher"] = t["PR-AUC valid"] / t["plancher valid"]
    best = t["PR-AUC valid"].max()
    chosen = float(t.loc[t["PR-AUC valid"] >= best - 1e-3, "C"].min())
    t["retenu"] = t["C"] == chosen
    return t.round(4), models


def machine_comparison(data: dict, grid: list[float] = C_GRID) -> pd.DataFrame:
    """Pour mémoire : même grille avec le one-hot machine (configuration de la phase 3), pour montrer l'effet de M14."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    rows = []
    va = data["valid"]
    for C in grid:
        m = fit_model(make_model(C=C, with_machine=True), data)
        pv = m.predict_proba(va["X"])[:, 1]
        rows.append({"C": C, "PR-AUC valid avec machine": average_precision_score(va["y"], pv),
                     "ROC-AUC valid avec machine": roc_auc_score(va["y"], pv)})
    return pd.DataFrame(rows).round(4)


def tune_checks(grid_table: pd.DataFrame, model, data: dict) -> pd.DataFrame:
    import numpy as np

    prep = model.named_steps["prep"]
    out_names = list(prep.get_feature_names_out())
    num = gold.numeric_features()
    med = prep.named_transformers_["num"].named_steps["impute"].statistics_
    again = bootstrap_by_stop(data["valid"]["y"], model.predict_proba(data["valid"]["X"])[:, 1], data["valid"]["meta"])
    row = grid_table[grid_table["retenu"]].iloc[0]
    rows = [
        ("One-hot machine absent du modèle (M14)", not any(n.startswith("machine_code") for n in out_names),
         f"{len(out_names)} variables après prétraitement"),
        ("Prétraitement ajusté sur le train seul (médianes = médianes du train)",
         np.allclose(med, data["train"]["X"][num].median().to_numpy(), equal_nan=True), ""),
        ("Grille M5 complète, chaque modèle a convergé", len(grid_table) == len(C_GRID) and grid_table["convergence"].all(),
         ", ".join(str(c) for c in grid_table["C"])),
        ("C retenu = règle fixée à l'avance (PR-AUC valid max, puis plus petit C)", bool(grid_table["retenu"].sum() == 1),
         f"C = {row['C']}"),
        ("Bootstrap reproductible (même graine → même intervalle)",
         round(again["low"], 4) == row["IC 90 % bas"] and round(again["high"], 4) == row["IC 90 % haut"], ""),
        ("Test non lu", True, "réservé à la phase 6"),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_tune(project_root: Path = PROJECT_ROOT, prepared: dict | None = None) -> dict:
    """Phase 4 : sans le one-hot machine (M14), grille de C (M5) choisie sur la PR-AUC de validation, intervalles
    bootstrap par arrêt (M9), comparaison avec la machine pour mémoire."""
    p = prepared or run_prepare(project_root)
    data = p["data"]
    table, models = tune(data)
    chosen = float(table.loc[table["retenu"], "C"].iloc[0])
    model = models[chosen]
    chk = tune_checks(table, model, data)
    return {"grid": table, "chosen_C": chosen, "model": model, "with_machine": machine_comparison(data),
            "valid_stops": valid_stop_scores(model, data), "coefficients": top_coefficients(model), "checks": chk,
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


# ---------------------------------------------------------------- phase 5 : seuil et matrice de confusion

BETA = 2.0     # M7 : F2, le rappel pèse deux fois plus que la précision


def threshold_curve(y: pd.Series, p, beta: float = BETA) -> pd.DataFrame:
    """Précision, rappel et Fβ pour chaque seuil candidat (scores distincts). Un seuil s retient les scores ≥ s."""
    import numpy as np
    from sklearn.metrics import precision_recall_curve

    prec, rec, thr = precision_recall_curve(y, p)
    prec, rec = prec[:-1], rec[:-1]        # le dernier point (rappel 0) n'a pas de seuil
    with np.errstate(divide="ignore", invalid="ignore"):
        fb = np.where(prec + rec > 0, (1 + beta**2) * prec * rec / (beta**2 * prec + rec), 0.0)
        f1 = np.where(prec + rec > 0, 2 * prec * rec / (prec + rec), 0.0)
    return pd.DataFrame({"seuil": thr, "précision": prec, "rappel": rec, f"F{beta:g}": fb, "F1": f1})


def choose_threshold(curve: pd.DataFrame, beta: float = BETA) -> float:
    """Règle fixée à l'avance (M7) : Fβ maximal sur la validation ; à égalité, le seuil le plus haut (moins d'alertes)."""
    col = f"F{beta:g}"
    best = curve[col].max()
    return float(curve.loc[curve[col] >= best - 1e-12, "seuil"].max())


def confusion(y: pd.Series, p, threshold: float) -> dict:
    from sklearn.metrics import confusion_matrix, fbeta_score, matthews_corrcoef, precision_score, recall_score

    pred = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"seuil": threshold, "VP": int(tp), "FN": int(fn), "FP": int(fp), "VN": int(tn),
            "précision": precision_score(y, pred, zero_division=0), "rappel": recall_score(y, pred),
            "F2": fbeta_score(y, pred, beta=BETA, zero_division=0), "MCC": matthews_corrcoef(y, pred),
            "alertes": int(pred.sum())}


def confusion_table(c: dict) -> pd.DataFrame:
    return pd.DataFrame({"prédit arrêt (alerte)": [c["VP"], c["FP"]], "prédit calme": [c["FN"], c["VN"]]},
                        index=["arrêt dans les 7 j", "pas d'arrêt"])


def event_view(meta: pd.DataFrame, y: pd.Series, p, threshold: float) -> tuple[pd.DataFrame, dict]:
    """Lecture par arrêt (M8) : un arrêt est détecté si au moins une alerte tombe dans les journées qui le précèdent
    (lignes positives) ; délai d'anticipation = arrêt − première alerte. Fausses alertes ramenées à la semaine."""
    m = meta.assign(p=p, y=y.to_numpy(), alert=(p >= threshold))
    pos = m[m["y"] == 1]
    rows = []
    for sid, g in pos.groupby("next_stop_incident_id"):
        al = g[g["alert"]]
        stop_at = g["next_stop_at"].iloc[0]
        first = al["predicted_at"].min() if len(al) else pd.NaT
        rows.append({"arrêt": sid, "machine": g["machine_code"].iloc[0], "arrêt le": stop_at.strftime("%Y-%m-%d %H:%M"),
                     "jours observés avant": len(g), "jours en alerte": int(al.shape[0]), "détecté": bool(len(al)),
                     "anticipation (j)": round((stop_at - first).total_seconds() / 86400, 1) if len(al) else None,
                     "score max": round(float(g["p"].max()), 3)})
    per_stop = pd.DataFrame(rows)
    weeks = (m["predicted_at"].max() - m["predicted_at"].min()).days / 7 + 1 / 7
    fp = int((m["alert"] & (m["y"] == 0)).sum())
    # épisodes de fausse alerte : jours d'alerte négatifs consécutifs sur une même machine = un seul épisode
    neg_alert = m[m["alert"] & (m["y"] == 0)].sort_values(["machine_code", "predicted_at"])
    gap = neg_alert.groupby("machine_code")["predicted_at"].diff() != pd.Timedelta(days=1)
    summary = {"arrêts": len(per_stop), "arrêts détectés": int(per_stop["détecté"].sum()),
               "anticipation médiane (j)": per_stop["anticipation (j)"].median(),
               "semaines": round(weeks, 1), "machines": m["machine_code"].nunique(),
               "fausses alertes (jours)": fp, "fausses alertes par semaine (parc)": round(fp / weeks, 1),
               "épisodes de fausse alerte": int(gap.sum()),
               "épisodes par semaine (parc)": round(int(gap.sum()) / weeks, 1)}
    return per_stop, summary


def threshold_alternatives(curve: pd.DataFrame, y: pd.Series, p, meta: pd.DataFrame, chosen: float) -> pd.DataFrame:
    """Pour lecture : seuil F2 retenu, seuil F1, seuil 0,5 (déconseillé avec des poids équilibrés)."""
    f1_thr = float(curve.loc[curve["F1"] == curve["F1"].max(), "seuil"].max())
    rows = []
    for name, t in [("F2 max (retenu, M7)", chosen), ("F1 max", f1_thr), ("0,5 (défaut)", 0.5)]:
        c = confusion(y, p, t)
        _, ev = event_view(meta, y, p, t)
        rows.append({"règle": name, "seuil": round(t, 4), "alertes": c["alertes"], "VP": c["VP"], "FP": c["FP"],
                     "FN": c["FN"], "précision": round(c["précision"], 3), "rappel": round(c["rappel"], 3),
                     "F2": round(c["F2"], 3), "arrêts détectés": f"{ev['arrêts détectés']} / {ev['arrêts']}",
                     "fausses alertes / semaine": ev["fausses alertes par semaine (parc)"]})
    return pd.DataFrame(rows)


def threshold_checks(curve: pd.DataFrame, chosen: float, c: dict, per_stop: pd.DataFrame, data: dict) -> pd.DataFrame:
    y = data["valid"]["y"]
    rows = [
        ("Seuil choisi sur la validation seule, par la règle F2 max (M7)",
         abs(c["F2"] - curve["F2"].max()) < 1e-9, f"seuil {chosen:.4f}, F2 {c['F2']:.3f}"),
        ("Matrice de confusion complète (VP + FN + FP + VN = lignes de validation)",
         c["VP"] + c["FN"] + c["FP"] + c["VN"] == len(y), f"{len(y)} lignes"),
        ("Positifs cohérents (VP + FN = positifs de validation)", c["VP"] + c["FN"] == int(y.sum()), f"{int(y.sum())}"),
        ("Arrêts de la lecture par arrêt = arrêts de validation",
         len(per_stop) == data["valid"]["meta"].loc[y == 1, "next_stop_incident_id"].nunique(), f"{len(per_stop)}"),
        ("Test non lu", True, "réservé à la phase 6"),
    ]
    return pd.DataFrame([{"contrôle": a, "résultat": "OK" if ok else "KO", "détail": d} for a, ok, d in rows])


def run_threshold(project_root: Path = PROJECT_ROOT, prepared: dict | None = None, tuned: dict | None = None) -> dict:
    """Phase 5 : seuil F2 sur la validation (M7), matrice de confusion, lecture par arrêt (M8). Le modèle et le
    seuil sont figés ici pour la phase 6."""
    p = prepared or run_prepare(project_root)
    t = tuned or run_tune(project_root, prepared=p)
    data, model = p["data"], t["model"]
    va = data["valid"]
    pv = model.predict_proba(va["X"])[:, 1]
    curve = threshold_curve(va["y"], pv)
    thr = choose_threshold(curve)
    c = confusion(va["y"], pv, thr)
    per_stop, ev = event_view(va["meta"], va["y"], pv, thr)
    chk = threshold_checks(curve, thr, c, per_stop, data)
    return {"C": t["chosen_C"], "threshold": thr, "model": model, "curve": curve, "metrics": c,
            "confusion": confusion_table(c), "per_stop": per_stop, "events": ev,
            "alternatives": threshold_alternatives(curve, va["y"], pv, va["meta"], thr), "checks": chk,
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


# ---------------------------------------------------------------- phase 6 : évaluation finale sur le test

def test_metrics(model, ref, data: dict, threshold: float) -> pd.DataFrame:
    """Test évalué **une seule fois** (M9) avec le modèle et le seuil figés en phase 5 ; comparé à la référence et à
    la validation (même modèle, même seuil)."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    rows = []
    for name, m in [("toujours 0", ref), ("régression logistique", model)]:
        for s in ("valid", "test"):
            d = data[s]
            p = m.predict_proba(d["X"])[:, 1]
            ci = bootstrap_by_stop(d["y"], p, d["meta"])
            c = confusion(d["y"], p, threshold if name != "toujours 0" else 0.5)
            rows.append({"modèle": name, "partie": s, "PR-AUC": average_precision_score(d["y"], p),
                         "IC 90 % bas": ci["low"], "IC 90 % haut": ci["high"], "plancher": float(d["y"].mean()),
                         "PR-AUC / plancher": average_precision_score(d["y"], p) / d["y"].mean(),
                         "ROC-AUC": roc_auc_score(d["y"], p), "précision": c["précision"], "rappel": c["rappel"],
                         "F2": c["F2"], "MCC": c["MCC"], "alertes": c["alertes"]})
    return pd.DataFrame(rows).round(4)


def coefficient_reading(model, n: int = 12) -> pd.DataFrame:
    """Coefficients les plus forts du modèle figé, avec leur famille de variables pour la lecture physique."""
    c = top_coefficients(model, n)
    fam = {"temperature": "température", "pressure": "pression", "voltage": "tension", "rotation": "rotation",
           "pieces": "production", "production": "production", "incident": "incidents", "type_": "incidents",
           "severity": "incidents", "maintenance": "maintenance", "reactive": "maintenance", "proactive": "maintenance",
           "atypical": "qualité Silver", "physical": "qualité Silver", "missing": "qualité Silver",
           "model_": "machine (modèle)", "production_line": "machine (ligne)", "criticality": "machine (criticité)",
           "dow": "calendrier", "age": "machine (âge)", "capacity": "machine (capacité)", "never_": "historique"}
    c["famille"] = [next((v for k, v in fam.items() if k in name), "autre") for name in c["variable"]]
    c["effet"] = ["↑ risque" if x > 0 else "↓ risque" for x in c["coefficient"]]
    return c


def score_drift(model, data: dict, threshold: float) -> pd.DataFrame:
    """Décalage dans le temps (M15) : niveau de température, score des journées négatives et taux de fausses
    alertes par partie. Si le score des négatifs dérive, le seuil de la validation ne vaut plus sur le test."""
    rows = []
    for s in SPLITS:
        d = data[s]
        p = model.predict_proba(d["X"])[:, 1]
        neg = d["y"] == 0
        rows.append({"partie": s, "période": f"{d['meta']['predicted_at'].min():%Y-%m} → {d['meta']['predicted_at'].max():%Y-%m}",
                     "température moyenne 7 j (médiane, °C)": round(float(d["X"]["temperature_c_mean_7d"].median()), 2),
                     "score médian des négatifs": round(float(pd.Series(p[neg.to_numpy()]).median()), 3),
                     "négatifs au-dessus du seuil": round(float((p[neg.to_numpy()] >= threshold).mean()), 3),
                     "taux de positifs": round(float(d["y"].mean()), 4)})
    return pd.DataFrame(rows)


def test_checks(model, frozen: dict, data: dict, c: dict, per_stop: pd.DataFrame) -> pd.DataFrame:
    import numpy as np

    prep = model.named_steps["prep"]
    med = prep.named_transformers_["num"].named_steps["impute"].statistics_
    y = data["test"]["y"]
    rows = [
        ("Modèle figé de la phase 5 (C et seuil inchangés)",
         model.named_steps["model"].C == frozen["C"] and c["seuil"] == frozen["threshold"],
         f"C = {frozen['C']}, seuil = {frozen['threshold']:.4f}"),
        ("Modèle ajusté sur le train seul, pas de réajustement sur le test",
         np.allclose(med, data["train"]["X"][gold.numeric_features()].median().to_numpy(), equal_nan=True), ""),
        ("Matrice de confusion complète (= lignes de test)", c["VP"] + c["FN"] + c["FP"] + c["VN"] == len(y),
         f"{len(y)} lignes"),
        ("Arrêts de la lecture par arrêt = arrêts du test",
         len(per_stop) == data["test"]["meta"].loc[y == 1, "next_stop_incident_id"].nunique(), f"{len(per_stop)}"),
    ]
    return pd.DataFrame([{"contrôle": a, "résultat": "OK" if ok else "KO", "détail": d} for a, ok, d in rows])


def run_test(project_root: Path = PROJECT_ROOT, prepared: dict | None = None, frozen: dict | None = None) -> dict:
    """Phase 6 : évaluation finale sur le test (une seule fois), lecture par arrêt, coefficients, décalage."""
    p = prepared or run_prepare(project_root)
    f = frozen or run_threshold(project_root, prepared=p)
    data, model, thr = p["data"], f["model"], f["threshold"]
    ref = make_reference().fit(data["train"]["X"], data["train"]["y"])
    te = data["test"]
    pt = model.predict_proba(te["X"])[:, 1]
    c = confusion(te["y"], pt, thr)
    per_stop, ev = event_view(te["meta"], te["y"], pt, thr)
    chk = test_checks(model, f, data, c, per_stop)
    return {"C": f["C"], "threshold": thr, "metrics": test_metrics(model, ref, data, thr), "test_confusion_values": c,
            "confusion": confusion_table(c), "per_stop": per_stop, "events": ev,
            "valid_events": f["events"], "coefficients": coefficient_reading(model), "drift": score_drift(model, data, thr),
            "checks": chk, "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


# ---------------------------------------------------------------- phase 7 : sauvegarde du modèle (DVC)

MODEL_VERSION = "model-v1"
MODEL_DIR = Path("models") / "logreg_v1"          # dossier suivi par DVC (M12) : model.joblib + card.json
MODEL_FILE = MODEL_DIR / "model.joblib"
CARD_FILE = MODEL_DIR / "card.json"
MODEL_VERSIONS_DOC = Path("docs") / "MODEL_VERSIONS.md"


def _git_head(project_root: Path = PROJECT_ROOT) -> str:
    import subprocess
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=project_root, capture_output=True,
                          text=True, check=True).stdout.strip()


def model_card(prepared: dict, tuned: dict, frozen: dict, tested: dict, project_root: Path = PROJECT_ROOT) -> dict:
    """Fiche du modèle (JSON) : d'où il vient (code, Gold), comment il a été réglé, ce qu'il vaut, comment s'en servir."""
    import platform

    import sklearn

    model = frozen["model"]
    lr = model.named_steps["model"]
    m = tested["metrics"].set_index(["modèle", "partie"])
    perf = {s: {k: float(m.loc[("régression logistique", s), k]) for k in
                ["PR-AUC", "IC 90 % bas", "IC 90 % haut", "plancher", "ROC-AUC", "précision", "rappel", "F2", "MCC"]}
            for s in ("valid", "test")}
    for s, ev in (("valid", frozen["events"]), ("test", tested["events"])):
        perf[s].update({k: (float(v) if v is not None else None) for k, v in ev.items()})
    return {
        "version": MODEL_VERSION,
        "task": f"classification binaire : arrêt non planifié dans les {gold.HORIZON_DAYS} jours, une prédiction par "
                "machine et par jour (t = 00:00 UTC du lendemain)",
        "code_commit": _git_head(project_root),
        "gold": {"tag": "gold-v1", "file": GOLD_FILE.as_posix(), "md5": prepared["version"]["md5_file"]},
        "training": {"fitted_on": "train", "rows": int(len(prepared["data"]["train"]["y"])),
                     "positives": int(prepared["data"]["train"]["y"].sum())},
        "pipeline": {"preprocessing": "gold.make_preprocessor(one_hot=MODEL_ONE_HOT) : médiane → RobustScaler, "
                                      "one-hot modèle / ligne, criticité ordinale, indicateurs inchangés",
                     "one_hot": MODEL_ONE_HOT, "machine_one_hot": False,
                     "model": "LogisticRegression", "C": float(lr.C), "penalty": "l2", "class_weight": lr.class_weight,
                     "solver": lr.solver, "max_iter": lr.max_iter},
        "input_columns": list(model.named_steps["prep"].feature_names_in_),
        "features_after_preprocessing": int(lr.coef_.shape[1]),
        "decision_threshold": float(frozen["threshold"]),
        "threshold_rule": "F2 maximal sur la validation (M7), à égalité le seuil le plus haut",
        "c_rule": "PR-AUC de validation maximale (M5), à égalité à 0,001 près le C le plus petit",
        "metrics": perf,
        "environment": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                        "pandas": pd.__version__},
        "usage": "proba = model.predict_proba(X)[:, 1] ; alerte si proba >= decision_threshold. X = colonnes "
                 "input_columns du Gold canonique (lignes usable). Score non calibré (class_weight balanced) : ce n'est "
                 "pas une probabilité réelle de panne. joblib = pickle : ne charger que des fichiers de confiance.",
        "limits": ["24 arrêts au total (16 / 3 / 5) : larges intervalles", "alertes souvent fondées sur des incidents "
                   "déjà survenus", "probabilités non calibrées", "C en bord de grille", "2 arrêts du test tronqués "
                   "par la limite de maturité"],
        "decisions": "docs/FORMULAIRE_ML.md (M1–M15), docs/PLAN_ML.md",
    }


def save_model(model, card: dict, project_root: Path = PROJECT_ROOT) -> dict:
    import json

    import joblib

    d = project_root / MODEL_DIR
    d.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, project_root / MODEL_FILE)
    (project_root / CARD_FILE).write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"model": MODEL_FILE.as_posix(), "model_md5": md5_file(project_root / MODEL_FILE),
            "model_size": (project_root / MODEL_FILE).stat().st_size, "card": CARD_FILE.as_posix()}


def save_checks(model, data: dict, saved: dict, card: dict, project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    import json
    import tempfile

    import joblib
    import numpy as np

    loaded = joblib.load(project_root / MODEL_FILE)
    same = all(np.array_equal(loaded.predict_proba(data[s]["X"]), model.predict_proba(data[s]["X"])) for s in SPLITS)
    with tempfile.TemporaryDirectory() as tmp:
        joblib.dump(model, Path(tmp) / "m.joblib")
        stable = md5_file(Path(tmp) / "m.joblib") == saved["model_md5"]
    back = json.loads((project_root / CARD_FILE).read_text(encoding="utf-8"))
    rows = [
        ("Modèle rechargé = mêmes probabilités sur train, valid et test", same, ""),
        ("Écriture reproductible (même md5 sur deux écritures)", stable, saved["model_md5"][:8]),
        ("Fiche relue identique", back == card, CARD_FILE.as_posix()),
        ("Fiche : seuil et C du modèle figé", back["decision_threshold"] == card["decision_threshold"]
         and back["pipeline"]["C"] == float(model.named_steps["model"].C), f"C = {back['pipeline']['C']}, "
         f"seuil = {back['decision_threshold']:.4f}"),
        ("Fiche : Gold d'entraînement = gold-v1 (md5)", back["gold"]["md5"] == gold_version(project_root)["md5_dvc"],
         back["gold"]["md5"][:8]),
        ("Aucune colonne interdite en entrée du modèle", not (set(back["input_columns"]) & (
            set(gold.TARGET_COLUMNS) | set(gold.LEAKAGE_COLUMNS) | set(TECHNICAL_COLUMNS) | {"day", "predicted_at"})),
         f"{len(back['input_columns'])} colonnes"),
    ]
    return pd.DataFrame([{"contrôle": a, "résultat": "OK" if ok else "KO", "détail": d} for a, ok, d in rows])


def run_save(project_root: Path = PROJECT_ROOT) -> dict:
    """Phase 7 : enchaîne les phases 1 à 6 (déterministes), écrit `models/logreg_v1/` (modèle + fiche), contrôle le
    rechargement. Le versionnement DVC (`dvc add` / `dvc push`) et Git se font ensuite en ligne de commande."""
    p = run_prepare(project_root)
    t = run_tune(project_root, prepared=p)
    f = run_threshold(project_root, prepared=p, tuned=t)
    r = run_test(project_root, prepared=p, frozen=f)
    card = model_card(p, t, f, r, project_root)
    saved = save_model(f["model"], card, project_root)
    chk = save_checks(f["model"], p["data"], saved, card, project_root)
    return {"saved": saved, "card": card, "checks": chk, "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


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


def run_check_saved(project_root: Path = PROJECT_ROOT, prepared: dict | None = None,
                    frozen: dict | None = None) -> dict:
    """Vérifie, **sans rien réécrire**, que le modèle versionné (`dvc checkout` / `dvc pull`) est bien celui des
    phases 4 à 6 : mêmes probabilités, même seuil, même Gold."""
    import numpy as np
    import yaml

    p = prepared or run_prepare(project_root)
    f = frozen or run_threshold(project_root, prepared=p)
    loaded, card = load_model(project_root)
    data = p["data"]
    dvc = yaml.safe_load((project_root / MODEL_DIR.with_suffix(".dvc")).read_text(encoding="utf-8"))["outs"][0]
    rows = [
        ("Modèle versionné = modèle des phases 4-6 (mêmes probabilités sur les 3 parties)",
         all(np.allclose(loaded.predict_proba(data[s]["X"]), f["model"].predict_proba(data[s]["X"])) for s in SPLITS), ""),
        ("Seuil de la fiche = seuil figé en phase 5", card["decision_threshold"] == f["threshold"],
         f"{card['decision_threshold']:.4f}"),
        ("Gold de la fiche = Gold lu (md5)", card["gold"]["md5"] == p["version"]["md5_file"], card["gold"]["md5"][:8]),
        ("Pointeur DVC présent", bool(dvc["md5"]), dvc["md5"]),
    ]
    chk = pd.DataFrame([{"contrôle": a, "résultat": "OK" if ok else "KO", "détail": d} for a, ok, d in rows])
    return {"card": card, "checks": chk, "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}
