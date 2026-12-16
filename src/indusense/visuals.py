"""Silver — Phase 4 : graphiques (« voir les données avant de préparer gold »). Plan : docs/medallion/PLAN_SILVER.md.

Lecture seule des tables `silver.*` (et de `bronze.telemetry` pour l'avant / après). Chaque graphique répond à une
question du guide (§4) ; le rapport `artifacts/silver/<date>/graphiques_HHMMSS.md` donne pour chacun la question,
la lecture chiffrée et l'usage.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402
from sklearn.neighbors import LocalOutlierFactor  # noqa: E402
from sqlalchemy import Engine, text  # noqa: E402

from indusense import silver  # noqa: E402
from indusense.db import PROJECT_ROOT  # noqa: E402

MEASURES = ["temperature_c", "pressure_bar", "voltage_mean_v", "rotation_mean_rpm", "pieces_produced"]
CURVES = ["temperature_c", "pressure_bar", "rotation_mean_rpm"]
UNITS = {"temperature_c": "°C", "pressure_bar": "bar", "voltage_mean_v": "V", "rotation_mean_rpm": "tr/min",
         "pieces_produced": "pièces/h"}
ZOOM_HOURS = 72
sns.set_theme(style="whitegrid", font_scale=0.85)


# ---------------------------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------------------------


def load_silver(engine: Engine) -> dict[str, pd.DataFrame]:
    q = lambda sql: pd.read_sql(text(sql), engine)  # noqa: E731
    d = {
        "telemetry": q("SELECT * FROM silver.telemetry"),
        "incidents": q("SELECT incident_id, machine_code, occurred_at, severity FROM silver.releves_incidents"),
        "maintenance": q("SELECT maintenance_id, machine_code, maintenance_at, maintenance_type, duration_hours "
                         "FROM silver.maintenance"),
        "machine": q("SELECT * FROM silver.machine"),
        "anomalies": q("SELECT bronze_hash, machine_code, measured_at, column_name, method, value, score "
                       "FROM silver._anomalies"),
        # Groupes de même clé au contenu différent : conflits en attente, ou doubles transmissions résolues (Q03)
        # dont la ligne gardée et les lignes écartées sont tracées dans silver._copies.
        "conflicts": q("SELECT group_id::text AS group_id, row_data FROM silver._conflicts "
                       "UNION ALL SELECT DISTINCT business_key, kept_data FROM silver._copies WHERE kept_data IS NOT NULL "
                       "UNION ALL SELECT business_key, discarded_data FROM silver._copies WHERE discarded_data IS NOT NULL"),
        "run": q("SELECT * FROM silver._run_log"),
    }
    # Q07 : télémétrie, incidents et maintenance sont tous en UTC (TIMESTAMPTZ) : comparaison directe.
    for name, col in (("telemetry", "measured_at"), ("incidents", "occurred_at"), ("maintenance", "maintenance_at"),
                      ("anomalies", "measured_at")):
        d[name][col] = pd.to_datetime(d[name][col], utc=True)
    d["telemetry"] = d["telemetry"].merge(d["machine"][["machine_code", "model"]], on="machine_code")
    return d


def pick_focus(d: dict) -> tuple[str, pd.Series]:
    """Machine la plus signalée ; incident grave (≥ 4) de cette machine précédé du plus d'anomalies en 24 h."""
    machine = d["anomalies"].groupby("machine_code")["bronze_hash"].nunique().idxmax()
    inc = d["incidents"][(d["incidents"]["machine_code"] == machine) & (d["incidents"]["severity"] >= 4)]
    an = d["anomalies"][d["anomalies"]["machine_code"] == machine].drop_duplicates("bronze_hash")
    counts = inc["occurred_at"].map(lambda t: int(an["measured_at"].between(t - pd.Timedelta(hours=24), t).sum()))
    incident = inc.loc[counts.idxmax()].copy()
    incident["anomalies_24h"] = int(counts.max())
    return machine, incident


# ---------------------------------------------------------------------------------------------
# Graphiques
# ---------------------------------------------------------------------------------------------


