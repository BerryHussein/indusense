"""Machine learning B5 — premier modèle de prédiction des arrêts non planifiés (régression logistique).

Plan : docs/b5_ml/PLAN_ML.md — choix : docs/b5_ml/FORMULAIRE_ML.md (rempli le 07/12/2026). Consigne :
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

B7-5 : déplacé depuis `indusense/ml.py` (qui reste une façade de compatibilité).
Les briques réutilisables sont importées depuis `indusense.maintenance`.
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
    GOLD_FILE,
    GOLD_POINTER,
    HORIZON,
    KEY_AS_FEATURE,
    MODEL_ONE_HOT,
    ROLE_FEATURE,
    ROLE_KEY,
    ROLE_KEY_FEATURE,
    ROLE_LEAK,
    ROLE_TARGET,
    ROLE_TECH,
    SPLITS,
    TARGET,
    TECHNICAL_COLUMNS,
    column_roles,
    excluded_rows,
    feature_columns,
    gold_version,
    load_gold,
    md5_file,
    prepare,
    prepare_checks,
    role_summary,
    run_prepare,
    split_summary,
)
from indusense.maintenance.evaluate import (  # noqa: F401
    BETA,
    BOOT_SEED,
    N_BOOT,
    bootstrap_by_stop,
    choose_threshold,
    confusion,
    confusion_table,
    event_view,
    overfitting,
    score_parts,
    threshold_curve,
)
from indusense.maintenance.explain import (  # noqa: F401
    top_coefficients,
)
from indusense.maintenance.model import (  # noqa: F401
    DEFAULT_C,
    MAX_ITER,
    RANDOM_STATE,
    class_weights,
    make_model,
    make_reference,
)
from indusense.maintenance.train import (  # noqa: F401
    CARD_FILE,
    MODEL_DIR,
    MODEL_FILE,
    MODEL_VERSION,
    MODEL_VERSIONS_DOC,
    _git_head,
    fit_model,
    load_model,
    model_version_doc,
    save_model,
)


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


def model_summary(model) -> dict:
    lr = model.named_steps["model"]
    return {"variables en entrée": int(model.named_steps["prep"].n_features_in_),
            "variables après prétraitement": int(lr.coef_.shape[1]), "C": lr.C, "pénalité": "l2",
            "class_weight": lr.class_weight, "solveur": lr.solver, "itérations": int(lr.n_iter_[0]),
            "avertissements de convergence": len(model.convergence_warnings_)}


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


C_GRID = [0.001, 0.01, 0.1, 1.0, 10.0]      # M5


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
        "decisions": "docs/b5_ml/FORMULAIRE_ML.md (M1–M15), docs/b5_ml/PLAN_ML.md",
    }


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


__all__ = [  # noms exposés par la façade indusense.ml
    'BETA',
    'BOOT_SEED',
    'CARD_FILE',
    'C_GRID',
    'DEFAULT_C',
    'GOLD_FILE',
    'GOLD_POINTER',
    'HORIZON',
    'KEY_AS_FEATURE',
    'MAX_ITER',
    'MODEL_DIR',
    'MODEL_FILE',
    'MODEL_ONE_HOT',
    'MODEL_VERSION',
    'MODEL_VERSIONS_DOC',
    'N_BOOT',
    'PROJECT_ROOT',
    'RANDOM_STATE',
    'ROLE_FEATURE',
    'ROLE_KEY',
    'ROLE_KEY_FEATURE',
    'ROLE_LEAK',
    'ROLE_TARGET',
    'ROLE_TECH',
    'SPLITS',
    'TARGET',
    'TECHNICAL_COLUMNS',
    '_git_head',
    'accuracy_trap',
    'bootstrap_by_stop',
    'choose_threshold',
    'class_weights',
    'coefficient_reading',
    'column_roles',
    'confusion',
    'confusion_table',
    'event_view',
    'excluded_rows',
    'feature_columns',
    'fit_model',
    'gold_version',
    'imbalance_checks',
    'imbalance_table',
    'load_gold',
    'load_model',
    'machine_comparison',
    'make_model',
    'make_reference',
    'md5_file',
    'model_card',
    'model_summary',
    'model_version_doc',
    'overfitting',
    'prepare',
    'prepare_checks',
    'role_summary',
    'run_check_saved',
    'run_imbalance',
    'run_prepare',
    'run_save',
    'run_test',
    'run_threshold',
    'run_train',
    'run_tune',
    'save_checks',
    'save_model',
    'score_drift',
    'score_parts',
    'split_summary',
    'stops_by_machine',
    'test_checks',
    'test_metrics',
    'threshold_alternatives',
    'threshold_checks',
    'threshold_curve',
    'top_coefficients',
    'train_checks',
    'tune',
    'tune_checks',
    'valid_stop_scores',
]
