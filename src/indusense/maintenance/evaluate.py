"""Évaluation : PR-AUC, ROC-AUC, validation croisée, seuil F2, matrice de confusion, lecture par arrêt,
bootstrap par arrêt, lecture d'un modèle figé sur la validation, tableau de référence.

Brique B7-5 : reprise sans changement de logique de ml.py / ml_compare.py / ml_optimize.py.
"""

from __future__ import annotations

import hashlib
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from indusense import config, gold
from indusense.config import PROJECT_ROOT
from indusense.maintenance.data import make_folds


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


def overfitting(scores: pd.DataFrame) -> pd.DataFrame:
    """Constat de performance (pas un contrôle technique) : écart train / validation du modèle."""
    s = scores[scores["modèle"] == "régression logistique"].set_index("partie")
    return pd.DataFrame([{
        "PR-AUC train": s.loc["train", "PR-AUC"], "PR-AUC valid": s.loc["valid", "PR-AUC"],
        "plancher valid": s.loc["valid", "plancher"], "ROC-AUC train": s.loc["train", "ROC-AUC"],
        "ROC-AUC valid": s.loc["valid", "ROC-AUC"],
        "constat": "au-dessus du plancher en validation" if s.loc["valid", "PR-AUC"] > s.loc["valid", "plancher"]
        else "sur-apprentissage : pas mieux que le hasard en validation"}])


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


def frozen_view(name: str, model, data: dict) -> dict:
    """Pour un modèle figé : PR-AUC valid avec IC par arrêt, seuil F2 choisi sur la validation (même règle que
    model-v1), matrice de confusion et lecture par arrêt sur la validation."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    va = data["valid"]
    pv = model.predict_proba(va["X"])[:, 1]
    curve = threshold_curve(va["y"], pv)
    thr = choose_threshold(curve)
    c = confusion(va["y"], pv, thr)
    per_stop, ev = event_view(va["meta"], va["y"], pv, thr)
    ci = bootstrap_by_stop(va["y"], pv, va["meta"])
    return {"modèle": name, "PR-AUC valid": average_precision_score(va["y"], pv), "IC 90 % bas": ci["low"],
            "IC 90 % haut": ci["high"], "plancher": float(va["y"].mean()), "ROC-AUC valid": roc_auc_score(va["y"], pv),
            "seuil F2": thr, "précision": c["précision"], "rappel": c["rappel"], "F2": c["F2"], "MCC": c["MCC"],
            "VP": c["VP"], "FP": c["FP"], "FN": c["FN"], "arrêts annoncés": f"{ev['arrêts détectés']} / {ev['arrêts']}",
            "anticipation médiane (j)": ev["anticipation médiane (j)"],
            "fausses alertes / semaine": ev["fausses alertes par semaine (parc)"], "_threshold": thr,
            "_per_stop": per_stop}


def always_alert(data: dict, part: str = "valid") -> dict:
    """Référence triviale « alerter tous les jours » : rappel 1, précision = taux de positifs. Un seuil F2 qui ne fait
    pas mieux que cette référence n'apporte rien (le modèle ne sépare pas assez les classes pour que le seuil serve)."""
    d = data[part]
    y = d["y"]
    prev = float(y.mean())
    weeks = (d["meta"]["predicted_at"].max() - d["meta"]["predicted_at"].min()).days / 7 + 1 / 7
    return {"modèle": "toujours alerter (référence)", "précision": prev, "rappel": 1.0,
            "F2": 5 * prev / (4 * prev + 1), "VP": int(y.sum()), "FP": int((y == 0).sum()), "FN": 0,
            "fausses alertes / semaine": round(int((y == 0).sum()) / weeks, 1)}