def _save(fig, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    path = out_dir / name
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def plot_year(d: dict, machine: str, out_dir: Path) -> tuple[Path, dict]:
    """Courbes journalières d'une machine sur toute la période, avec incidents, maintenances et anomalies."""
    t = d["telemetry"][d["telemetry"]["machine_code"] == machine].sort_values("measured_at")
    day = t.set_index("measured_at")[CURVES].resample("D").agg(["median", "min", "max"])
    an = d["anomalies"][d["anomalies"]["machine_code"] == machine].drop_duplicates("bronze_hash")
    an_day = an.set_index("measured_at").resample("D").size()
    inc = d["incidents"][d["incidents"]["machine_code"] == machine]
    mnt = d["maintenance"][d["maintenance"]["machine_code"] == machine]
    fig, axes = plt.subplots(len(CURVES) + 1, 1, figsize=(12, 9), sharex=True)
    for ax, col in zip(axes, CURVES):
        ax.fill_between(day.index, day[(col, "min")], day[(col, "max")], color="#9ecae1", alpha=0.5, label="min–max du jour")
        ax.plot(day.index, day[(col, "median")], color="#08519c", lw=0.9, label="médiane du jour")
        ax.set_ylabel(f"{col}\n({UNITS[col]})")
        for _, r in inc[inc["severity"] >= 4].iterrows():
            ax.axvline(r["occurred_at"], color="#e6550d", alpha=0.35, lw=0.8)
        for _, r in mnt.iterrows():
            ax.axvline(r["maintenance_at"], color="#31a354", alpha=0.8, lw=1.2, ls="--")
    axes[0].legend(loc="upper right", fontsize=7)
    axes[-1].bar(an_day.index, an_day.values, width=1, color="#756bb1")
    axes[-1].set_ylabel("lignes\natypiques / jour")
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    axes[0].set_title(f"{machine} — mesures journalières ; traits orange : incidents de sévérité ≥ 4 ; "
                      "tirets verts : maintenances")
    info = {"machine": machine, "days": len(day), "incidents_grave": int((inc["severity"] >= 4).sum()),
            "incidents": len(inc), "maintenances": len(mnt), "anomalous_rows": len(an),
            "max_anomalies_day": int(an_day.max()) if len(an_day) else 0,
            "max_anomalies_date": f"{an_day.idxmax():%d/%m/%Y}" if len(an_day) else "-"}
    return _save(fig, out_dir, "09_courbes_annee.png"), info


def plot_zoom(d: dict, machine: str, incident: pd.Series, out_dir: Path) -> tuple[Path, dict]:
    """Mesures horaires autour d'un incident grave, valeurs atypiques mises en évidence par méthode."""
    t0 = incident["occurred_at"]
    lo, hi = t0 - pd.Timedelta(hours=ZOOM_HOURS), t0 + pd.Timedelta(hours=ZOOM_HOURS // 2)
    t = d["telemetry"][(d["telemetry"]["machine_code"] == machine) & d["telemetry"]["measured_at"].between(lo, hi)]
    t = t.sort_values("measured_at")
    an = d["anomalies"][(d["anomalies"]["machine_code"] == machine) & d["anomalies"]["measured_at"].between(lo, hi)]
    inc = d["incidents"][(d["incidents"]["machine_code"] == machine) & d["incidents"]["occurred_at"].between(lo, hi)]
    markers = {"saturation": ("X", "#a50f15"), "mad": ("o", "#e6550d"), "iqr": ("s", "#fdae6b"), "lof": ("D", "#756bb1")}
    fig, axes = plt.subplots(len(CURVES), 1, figsize=(12, 7.5), sharex=True)
    for ax, col in zip(axes, CURVES):
        ax.plot(t["measured_at"], t[col], color="#08519c", lw=1, marker=".", ms=3)
        for method, (m, c) in markers.items():
            hit = an[(an["method"] == method) & an["column_name"].isin([col, "*"])]
            pts = t[t["_bronze_hash"].isin(hit["bronze_hash"])]
            if len(pts):
                ax.scatter(pts["measured_at"], pts[col], marker=m, s=38, facecolors="none", edgecolors=c,
                           linewidths=1.3, label=method, zorder=5)
        for _, r in inc.iterrows():
            ax.axvline(r["occurred_at"], color="black", ls="--", lw=1)
            ax.text(r["occurred_at"], ax.get_ylim()[1], f" sév. {r['severity']}", fontsize=7, va="top")
        ax.set_ylabel(f"{col}\n({UNITS[col]})")
    handles, labels = axes[0].get_legend_handles_labels()
    for ax in axes[1:]:
        h, lab = ax.get_legend_handles_labels()
        for hh, ll in zip(h, lab):
            if ll not in labels:
                handles.append(hh)
                labels.append(ll)
    axes[0].legend(handles, labels, loc="upper left", fontsize=7, ncol=4)
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %Hh"))
    axes[0].set_title(f"{machine} — {ZOOM_HOURS} h avant / {ZOOM_HOURS // 2} h après l'incident {incident['incident_id']} "
                      f"(sévérité {incident['severity']}, {t0:%d/%m/%Y %H:%M}) ; tirets : incidents déclarés")
    info = {"incident": incident["incident_id"], "at": f"{t0:%d/%m/%Y %H:%M}", "severity": int(incident["severity"]),
            "anomalies_24h": int(incident["anomalies_24h"]), "incidents_in_window": len(inc),
            "methods_in_window": ", ".join(f"{k} {v}" for k, v in an.drop_duplicates(["bronze_hash", "method"])
                                           ["method"].value_counts().items())}
    return _save(fig, out_dir, "10_zoom_incident.png"), info


def plot_boxplots(d: dict, out_dir: Path) -> tuple[Path, pd.DataFrame]:
    """Boîtes à moustaches par machine, regroupées et colorées par modèle."""
    t = d["telemetry"].copy()
    cap = d["machine"].set_index("machine_code")["max_hourly_capacity_pieces"]
    t["production / capacité"] = t["pieces_produced"] / t["machine_code"].map(cap)
    cols = ["temperature_c", "pressure_bar", "voltage_mean_v", "rotation_mean_rpm", "production / capacité"]
    order = d["machine"].sort_values(["model", "machine_code"])["machine_code"].tolist()
    fig, axes = plt.subplots(len(cols), 1, figsize=(12, 13), sharex=True)
    for ax, col in zip(axes, cols):
        sns.boxplot(data=t, x="machine_code", y=col, hue="model", order=order, dodge=False, fliersize=1,
                    linewidth=0.7, ax=ax, legend=ax is axes[0])
        ax.set_xlabel("")
    axes[0].legend(title="modèle", ncol=4, fontsize=7, loc="upper right")
    axes[-1].axhline(1, color="red", ls=":", lw=1)
    axes[-1].tick_params(axis="x", rotation=45)
    axes[0].set_title("Distribution des mesures par machine, regroupées par modèle")
    stats = t.groupby("model")[MEASURES].median().round(2)
    stats["machines"] = d["machine"].groupby("model").size()
    return _save(fig, out_dir, "11_boites_par_modele.png"), stats.reset_index()


def plot_histograms(d: dict, out_dir: Path) -> Path:
    """Histogrammes (densité) de chaque mesure par modèle : les groupes sont-ils comparables ?"""
    t = d["telemetry"]
    fig, axes = plt.subplots(1, len(MEASURES), figsize=(15, 3.4))
    for ax, col in zip(axes, MEASURES):
        sns.histplot(data=t, x=col, hue="model", stat="density", common_norm=False, element="step", fill=False,
                     bins=60, ax=ax, legend=ax is axes[-1])
        ax.set(xlabel=f"{col} ({UNITS[col]})", ylabel="densité" if ax is axes[0] else "")
    axes[0].set_title("Histogrammes par modèle (densités normalisées par modèle)", loc="left")
    return _save(fig, out_dir, "12_histogrammes_par_modele.png")


def method_overlap(d: dict) -> pd.DataFrame:
    """Combinaisons de méthodes qui signalent une même ligne (toutes machines)."""
    sets = d["anomalies"].groupby("bronze_hash")["method"].agg(lambda s: " + ".join(sorted(set(s))))
    out = sets.value_counts().rename_axis("Methods").reset_index(name="Rows")
    out["%"] = (100 * out["Rows"] / out["Rows"].sum()).round(1)
    return out


def plot_mad_vs_lof(d: dict, machine: str, out_dir: Path) -> tuple[Path, dict]:
    """Score MAD maximal (5 mesures) vs facteur LOF pour toutes les lignes complètes d'une machine."""
    t = d["telemetry"][d["telemetry"]["machine_code"] == machine]
    complete = t.dropna(subset=MEASURES)
    x = complete[MEASURES].astype("float64")
    z = x.apply(silver.robust_z).abs().max(axis=1)
    iqr = (x.quantile(0.75) - x.quantile(0.25)).replace(0, 1)
    lof = LocalOutlierFactor(n_neighbors=silver.LOF_NEIGHBORS).fit((x - x.median()) / iqr)
    score = pd.Series(-lof.negative_outlier_factor_, index=x.index)
    mad_hit, lof_hit = z > silver.MAD_THRESHOLD, score > silver.LOF_THRESHOLD
    cat = np.select([mad_hit & lof_hit, mad_hit, lof_hit], ["MAD et LOF", "MAD seul", "LOF seul"], "aucune")
    overlap = method_overlap(d)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [1.3, 1]})
    palette = {"aucune": "#bdbdbd", "MAD seul": "#e6550d", "LOF seul": "#756bb1", "MAD et LOF": "#a50f15"}
    sns.scatterplot(x=z, y=score, hue=cat, palette=palette, s=8, linewidth=0, ax=ax,
                    hue_order=["aucune", "MAD seul", "LOF seul", "MAD et LOF"])
    ax.axvline(silver.MAD_THRESHOLD, color="#e6550d", ls=":")
    ax.axhline(silver.LOF_THRESHOLD, color="#756bb1", ls=":")
    ax.set(xscale="symlog", yscale="log", xlabel="max |score MAD| sur les 5 mesures", ylabel="facteur LOF",
           title=f"{machine} — MAD (une mesure à la fois) vs LOF (combinaison)")
    top = overlap.head(10).iloc[::-1]
    ax2.barh(top["Methods"], top["Rows"], color="#6baed6")
    for i, (n, p) in enumerate(zip(top["Rows"], top["%"])):
        ax2.text(n, i, f" {n} ({p} %)", va="center", fontsize=7)
    ax2.set(title="Toutes machines — combinaisons de méthodes par ligne", xlabel="lignes signalées")
    ax2.set_xlim(0, top["Rows"].max() * 1.3)
    counts = pd.Series(cat).value_counts().to_dict()
    return _save(fig, out_dir, "13_mad_vs_lof.png"), {"machine": machine, "rows": len(x), **counts}


