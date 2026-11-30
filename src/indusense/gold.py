"""Gold — préparation du jeu de données de prédiction des arrêts non planifiés. Plan : docs/PLAN_GOLD.md.

Phase 1 (ce module, partie « réception ») : lecture seule du schéma `silver` — « qu'avons-nous reçu ? ».
Manifeste Silver -> Gold, périmètre (lignes retenues seulement), contrôles, événements cibles (arrêts non planifiés),
maturité des labels, couverture de la télémétrie, état des questions, décision go / no-go. Aucune écriture en base.

Décisions de cadrage (client, 30/11/2026 — `docs/FORMULAIRE_SILVER.md`, sections D et E) :
- cible  : arrêt non planifié = incident lié à une maintenance **réactive**, daté par l'incident (D5, G-Q2) ;
- lien   : le **dernier incident de la même machine** au plus 24 h avant la maintenance réactive (G-Q3) — le lien
  `related_incident_id` de la source est incohérent (24 / 25 sur une autre machine) et n'est gardé qu'en comparaison ;
- horizon : 7 jours ; une prédiction par jour et par machine (G-Q1) ;
- un label dont l'horizon n'est pas entièrement observé est **inconnu**, jamais 0 (règle 2 du plan).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # fichiers PNG, sans fenêtre
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sqlalchemy import Engine, text  # noqa: E402

from indusense.db import PROJECT_ROOT  # noqa: E402
from indusense.dictionary import question_status  # noqa: E402

SILVER = "silver"
TABLES = ("telemetry", "releves_incidents", "maintenance", "machine")
MEASURES = ["temperature_c", "pressure_bar", "voltage_mean_v", "rotation_mean_rpm", "pieces_produced"]

# Cadrage décidé par le client (30/11)
TARGET_MAINTENANCE_TYPE = "reactive"
HORIZON_DAYS = 7
PREDICTION_GRAIN = "jour"            # une prédiction par jour et par machine, en fin de journée (00:00 UTC du lendemain)
LINK_MAX_DELAY_HOURS = 24            # G-Q3 : incident de la même machine au plus 24 h avant la maintenance réactive
DECISIONS = [
    {"Id": "D5", "Sujet": "Cible", "Décision": "arrêts non planifiés = maintenances réactives uniquement"},
    {"Id": "G-Q1", "Sujet": "Horizon, grain, cible", "Décision": "7 jours ; une prédiction par jour et par machine ; "
                                                                 "cible gardée malgré le faible nombre d'arrêts"},
    {"Id": "G-Q2", "Sujet": "Instant de l'arrêt", "Décision": "l'incident lié (`occurred_at`) — la mention « délai de "
                                                              "plusieurs semaines normal » reposait sur le lien erroné, "
                                                              "remplacée par G-Q3"},
    {"Id": "G-Q3", "Sujet": "Lien incident ↔ maintenance", "Décision": "dernier incident de la même machine, au plus "
                                                                     f"{LINK_MAX_DELAY_HOURS} h avant la maintenance "
                                                                     "réactive ; incohérence signalée dans le Silver "
                                                                     "(règle de contrat `warning`)"},
]

# Palette de référence (skill dataviz, mode clair) : identité par série, texte en encres neutres
BLUE, ORANGE = "#257de0", "#f47230"
INK, INK_2, GRID, SURFACE_MUTED = "#191919", "#666666", "#e5e5e5", "#f2f2f2"


# ---------------------------------------------------------------------------------------------
# Lecture (lecture seule)
# ---------------------------------------------------------------------------------------------


def _utc(df: pd.DataFrame, *cols: str) -> pd.DataFrame:
    for c in cols:
        df[c] = pd.to_datetime(df[c], utc=True)
    return df


def read_silver(engine: Engine) -> dict[str, pd.DataFrame]:
    """Tables Silver utiles au Gold (lignes retenues) + registres et journal d'exécution."""
    q = lambda sql: pd.read_sql(text(sql), engine)  # noqa: E731
    d = {
        "run": q(f"SELECT * FROM {SILVER}._run_log"),
        "telemetry": _utc(q(f"SELECT machine_code, measured_at, {', '.join(MEASURES)}, "
                            "cardinality(_missing) AS n_missing, cardinality(_quality_flags) AS n_flags "
                            f"FROM {SILVER}.telemetry"), "measured_at"),
        "incidents": _utc(q(f"SELECT incident_id, machine_code, occurred_at, severity FROM {SILVER}.releves_incidents"),
                          "occurred_at"),
        "maintenance": _utc(q(f"SELECT maintenance_id, machine_code, maintenance_at, maintenance_type, action_type, "
                              f"related_incident_id, duration_hours FROM {SILVER}.maintenance"), "maintenance_at"),
        "machine": q(f"SELECT machine_code, model, production_line, criticality, max_hourly_capacity_pieces "
                     f"FROM {SILVER}.machine"),
        "status": q(f"""SELECT table_name, 'copie' AS statut, count(*) AS n FROM {SILVER}._copies GROUP BY 1
                        UNION ALL SELECT table_name, 'conflit', count(*) FROM {SILVER}._conflicts GROUP BY 1
                        UNION ALL SELECT table_name, 'quarantaine', count(DISTINCT bronze_hash)
                                  FROM {SILVER}._quarantine GROUP BY 1"""),
        "bronze": q(" UNION ALL ".join(f"SELECT '{t}' AS table_name, count(*) AS n FROM bronze.{t}" for t in TABLES)),
        "columns": q(f"SELECT table_name, column_name, data_type FROM information_schema.columns "
                     f"WHERE table_schema = '{SILVER}' AND table_name IN ({', '.join(repr(t) for t in TABLES)})"),
    }
    return d


# ---------------------------------------------------------------------------------------------
# Manifeste, périmètre, contrôles
# ---------------------------------------------------------------------------------------------


def manifest(d: dict) -> pd.DataFrame:
    run = d["run"]
    if len(run) != 1:
        raise ValueError(f"{len(run)} exécutions dans silver._run_log : une seule attendue (rechargement complet)")
    r = run.iloc[0]
    return pd.DataFrame([
        {"Item": "Exécution Silver (run_id)", "Value": r["run_id"]},
        {"Item": "Statut de l'exécution", "Value": r["status"]},
        {"Item": "Fin de l'exécution (UTC)", "Value": f"{pd.Timestamp(r['ended_at']):%d/%m/%Y %H:%M}"},
        {"Item": "Version du dictionnaire", "Value": r["dictionary_version"]},
        {"Item": "Versions des contrats", "Value": r["contract_versions"]},
        {"Item": "Lots Bronze", "Value": r["bronze_batches"]},
    ])