def cross_validate(make, data: dict, folds: list[dict], report=None) -> dict:
    """Ajuste `make()` sur la partie entraînement de chaque pli et le mesure sur la partie évaluation.
    `report(k, score_moyen)` est appelé après chaque pli : Optuna s'en sert pour l'élagage (phase O3)."""
    import warnings
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.metrics import average_precision_score, roc_auc_score

    X, y = data["train"]["X"], data["train"]["y"]
    rows = []
    for f in folds:
        m = make()
        t0 = time.perf_counter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            m.fit(X.iloc[f["train"]], y.iloc[f["train"]])
        fit_s = time.perf_counter() - t0
        p = m.predict_proba(X.iloc[f["eval"]])[:, 1]
        ye = y.iloc[f["eval"]]
        p_tr = m.predict_proba(X.iloc[f["train"]])[:, 1]
        rows.append({"pli": f["fold"], "PR-AUC": average_precision_score(ye, p), "ROC-AUC": roc_auc_score(ye, p),
                     "plancher": float(ye.mean()), "PR-AUC train du pli": average_precision_score(y.iloc[f["train"]], p_tr),
                     "ajustement (s)": fit_s})
        if report is not None:
            report(f["fold"], float(np.mean([r["PR-AUC"] for r in rows])))
    t = pd.DataFrame(rows)
    t["PR-AUC / plancher"] = t["PR-AUC"] / t["plancher"]
    return {"folds": t, "mean": float(t["PR-AUC"].mean()), "std": float(t["PR-AUC"].std(ddof=1)),
            "roc_mean": float(t["ROC-AUC"].mean()), "ratio_mean": float(t["PR-AUC / plancher"].mean()),
            "fit_s": float(t["ajustement (s)"].sum())}


# ---------------------------------------------------------------- évaluation B7 (tableau de référence)

def folds_for(data: dict) -> list[dict]:
    """Plis de la validation croisée temporelle (3 plis, fenêtre croissante, purge 7 jours), identiques au 09/12."""
    tr = data["train"]
    return make_folds(tr["meta"], tr["y"])


def fit_train(make, data: dict):
    """Ajuste un pipeline neuf sur **tout** le train ; renvoie (modèle, durée en s)."""
    from sklearn.exceptions import ConvergenceWarning

    m = make()
    t0 = time.perf_counter()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        m.fit(data["train"]["X"], data["train"]["y"])
    return m, time.perf_counter() - t0


def valid_view(name: str, model, data: dict) -> dict:
    """Lecture sur la validation : PR-AUC (intervalle par arrêt), ROC-AUC, seuil F2, arrêts annoncés, fausses alertes."""
    return frozen_view(name, model, data)


def train_pr_auc(model, data: dict) -> float:
    from sklearn.metrics import average_precision_score
    tr = data["train"]
    return float(average_precision_score(tr["y"], model.predict_proba(tr["X"])[:, 1]))


REFERENCE_COLUMNS = ["modèle", "PR-AUC VC", "écart-type VC", "ROC-AUC VC", "PR-AUC train", "PR-AUC valid",
                     "IC 90 % bas", "IC 90 % haut", "ROC-AUC valid", "plancher valid", "arrêts annoncés",
                     "fausses alertes / semaine", "ajustement (s)"]


def reference_row(name: str, cv: dict, model, data: dict, fit_s: float) -> dict:
    """Une ligne du tableau de référence : validation croisée + validation + écart train (sur-apprentissage)."""
    v = valid_view(name, model, data)
    return {"modèle": name, "PR-AUC VC": cv["mean"], "écart-type VC": cv["std"], "ROC-AUC VC": cv["roc_mean"],
            "PR-AUC train": train_pr_auc(model, data), "PR-AUC valid": v["PR-AUC valid"],
            "IC 90 % bas": v["IC 90 % bas"], "IC 90 % haut": v["IC 90 % haut"], "ROC-AUC valid": v["ROC-AUC valid"],
            "plancher valid": v["plancher"], "arrêts annoncés": v["arrêts annoncés"],
            "fausses alertes / semaine": v["fausses alertes / semaine"], "ajustement (s)": fit_s}


def same_predictions(make, data: dict) -> bool:
    """Deux ajustements indépendants donnent-ils exactement les mêmes probabilités sur la validation ?"""
    a, _ = fit_train(make, data)
    b, _ = fit_train(make, data)
    X = data["valid"]["X"]
    return bool(np.array_equal(a.predict_proba(X), b.predict_proba(X)))


def to_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)[REFERENCE_COLUMNS]


# ---------------------------------------------------------------- tableau d'arbitrage du script (B7-6, partie E)

ARBITRATION_COLUMNS = ["modèle", "PR-AUC VC", "PR-AUC valid", "IC 90 % valid", "arrêts annoncés",
                       "fausses alertes / semaine", "gCO2eq", "interprétabilité (SHAP)", "décision"]


def arbitration_row(name: str, cv: dict, view: dict, gco2: float, shap_text: str, decision: str) -> dict:
    return {"modèle": name, "PR-AUC VC": round(cv["mean"], 4), "PR-AUC valid": round(view["PR-AUC valid"], 4),
            "IC 90 % valid": f"[{view['IC 90 % bas']:.3f} ; {view['IC 90 % haut']:.3f}]",
            "arrêts annoncés": view["arrêts annoncés"], "fausses alertes / semaine": view["fausses alertes / semaine"],
            "gCO2eq": gco2, "interprétabilité (SHAP)": shap_text, "décision": decision}