def correlations(d: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    t = d["telemetry"][MEASURES].astype("float64")
    present = t.notna().astype(int)
    pairs = present.T @ present
    return t.corr("pearson").round(2), t.corr("spearman").round(2), pairs


def plot_correlations(d: dict, out_dir: Path) -> tuple[Path, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    pearson, spearman, pairs = correlations(d)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    for ax, m, name in ((axes[0], pearson, "Pearson (linéaire)"), (axes[1], spearman, "Spearman (monotone)")):
        sns.heatmap(m, annot=True, fmt=".2f", vmin=-1, vmax=1, cmap="RdBu_r", square=True, cbar=ax is axes[1], ax=ax)
        ax.set_title(name)
    fig.suptitle(f"Corrélations entre mesures — lignes retenues ; couples présents : {int(pairs.values.min())} "
                 f"à {int(pairs.values.max())}", fontsize=10)
    return _save(fig, out_dir, "14_correlations.png"), pearson, spearman, pairs


def before_after(engine: Engine, d: dict) -> pd.DataFrame:
    """Quantiles par mesure : Bronze (toutes lignes, 'nan' = absent) vs Silver (lignes retenues)."""
    b = pd.read_sql(text("SELECT " + ", ".join(MEASURES) + " FROM bronze.telemetry"), engine)
    b = b.apply(lambda s: pd.to_numeric(s.where(~s.isin(["nan", ""])), errors="coerce"))
    rows = []
    for col in MEASURES:
        for label, s in (("Bronze", b[col]), ("Silver", d["telemetry"][col].astype("float64"))):
            q = s.quantile([0.01, 0.25, 0.5, 0.75, 0.99])
            rows.append({"Measure": col, "Layer": label, "Rows": int(s.notna().sum()), "Missing": int(s.isna().sum()),
                         "Mean": round(s.mean(), 3), "P01": round(q[0.01], 3), "Q1": round(q[0.25], 3),
                         "Median": round(q[0.5], 3), "Q3": round(q[0.75], 3), "P99": round(q[0.99], 3)})
    return pd.DataFrame(rows), b


def plot_before_after(d: dict, bronze_values: pd.DataFrame, out_dir: Path) -> Path:
    fig, axes = plt.subplots(1, len(MEASURES), figsize=(15, 3.2))
    for ax, col in zip(axes, MEASURES):
        lo, hi = bronze_values[col].quantile([0.001, 0.999])
        bins = np.linspace(lo, hi, 60)
        ax.hist(bronze_values[col].dropna(), bins=bins, histtype="step", color="#636363", lw=1.6, label="Bronze")
        ax.hist(d["telemetry"][col].dropna().astype(float), bins=bins, histtype="step", color="#e6550d", lw=1,
                label="Silver")
        ax.set(xlabel=f"{col}", yticks=[])
    axes[0].legend(fontsize=7)
    axes[0].set_title("Avant / après : distributions Bronze (toutes lignes) vs Silver (retenues)", loc="left")
    return _save(fig, out_dir, "15_avant_apres.png")


def conflict_gaps(d: dict) -> pd.DataFrame:
    """Écart (max − min) au sein de chaque groupe en conflit, rapporté à l'écart-type de la mesure en Silver."""
    rows = pd.DataFrame([{**(json.loads(r) if isinstance(r, str) else r), "group_id": g}
                         for g, r in zip(d["conflicts"]["group_id"], d["conflicts"]["row_data"])])
    out = []
    for col in MEASURES:
        gap = rows.groupby("group_id")[col].agg(lambda s: pd.to_numeric(s, errors="coerce").max()
                                                - pd.to_numeric(s, errors="coerce").min())
        std = d["telemetry"][col].astype(float).std()
        out.append(pd.DataFrame({"Measure": col, "Gap": gap, "Gap / Std": gap / std}))
    return pd.concat(out, ignore_index=True)


def plot_conflict_gaps(gaps: pd.DataFrame, out_dir: Path) -> tuple[Path, pd.DataFrame]:
    fig, ax = plt.subplots(figsize=(10, 3.6))
    data = gaps.dropna()
    sns.boxplot(data=data, x="Measure", y="Gap / Std", color="#fdae6b", fliersize=2, ax=ax)
    ax.axhline(0.1, color="grey", ls=":", lw=1)
    ax.text(-0.4, 0.101, "0,1 écart-type", fontsize=7, color="grey", va="bottom")
    ax.set_ylim(0, 0.12)
    ax.set(ylabel="écart dans le groupe / écart-type", xlabel="",
           title="Doubles transmissions (même machine, même heure) : taille des écarts entre lignes du groupe")
    summary = data.groupby("Measure").agg(Groups=("Gap", "size"), Median_Gap=("Gap", "median"),
                                          Max_Gap=("Gap", "max"), Median_Ratio=("Gap / Std", "median"),
                                          Share_Below_0_1_Std=("Gap / Std", lambda s: round(100 * (s < 0.1).mean(), 1)))
    return _save(fig, out_dir, "16_ecarts_conflits.png"), summary.round(4).reset_index()


# ---------------------------------------------------------------------------------------------
# Rapport
# ---------------------------------------------------------------------------------------------


def _md(df: pd.DataFrame, index: bool = False) -> list[str]:
    if index:
        df = df.reset_index()
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(str(v).replace("|", "\\|") for v in r) + " |" for r in df.itertuples(index=False)]
    return [head, sep, *body]


def write_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "silver" / f"{begin:%Y-%m-%d}"
    fig = {k: p.relative_to(out_dir).as_posix() for k, p in r["figures"].items()}
    y, z, ml = r["year"], r["zoom"], r["mad_lof"]
    corr = r["pearson"].where(~np.eye(len(r["pearson"]), dtype=bool)).stack()
    strongest = corr.abs().sort_values(ascending=False).index[0]
    ba = r["before_after"]
    lines = [
        "# Silver — Phase 4 : graphiques", "",
        "> Lecture seule des tables `silver.*`. Pour chaque graphique : la question posée (guide, §4), la lecture et "
        "l'usage. Les graphiques des absences et de la complétude sont ceux de la phase 1 (`reception_*.md`).", "",
        f"- Silver RunId: {r['run_id']}",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Machine de focus : **{y['machine']}** (la plus signalée) ; incident de focus : **{z['incident']}**", "",
        "## 1. Courbes dans le temps, avec incidents et maintenances", "",
        "**Question** : le pic est-il isolé ? Suit-il un changement connu ?", "",
        f"![Courbes]({fig['year']})", "",
        f"**Lecture** : {y['machine']} — {y['days']} jours, {y['incidents']} incidents dont {y['incidents_grave']} de "
        f"sévérité ≥ 4, {y['maintenances']} maintenances, {y['anomalous_rows']} heures atypiques "
        f"(maximum {y['max_anomalies_day']} le {y['max_anomalies_date']}).", "",
        f"![Zoom]({fig['zoom']})", "",
        f"**Lecture** : incident {z['incident']} (sévérité {z['severity']}, {z['at']}), précédé de "
        f"{z['anomalies_24h']} heures atypiques dans les 24 h ; méthodes dans la fenêtre : {z['methods_in_window']} ; "
        f"{z['incidents_in_window']} incident(s) déclarés dans la fenêtre.", "",
        "**Usage** : séparer erreur probable et phénomène métier ; proposer des fenêtres de mesures antérieures à "
        "l'incident pour le Gold.", "",
        "## 2. Boîtes à moustaches et histogrammes par groupe comparable", "",
        "**Question** : comparons-nous des choses de même nature ?", "",
        f"![Boîtes]({fig['boxplots']})", "",
        f"![Histogrammes]({fig['histograms']})", "",
        "Médianes par modèle :", "", *_md(r["model_stats"]), "",
        "**Usage** : décider du niveau de comparaison des seuils (machine ou modèle) ; aucune suppression.", "",
        "## 3. Valeurs atypiques : MAD vs LOF", "",
        "**Question** : les méthodes repèrent-elles les mêmes lignes ?", "",
        f"![MAD vs LOF]({fig['mad_lof']})", "",
        f"**Lecture** ({ml['machine']}, {ml['rows']} lignes complètes) : "
        + ", ".join(f"{k} {v}" for k, v in ml.items() if k not in ("machine", "rows")) + ".", "",
        "Combinaisons de méthodes, toutes machines :", "", *_md(r["overlap"]), "",
        "**Usage** : le MAD repère une mesure extrême, le LOF une **combinaison** inhabituelle de mesures "
        "individuellement normales ; les deux sont complémentaires (Q11).", "",
        "## 4. Corrélations entre mesures", "",
        "**Question** : quelles mesures évoluent ensemble ?", "",
        f"![Corrélations]({fig['correlations']})", "",
        "Pearson :", "", *_md(r["pearson"], index=True), "",
        "Spearman :", "", *_md(r["spearman"], index=True), "",
        "Couples de valeurs présents :", "", *_md(r["pairs"], index=True), "",
        f"**Lecture** : corrélation la plus forte (Pearson) : {strongest[0]} / {strongest[1]} = "
        f"{r['pearson'].loc[strongest]:.2f}. Une corrélation n'est pas une causalité.", "",
        "**Usage** : hypothèses de variables pour le Gold.", "",
        "## 5. Avant / après", "",
        "**Question** : le traitement a-t-il changé l'histoire racontée par les données ?", "",
        f"![Avant après]({fig['before_after']})", "",
        *_md(ba), "",
        "**Lecture** : les quantiles Bronze et Silver sont comparés mesure par mesure ; seules les doubles "
        "transmissions écartées (Q03 : 1re ligne gardée, ≈ 1 % de la télémétrie) sont absentes du Silver, aucune "
        "valeur n'est modifiée ni estimée.", "",
        f"![Écarts des doubles transmissions]({fig['conflicts']})", "",
        *_md(r["conflict_summary"]), "",
        "**Lecture** : taille des écarts entre les lignes d'un même groupe (même machine, même heure), rapportée à la "
        "variabilité normale de la mesure — justifie la règle Q03 (doubles transmissions : écarts négligeables, "
        "garder la 1re ligne ne change pas l'information).", "",
    ]
    path = out_dir / f"graphiques_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    begin = datetime.now()
    out_dir = project_root / "artifacts" / "silver" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    d = load_silver(engine)
    machine, incident = pick_focus(d)
    r: dict = {"run_id": d["run"]["run_id"].iloc[0], "figures": {}}
    r["figures"]["year"], r["year"] = plot_year(d, machine, out_dir)
    r["figures"]["zoom"], r["zoom"] = plot_zoom(d, machine, incident, out_dir)
    r["figures"]["boxplots"], r["model_stats"] = plot_boxplots(d, out_dir)
    r["figures"]["histograms"] = plot_histograms(d, out_dir)
    r["overlap"] = method_overlap(d)
    r["figures"]["mad_lof"], r["mad_lof"] = plot_mad_vs_lof(d, machine, out_dir)
    r["figures"]["correlations"], r["pearson"], r["spearman"], r["pairs"] = plot_correlations(d, out_dir)
    r["before_after"], bronze_values = before_after(engine, d)
    r["figures"]["before_after"] = plot_before_after(d, bronze_values, out_dir)
    r["figures"]["conflicts"], r["conflict_summary"] = plot_conflict_gaps(conflict_gaps(d), out_dir)
    return r, write_report(r, begin, datetime.now(), project_root)