def perimeter(d: dict) -> pd.DataFrame:
    """Bronze -> Silver par table : seules les lignes retenues entrent dans le Gold."""
    bronze = d["bronze"].set_index("table_name")["n"]
    status = d["status"].pivot_table(index="table_name", columns="statut", values="n", aggfunc="sum", fill_value=0)
    key = {"telemetry": "telemetry", "releves_incidents": "incidents", "maintenance": "maintenance",
           "machine": "machine"}
    rows = []
    for t in TABLES:
        st = status.loc[t] if t in status.index else pd.Series(dtype=int)
        row = {"Table": t, "Bronze": int(bronze[t]), "Retenues (→ Gold)": len(d[key[t]]),
               **{s.capitalize(): int(st.get(s, 0)) for s in ("copie", "conflit", "quarantaine")}}
        row["Check"] = "OK" if row["Retenues (→ Gold)"] + row["Copie"] + row["Conflit"] + row["Quarantaine"] \
            == row["Bronze"] else "KO"
        rows.append(row)
    return pd.DataFrame(rows)


def checks(d: dict) -> pd.DataFrame:
    """Contrôles préalables au Gold."""
    tel, inc, mnt = d["telemetry"], d["incidents"], d["maintenance"]
    types = d["columns"].set_index(["table_name", "column_name"])["data_type"]
    tz_cols = [("telemetry", "measured_at"), ("releves_incidents", "occurred_at"), ("maintenance", "maintenance_at")]
    known_machines = set(d["machine"]["machine_code"])
    rows = [
        ("Exécution Silver au statut OK", d["run"]["status"].iloc[0] == "OK", d["run"]["status"].iloc[0]),
        ("Aucun conflit en attente (Q03 résolue)", int(d["status"].query("statut == 'conflit'")["n"].sum()) == 0,
         f"{int(d['status'].query('statut == \"conflit\"')['n'].sum())} lignes en conflit"),
        ("Clé (machine, heure) unique en télémétrie", not tel.duplicated(["machine_code", "measured_at"]).any(),
         f"{int(tel.duplicated(['machine_code', 'measured_at']).sum())} doublons"),
        ("Horodatages en UTC (TIMESTAMPTZ, Q07)",
         all(types.get(c) == "timestamp with time zone" for c in tz_cols),
         ", ".join(f"{t}.{c} = {types.get((t, c))}" for t, c in tz_cols)),
        ("Machines connues du référentiel (télémétrie, incidents, maintenance)",
         set(tel["machine_code"]) | set(inc["machine_code"]) | set(mnt["machine_code"]) <= known_machines,
         f"{len(known_machines)} machines au référentiel"),
        ("Maintenance réactive toujours liée à un incident retenu",
         mnt.query("maintenance_type == @TARGET_MAINTENANCE_TYPE")["related_incident_id"].isin(inc["incident_id"]).all(),
         f"{int((mnt['maintenance_type'] == TARGET_MAINTENANCE_TYPE).sum())} maintenances réactives"),
    ]
    linked = link_consistency(mnt, inc)
    bad = int((~linked["Same Machine"]).sum())
    out = pd.DataFrame([{"Check": c, "Status": "OK" if ok else "KO", "Detail": det} for c, ok, det in rows])
    matched = int(linked["Nearest Delay (h)"].le(LINK_MAX_DELAY_HOURS).sum())
    link = pd.DataFrame([
        # Incohérence de la source : connue et contournée par la règle G-Q3 -> avertissement, pas un blocage
        {"Check": LINK_CHECK, "Status": "WARN" if bad else "OK",
         "Detail": f"{bad} / {len(linked)} maintenances réactives sur une autre machine que l'incident lié "
                   "(`related_incident_id` non utilisé, G-Q3)"},
        {"Check": f"Maintenance réactive précédée d'un incident de la même machine (≤ {LINK_MAX_DELAY_HOURS} h, G-Q3)",
         "Status": "OK" if matched == len(linked) else "KO",
         "Detail": f"{matched} / {len(linked)} ; délai {linked['Nearest Delay (h)'].min()} à "
                   f"{linked['Nearest Delay (h)'].max()} h"},
    ])
    return pd.concat([out, link], ignore_index=True)


# ---------------------------------------------------------------------------------------------
# Cohérence du lien incident <-> maintenance réactive (constat du 30/11, question G-Q3)
# ---------------------------------------------------------------------------------------------

LINK_CHECK = "Machine de la maintenance réactive = machine de l'incident lié"


def link_consistency(maintenance: pd.DataFrame, incidents: pd.DataFrame) -> pd.DataFrame:
    """Compare, pour chaque maintenance réactive, l'incident désigné par `related_incident_id` et le dernier incident
    de la **même machine** avant la maintenance (lien retenu par le client, G-Q3)."""
    m = maintenance[maintenance["maintenance_type"] == TARGET_MAINTENANCE_TYPE].sort_values("maintenance_at")
    inc = incidents.sort_values("occurred_at")
    linked = m.merge(inc.rename(columns={"incident_id": "related_incident_id", "machine_code": "incident_machine",
                                         "occurred_at": "related_at", "severity": "related_severity"}),
                     on="related_incident_id", how="left")
    nearest = pd.merge_asof(linked, inc.rename(columns={"incident_id": "nearest_incident_id",
                                                        "occurred_at": "nearest_at", "severity": "nearest_severity"}),
                            left_on="maintenance_at", right_on="nearest_at", by="machine_code", direction="backward")
    return pd.DataFrame({
        "Maintenance": nearest["maintenance_id"], "Machine": nearest["machine_code"],
        "Maintenance At": nearest["maintenance_at"].dt.strftime("%d/%m/%Y %H:%M"),
        "Related Incident": nearest["related_incident_id"], "Related Machine": nearest["incident_machine"],
        "Related Delay (d)": ((nearest["maintenance_at"] - nearest["related_at"]).dt.total_seconds() / 86400).round(1),
        "Same Machine": nearest["machine_code"] == nearest["incident_machine"],
        "Nearest Same-Machine Incident": nearest["nearest_incident_id"],
        "Nearest Delay (h)": ((nearest["maintenance_at"] - nearest["nearest_at"]).dt.total_seconds() / 3600).round(1),
        "Nearest Severity": nearest["nearest_severity"],
    })