def decide(cand_cv: float, cand_valid: float, ref_cv: float, ref_valid: float, same: bool) -> str:
    """Règle d'adoption B7 (B7-Q5), fixée avant de lancer : meilleur que la référence en VC **et** sur la validation.
    Le script ne crée jamais de nouvelle version : il propose, l'humain décide (pas de model-v3 automatique)."""
    if same:
        return "reproduit la référence (mêmes probabilités)"
    if cand_cv > ref_cv and cand_valid > ref_valid:
        return "meilleur que la référence en VC et en validation : candidat à une nouvelle version (à valider)"
    return "pas meilleur que la référence partout : garder la référence"


# ---------------------------------------------------------------- lecture du test (B7-8, une seule fois)

def test_view(name: str, model, data: dict, threshold: float) -> dict:
    """Lecture du **test** au seuil choisi sur la validation (jamais réglé sur le test) : PR-AUC avec IC par arrêt,
    ROC-AUC, arrêts annoncés, fausses alertes. Même code que la lecture de la validation."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    te = data["test"]
    p = model.predict_proba(te["X"])[:, 1]
    ci = bootstrap_by_stop(te["y"], p, te["meta"])
    c = confusion(te["y"], p, threshold)
    _, e = event_view(te["meta"], te["y"], p, threshold)
    ap = float(average_precision_score(te["y"], p))
    return {"modèle": name, "PR-AUC test": ap, "IC 90 % bas": ci["low"], "IC 90 % haut": ci["high"],
            "plancher": float(te["y"].mean()), "PR-AUC / plancher": ap / float(te["y"].mean()),
            "ROC-AUC test": float(roc_auc_score(te["y"], p)), "seuil (validation)": threshold,
            "rappel": c["rappel"], "précision": c["précision"],
            "arrêts annoncés": f"{e['arrêts détectés']} / {e['arrêts']}",
            "fausses alertes / semaine": e["fausses alertes par semaine (parc)"]}


def paired_bootstrap_by_stop(y: pd.Series, scores: dict, meta: pd.DataFrame, pairs: list[tuple[str, str]],
                             names: dict | None = None, n_boot: int = N_BOOT, seed: int = BOOT_SEED,
                             level: float = 0.90) -> pd.DataFrame:
    """Écart de PR-AUC entre deux modèles, avec les **mêmes** tirages par blocs (arrêts ; machine × semaine) pour
    les deux : intervalle de l'écart. S'il contient 0, les deux modèles ne sont pas départagés."""
    from sklearn.metrics import average_precision_score

    names = names or {}
    yv = y.to_numpy()
    week = meta["predicted_at"].dt.strftime("%G-%V").to_numpy()
    block = np.where(yv == 1, meta["next_stop_incident_id"].astype(str).to_numpy(),
                     "neg|" + meta["machine_code"].astype(str).to_numpy() + "|" + week)
    pos_b, neg_b = pd.unique(block[yv == 1]), pd.unique(block[yv == 0])
    index = pd.Series(np.arange(len(yv))).groupby(block).apply(list).to_dict()
    rng = np.random.default_rng(seed)
    diffs = {pr: [] for pr in pairs}
    for _ in range(n_boot):
        rows = [i for b in rng.choice(pos_b, len(pos_b)) for i in index[b]]
        rows += [i for b in rng.choice(neg_b, len(neg_b)) for i in index[b]]
        ap = {k: average_precision_score(yv[rows], np.asarray(s)[rows]) for k, s in scores.items()}
        for a, b in pairs:
            diffs[(a, b)].append(ap[a] - ap[b])
    out = []
    for (a, b), d in diffs.items():
        d = np.array(d)
        lo, hi = np.quantile(d, [(1 - level) / 2, (1 + level) / 2])
        point = average_precision_score(yv, scores[a]) - average_precision_score(yv, scores[b])
        out.append({"comparaison": f"{names.get(a, a)} − {names.get(b, b)}", "écart de PR-AUC": point,
                    "IC 90 % bas": lo, "IC 90 % haut": hi, "part des tirages où le premier fait mieux": (d > 0).mean(),
                    "sens": "premier meilleur" if lo > 0 else ("second meilleur" if hi < 0 else "non départagés")})
    return pd.DataFrame(out).round(4)
