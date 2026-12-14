"""Explicabilité avec SHAP (B7-4) : valeurs, importance globale, cas individuels, dépendances, diagnostic.

- XGBoost : `TreeExplainer` (exact pour les arbres) ; logistique : `LinearExplainer` (fond = train entier).
- Les valeurs SHAP sont en **log-odds** (échelle avant la sigmoïde) pour les deux modèles : elles s'additionnent
  et sont comparables d'un modèle à l'autre. Pour chaque journée : base + somme des SHAP = score du modèle.
- On explique la **validation** (B7-Q9) ; le test reste intouché.
- SHAP dit **ce que le modèle utilise**, pas ce qui **cause** les pannes.

B7-5 : on y ajoute `top_coefficients` (lecture des coefficients de la logistique, B5).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from indusense import gold

# Familles de variables, testées dans cet ordre (le plus précis d'abord)
FAMILIES = [
    ("never_", "historique (jamais vu)"),
    ("production_line", "machine (ligne)"), ("model_", "machine (modèle)"), ("criticality", "machine (criticité)"),
    ("machine_age", "machine (âge)"), ("capacity", "machine (capacité)"),
    ("dow_", "calendrier"),
    ("temperature", "température"), ("pressure", "pression"), ("voltage", "tension"), ("rotation", "rotation"),
    ("vibration_", "vibration"), ("pieces", "production"), ("production", "production"),
    ("maintenance", "maintenance"), ("reactive", "maintenance"), ("proactive", "maintenance"),
    ("incident", "incidents"), ("type_", "incidents"), ("severity", "incidents"),
    ("atypical", "qualité Silver"), ("physical", "qualité Silver"), ("missing", "qualité Silver"),
]
MACHINE_FAMILIES = {"machine (ligne)", "machine (modèle)", "machine (criticité)", "machine (âge)", "machine (capacité)"}

LEAK_SHARE = 0.30           # une variable qui porte plus de 30 % de l'impact total doit faire vérifier une fuite
CONCENTRATED_TOP5 = 0.60    # top 5 ≥ 60 % de l'impact : concentré ; sinon diffus


def family(name: str) -> str:
    return next((v for k, v in FAMILIES if k in name), "autre")


def explain(pipeline, data: dict, kind: str, part: str = "valid"):
    """Valeurs SHAP du pipeline sur une partie. Renvoie un `shap.Explanation` dont `data` contient les valeurs
    **d'origine** des variables (avant mise à l'échelle) quand elles existent, pour des figures lisibles."""
    import shap

    prep, est = pipeline.steps[0][1], pipeline.steps[-1][1]
    names = list(prep.get_feature_names_out())
    Xp = np.asarray(prep.transform(data[part]["X"]), dtype=float)   # le préprocesseur rend un DataFrame
    if kind == "tree":
        booster = getattr(est, "model_", est)
        explainer = shap.TreeExplainer(booster)
        values, base = explainer.shap_values(Xp), explainer.expected_value
        margin = booster.predict(Xp, output_margin=True)
    elif kind == "linear":
        Xtr = np.asarray(prep.transform(data["train"]["X"]), dtype=float)
        explainer = shap.LinearExplainer(est, shap.maskers.Independent(Xtr, max_samples=len(Xtr)))
        values, base = explainer.shap_values(Xp), explainer.expected_value
        margin = est.decision_function(Xp)
    else:
        raise ValueError(kind)
    raw = data[part]["X"]
    display = np.column_stack([raw[n].to_numpy(dtype=float) if n in raw.columns and pd.api.types.is_numeric_dtype(raw[n])
                               else Xp[:, i] for i, n in enumerate(names)])
    base = float(np.ravel(base)[0])
    ex = shap.Explanation(values=np.asarray(values), base_values=np.full(len(Xp), base), data=display,
                          feature_names=names)
    ex.margin_ = np.asarray(margin, dtype=float)      # score du modèle (log-odds), pour le contrôle d'additivité
    return ex


def additivity_error(ex) -> float:
    """max |base + somme des SHAP − score du modèle| : doit être ≈ 0."""
    return float(np.max(np.abs(ex.base_values + ex.values.sum(axis=1) - ex.margin_)))


def global_importance(ex) -> pd.DataFrame:
    """Importance moyenne |SHAP| par variable, part de l'impact total, sens de l'effet (corrélation de rang entre la
    valeur de la variable et sa contribution : > 0 = une valeur haute pousse vers l'arrêt)."""
    from scipy.stats import spearmanr

    v, x = ex.values, ex.data
    mean_abs = np.abs(v).mean(axis=0)
    rows = []
    for i, n in enumerate(ex.feature_names):
        rho = spearmanr(x[:, i], v[:, i]).statistic if np.ptp(x[:, i]) > 0 and np.ptp(v[:, i]) > 0 else np.nan
        rows.append({"variable": n, "famille": family(n), "|SHAP| moyen": mean_abs[i], "sens": rho})
    t = pd.DataFrame(rows).sort_values("|SHAP| moyen", ascending=False).reset_index(drop=True)
    t["part de l'impact"] = t["|SHAP| moyen"] / t["|SHAP| moyen"].sum()
    t["part cumulée"] = t["part de l'impact"].cumsum()
    t["lecture"] = [("valeur haute → ↑ risque" if s > 0.3 else "valeur haute → ↓ risque" if s < -0.3 else "effet mêlé")
                    if pd.notna(s) else "constante" for s in t["sens"]]
    t.insert(0, "rang", t.index + 1)
    return t


def family_importance(imp: pd.DataFrame) -> pd.DataFrame:
    return (imp.groupby("famille")["part de l'impact"].sum().sort_values(ascending=False).to_frame()
            .assign(**{"variables": imp.groupby("famille").size()}))


def concentration(imp: pd.DataFrame) -> dict:
    """Impact concentré sur quelques variables fortes, ou diffus sur beaucoup de variables faibles ?"""
    share = imp["part de l'impact"].to_numpy()
    s = np.sort(share)
    n = len(s)
    gini = float((2 * np.arange(1, n + 1) - n - 1) @ s / (n * s.sum()))
    top5 = float(share[:5].sum())
    return {"variables": n, "part de la 1re": float(share[0]), "part du top 5": top5, "part du top 10": float(share[:10].sum()),
            "variables pour 50 %": int(np.searchsorted(np.cumsum(share), 0.5) + 1),
            "variables pour 80 %": int(np.searchsorted(np.cumsum(share), 0.8) + 1),
            "Gini": gini, "diagnostic": "concentré" if top5 >= CONCENTRATED_TOP5 else "diffus"}


def leak_check(imp: pd.DataFrame) -> pd.DataFrame:
    """Une variable « qui explique tout » doit alerter. On vérifie aussi qu'aucune colonne interdite du Gold
    (cible, colonnes qui regardent le futur) n'est parmi les variables."""
    forbidden = set(gold.TARGET_COLUMNS) | set(gold.LEAKAGE_COLUMNS)
    top = imp.iloc[0]
    return pd.DataFrame([
        {"contrôle": f"Aucune variable ne porte plus de {LEAK_SHARE:.0%} de l'impact",
         "ok": top["part de l'impact"] <= LEAK_SHARE, "détail": f"1re : {top['variable']} ({top['part de l\'impact']:.1%})"},
        {"contrôle": "Aucune colonne cible ou « futur » du Gold parmi les variables",
         "ok": not (set(imp["variable"]) & forbidden), "détail": f"{len(forbidden)} colonnes interdites vérifiées"},
    ])


def pick_cases(meta: pd.DataFrame, y: pd.Series, proba: np.ndarray, threshold: float) -> dict:
    """Cas expliqués localement (B7-Q9) : le vrai positif le mieux noté et la fausse alerte la mieux notée."""
    yv = y.to_numpy()
    out = {}
    for case, mask in (("vrai positif", (yv == 1) & (proba >= threshold)), ("fausse alerte", (yv == 0) & (proba >= threshold))):
        idx = np.flatnonzero(mask)
        if len(idx):
            i = int(idx[np.argmax(proba[idx])])
            out[case] = {"position": i, "machine": meta["machine_code"].iloc[i],
                         "jour": meta["predicted_at"].iloc[i].strftime("%Y-%m-%d"), "probabilité": float(proba[i]),
                         "seuil": threshold, "arrêt dans 7 jours": bool(yv[i])}
    return out


def local_table(ex, i: int, n: int = 8) -> pd.DataFrame:
    """Les `n` contributions les plus fortes d'une journée, avec la valeur de la variable."""
    v = ex.values[i]
    order = np.argsort(-np.abs(v))[:n]
    return pd.DataFrame({"variable": [ex.feature_names[j] for j in order], "valeur": ex.data[i, order],
                         "contribution (log-odds)": v[order],
                         "pousse vers": ["arrêt" if c > 0 else "pas d'arrêt" for c in v[order]]})


def compare_models(imp_a: pd.DataFrame, imp_b: pd.DataFrame, top: int = 10) -> dict:
    from scipy.stats import spearmanr
    a, b = imp_a.set_index("variable"), imp_b.set_index("variable")
    common = a.index.intersection(b.index)
    return {"variables communes au top 10": sorted(set(imp_a["variable"][:top]) & set(imp_b["variable"][:top])),
            "corrélation de rang des importances": float(spearmanr(a.loc[common, "|SHAP| moyen"],
                                                                   b.loc[common, "|SHAP| moyen"]).statistic)}


# ---------------------------------------------------------------- résumé et figures du script (B7-6)

def summarize(pipeline, data: dict, kind: str, threshold: float, part: str = "valid") -> dict:
    """Tout ce que le script garde de SHAP : explication, importance globale, concentration, fuite, cas locaux."""
    ex = explain(pipeline, data, kind, part)
    imp = global_importance(ex)
    conc = concentration(imp)
    proba = pipeline.predict_proba(data[part]["X"])[:, 1]
    return {"explanation": ex, "importance": imp, "concentration": conc, "leak": leak_check(imp),
            "additivity": additivity_error(ex), "cases": pick_cases(data[part]["meta"], data[part]["y"], proba, threshold),
            "text": f"{conc['diagnostic']} (top 5 = {conc['part du top 5']:.0%}, 1re : {imp['variable'].iloc[0]})"}


def save_figures(summary: dict, out_dir: Path, max_display: int = 15) -> list[Path]:
    """Summary plot (beeswarm), barres et un waterfall par cas local, en PNG dans `out_dir` (écrasés à chaque relance)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import shap

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ex, paths = summary["explanation"], []

    def save(name):
        f = out_dir / name
        plt.gcf().savefig(f, dpi=110, bbox_inches="tight")
        plt.close("all")
        paths.append(f)

    shap.plots.beeswarm(ex, max_display=max_display, show=False)
    save("shap_summary.png")
    shap.plots.bar(ex, max_display=max_display, show=False)
    save("shap_bar.png")
    for case, c in summary["cases"].items():
        shap.plots.waterfall(ex[c["position"]], max_display=10, show=False)
        save("shap_waterfall_" + ("vrai_positif" if case == "vrai positif" else "fausse_alerte") + ".png")
    return paths


# ---------------------------------------------------------------- coefficients du modèle linéaire (B5)

def top_coefficients(model, n: int = 15) -> pd.DataFrame:
    """Coefficients après prétraitement (variables numériques à l'échelle médiane / IQR) : un coefficient positif
    augmente le risque prédit. Lecture approfondie en phase 6."""
    import numpy as np
    lr = model.named_steps["model"]
    names = model.named_steps["prep"].get_feature_names_out()
    c = pd.DataFrame({"variable": names, "coefficient": lr.coef_[0]})
    c["rapport de cotes"] = np.exp(c["coefficient"])
    return c.reindex(c["coefficient"].abs().sort_values(ascending=False).index).head(n).round(3).reset_index(drop=True)