def link_summary(linked: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([
        {"Lien": "`related_incident_id` (source)",
         "Même machine": f"{int(linked['Same Machine'].sum())} / {len(linked)}",
         "Délai jusqu'à la maintenance": f"{linked['Related Delay (d)'].min()} à {linked['Related Delay (d)'].max()} j "
                                         f"(médiane {linked['Related Delay (d)'].median()} j), croissant avec le n° de maintenance"},
        {"Lien": "dernier incident de la même machine",
         "Même machine": f"{len(linked)} / {len(linked)}",
         "Délai jusqu'à la maintenance": f"{linked['Nearest Delay (h)'].min()} à {linked['Nearest Delay (h)'].max()} h "
                                         f"(médiane {linked['Nearest Delay (h)'].median()} h) ; sévérité "
                                         f"{int(linked['Nearest Severity'].min())} à {int(linked['Nearest Severity'].max())}"},
    ])


# ---------------------------------------------------------------------------------------------
# Événements cibles et maturité des labels
# ---------------------------------------------------------------------------------------------


def unplanned_stops_source_link(maintenance: pd.DataFrame, incidents: pd.DataFrame) -> pd.DataFrame:
    """Comparaison seulement : arrêts selon `related_incident_id` (lien de la source, écarté par G-Q3)."""
    reactive = maintenance[maintenance["maintenance_type"] == TARGET_MAINTENANCE_TYPE]
    ev = reactive.merge(incidents, left_on="related_incident_id", right_on="incident_id", how="inner",
                        suffixes=("_maintenance", ""))
    ev = ev.rename(columns={"occurred_at": "stop_at", "machine_code_maintenance": "maintenance_machine"})
    ev["delay_days"] = (ev["maintenance_at"] - ev["stop_at"]).dt.total_seconds() / 86400
    cols = ["machine_code", "incident_id", "stop_at", "severity", "maintenance_id", "maintenance_machine",
            "maintenance_at", "delay_days"]
    return ev[cols].sort_values("stop_at").reset_index(drop=True)


def unplanned_stops(maintenance: pd.DataFrame, incidents: pd.DataFrame,
                    max_delay_hours: float = LINK_MAX_DELAY_HOURS) -> pd.DataFrame:
    """Arrêts non planifiés (G-Q3) : pour chaque maintenance réactive, le **dernier incident de la même machine** au
    plus `max_delay_hours` avant elle ; l'arrêt est daté par cet incident (G-Q2). Une maintenance réactive sans
    incident dans ce délai ne donne pas d'arrêt daté (comptée dans le rapport)."""
    m = maintenance[maintenance["maintenance_type"] == TARGET_MAINTENANCE_TYPE].sort_values("maintenance_at")
    inc = incidents.sort_values("occurred_at")
    ev = pd.merge_asof(m, inc, left_on="maintenance_at", right_on="occurred_at", by="machine_code",
                       direction="backward", tolerance=pd.Timedelta(hours=max_delay_hours)) \
        .rename(columns={"occurred_at": "stop_at"}).dropna(subset=["stop_at"])
    ev["maintenance_machine"] = ev["machine_code"]
    ev["delay_days"] = (ev["maintenance_at"] - ev["stop_at"]).dt.total_seconds() / 86400
    cols = ["machine_code", "incident_id", "stop_at", "severity", "maintenance_id", "maintenance_machine",
            "maintenance_at", "delay_days"]
    return ev[cols].sort_values("stop_at").reset_index(drop=True)


def label_maturity(stops: pd.DataFrame, maintenance: pd.DataFrame, incidents: pd.DataFrame,
                   max_delay: pd.Timedelta | None = None) -> dict:
    """Jusqu'où un label est-il connu ?

    Un incident ne devient « arrêt non planifié » qu'une fois la maintenance réactive enregistrée. La maintenance est
    connue jusqu'à `maintenance_end`. Au-delà de `cutoff = maintenance_end - max_delay`, un incident peut encore
    devenir un arrêt : le label y est inconnu. `max_delay` = délai maximal de la règle de lien (G-Q3 : 24 h) ; à
    défaut, le délai le plus long observé (comparaison du lien de la source)."""
    maintenance_end = maintenance["maintenance_at"].max()
    if max_delay is None:
        max_delay = pd.Timedelta(days=float(stops["delay_days"].max()))
    cutoff = maintenance_end - max_delay
    return {
        "maintenance_end": maintenance_end, "max_delay_days": round(max_delay.total_seconds() / 86400, 1),
        "median_delay_days": round(float(stops["delay_days"].median()), 1),
        "min_delay_days": round(float(stops["delay_days"].min()), 1),
        "cutoff": cutoff, "last_stop": stops["stop_at"].max(),
        "incidents_after_cutoff": int((incidents["occurred_at"] > cutoff).sum()),
        "stops_after_cutoff": int((stops["stop_at"] > cutoff).sum()),
    }


def mature_days(telemetry: pd.DataFrame, cutoff: pd.Timestamp, horizon_days: int = HORIZON_DAYS) -> pd.DataFrame:
    """Jours de prédiction possibles par machine : t = fin de journée ; mûr si t + horizon <= cutoff."""
    days = telemetry.assign(day=telemetry["measured_at"].dt.floor("D")).groupby("machine_code")["day"] \
        .agg(["min", "max"])
    rows = []
    for m, r in days.iterrows():
        for day in pd.date_range(r["min"], r["max"], freq="D"):
            t = day + pd.Timedelta(days=1)
            rows.append({"machine_code": m, "day": day, "predicted_at": t,
                         "mature": t + pd.Timedelta(days=horizon_days) <= cutoff})
    return pd.DataFrame(rows)


def label_preview(days: pd.DataFrame, stops: pd.DataFrame, horizon_days: int = HORIZON_DAYS) -> pd.DataFrame:
    """Aperçu (phase 2 à venir) : label = au moins un arrêt de la machine dans ]t ; t + horizon]."""
    out = days.copy()
    h = pd.Timedelta(days=horizon_days).value
    ns = lambda s: np.array([t.value for t in s], dtype="int64")  # noqa: E731 (instants UTC en nanosecondes)
    label = np.zeros(len(out), dtype="int64")
    for m, idx in out.groupby("machine_code").groups.items():
        s = np.sort(ns(stops.loc[stops["machine_code"] == m, "stop_at"]))
        if not len(s):
            continue
        t = ns(out.loc[idx, "predicted_at"])
        # nombre d'arrêts dans ]t ; t + h] = (arrêts <= t + h) - (arrêts <= t)
        n = np.searchsorted(s, t + h, side="right") - np.searchsorted(s, t, side="right")
        label[out.index.get_indexer(idx)] = (n > 0).astype("int64")
    out["label"] = pd.array(label, dtype="Int64")
    out.loc[~out["mature"], "label"] = pd.NA
    return out


def stops_by_machine(stops: pd.DataFrame, machine: pd.DataFrame) -> pd.DataFrame:
    g = stops.groupby("machine_code").agg(Stops=("incident_id", "size"), First=("stop_at", "min"),
                                         Last=("stop_at", "max"), Median_Delay_Days=("delay_days", "median"))
    out = machine[["machine_code", "model", "criticality"]].merge(g, left_on="machine_code", right_index=True,
                                                                    how="left")
    out["Stops"] = out["Stops"].fillna(0).astype(int)
    for c in ("First", "Last"):
        out[c] = out[c].dt.strftime("%d/%m/%Y").fillna("-")
    out["Median_Delay_Days"] = out["Median_Delay_Days"].round(1).fillna("-")
    return out.sort_values("machine_code").reset_index(drop=True)


def stops_by_month(stops: pd.DataFrame, cutoff: pd.Timestamp, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    months = pd.period_range(start.tz_localize(None), end.tz_localize(None), freq="M")
    counts = stops["stop_at"].dt.tz_localize(None).dt.to_period("M").value_counts()
    return pd.DataFrame({"Month": [str(m) for m in months], "Stops": [int(counts.get(m, 0)) for m in months],
                         "Labels": ["mûrs" if m.to_timestamp(how="end").tz_localize("UTC") <= cutoff
                                    else ("en partie mûrs" if m.to_timestamp().tz_localize("UTC") <= cutoff
                                          else "non mûrs") for m in months]})


# ---------------------------------------------------------------------------------------------
# Couverture de la télémétrie
# ---------------------------------------------------------------------------------------------


def telemetry_coverage(telemetry: pd.DataFrame) -> pd.DataFrame:
    """Heures présentes / attendues et heures complètes par machine (base des fenêtres glissantes)."""
    g = telemetry.groupby("machine_code")
    out = pd.DataFrame({"First": g["measured_at"].min(), "Last": g["measured_at"].max(), "Hours": g.size(),
                        "Hours With Missing": g["n_missing"].apply(lambda s: int((s > 0).sum())),
                        "Hours Flagged": g["n_flags"].apply(lambda s: int((s > 0).sum()))})
    out["Expected Hours"] = ((out["Last"] - out["First"]).dt.total_seconds() // 3600 + 1).astype(int)
    out["Coverage %"] = (100 * out["Hours"] / out["Expected Hours"]).round(2)
    out["Complete %"] = (100 * (out["Hours"] - out["Hours With Missing"]) / out["Hours"]).round(2)
    for c in ("First", "Last"):
        out[c] = out[c].dt.strftime("%d/%m/%Y %H:%M")
    return out.reset_index()[["machine_code", "First", "Last", "Expected Hours", "Hours", "Coverage %",
                              "Hours With Missing", "Complete %", "Hours Flagged"]]


# ---------------------------------------------------------------------------------------------
# Questions et décision
# ---------------------------------------------------------------------------------------------


def questions_state() -> pd.DataFrame:
    rows = [{"Id": q, "Sujet": s, "Statut": st} for q, (s, st) in sorted(question_status().items())]
    return pd.DataFrame(rows)


def reception_decision(chk: pd.DataFrame, maturity: dict, preview: pd.DataFrame,
                       qs: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    mature = preview[preview["mature"]]
    pos = int(mature["label"].sum())
    open_q = qs[qs["Statut"] == "ouverte"]["Id"].tolist()
    balance = pd.DataFrame([
        {"Point": "Contrôles préalables", "Result": f"{int((chk['Status'] == 'OK').sum())} / {len(chk)} OK"},
        {"Point": "Questions métier ouvertes", "Result": ", ".join(open_q) or "aucune"},
        {"Point": "Période des labels mûrs",
         "Result": f"{mature['predicted_at'].min():%d/%m/%Y} → {mature['predicted_at'].max():%d/%m/%Y} "
                   f"(limite {maturity['cutoff']:%d/%m/%Y})"},
        {"Point": "Jours-machine mûrs / positifs (aperçu)",
         "Result": f"{len(mature)} / {pos} ({100 * pos / len(mature):.1f} %)"},
        {"Point": "Jours-machine exclus (label non mûr)", "Result": str(int((~preview['mature']).sum()))},
    ])
    ko = chk[chk["Status"] == "KO"]["Check"].tolist()
    if ko:
        return balance, "NO-GO — un contrôle préalable est en échec"
    if open_q:
        return balance, "GO GOLD AVEC RÉSERVES — questions métier encore ouvertes"
    warn = chk[chk["Status"] == "WARN"]["Check"].tolist()
    return balance, ("GO GOLD — Silver conforme et questions décidées ; réserves : peu d'arrêts non planifiés "
                     f"({maturity.get('n_stops', '?')}), labels non mûrs après le {maturity['cutoff']:%d/%m/%Y}"
                     + (f" ; avertissement : {', '.join(warn)} (contourné par G-Q3)" if warn else ""))


# ---------------------------------------------------------------------------------------------
# Graphiques
# ---------------------------------------------------------------------------------------------


def _style(ax) -> None:
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK_2, labelsize=8)
    ax.title.set_color(INK)


def _save(fig, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor="white")
    plt.close(fig)
    return path


def plot_stops_timeline(stops: pd.DataFrame, incidents: pd.DataFrame, maturity: dict, machines: list[str],
                        out_dir: Path, title: str = "", name: str = "G01_arrets_non_planifies.png") -> Path:
    """G01 — incidents, arrêts non planifiés et maintenances réactives par machine ; zone des labels non mûrs."""
    fig, ax = plt.subplots(figsize=(11, 5.2))
    _style(ax)
    y = {m: i for i, m in enumerate(sorted(machines, reverse=True))}
    start = min(incidents["occurred_at"].min(), stops["stop_at"].min())
    end = max(incidents["occurred_at"].max(), maturity["maintenance_end"])
    ax.axvspan(maturity["cutoff"], end, color=SURFACE_MUTED, zorder=0)
    close = (maturity["maintenance_end"] - maturity["cutoff"]) < pd.Timedelta(days=20)
    if not close:
        ax.text(maturity["cutoff"] + (end - maturity["cutoff"]) / 2, len(y) - 0.4, "labels non mûrs",
                ha="center", va="bottom", fontsize=8, color=INK_2)
    ax.scatter(incidents["occurred_at"], incidents["machine_code"].map(y), s=6, color="#c4c4c4", lw=0,
               label="incident (tous)", zorder=2)
    for _, r in stops.iterrows():   # trait incident -> maintenance (oblique si la maintenance est sur une autre machine)
        ax.plot([r["stop_at"], r["maintenance_at"]], [y[r["machine_code"]], y[r["maintenance_machine"]]],
                color=INK_2, lw=1, zorder=3)
    # incident (gros point) dessous, maintenance (petit losange) dessus : les deux restent visibles s'ils sont proches
    ax.scatter(stops["stop_at"], stops["machine_code"].map(y), s=70, color=BLUE, edgecolor="white", lw=1.5,
               label="arrêt non planifié (incident lié)", zorder=4)
    ax.scatter(stops["maintenance_at"], stops["maintenance_machine"].map(y), s=30, marker="D", color=ORANGE,
               edgecolor="white", lw=1.2, label="maintenance réactive", zorder=5)
    marks = ([(maturity["cutoff"], f"limite de maturité ≈ fin de la maintenance {maturity['maintenance_end']:%d/%m/%Y}",
               "right")] if close else
             [(maturity["cutoff"], f"limite de maturité {maturity['cutoff']:%d/%m/%Y}", "center"),
              (maturity["maintenance_end"], f"fin de la maintenance {maturity['maintenance_end']:%d/%m/%Y}", "center")])
    for x, lab, ha in marks:
        ax.axvline(x, color=INK_2, ls="--", lw=1, zorder=1)
        ax.text(x, -0.9, lab, rotation=0, ha=ha, va="top", fontsize=7, color=INK_2)
    ax.set_yticks(list(y.values()), list(y.keys()))
    ax.set_ylim(-1.6, len(y) - 0.1)
    ax.set_xlim(start - pd.Timedelta(days=5), end + pd.Timedelta(days=5))
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_title(title or "Arrêts non planifiés : incident → maintenance réactive (trait), par machine", loc="left",
                 fontsize=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, frameon=False, fontsize=8)
    return _save(fig, out_dir, name)


def plot_delays(stops: pd.DataFrame, maturity: dict, out_dir: Path) -> Path:
    """G02 — délai entre l'incident et la maintenance réactive (un point par arrêt)."""
    fig, ax = plt.subplots(figsize=(9, 2.8))
    _style(ax)
    d = stops.sort_values("delay_days").reset_index(drop=True)
    ax.hlines(range(len(d)), 0, d["delay_days"], color=GRID, lw=1)
    ax.scatter(d["delay_days"], range(len(d)), s=40, color=BLUE, edgecolor="white", lw=1.5, zorder=3)
    med = maturity["median_delay_days"]
    ax.axvline(med, color=INK_2, ls="--", lw=1)
    ax.text(med, len(d) - 0.5, f" médiane {med:.0f} j", fontsize=8, color=INK_2, va="bottom")
    ax.text(d["delay_days"].iloc[-1], len(d) - 1, f"  max {maturity['max_delay_days']:.0f} j", fontsize=8,
            color=INK_2, va="center")
    ax.set_yticks([])
    ax.set_xlabel("jours entre l'incident et la maintenance réactive", fontsize=8, color=INK_2)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_title(f"Lien de la source (écarté, G-Q3) : délai incident → maintenance réactive ({len(d)} arrêts)",
                 loc="left", fontsize=10)
    return _save(fig, out_dir, "G02_delai_incident_maintenance.png")


# ---------------------------------------------------------------------------------------------
# Rapport
# ---------------------------------------------------------------------------------------------


def _md(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["_(aucune ligne)_"]
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in r) + " |"
            for r in df.itertuples(index=False)]
    return [head, sep, *body]


def write_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = {p.stem: p.relative_to(out_dir).as_posix() for p in r["figures"]}
    m = r["maturity"]
    lines = [
        "# Gold — Phase 1 : réception du Silver", "",
        "> Lecture seule du schéma `silver` : aucune transformation, aucune écriture. Question : **qu'avons-nous reçu "
        "pour construire le jeu de données de prédiction des arrêts non planifiés ?**", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Target: arrêt non planifié = incident lié à une maintenance `{TARGET_MAINTENANCE_TYPE}`, daté par l'incident",
        f"- Link (G-Q3): dernier incident de la même machine, au plus {LINK_MAX_DELAY_HOURS} h avant la maintenance",
        f"- Horizon: {HORIZON_DAYS} jours — Grain: une prédiction par {PREDICTION_GRAIN} et par machine",
        f"- Decision: **{r['decision']}**", "",
        "## 1. Manifeste Silver → Gold", "",
        *_md(r["manifest"]), "",
        "## 2. Périmètre : seules les lignes retenues entrent dans le Gold", "",
        *_md(r["perimeter"]), "",
        "Les lignes non retenues restent tracées dans les registres Silver (`_copies`, `_conflicts`, `_quarantine`) ; "
        "elles ne sont jamais reprises dans le Gold.", "",
        "## 3. Contrôles préalables", "",
        *_md(r["checks"]), "",
        "## 4. Lien incident ↔ maintenance réactive (G-Q3)", "",
        "Le lien de la source `maintenance.related_incident_id` est incohérent : la maintenance réactive est presque "
        "toujours sur une autre machine que l'incident lié, et le délai croît régulièrement avec le n° de maintenance "
        "(identifiants liés ≈ 0,7 × l'incident de la même machine : lien probablement décalé à la génération). "
        f"**Décision du client (G-Q3, 30/11)** : l'arrêt est le **dernier incident de la même machine**, au plus "
        f"{LINK_MAX_DELAY_HOURS} h avant la maintenance réactive ; `related_incident_id` n'est pas utilisé. "
        "L'incohérence est signalée dans le Silver (règle de contrat `equalsReference`, `warning`).", "",
        *_md(r["link_summary"]), "",
        "Détail par maintenance réactive :", "",
        *_md(r["linked"]), "",
        "Conséquences des deux liens sur la cible :", "",
        *_md(r["scenarios"]), "",
        f"![Lien retenu]({fig.get('G01_arrets_non_planifies', '')})", "",
        f"![Lien de la source, écarté]({fig.get('G03_lien_source_ecarte', '')})", "",
        "## 4 bis. Événements cibles (lien retenu)", "",
        f"**{len(r['stops'])} arrêts** sur {int((r['by_machine']['Stops'] > 0).sum())} machines "
        f"(maintenances réactives précédées d'un incident de la même machine). Maintenances proactives (arrêts "
        f"planifiés) : {int((r['maintenance_types'].get('proactive', 0)))} — ce ne sont **pas** des positifs.", "",
        *_md(r["by_machine"]), "",
        *_md(r["by_month"]), "",
        "## 5. Maturité des labels", "",
        f"- Maintenance connue jusqu'au **{m['maintenance_end']:%d/%m/%Y %H:%M}** (UTC).",
        f"- Délai incident → maintenance réactive (lien retenu) : {round(m['min_delay_days'] * 24, 1)} h au minimum, "
        f"**{round(m['median_delay_days'] * 24, 1)} h en médiane** ; délai maximal de la règle : "
        f"**{LINK_MAX_DELAY_HOURS} h** (G-Q3).",
        f"- Limite de maturité = fin de la maintenance − {LINK_MAX_DELAY_HOURS} h = **{m['cutoff']:%d/%m/%Y %H:%M}** ; "
        f"dernier arrêt connu : {m['last_stop']:%d/%m/%Y %H:%M} ; arrêts après la limite : {m['stops_after_cutoff']}.",
        f"- **{m['incidents_after_cutoff']} incidents** postérieurs à la limite pourraient encore être suivis d'une "
        "maintenance réactive non enregistrée : leur label est **inconnu** (pas 0). Un jour de prédiction `t` est mûr "
        "si `t + horizon` ≤ limite.", "",
        "Pour mémoire, avec le lien de la source (écarté), les délais allaient de 2 à 103 jours et la limite tombait au "
        "17/02/2026 :", "",
        f"![Délais du lien de la source]({fig.get('G02_delai_incident_maintenance', '')})", "",
        "Aperçu des labels (définition de la phase 2, calculée ici pour vérifier la faisabilité) :", "",
        *_md(r["preview_summary"]), "",
        "## 6. Couverture de la télémétrie (base des fenêtres glissantes)", "",
        *_md(r["coverage"]), "",
        "Absences (Q02) conservées en Silver ; elles seront comptées et comblées dans le Gold (phase 4, réglages "
        "calculés sur le train).", "",
        "## 7. Questions et décisions", "",
        *_md(r["questions"]), "",
        *_md(pd.DataFrame(DECISIONS)), "",
        "## 8. Bilan de réception", "",
        *_md(r["balance"]), "",
        f"**Décision : {r['decision']}**", "",
    ]
    path = out_dir / f"reception_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def link_scenario(name: str, stops: pd.DataFrame, d: dict, max_delay: pd.Timedelta | None = None) -> dict:
    """Conséquences d'une règle de lien sur la cible : maturité, jours mûrs, positifs, arrêts par mois."""
    mat = label_maturity(stops, d["maintenance"], d["incidents"], max_delay)
    pv = label_preview(mature_days(d["telemetry"], mat["cutoff"]), stops)
    mature = pv[pv["mature"]]
    months = stops["stop_at"].dt.tz_localize(None).dt.to_period("M").value_counts().sort_index()
    return {"Lien": name, "Arrêts": len(stops), "Machines": stops["machine_code"].nunique(),
            "Délai médian": f"{stops['delay_days'].median() * 24:.1f} h" if stops["delay_days"].max() < 1
            else f"{stops['delay_days'].median():.1f} j",
            "Limite de maturité": f"{mat['cutoff']:%d/%m/%Y}",
            "Jours-machine mûrs": len(mature), "Positifs": int(mature["label"].sum()),
            "Taux %": round(100 * float(mature["label"].mean()), 1),
            "Dernier arrêt": f"{stops['stop_at'].max():%d/%m/%Y}",
            "Mois sans arrêt connu (fin de période)": ", ".join(
                str(p) for p in pd.period_range(months.index.max() + 1,
                                                 d["incidents"]["occurred_at"].max().tz_localize(None).to_period("M"),
                                                 freq="M")) or "aucun"}


def run(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 1 complète : lecture du Silver, contrôles, cible, maturité, couverture, graphiques, rapport."""
    begin = datetime.now()
    d = read_silver(engine)
    linked = link_consistency(d["maintenance"], d["incidents"])
    rule_delay = pd.Timedelta(hours=LINK_MAX_DELAY_HOURS)
    stops = unplanned_stops(d["maintenance"], d["incidents"])                  # règle G-Q3 (retenue)
    stops_source = unplanned_stops_source_link(d["maintenance"], d["incidents"])  # comparaison
    maturity = label_maturity(stops, d["maintenance"], d["incidents"], rule_delay)
    maturity["n_stops"] = len(stops)
    days = mature_days(d["telemetry"], maturity["cutoff"])
    preview = label_preview(days, stops)
    mature = preview[preview["mature"]]
    r: dict = {
        "data": d, "stops": stops, "maturity": maturity, "preview": preview,
        "manifest": manifest(d), "perimeter": perimeter(d), "checks": checks(d),
        "by_machine": stops_by_machine(stops, d["machine"]),
        "by_month": stops_by_month(stops, maturity["cutoff"], d["incidents"]["occurred_at"].min(),
                                   d["incidents"]["occurred_at"].max()),
        "maintenance_types": d["maintenance"]["maintenance_type"].value_counts().to_dict(),
        "coverage": telemetry_coverage(d["telemetry"]),
        "questions": questions_state(),
        "linked": linked, "link_summary": link_summary(linked), "stops_source": stops_source,
        "scenarios": pd.DataFrame([
            link_scenario(f"**dernier incident de la même machine (≤ {LINK_MAX_DELAY_HOURS} h) — retenu (G-Q3)**",
                          stops, d, rule_delay),
            link_scenario("`related_incident_id` (source) — écarté", stops_source, d)]),
        "preview_summary": pd.DataFrame([
            {"Population": "jours-machine possibles", "Rows": len(preview), "Positive": "-", "Rate %": "-"},
            {"Population": "jours-machine mûrs", "Rows": len(mature), "Positive": int(mature["label"].sum()),
             "Rate %": round(100 * float(mature["label"].mean()), 1)},
            {"Population": "jours-machine exclus (label non mûr)", "Rows": int((~preview["mature"]).sum()),
             "Positive": "inconnu", "Rate %": "-"},
        ]),
    }
    r["balance"], r["decision"] = reception_decision(r["checks"], maturity, preview, r["questions"])
    fig_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    r["figures"] = [
        plot_stops_timeline(stops, d["incidents"], maturity, d["machine"]["machine_code"].tolist(), fig_dir,
                            f"Lien retenu (G-Q3) : dernier incident de la même machine ≤ {LINK_MAX_DELAY_HOURS} h → "
                            "maintenance réactive (points superposés)"),
        plot_delays(stops_source, label_maturity(stops_source, d["maintenance"], d["incidents"]), fig_dir),
        plot_stops_timeline(stops_source, d["incidents"],
                            label_maturity(stops_source, d["maintenance"], d["incidents"]),
                            d["machine"]["machine_code"].tolist(), fig_dir,
                            "Lien de la source `related_incident_id` (écarté, G-Q3) : incident → maintenance réactive",
                            "G03_lien_source_ecarte.png"),
    ]
    return r, write_report(r, begin, datetime.now(), project_root)



# =============================================================================================
# Phase 2 — Définir la cible (table des labels, une ligne par jour et par machine)
# =============================================================================================

# Colonnes d'explication du label : jamais des variables d'entrée (elles regardent le futur). Exclues des features
# en phase 3 et marquées dans le dictionnaire Gold.
LEAKAGE_COLUMNS = ["next_stop_incident_id", "next_stop_at", "hours_to_next_stop"]


def target_table(telemetry: pd.DataFrame, stops: pd.DataFrame, cutoff: pd.Timestamp,
                 horizon_days: int = HORIZON_DAYS) -> pd.DataFrame:
    """Une ligne par (machine, jour) : t = fin du jour (00:00 UTC du lendemain), label = au moins un arrêt non
    planifié de la machine dans ]t ; t + horizon]. Label inconnu (NA) si t + horizon > limite de maturité, avec motif.
    Le prochain arrêt de la fenêtre (identifiant, instant, délai) est gardé pour l'évaluation par arrêt."""
    out = label_preview(mature_days(telemetry, cutoff, horizon_days), stops, horizon_days)
    h = pd.Timedelta(days=horizon_days)
    out["label_status"] = np.where(out["mature"], "mûr", "non mûr")
    out["exclusion_reason"] = np.where(out["mature"], "",
                                       f"label non mûr : t + {horizon_days} j > {cutoff:%d/%m/%Y %H:%M}")
    nxt = pd.merge_asof(out.sort_values("predicted_at").reset_index(),
                        stops[["machine_code", "stop_at", "incident_id"]].sort_values("stop_at"),
                        left_on="predicted_at", right_on="stop_at", by="machine_code", direction="forward",
                        allow_exact_matches=False).set_index("index").sort_index()
    in_window = nxt["stop_at"].notna() & (nxt["stop_at"] <= nxt["predicted_at"] + h) & out["mature"]
    out["next_stop_incident_id"] = nxt["incident_id"].where(in_window)
    out["next_stop_at"] = nxt["stop_at"].where(in_window)
    out["hours_to_next_stop"] = ((nxt["stop_at"] - nxt["predicted_at"]).dt.total_seconds() / 3600).where(in_window) \
        .round(1)
    out["label"] = out["label"].astype("Int8")
    out["day"] = out["day"].dt.date
    cols = ["machine_code", "day", "predicted_at", "label", "label_status", "exclusion_reason", *LEAKAGE_COLUMNS]
    return out[cols].sort_values(["predicted_at", "machine_code"]).reset_index(drop=True)


def target_checks(t: pd.DataFrame, stops: pd.DataFrame, cutoff: pd.Timestamp,
                  horizon_days: int = HORIZON_DAYS) -> pd.DataFrame:
    mature = t[t["label_status"] == "mûr"]
    covered = set(mature["next_stop_incident_id"].dropna())
    stops_in = stops[stops["stop_at"] <= cutoff]
    rows = [
        ("Clé (machine, jour) unique", not t.duplicated(["machine_code", "day"]).any(),
         f"{len(t)} lignes"),
        ("Label 0 / 1 sur les lignes mûres, inconnu (NA) sur les autres",
         bool(mature["label"].isin([0, 1]).all()) and bool(t.loc[t["label_status"] != "mûr", "label"].isna().all()),
         f"{len(mature)} mûres, {len(t) - len(mature)} non mûres"),
        ("Toute ligne non mûre a un motif d'exclusion",
         bool((t.loc[t["label_status"] != "mûr", "exclusion_reason"] != "").all()), "-"),
        ("Positif si et seulement si un arrêt est dans la fenêtre",
         bool(((mature["label"] == 1) == mature["next_stop_incident_id"].notna()).all()), "-"),
        ("Chaque arrêt avant la limite produit au moins un jour positif",
         set(stops_in["incident_id"]) <= covered,
         f"{len(covered)} / {len(stops_in)} arrêts couverts"),
        (f"Aucune fenêtre mûre ne dépasse la limite de maturité ({cutoff:%d/%m/%Y %H:%M})",
         bool((mature["predicted_at"] + pd.Timedelta(days=horizon_days) <= cutoff).all()), "-"),
    ]
    return pd.DataFrame([{"Check": c, "Status": "OK" if ok else "KO", "Detail": det} for c, ok, det in rows])


def target_counts(t: pd.DataFrame, by: str) -> pd.DataFrame:
    """Comptes de labels par classe (0 / 1 / inconnu) selon `by` ('machine_code' ou 'month')."""
    df = t.assign(month=pd.to_datetime(t["day"]).dt.to_period("M").astype(str))
    g = df.groupby(by)
    out = pd.DataFrame({"Rows": g.size(),
                        "Label 0": g["label"].apply(lambda s: int((s == 0).sum())),
                        "Label 1": g["label"].apply(lambda s: int((s == 1).sum())),
                        "Unknown": g["label"].apply(lambda s: int(s.isna().sum())),
                        "Stops In Window": g["next_stop_incident_id"].nunique()})
    known = out["Label 0"] + out["Label 1"]
    out["Positive %"] = (100 * out["Label 1"] / known.where(known > 0)).round(1).fillna(0)
    return out.reset_index()


def plot_positives_by_month(counts: pd.DataFrame, out_dir: Path) -> Path:
    """G04 — jours-machine positifs par mois (une série) ; mois non mûrs signalés."""
    fig, ax = plt.subplots(figsize=(10, 3.4))
    _style(ax)
    x = np.arange(len(counts))
    ax.bar(x, counts["Label 1"], width=0.7, color=BLUE, edgecolor="white", lw=2, zorder=3)
    for i, r in counts.iterrows():
        txt = f"{int(r['Label 1'])}" if r["Label 0"] + r["Label 1"] else "non mûr"
        ax.text(i, r["Label 1"] + 0.5, txt, ha="center", va="bottom", fontsize=8, color=INK_2)
    ax.set_xticks(x, counts["month"], fontsize=8)
    ax.set_ylabel("jours-machine positifs", fontsize=8, color=INK_2)
    ax.set_ylim(0, max(1, counts["Label 1"].max()) * 1.18)
    ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
    ax.set_title("Label = 1 : arrêt non planifié dans les 7 jours — jours-machine positifs par mois", loc="left",
                 fontsize=10)
    return _save(fig, out_dir, "G04_positifs_par_mois.png")


def plot_positives_by_machine(counts: pd.DataFrame, out_dir: Path) -> Path:
    """G05 — jours-machine positifs par machine (étiquette : nombre d'arrêts)."""
    fig, ax = plt.subplots(figsize=(10, 3.4))
    _style(ax)
    x = np.arange(len(counts))
    ax.bar(x, counts["Label 1"], width=0.7, color=BLUE, edgecolor="white", lw=2, zorder=3)
    for i, r in counts.iterrows():
        n = int(r["Stops In Window"])
        ax.text(i, r["Label 1"] + 0.5, f"{n} arrêt" + ("s" if n > 1 else ""), ha="center", va="bottom",
                fontsize=7, color=INK_2)
    ax.set_xticks(x, counts["machine_code"], fontsize=8)
    ax.set_ylabel("jours-machine positifs", fontsize=8, color=INK_2)
    ax.set_ylim(0, max(1, counts["Label 1"].max()) * 1.18)
    ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
    ax.set_title("Jours-machine positifs par machine (étiquette : nombre d'arrêts non planifiés)", loc="left",
                 fontsize=10)
    return _save(fig, out_dir, "G05_positifs_par_machine.png")


def write_target_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = {p.stem: p.relative_to(out_dir).as_posix() for p in r["figures"]}
    t, m = r["targets"], r["maturity"]
    mature = t[t["label_status"] == "mûr"]
    lines = [
        "# Gold — Phase 2 : définir la cible", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Silver Run: {r['silver_run']}",
        f"- Status: **{r['status']}**", "",
        "## 1. Définition", "",
        "| Élément | Définition | Décision |",
        "|---------|------------|----------|",
        "| Ligne | une machine × un jour | G-Q1 |",
        "| Instant de prédiction `t` | fin du jour : 00:00 UTC du lendemain (les mesures du jour sont connues) | G3 |",
        f"| Arrêt non planifié | dernier incident de la même machine au plus {LINK_MAX_DELAY_HOURS} h avant une "
        "maintenance **réactive**, daté par l'incident | D5, G-Q2, G-Q3 |",
        f"| Label | 1 si au moins un arrêt de la machine dans `]t ; t + {HORIZON_DAYS} j]`, 0 si aucun (absence "
        "observée) | G1, G2 |",
        f"| Label inconnu | `t + {HORIZON_DAYS} j` > limite de maturité ({m['cutoff']:%d/%m/%Y %H:%M} = fin de la "
        f"maintenance − {LINK_MAX_DELAY_HOURS} h) : ligne gardée, label NA, motif — **jamais 0** | Règle 2 du plan |",
        "| Maintenances proactives | arrêts planifiés : **pas** des positifs | D5 |", "",
        "Colonnes d'explication (évaluation par arrêt) : " + ", ".join(f"`{c}`" for c in LEAKAGE_COLUMNS)
        + " — elles regardent le futur : **interdites comme variables** (phase 3).", "",
        "## 2. Contrôles", "",
        *_md(r["checks"]), "",
        "## 3. Bilan des labels", "",
        *_md(pd.DataFrame([
            {"Population": "jours-machine", "Rows": len(t)},
            {"Population": "label 0 (pas d'arrêt dans les 7 jours)", "Rows": int((mature["label"] == 0).sum())},
            {"Population": "label 1 (arrêt dans les 7 jours)", "Rows": int((mature["label"] == 1).sum())},
            {"Population": "label inconnu (non mûr, exclu de l'apprentissage)", "Rows": int(t["label"].isna().sum())},
            {"Population": "arrêts non planifiés couverts", "Rows": int(mature["next_stop_incident_id"].nunique())},
        ])), "",
        f"Taux de positifs (lignes mûres) : **{100 * float(mature['label'].mean()):.1f} %** — déséquilibre à traiter "
        "à l'entraînement (pondération, seuil, métriques adaptées), **pas** dans le Gold (pas de SMOTE).", "",
        "### Par mois", "",
        *_md(r["by_month"]), "",
        f"![Positifs par mois]({fig.get('G04_positifs_par_mois', '')})", "",
        "Aucun arrêt en février et mars 2026 : à prendre en compte pour les bornes du split (phase 5).", "",
        "### Par machine", "",
        *_md(r["by_machine"]), "",
        f"![Positifs par machine]({fig.get('G05_positifs_par_machine', '')})", "",
        "## 4. Exemple", "",
        "Jours positifs qui précèdent le premier arrêt :", "",
        *_md(r["example"].astype(str)), "",
    ]
    path = out_dir / f"cible_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run_target(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 2 : table des labels (en mémoire ; l'export parquet est fait en phase 7), contrôles, comptes, rapport."""
    begin = datetime.now()
    d = read_silver(engine)
    stops = unplanned_stops(d["maintenance"], d["incidents"])
    maturity = label_maturity(stops, d["maintenance"], d["incidents"], pd.Timedelta(hours=LINK_MAX_DELAY_HOURS))
    t = target_table(d["telemetry"], stops, maturity["cutoff"])
    chk = target_checks(t, stops, maturity["cutoff"])
    first = stops.iloc[0]["incident_id"]
    r = {"targets": t, "stops": stops, "maturity": maturity, "checks": chk,
         "silver_run": d["run"]["run_id"].iloc[0],
         "status": "OK" if (chk["Status"] == "OK").all() else "KO",
         "by_month": target_counts(t, "month"), "by_machine": target_counts(t, "machine_code"),
         "example": t[t["next_stop_incident_id"] == first][["machine_code", "day", "predicted_at", "label",
                                                              "next_stop_incident_id", "next_stop_at",
                                                              "hours_to_next_stop"]]}
    fig_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    r["figures"] = [plot_positives_by_month(r["by_month"], fig_dir),
                    plot_positives_by_machine(r["by_machine"], fig_dir)]
    return r, write_target_report(r, begin, datetime.now(), project_root)
