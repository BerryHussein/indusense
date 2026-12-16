"""Gold — préparation du jeu de données de prédiction des arrêts non planifiés. Plan : docs/medallion/PLAN_GOLD.md.

Phase 1 (ce module, partie « réception ») : lecture seule du schéma `silver` — « qu'avons-nous reçu ? ».
Manifeste Silver -> Gold, périmètre (lignes retenues seulement), contrôles, événements cibles (arrêts non planifiés),
maturité des labels, couverture de la télémétrie, état des questions, décision go / no-go. Aucune écriture en base.

Décisions de cadrage (client, 30/11/2026 — `docs/medallion/FORMULAIRE_SILVER.md`, sections D et E) :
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
INCIDENT_TYPES = ["type_surchauffe", "type_baisse_pression", "type_vibration", "type_bruit_mecanique",
                  "type_surconsommation", "type_blocage_mecanique", "type_alarme_capteur", "type_arret_urgence",
                  "type_defaut_qualite"]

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
                            "cardinality(_missing) AS n_missing, cardinality(_quality_flags) AS n_flags, "
                            "EXISTS (SELECT 1 FROM unnest(_quality_flags) f WHERE starts_with(f, 'atypique_')) "
                            "AS is_atypical, "
                            "EXISTS (SELECT 1 FROM unnest(_quality_flags) f WHERE starts_with(f, 'atypique_saturation')) "
                            "AS is_physical_limit "
                            f"FROM {SILVER}.telemetry"), "measured_at"),
        "incidents": _utc(q(f"SELECT incident_id, machine_code, occurred_at, severity, {', '.join(INCIDENT_TYPES)} "
                            f"FROM {SILVER}.releves_incidents"), "occurred_at"),
        "maintenance": _utc(q(f"SELECT maintenance_id, machine_code, maintenance_at, maintenance_type, action_type, "
                              f"related_incident_id, duration_hours FROM {SILVER}.maintenance"), "maintenance_at"),
        "machine": q(f"SELECT machine_code, model, production_line, criticality, max_hourly_capacity_pieces, "
                     "commissioning_date "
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



# =============================================================================================
# Phase 3 — Feature engineering (passé uniquement : tout ce qui est utilisé est strictement antérieur à t)
# =============================================================================================

WINDOWS = {"24h": 1, "72h": 3, "7d": 7}            # fenêtres glissantes, en jours, se terminant à t
TEL_STATS = ["mean", "std", "min", "max", "slope"]
HOUR0 = pd.Timestamp("2025-01-01", tz="UTC")       # origine des heures pour la pente (stabilité numérique)
CATEGORICAL = ["machine_code", "model", "production_line", "criticality"]   # encodées en phase 6
KEY_COLUMNS = ["machine_code", "day", "predicted_at"]
TARGET_COLUMNS = ["label", "label_status", "exclusion_reason"]


def _catalog_row(feature: str, family: str, source: str, window: str, formula: str, unit: str = "-") -> dict:
    return {"feature": feature, "family": family, "source": source, "window": window, "formula": formula,
            "unit": unit}


UNITS = {"temperature_c": "°C", "pressure_bar": "bar", "voltage_mean_v": "V", "rotation_mean_rpm": "tr/min",
         "pieces_produced": "pièces / h"}


def feature_catalog() -> pd.DataFrame:
    """Dictionnaire des variables : une ligne = une variable = une formule = une fenêtre (se terminant à t)."""
    rows = []
    for m in MEASURES:
        for w in WINDOWS:
            rows += [
                _catalog_row(f"{m}_mean_{w}", "mesures glissantes", f"telemetry.{m}", w, "moyenne des heures présentes",
                             UNITS[m]),
                _catalog_row(f"{m}_std_{w}", "mesures glissantes", f"telemetry.{m}", w, "écart-type (n − 1)", UNITS[m]),
                _catalog_row(f"{m}_min_{w}", "mesures glissantes", f"telemetry.{m}", w, "minimum", UNITS[m]),
                _catalog_row(f"{m}_max_{w}", "mesures glissantes", f"telemetry.{m}", w, "maximum", UNITS[m]),
                _catalog_row(f"{m}_slope_{w}", "mesures glissantes", f"telemetry.{m}", w,
                             "pente des moindres carrés (valeur ~ heure)", f"{UNITS[m]} / h"),
            ]
        rows.append(_catalog_row(f"{m}_delta_24h_vs_prev7d", "variations", f"telemetry.{m}", "24h vs 7 j précédents",
                                 "moyenne du jour − moyenne des 7 jours précédents", UNITS[m]))
    for w in WINDOWS:
        rows += [
            _catalog_row(f"missing_hours_{w}", "qualité Silver", "telemetry._missing", w,
                         "heures avec au moins une mesure absente", "heures"),
            _catalog_row(f"atypical_hours_{w}", "qualité Silver", "telemetry._quality_flags", w,
                         "heures signalées atypiques (saturation, MAD, IQR, LOF)", "heures"),
            _catalog_row(f"physical_limit_hours_{w}", "qualité Silver", "telemetry._quality_flags", w,
                         "heures à une limite physique (drapeau saturation, Q04)", "heures"),
        ]
    rows += [
        _catalog_row("history_days", "qualité Silver", "telemetry", "7 j", "jours de télémétrie disponibles (≤ 7)",
                     "jours"),
        _catalog_row("production_ratio_24h", "production", "telemetry.pieces_produced / machine.max_hourly_capacity_pieces",
                     "24h", "production horaire moyenne / cadence nominale (Q05 : peut dépasser 1)"),
        _catalog_row("production_ratio_7d", "production", "telemetry.pieces_produced / machine.max_hourly_capacity_pieces",
                     "7d", "production horaire moyenne / cadence nominale"),
        _catalog_row("days_since_maintenance", "maintenance", "maintenance.maintenance_at", "passé",
                     "jours depuis la dernière maintenance (toutes) ; vide si aucune", "jours"),
        _catalog_row("days_since_proactive", "maintenance", "maintenance (proactive)", "passé",
                     "jours depuis la dernière maintenance proactive ; vide si aucune", "jours"),
        _catalog_row("days_since_reactive", "maintenance", "maintenance (reactive)", "passé",
                     "jours depuis la dernière maintenance réactive ; vide si aucune", "jours"),
        _catalog_row("maintenances_30d", "maintenance", "maintenance", "30 j", "nombre de maintenances"),
        _catalog_row("maintenance_hours_30d", "maintenance", "maintenance.duration_hours", "30 j",
                     "durée cumulée des maintenances", "heures"),
        _catalog_row("incidents_7d", "incidents", "releves_incidents", "7 j", "nombre d'incidents"),
        _catalog_row("incidents_30d", "incidents", "releves_incidents", "30 j", "nombre d'incidents"),
        _catalog_row("max_severity_7d", "incidents", "releves_incidents.severity", "7 j",
                     "sévérité maximale (0 si aucun incident)", "niveau 0–5"),
        _catalog_row("days_since_incident", "incidents", "releves_incidents.occurred_at", "passé",
                     "jours depuis le dernier incident ; vide si aucun", "jours"),
    ]
    rows += [_catalog_row(f"{c}_7d", "incidents", f"releves_incidents.{c}", "7 j", f"nombre d'incidents {c[5:]}")
             for c in INCIDENT_TYPES]
    rows += [
        _catalog_row("dow_sin", "calendrier", "predicted_at", "jour", "sin(2π × jour de la semaine / 7) du jour observé"),
        _catalog_row("dow_cos", "calendrier", "predicted_at", "jour", "cos(2π × jour de la semaine / 7) du jour observé"),
        _catalog_row("machine_age_days", "machine", "machine.commissioning_date", "-", "jours depuis la mise en service",
                     "jours"),
        _catalog_row("max_hourly_capacity_pieces", "machine", "machine.max_hourly_capacity_pieces", "-",
                     "cadence nominale (Q05)", "pièces / h"),
    ]
    rows += [_catalog_row(c, "machine (catégorie)", f"machine.{c}" if c != "machine_code" else "clé", "-",
                          "catégorie brute — encodée en phase 6 (ajustée sur le train)") for c in CATEGORICAL]
    return pd.DataFrame(rows)


def daily_telemetry(telemetry: pd.DataFrame) -> pd.DataFrame:
    """Sommes journalières par machine (valeurs présentes uniquement) : base des fenêtres glissantes."""
    t = telemetry.copy()
    t["day"] = t["measured_at"].dt.floor("D")
    x = (t["measured_at"] - HOUR0).dt.total_seconds() / 3600
    agg = {"hours": ("measured_at", "size"),
           "missing_hours": ("n_missing", lambda s: int((s > 0).sum())),
           "atypical_hours": ("is_atypical", "sum"), "physical_limit_hours": ("is_physical_limit", "sum")}
    for m in MEASURES:
        v = t[m].astype("float64")
        present = v.notna()
        t[f"{m}__n"] = present.astype("float64")
        t[f"{m}__s"] = v.fillna(0.0)
        t[f"{m}__ss"] = (v ** 2).fillna(0.0)
        t[f"{m}__sx"] = x.where(present, 0.0)
        t[f"{m}__sxx"] = (x ** 2).where(present, 0.0)
        t[f"{m}__sxy"] = (x * v).fillna(0.0)
        for k in ("n", "s", "ss", "sx", "sxx", "sxy"):
            agg[f"{m}__{k}"] = (f"{m}__{k}", "sum")
        agg[f"{m}__min"] = (m, "min")
        agg[f"{m}__max"] = (m, "max")
    daily = t.groupby(["machine_code", "day"]).agg(**agg).reset_index()
    # calendrier complet par machine (un jour sans télémétrie garde des sommes nulles)
    full = []
    for mc, g in daily.groupby("machine_code"):
        idx = pd.date_range(g["day"].min(), g["day"].max(), freq="D")
        full.append(g.set_index("day").reindex(idx).rename_axis("day").reset_index().assign(machine_code=mc))
    return pd.concat(full, ignore_index=True)


def telemetry_features(daily: pd.DataFrame) -> pd.DataFrame:
    """Fenêtres 24 h / 72 h / 7 j se terminant à la fin du jour (= t). Fenêtre incomplète (début de série) -> vide."""
    out = daily[["machine_code", "day"]].copy()
    g = daily.groupby("machine_code", group_keys=False)
    roll = lambda col, k, how="sum": g[col].apply(lambda s: getattr(s.rolling(k, min_periods=k), how)())  # noqa: E731
    out["history_days"] = g["hours"].apply(lambda s: s.notna().rolling(7, min_periods=1).sum())
    for w, k in WINDOWS.items():
        for q in ("missing_hours", "atypical_hours", "physical_limit_hours"):
            out[f"{q}_{w}"] = roll(q, k)
        for m in MEASURES:
            n, s_, ss = roll(f"{m}__n", k), roll(f"{m}__s", k), roll(f"{m}__ss", k)
            sx, sxx, sxy = roll(f"{m}__sx", k), roll(f"{m}__sxx", k), roll(f"{m}__sxy", k)
            n_ok = n.where(n > 0)
            out[f"{m}_mean_{w}"] = s_ / n_ok
            out[f"{m}_std_{w}"] = np.sqrt(((ss - s_ ** 2 / n_ok) / (n_ok - 1)).clip(lower=0)).where(n > 1)
            out[f"{m}_min_{w}"] = roll(f"{m}__min", k, "min")
            out[f"{m}_max_{w}"] = roll(f"{m}__max", k, "max")
            den = n * sxx - sx ** 2
            out[f"{m}_slope_{w}"] = ((n * sxy - sx * s_) / den.where(den > 0)).where(n > 2)
    for m in MEASURES:   # moyenne du jour − moyenne des 7 jours précédents (D-7 .. D-1)
        prev_s = g[f"{m}__s"].apply(lambda s: s.shift(1).rolling(7, min_periods=7).sum())
        prev_n = g[f"{m}__n"].apply(lambda s: s.shift(1).rolling(7, min_periods=7).sum())
        out[f"{m}_delta_24h_vs_prev7d"] = out[f"{m}_mean_24h"] - prev_s / prev_n.where(prev_n > 0)
    return out.copy()


def _window_counts(times: np.ndarray, values: np.ndarray, t: np.ndarray, w: np.timedelta64) -> np.ndarray:
    """Somme de `values` pour les événements dans [t − w ; t[ (temps triés, numpy datetime64)."""
    cum = np.concatenate([np.zeros((1, values.shape[1])), np.cumsum(values, axis=0)])
    hi = np.searchsorted(times, t, side="left")
    lo = np.searchsorted(times, t - w, side="left")
    return cum[hi] - cum[lo]


def event_features(keys: pd.DataFrame, incidents: pd.DataFrame, maintenance: pd.DataFrame) -> pd.DataFrame:
    """Historique des incidents et maintenances **strictement avant** t, par machine."""
    out = keys[["machine_code", "day", "predicted_at"]].copy()
    cols = {c: np.full(len(out), np.nan) for c in
            ["days_since_maintenance", "days_since_proactive", "days_since_reactive", "maintenances_30d",
             "maintenance_hours_30d", "incidents_7d", "incidents_30d", "max_severity_7d", "days_since_incident",
             *[f"{c}_7d" for c in INCIDENT_TYPES]]}
    d7, d30 = np.timedelta64(7, "D"), np.timedelta64(30, "D")
    for mc, idx in out.groupby("machine_code").groups.items():
        pos = out.index.get_indexer(idx)
        t = out.loc[idx, "predicted_at"].dt.tz_convert(None).to_numpy("datetime64[ns]")

        def since(times: np.ndarray) -> np.ndarray:
            if not len(times):                       # aucun événement de ce type : vide (jamais inventé)
                return np.full(len(t), np.nan)
            i = np.searchsorted(times, t, side="left")
            last = np.where(i > 0, times[np.maximum(i - 1, 0)], np.datetime64("NaT", "ns"))
            return (t - last) / np.timedelta64(1, "D")

        mnt = maintenance[maintenance["machine_code"] == mc].sort_values("maintenance_at")
        mt = mnt["maintenance_at"].dt.tz_convert(None).to_numpy("datetime64[ns]")
        cols["days_since_maintenance"][pos] = since(mt)
        for kind in ("proactive", "reactive"):
            cols[f"days_since_{kind}"][pos] = since(mt[(mnt["maintenance_type"] == kind).to_numpy()])
        mv = np.column_stack([np.ones(len(mnt)), mnt["duration_hours"].astype(float).to_numpy()])
        c30 = _window_counts(mt, mv, t, d30)
        cols["maintenances_30d"][pos], cols["maintenance_hours_30d"][pos] = c30[:, 0], c30[:, 1]

        inc = incidents[incidents["machine_code"] == mc].sort_values("occurred_at")
        it = inc["occurred_at"].dt.tz_convert(None).to_numpy("datetime64[ns]")
        iv = np.column_stack([np.ones(len(inc)), inc[INCIDENT_TYPES].astype(float).to_numpy()])
        c7, c30i = _window_counts(it, iv, t, d7), _window_counts(it, iv[:, :1], t, d30)
        cols["incidents_7d"][pos], cols["incidents_30d"][pos] = c7[:, 0], c30i[:, 0]
        for j, c in enumerate(INCIDENT_TYPES, start=1):
            cols[f"{c}_7d"][pos] = c7[:, j]
        cols["days_since_incident"][pos] = since(it)
        sev = inc["severity"].astype(float).to_numpy()
        hi, lo = np.searchsorted(it, t, side="left"), np.searchsorted(it, t - d7, side="left")
        cols["max_severity_7d"][pos] = [sev[a:b].max() if b > a else 0.0 for a, b in zip(lo, hi)]
    for c, v in cols.items():
        out[c] = v
    return out.drop(columns=["predicted_at"])


def build_features(d: dict, targets: pd.DataFrame) -> pd.DataFrame:
    """Table Gold (avant imputation, split, encodage) : clé + cible + variables (+ colonnes d'explication)."""
    tel = telemetry_features(daily_telemetry(d["telemetry"]))
    tel["day"] = tel["day"].dt.date
    keys = targets[KEY_COLUMNS]
    ev = event_features(keys, d["incidents"], d["maintenance"])
    mach = d["machine"].copy()
    out = targets.merge(tel, on=["machine_code", "day"], how="left", validate="one_to_one") \
        .merge(ev, on=["machine_code", "day"], how="left", validate="one_to_one") \
        .merge(mach, on="machine_code", how="left", validate="many_to_one").copy()
    cap = out["max_hourly_capacity_pieces"].astype(float)
    out["production_ratio_24h"] = out["pieces_produced_mean_24h"] / cap
    out["production_ratio_7d"] = out["pieces_produced_mean_7d"] / cap
    dow = pd.to_datetime(out["day"]).dt.day_of_week
    out["dow_sin"], out["dow_cos"] = np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)
    out["machine_age_days"] = (pd.to_datetime(out["day"]) - pd.to_datetime(out["commissioning_date"])).dt.days + 1
    features = feature_catalog()["feature"].tolist()
    return out[[*KEY_COLUMNS, *TARGET_COLUMNS, *LEAKAGE_COLUMNS, *[f for f in features if f not in KEY_COLUMNS]]]


def leakage_check(d: dict, targets: pd.DataFrame, gold_df: pd.DataFrame, dates: list[str]) -> pd.DataFrame:
    """Preuve de non-fuite : pour chaque date, les variables recalculées avec les seules données antérieures à t
    doivent être identiques à celles calculées sur toute la période."""
    features = [f for f in feature_catalog()["feature"] if f not in CATEGORICAL]
    rows = []
    for day in dates:
        t = pd.Timestamp(day, tz="UTC") + pd.Timedelta(days=1)
        past = {**d,
                "telemetry": d["telemetry"][d["telemetry"]["measured_at"] < t],
                "incidents": d["incidents"][d["incidents"]["occurred_at"] < t],
                "maintenance": d["maintenance"][d["maintenance"]["maintenance_at"] < t]}
        tg = targets[targets["predicted_at"] <= t]
        a = build_features(past, tg)
        a = a[a["predicted_at"] == t].set_index("machine_code")[features].astype(float)
        b = gold_df[gold_df["predicted_at"] == t].set_index("machine_code")[features].astype(float)
        same = np.isclose(a.to_numpy(), b.loc[a.index].to_numpy(), equal_nan=True, rtol=1e-9, atol=1e-9)
        rows.append({"Date (jour observé)": day, "Machines": len(a), "Variables": len(features),
                     "Valeurs différentes": int((~same).sum()), "Status": "OK" if same.all() else "KO"})
    return pd.DataFrame(rows)


def feature_checks(gold_df: pd.DataFrame, targets: pd.DataFrame, leak: pd.DataFrame) -> pd.DataFrame:
    cat = feature_catalog()
    rows = [
        ("Même lignes que la table de cible", len(gold_df) == len(targets)
         and not gold_df.duplicated(["machine_code", "day"]).any(), f"{len(gold_df)} lignes"),
        ("Aucune colonne d'explication du label parmi les variables",
         not set(LEAKAGE_COLUMNS) & set(cat["feature"]), ", ".join(LEAKAGE_COLUMNS)),
        ("Chaque variable est décrite (dictionnaire Gold)", set(cat["feature"]) <= set(gold_df.columns),
         f"{len(cat)} variables"),
        ("Non-fuite : variables identiques avec les seules données antérieures à t", (leak["Status"] == "OK").all(),
         f"{len(leak)} dates testées"),
        ("Aucune donnée personnelle (pseudonymes opérateur) parmi les colonnes",
         not {c for c in gold_df.columns if "operator" in c or "badge" in c}, "-"),
    ]
    return pd.DataFrame([{"Check": c, "Status": "OK" if ok else "KO", "Detail": det} for c, ok, det in rows])


def missing_by_feature(gold_df: pd.DataFrame) -> pd.DataFrame:
    cat = feature_catalog().set_index("feature")
    na = gold_df[cat.index].isna().sum()
    out = pd.DataFrame({"Family": cat["family"], "Missing": na, "Missing %": (100 * na / len(gold_df)).round(2)})
    return out[out["Missing"] > 0].sort_values("Missing", ascending=False).rename_axis("Feature").reset_index()


def separation(gold_df: pd.DataFrame, top: int = 15) -> pd.DataFrame:
    """Descriptif seulement (aucune sélection ici) : différence de moyenne standardisée positifs / négatifs,
    sur les lignes mûres. Une éventuelle sélection de variables se fera sur le train uniquement."""
    feats = [f for f in feature_catalog()["feature"] if f not in CATEGORICAL]
    m = gold_df[gold_df["label_status"] == "mûr"]
    pos, neg = m[m["label"] == 1][feats].astype(float), m[m["label"] == 0][feats].astype(float)
    sd = m[feats].astype(float).std()
    smd = ((pos.mean() - neg.mean()) / sd.where(sd > 0)).dropna()
    out = smd.reindex(smd.abs().sort_values(ascending=False).index).head(top)
    return pd.DataFrame({"Feature": out.index, "Std Mean Diff": out.round(3).to_numpy(),
                         "Mean (label 1)": pos.mean()[out.index].round(3).to_numpy(),
                         "Mean (label 0)": neg.mean()[out.index].round(3).to_numpy()})


def plot_separation(sep: pd.DataFrame, out_dir: Path) -> Path:
    """G06 — différence de moyenne standardisée (positifs − négatifs), une barre par variable."""
    fig, ax = plt.subplots(figsize=(9, 4.6))
    _style(ax)
    s = sep.iloc[::-1]
    ax.barh(s["Feature"], s["Std Mean Diff"], color=BLUE, edgecolor="white", lw=2, height=0.7, zorder=3)
    ax.axvline(0, color=INK_2, lw=1)
    for y, v in enumerate(s["Std Mean Diff"]):
        ax.text(v + (0.02 if v >= 0 else -0.02), y, f"{v:+.2f}", va="center", ha="left" if v >= 0 else "right",
                fontsize=7, color=INK_2)
    ax.tick_params(axis="y", labelsize=7)
    ax.set_xlabel("(moyenne label 1 − moyenne label 0) / écart-type", fontsize=8, color=INK_2)
    ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
    lim = float(s["Std Mean Diff"].abs().max()) * 1.25
    ax.set_xlim(-lim if (s["Std Mean Diff"] < 0).any() else -0.05, lim)
    ax.set_title("Variables les plus différentes avant un arrêt (descriptif, lignes mûres — aucune sélection)",
                 loc="left", fontsize=10)
    return _save(fig, out_dir, "G06_separation_variables.png")


def write_feature_dictionary(project_root: Path = PROJECT_ROOT) -> tuple[Path, Path]:
    """dictionary/gold.yaml et docs/medallion/DICTIONNAIRE_GOLD.md, générés depuis `feature_catalog` (source de vérité)."""
    import yaml
    cat = pd.concat([feature_catalog(), imputation_catalog()], ignore_index=True)
    roles = {"key": KEY_COLUMNS, "target": TARGET_COLUMNS, "explanation_forbidden_as_feature": LEAKAGE_COLUMNS,
             "learning_filter": ["usable", "observed_days"]}
    doc = {"version": "1.1.0", "date": "2026-11-30",
           "generated_by": "src/indusense/gold.py (feature_catalog) — ne pas modifier à la main",
           "grain": "1 ligne = 1 machine × 1 jour ; t = 00:00 UTC du lendemain",
           "rule": "toute variable n'utilise que des données strictement antérieures à t (fenêtres se terminant à t)",
           "roles": roles, "features": cat.to_dict("records")}
    ypath = project_root / "dictionary" / "gold.yaml"
    ypath.write_text("# Dictionnaire Gold — généré, ne pas modifier à la main\n"
                     + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    lines = ["# Dictionnaire Gold", "",
             "> **Document généré** depuis `src/indusense/gold.py` (`feature_catalog`) — ne pas modifier à la main.", "",
             f"- Grain : {doc['grain']}", f"- Règle : {doc['rule']}", "",
             "## Rôles des colonnes", "",
             "| Rôle | Colonnes |", "|------|----------|",
             f"| Clé | {', '.join(f'`{c}`' for c in KEY_COLUMNS)} |",
             f"| Cible | {', '.join(f'`{c}`' for c in TARGET_COLUMNS)} |",
             f"| Explication du label — **interdite comme variable** | {', '.join(f'`{c}`' for c in LEAKAGE_COLUMNS)} |",
             "| Filtre d'apprentissage (phase 4) — **pas une variable** | `usable` (label mûr et historique ≥ "
             f"{MIN_HISTORY_DAYS} jours), `observed_days` |",
             "", f"## Variables ({len(cat)})", ""]
    for fam, g in cat.groupby("family", sort=False):
        lines += [f"### {fam} ({len(g)})", "", *_md(g.drop(columns="family")), ""]
    mpath = project_root / "docs" / "medallion" / "DICTIONNAIRE_GOLD.md"
    mpath.write_text("\n".join(lines), encoding="utf-8")
    return ypath, mpath


LEAK_TEST_DATES = ["2025-07-15", "2025-11-20", "2026-04-10"]


def write_feature_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = {p.stem: p.relative_to(out_dir).as_posix() for p in r["figures"]}
    g, cat = r["gold"], feature_catalog()
    fam = cat.groupby("family", sort=False).agg(Variables=("feature", "size"),
                                                Exemples=("feature", lambda s: ", ".join(s.head(3)))).reset_index()
    lines = [
        "# Gold — Phase 3 : feature engineering", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Rows: {len(g)} — Variables: {len(cat)} — Status: **{r['status']}**",
        f"- Dictionnaire : `{r['dictionary'][0].relative_to(project_root).as_posix()}`, "
        f"`{r['dictionary'][1].relative_to(project_root).as_posix()}`", "",
        "## 1. Principe", "",
        "Une variable à l'instant `t` (fin du jour) n'utilise que des données **strictement antérieures à `t`** : "
        "télémétrie des heures se terminant au plus tard à `t`, incidents et maintenances antérieurs à `t`. Fenêtres "
        "24 h (le jour), 72 h et 7 jours, toutes se terminant à `t`. Une fenêtre incomplète (début de série) donne une "
        "valeur vide : rien n'est estimé ici (phase 4). Les catégories restent brutes (encodage en phase 6, ajusté "
        "sur le train). Aucune donnée opérateur.", "",
        "## 2. Familles de variables", "",
        *_md(fam), "",
        "## 3. Contrôles", "",
        *_md(r["checks"]), "",
        "### Preuve de non-fuite", "",
        "Pour chaque date, toutes les variables sont recalculées avec les seules données antérieures à `t` puis "
        "comparées à celles calculées sur toute la période :", "",
        *_md(r["leakage"]), "",
        "## 4. Valeurs manquantes (traitées en phase 4)", "",
        *_md(r["missing"]), "",
        "## 5. Lecture descriptive (aucune sélection)", "",
        "Différence de moyenne standardisée entre jours positifs et négatifs (lignes mûres). Indicatif : la sélection "
        "éventuelle de variables se fera **sur le train uniquement** pour éviter une fuite.", "",
        *_md(r["separation"]), "",
        f"![Séparation]({fig.get('G06_separation_variables', '')})", "",
    ]
    path = out_dir / f"variables_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run_features(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 3 : variables (en mémoire ; export parquet en phase 7), dictionnaire Gold, preuve de non-fuite, rapport."""
    begin = datetime.now()
    d = read_silver(engine)
    stops = unplanned_stops(d["maintenance"], d["incidents"])
    maturity = label_maturity(stops, d["maintenance"], d["incidents"], pd.Timedelta(hours=LINK_MAX_DELAY_HOURS))
    targets = target_table(d["telemetry"], stops, maturity["cutoff"])
    gold_df = build_features(d, targets)
    leak = leakage_check(d, targets, gold_df, LEAK_TEST_DATES)
    chk = feature_checks(gold_df, targets, leak)
    r = {"gold": gold_df, "leakage": leak, "checks": chk, "missing": missing_by_feature(gold_df),
         "separation": separation(gold_df), "dictionary": write_feature_dictionary(project_root),
         "status": "OK" if (chk["Status"] == "OK").all() else "KO"}
    fig_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    r["figures"] = [plot_separation(r["separation"], fig_dir)]
    return r, write_feature_report(r, begin, datetime.now(), project_root)



# =============================================================================================
# Phase 4 — Combler les manquants (sans aucun réglage appris des données : pas besoin du split)
# =============================================================================================

# Les variables « jours depuis le dernier … » sont vides quand l'événement n'a jamais eu lieu depuis le début de
# l'observation. Ce n'est pas une mesure perdue : c'est une information (« jamais »). Remplacement déterministe par
# une borne basse (jours depuis le début de l'observation de la machine) + indicateur `never_*`.
STRUCTURAL_FILL = {"days_since_maintenance": "never_maintenance", "days_since_proactive": "never_proactive",
                   "days_since_reactive": "never_reactive", "days_since_incident": "never_incident"}
MIN_HISTORY_DAYS = 8      # 7 jours de fenêtre + 7 jours précédents pour la variation => 8 jours observés au minimum


def imputation_catalog() -> pd.DataFrame:
    """Variables ajoutées en phase 4 (indicateurs d'absence), pour le dictionnaire Gold."""
    return pd.DataFrame([_catalog_row(ind, "indicateurs d'absence", f"{col} (phase 4)", "passé",
                                      f"1 si `{col}` était vide (aucun événement depuis le début de l'observation), "
                                      "0 sinon") for col, ind in STRUCTURAL_FILL.items()])


def history_rule(df: pd.DataFrame, min_days: int = MIN_HISTORY_DAYS) -> pd.DataFrame:
    """Jours d'observation depuis le début de la série de la machine ; moins de `min_days` -> ligne non utilisable
    (fenêtres 7 jours et variation incomplètes), avec motif. Rien n'est estimé."""
    out = df.copy()
    first = pd.to_datetime(out.groupby("machine_code")["day"].transform("min"))
    out["observed_days"] = (pd.to_datetime(out["day"]) - first).dt.days + 1
    short = out["observed_days"] < min_days
    reason = f"historique < {min_days} jours (fenêtres incomplètes)"
    out["exclusion_reason"] = np.where(short, np.where(out["exclusion_reason"] != "",
                                                       out["exclusion_reason"] + " ; " + reason, reason),
                                       out["exclusion_reason"])
    out["usable"] = (out["label_status"] == "mûr") & ~short
    return out


def fill_structural(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Remplace les « jours depuis … » vides par la borne basse « jours depuis le début de l'observation » et ajoute
    l'indicateur `never_*`. Déterministe, sans paramètre appris : identique quel que soit le split."""
    out = df.copy()
    since_start = (out["predicted_at"] - pd.to_datetime(out.groupby("machine_code")["day"].transform("min"))
                   .dt.tz_localize("UTC")).dt.total_seconds() / 86400
    rows = []
    for col, ind in STRUCTURAL_FILL.items():
        miss = out[col].isna()
        out[ind] = miss.astype("int8")
        out[col] = out[col].where(~miss, since_start)
        rows.append({"Column": col, "Method": "borne basse : jours depuis le début de l'observation + indicateur",
                     "Indicator": ind, "Learned From Data": "non", "Filled (all rows)": int(miss.sum()),
                     "Filled (usable rows)": int((miss & out["usable"]).sum())})
    return out, pd.DataFrame(rows)


def missing_after(df: pd.DataFrame) -> pd.DataFrame:
    feats = [*feature_catalog()["feature"], *imputation_catalog()["feature"]]
    u = df[df["usable"]]
    na = u[feats].isna().sum()
    return pd.DataFrame({"Feature": na.index, "Missing (usable rows)": na.to_numpy()}).query("`Missing (usable rows)` > 0")


def usability_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Lignes utilisables pour l'apprentissage et motifs d'exclusion (catégories exclusives)."""
    cat = np.select([df["usable"], df["label_status"] != "mûr"],
                    ["utilisable", "label non mûr"], default=f"historique < {MIN_HISTORY_DAYS} jours")
    g = df.assign(Category=cat).groupby("Category")
    out = pd.DataFrame({"Rows": g.size(), "Label 1": g["label"].apply(lambda s: int((s == 1).sum())),
                        "Label 0": g["label"].apply(lambda s: int((s == 0).sum()))}).reset_index()
    return out.sort_values("Rows", ascending=False).reset_index(drop=True)


def missing_checks(before: pd.DataFrame, after: pd.DataFrame) -> pd.DataFrame:
    feats = [*feature_catalog()["feature"], *imputation_catalog()["feature"]]
    u = after[after["usable"]]
    rows = [
        ("Aucune valeur manquante parmi les variables des lignes utilisables", int(u[feats].isna().sum().sum()) == 0,
         f"{len(u)} lignes utilisables"),
        ("Labels inchangés", before["label"].equals(after["label"]), "-"),
        ("Aucune valeur observée modifiée (seules les cases vides sont comblées)",
         all(before[c].dropna().equals(after.loc[before[c].notna(), c]) for c in STRUCTURAL_FILL), "-"),
        ("Indicateur = 1 exactement là où la valeur était vide",
         all((after[i] == 1).equals(before[c].isna()) for c, i in STRUCTURAL_FILL.items()), "-"),
        ("Chaque ligne non utilisable a un motif",
         bool((after.loc[~after["usable"], "exclusion_reason"] != "").all()), "-"),
        ("Aucun réglage appris des données (pas de médiane, pas de moyenne)", True,
         "remplissages déterministes ; une imputation apprise se ferait sur le train en phase 6"),
    ]
    return pd.DataFrame([{"Check": c, "Status": "OK" if ok else "KO", "Detail": det} for c, ok, det in rows])


def write_missing_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Gold — Phase 4 : combler les manquants", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Status: **{r['status']}**", "",
        "## 1. Principe", "",
        "Le Silver ne comble rien (Q02 : capteur muet ou machine à l'arrêt). Dans le Gold, chaque valeur manquante "
        "est expliquée avant d'être traitée :", "",
        "| Cas | Cause | Traitement | Appris des données ? |",
        "|-----|-------|------------|----------------------|",
        "| Mesure horaire absente | capteur muet, arrêt (Q02) | absorbée par les fenêtres (moyenne des heures présentes) ; "
        "comptée dans `missing_hours_*` | non |",
        f"| Fenêtre incomplète en début de série | moins de {MIN_HISTORY_DAYS} jours observés | ligne **non utilisable**, "
        "avec motif (rien n'est estimé) | non |",
        "| « Jours depuis le dernier … » vide | aucun événement depuis le début de l'observation | borne basse (jours "
        "depuis le début de l'observation) + indicateur `never_*` | non |",
        "| Autre manquant | — | aucun constaté ; s'il en apparaît dans une version future : médiane **ajustée sur le "
        "train** + indicateur, en phase 6 | oui, train seulement |", "",
        "Aucun remplissage n'utilise de statistique (moyenne, médiane) : le traitement est identique quel que soit "
        "le split, sans fuite possible.", "",
        "## 2. Contrôles", "",
        *_md(r["checks"]), "",
        "## 3. Lignes utilisables pour l'apprentissage", "",
        *_md(r["usability"]), "",
        "## 4. Registre d'imputation", "",
        *_md(r["registry"]), "",
        "## 5. Manquants avant / après (lignes utilisables)", "",
        "Avant (après la règle d'historique) :", "",
        *_md(r["missing_before"]), "",
        "Après :", "",
        *(_md(r["missing_after"]) if not r["missing_after"].empty else ["**Aucune valeur manquante.**"]), "",
    ]
    path = out_dir / f"manquants_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def build_gold(d: dict) -> tuple[pd.DataFrame, dict]:
    """Phases 2 à 4 enchaînées : cible, variables, règle d'historique, remplissages structurels."""
    stops = unplanned_stops(d["maintenance"], d["incidents"])
    maturity = label_maturity(stops, d["maintenance"], d["incidents"], pd.Timedelta(hours=LINK_MAX_DELAY_HOURS))
    targets = target_table(d["telemetry"], stops, maturity["cutoff"])
    features = history_rule(build_features(d, targets))
    filled, registry = fill_structural(features)
    return filled, {"stops": stops, "maturity": maturity, "targets": targets, "features": features,
                    "registry": registry}


def run_missing(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 4 : règle d'historique, remplissages structurels, registre d'imputation, rapport."""
    begin = datetime.now()
    d = read_silver(engine)
    filled, ctx = build_gold(d)
    before = ctx["features"]
    u = before[before["usable"]]
    na = u[feature_catalog()["feature"]].isna().sum()
    chk = missing_checks(before, filled)
    r = {"gold": filled, "registry": ctx["registry"], "checks": chk, "usability": usability_summary(filled),
         "missing_before": pd.DataFrame({"Feature": na.index, "Missing (usable rows)": na.to_numpy()})
         .query("`Missing (usable rows)` > 0"),
         "missing_after": missing_after(filled), "status": "OK" if (chk["Status"] == "OK").all() else "KO"}
    return r, write_missing_report(r, begin, datetime.now(), project_root)



# =============================================================================================
# Phase 5 — Split temporel (bornes choisies sans couper la fenêtre d'un arrêt, purge = horizon)
# =============================================================================================

SPLITS = ("train", "valid", "test")
SPLIT_TARGET = (0.70, 0.15, 0.15)       # parts cibles des lignes utilisables
MIN_STOPS_PER_SPLIT = 3                 # au moins 3 arrêts non planifiés dans chaque partie
SPLIT_COLORS = {"train": BLUE, "valid": ORANGE, "test": "#00b894"}   # palette de référence, ordre fixe


def allowed_boundaries(days: pd.Series, stops: pd.Series, horizon_days: int = HORIZON_DAYS) -> pd.DatetimeIndex:
    """Bornes possibles b (instant de prédiction, 00:00 UTC) : aucun arrêt dans ]b − horizon ; b + horizon[.
    Ainsi, les jours positifs d'un arrêt sont tous d'un même côté de la borne (aucun positif purgé ni coupé)."""
    h = pd.Timedelta(days=horizon_days)
    cand = pd.DatetimeIndex(sorted(days.unique()))
    s = np.sort(stops.to_numpy("datetime64[ns]")) if len(stops) else np.array([], dtype="datetime64[ns]")
    lo = np.searchsorted(s, (cand - h).tz_convert(None).to_numpy("datetime64[ns]"), side="right")
    hi = np.searchsorted(s, (cand + h).tz_convert(None).to_numpy("datetime64[ns]"), side="left")
    return cand[hi == lo]


def assign_split(df: pd.DataFrame, b1: pd.Timestamp, b2: pd.Timestamp,
                 horizon_days: int = HORIZON_DAYS) -> pd.DataFrame:
    """train : t ≤ b1 − h ; valid : b1 ≤ t ≤ b2 − h ; test : t ≥ b2. Les lignes entre b − h et b sont purgées
    (leur fenêtre de label déborderait sur la partie suivante). Lignes non utilisables : pas de partie."""
    out = df.copy()
    h = pd.Timedelta(days=horizon_days)
    t = out["predicted_at"]
    part = np.select([t < b1, t < b2], ["train", "valid"], default="test")
    purge = ((t > b1 - h) & (t < b1)) | ((t > b2 - h) & (t < b2))
    out["split"] = np.where(out["usable"] & ~purge, part, "")
    reason = f"purge : fenêtre de label de {horizon_days} j débordant sur la partie suivante"
    hit = out["usable"] & purge
    out.loc[hit, "exclusion_reason"] = reason
    out["usable"] = out["usable"] & ~purge
    return out


def split_summary(df: pd.DataFrame) -> pd.DataFrame:
    u = df[df["split"] != ""]
    rows = []
    for s in SPLITS:
        p = u[u["split"] == s]
        rows.append({"Split": s, "From (t)": f"{p['predicted_at'].min():%d/%m/%Y}",
                     "To (t)": f"{p['predicted_at'].max():%d/%m/%Y}", "Days": p["day"].nunique(),
                     "Rows": len(p), "Rows %": round(100 * len(p) / len(u), 1),
                     "Label 1": int(p["label"].sum()), "Positive %": round(100 * float(p["label"].mean()), 2),
                     "Stops": int(p["next_stop_incident_id"].nunique()), "Machines": p["machine_code"].nunique(),
                     "Machines With Stop": int(p.loc[p["label"] == 1, "machine_code"].nunique())})
    return pd.DataFrame(rows)


def choose_split(df: pd.DataFrame, stops: pd.DataFrame, target: tuple = SPLIT_TARGET,
                 min_stops: int = MIN_STOPS_PER_SPLIT, horizon_days: int = HORIZON_DAYS
                 ) -> tuple[pd.Timestamp, pd.Timestamp, pd.DataFrame]:
    """Bornes (b1, b2) parmi les bornes autorisées : au moins `min_stops` arrêts par partie, puis parts de lignes les
    plus proches de `target` (somme des écarts absolus). Déterministe ; candidats évalués dans un tableau."""
    u = df[df["usable"]]
    t = u["predicted_at"].to_numpy("datetime64[ns]")
    pos_stop = u["next_stop_incident_id"].where(u["label"] == 1)
    cand = allowed_boundaries(u["predicted_at"], stops["stop_at"].dt.tz_convert(None), horizon_days)
    cand = cand[(cand > u["predicted_at"].min()) & (cand < u["predicted_at"].max())]
    c = cand.tz_convert(None).to_numpy("datetime64[ns]")
    h = np.timedelta64(horizon_days, "D")
    order = np.argsort(t)
    ts = t[order]
    n_before = np.searchsorted(ts, c, side="left")                 # lignes t < b
    n_purge_end = np.searchsorted(ts, c - h, side="right")          # lignes t <= b − h
    stop_first = u.loc[u["label"] == 1].groupby("next_stop_incident_id")["predicted_at"].min() \
        .dt.tz_convert(None).to_numpy("datetime64[ns]")
    stop_first.sort()
    s_before = np.searchsorted(stop_first, c, side="left")         # arrêts dont les positifs commencent avant b
    total, total_stops = len(ts), len(stop_first)
    best, rows = None, []
    for i in range(len(c)):
        for j in range(i + 1, len(c)):
            n_train = n_purge_end[i]
            n_valid = n_purge_end[j] - n_before[i]
            n_test = total - n_before[j]
            st = (s_before[i], s_before[j] - s_before[i], total_stops - s_before[j])
            if min(st) < min_stops or n_valid <= 0:
                continue
            kept = n_train + n_valid + n_test
            shares = (n_train / kept, n_valid / kept, n_test / kept)
            score = sum(abs(a - b) for a, b in zip(shares, target))
            if best is None or score < best[0]:
                best = (score, i, j, shares, st)
    if best is None:
        raise ValueError("aucune paire de bornes ne respecte les contraintes (arrêts par partie)")
    score, i, j, shares, st = best
    b1, b2 = cand[i], cand[j]
    info = pd.DataFrame([
        {"Item": "Bornes autorisées (aucun arrêt à moins de 7 jours)", "Value": f"{len(cand)} jours"},
        {"Item": "Borne train → valid (b1)", "Value": f"{b1:%d/%m/%Y %H:%M} UTC"},
        {"Item": "Borne valid → test (b2)", "Value": f"{b2:%d/%m/%Y %H:%M} UTC"},
        {"Item": "Parts de lignes obtenues (cible 70 / 15 / 15)",
         "Value": " / ".join(f"{100 * s:.1f} %" for s in shares)},
        {"Item": f"Arrêts par partie (minimum {min_stops})", "Value": " / ".join(str(int(x)) for x in st)},
        {"Item": "Écart total à la cible", "Value": f"{score:.3f}"},
    ])
    return b1, b2, info


def split_checks(df: pd.DataFrame, b1: pd.Timestamp, b2: pd.Timestamp, before_usable: pd.Series,
                 horizon_days: int = HORIZON_DAYS) -> pd.DataFrame:
    h = pd.Timedelta(days=horizon_days)
    u = df[df["split"] != ""]
    g = {s: u[u["split"] == s] for s in SPLITS}
    stop_parts = u[u["label"] == 1].groupby("next_stop_incident_id")["split"].nunique()
    lost_pos = int(((df["label"] == 1) & before_usable & (df["split"] == "")).sum())
    rows = [
        ("Ordre chronologique : train < valid < test",
         g["train"]["predicted_at"].max() < g["valid"]["predicted_at"].min()
         and g["valid"]["predicted_at"].max() < g["test"]["predicted_at"].min(), "-"),
        (f"Aucune fenêtre de label ne déborde sur la partie suivante (purge {horizon_days} j)",
         bool((g["train"]["predicted_at"] + h <= b1).all() and (g["valid"]["predicted_at"] + h <= b2).all()),
         f"b1 = {b1:%d/%m/%Y}, b2 = {b2:%d/%m/%Y}"),
        ("Chaque arrêt est dans une seule partie", bool((stop_parts == 1).all()), f"{len(stop_parts)} arrêts"),
        ("Aucun positif perdu par la purge", lost_pos == 0, f"{lost_pos} positif(s) purgé(s)"),
        (f"Au moins {MIN_STOPS_PER_SPLIT} arrêts par partie",
         all(g[s]["next_stop_incident_id"].nunique() >= MIN_STOPS_PER_SPLIT for s in SPLITS),
         " / ".join(str(g[s]["next_stop_incident_id"].nunique()) for s in SPLITS)),
        ("Toutes les machines présentes dans chaque partie",
         all(g[s]["machine_code"].nunique() == df["machine_code"].nunique() for s in SPLITS), "-"),
        ("Les lignes purgées ont un motif", bool((df.loc[before_usable & (df["split"] == ""), "exclusion_reason"]
                                                   .str.startswith("purge")).all()), "-"),
    ]
    return pd.DataFrame([{"Check": c, "Status": "OK" if ok else "KO", "Detail": det} for c, ok, det in rows])


def plot_split(df: pd.DataFrame, b1: pd.Timestamp, b2: pd.Timestamp, out_dir: Path) -> Path:
    """G07 — jours-machine positifs par semaine, couleur = partie ; zones de purge grisées ; bornes."""
    fig, ax = plt.subplots(figsize=(11, 3.6))
    _style(ax)
    u = df[df["split"] != ""].copy()
    u["week"] = u["predicted_at"].dt.tz_convert(None).dt.to_period("W").dt.start_time
    w = u.groupby(["week", "split"])["label"].sum().unstack(fill_value=0)
    h = pd.Timedelta(days=HORIZON_DAYS)
    for b in (b1, b2):
        ax.axvspan((b - h).tz_convert(None), b.tz_convert(None), color=SURFACE_MUTED, zorder=0)
        ax.axvline(b.tz_convert(None), color=INK_2, ls="--", lw=1, zorder=1)
        ax.text(b.tz_convert(None), 1.0, f" {b:%d/%m/%Y}", transform=ax.get_xaxis_transform(), fontsize=7,
                color=INK_2, va="top")
    for s in SPLITS:
        if s in w:
            ax.bar(w.index, w[s], width=5.5, color=SPLIT_COLORS[s], edgecolor="white", lw=1, label=s, zorder=3)
    ax.set_ylabel("jours-machine positifs / semaine", fontsize=8, color=INK_2)
    ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, frameon=False, fontsize=8)
    ax.set_title("Split temporel : positifs par semaine et par partie (gris : purge de 7 jours avant chaque borne)",
                 loc="left", fontsize=10)
    return _save(fig, out_dir, "G07_split_temporel.png")


def write_split_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = {p.stem: p.relative_to(out_dir).as_posix() for p in r["figures"]}
    lines = [
        "# Gold — Phase 5 : split temporel", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Status: **{r['status']}**", "",
        "## 1. Règle", "",
        "- **Temporel**, commun à toutes les machines : train, puis valid, puis test (jamais de mélange aléatoire : "
        "les jours consécutifs d'une machine se ressemblent).",
        f"- **Borne autorisée** : aucun arrêt non planifié à moins de {HORIZON_DAYS} jours de part et d'autre — les "
        "jours positifs d'un arrêt restent tous dans la même partie.",
        f"- **Choix des bornes** : au moins {MIN_STOPS_PER_SPLIT} arrêts par partie, puis parts de lignes les plus "
        "proches de 70 / 15 / 15. Un découpage sur le seul calendrier laissait la validation sans arrêt (aucun arrêt "
        "de mi-janvier à avril 2026).",
        f"- **Purge** : les {HORIZON_DAYS} jours qui précèdent chaque borne sont retirés (leur fenêtre de label "
        "déborderait sur la partie suivante) ; par construction ce sont des négatifs.",
        "- Les variables d'une ligne peuvent utiliser des données de la partie précédente (passé) : ce n'est pas une "
        "fuite, c'est ce qui sera disponible au moment de prédire.", "",
        "## 2. Bornes retenues", "",
        *_md(r["choice"]), "",
        "## 3. Contrôles", "",
        *_md(r["checks"]), "",
        "## 4. Parties", "",
        *_md(r["summary"]), "",
        f"![Split]({fig.get('G07_split_temporel', '')})", "",
        "Lignes non retenues pour l'apprentissage :", "",
        *_md(r["excluded"]), "",
        "## 5. Arrêts par partie", "",
        *_md(r["stops_by_split"]), "",
        "## 6. Lecture", "",
        "- Peu d'arrêts en valid et en test : les métriques devront être lues **par arrêt** (combien d'arrêts "
        "annoncés au moins un jour à l'avance) autant que par ligne, avec leur incertitude.",
        "- Le déséquilibre se traite à l'entraînement (pondération, seuil), jamais en modifiant valid ou test.", "",
    ]
    path = out_dir / f"split_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def build_split(d: dict) -> tuple[pd.DataFrame, dict]:
    """Phases 2 à 5 enchaînées."""
    filled, ctx = build_gold(d)
    stops = ctx["stops"][ctx["stops"]["stop_at"] <= ctx["maturity"]["cutoff"]]
    b1, b2, choice = choose_split(filled, stops)
    out = assign_split(filled, b1, b2)
    ctx.update({"b1": b1, "b2": b2, "choice": choice, "before_usable": filled["usable"]})
    return out, ctx


def run_split(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    begin = datetime.now()
    d = read_silver(engine)
    g, ctx = build_split(d)
    chk = split_checks(g, ctx["b1"], ctx["b2"], ctx["before_usable"])
    excl = g[g["split"] == ""].assign(Reason=lambda x: x["exclusion_reason"].str.split(" :").str[0]) \
        .groupby("Reason").agg(Rows=("label", "size"), Positives=("label", lambda s: int((s == 1).sum()))) \
        .reset_index()
    st = g[(g["split"] != "") & (g["label"] == 1)].groupby("next_stop_incident_id") \
        .agg(Split=("split", "first"), Machine=("machine_code", "first"), Stop_At=("next_stop_at", "first"),
             Positive_Days=("label", "size")).reset_index().sort_values("Stop_At")
    st["Stop_At"] = st["Stop_At"].dt.strftime("%d/%m/%Y %H:%M")
    r = {"gold": g, "choice": ctx["choice"], "checks": chk, "summary": split_summary(g), "excluded": excl,
         "stops_by_split": st.rename(columns={"next_stop_incident_id": "Stop (incident)"}),
         "b1": ctx["b1"], "b2": ctx["b2"], "status": "OK" if (chk["Status"] == "OK").all() else "KO"}
    fig_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    r["figures"] = [plot_split(g, ctx["b1"], ctx["b2"], fig_dir)]
    return r, write_split_report(r, begin, datetime.now(), project_root)



# =============================================================================================
# Phase 6 — Encodage et mise à l'échelle (niveau « prêt pour le modèle ») : ajustés sur le train SEULEMENT
# =============================================================================================

CRITICALITY_ORDER = ["LOW", "MEDIUM", "HIGH"]           # ordre métier connu (pas appris des données)
ONE_HOT = ["machine_code", "model", "production_line"]  # catégories apprises sur le train
BINARY_FEATURES = list(STRUCTURAL_FILL.values())        # indicateurs never_* : 0 / 1, laissés tels quels
BOUNDED_FEATURES = ["dow_sin", "dow_cos"]               # déjà dans [-1 ; 1] : laissés tels quels


def numeric_features() -> list[str]:
    excluded = set(CATEGORICAL) | set(BINARY_FEATURES) | set(BOUNDED_FEATURES)
    return [f for f in feature_catalog()["feature"] if f not in excluded]


def make_preprocessor(one_hot: list[str] | None = None):
    """Imputation de sécurité (médiane du train — 0 valeur à combler dans cette version) puis RobustScaler
    (médiane / IQR) pour les variables numériques ; one-hot (inconnu ignoré) ; criticité ordinale ; indicateurs et
    variables bornées inchangés. Tout est ajusté par `fit` sur le train uniquement.

    `one_hot` : catégories à encoder (défaut `ONE_HOT`, utilisé pour l'export du Gold). Le ML peut en retirer
    (`docs/b5_ml/PLAN_ML.md`, M14 : sans la machine)."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, RobustScaler
    num = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", RobustScaler())])
    pre = ColumnTransformer([
        ("num", num, numeric_features()),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype="int8"),
         ONE_HOT if one_hot is None else one_hot),
        ("criticality", OrdinalEncoder(categories=[CRITICALITY_ORDER], dtype="int8"), ["criticality"]),
        ("keep", "passthrough", [*BINARY_FEATURES, *BOUNDED_FEATURES]),
    ], verbose_feature_names_out=False)
    return pre.set_output(transform="pandas")


def model_ready(gold_split: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], object]:
    """Ajuste le préprocesseur sur le train, l'applique aux trois parties. Retourne {partie: DataFrame} avec clé,
    label et variables transformées ; les colonnes d'explication du label ne sont jamais incluses."""
    pre = make_preprocessor()
    parts = {s: gold_split[gold_split["split"] == s] for s in SPLITS}
    cols = [*numeric_features(), *ONE_HOT, "criticality", *BINARY_FEATURES, *BOUNDED_FEATURES]
    pre.fit(parts["train"][cols])
    out = {}
    for s, p in parts.items():
        x = pre.transform(p[cols])
        x.index = p.index
        out[s] = pd.concat([p[["machine_code", "day", "predicted_at", "label"]].rename(
            columns={"machine_code": "machine"}), x], axis=1).reset_index(drop=True)
        out[s]["label"] = out[s]["label"].astype("int8")
    return out, pre


def preprocessing_params(pre, n_train: int) -> dict:
    """Réglages appris (sur le train) en clair, pour l'export JSON et la traçabilité."""
    num = pre.named_transformers_["num"]
    imp, sc = num.named_steps["impute"], num.named_steps["scale"]
    feats = numeric_features()
    oh = pre.named_transformers_["onehot"]
    return {
        "fitted_on": "train", "fitted_rows": int(n_train),
        "numeric": {"columns": feats, "imputer_median": dict(zip(feats, map(float, imp.statistics_))),
                    "robust_center_median": dict(zip(feats, map(float, sc.center_))),
                    "robust_scale_iqr": dict(zip(feats, map(float, sc.scale_)))},
        "one_hot": {c: [str(v) for v in cats] for c, cats in zip(ONE_HOT, oh.categories_)},
        "one_hot_unknown": "ignore (toutes les colonnes à 0)",
        "criticality_order": CRITICALITY_ORDER,
        "passthrough": [*BINARY_FEATURES, *BOUNDED_FEATURES],
        "output_columns": list(pre.get_feature_names_out()),
        "not_applied": "aucun rééquilibrage (SMOTE) : à faire à l'entraînement, sur le train",
    }


def preprocessing_checks(gold_split: pd.DataFrame, ready: dict, pre) -> pd.DataFrame:
    feats = numeric_features()
    tr = ready["train"][feats]
    med = tr.median().abs().max()
    iqr = (tr.quantile(0.75) - tr.quantile(0.25))
    # IQR 1 après mise à l'échelle ; 0 pour une variable constante sur le train (échelle laissée à 1 par sklearn)
    iqr_ok = bool((((iqr - 1).abs() < 1e-6) | (iqr.abs() < 1e-9)).all())
    n_train = int((gold_split["split"] == "train").sum())
    cols = {s: list(ready[s].columns) for s in SPLITS}
    unknown = {s: int((ready[s][[c for c in ready[s].columns if any(c.startswith(o + "_") for o in ONE_HOT)]]
                       .sum(axis=1) < len(ONE_HOT)).sum()) for s in ("valid", "test")}
    rows = [
        ("Ajusté sur le train uniquement", pre.n_features_in_ > 0 and
         preprocessing_params(pre, n_train)["fitted_rows"] == len(ready["train"]), f"{n_train} lignes train"),
        ("Train transformé : médiane 0 et IQR 1 (variables numériques)", med < 1e-6 and iqr_ok,
         f"|médiane| max {med:.2e}"),
        ("Mêmes colonnes, même ordre dans les trois parties", cols["train"] == cols["valid"] == cols["test"],
         f"{len(cols['train'])} colonnes"),
        ("Aucune valeur manquante après transformation",
         all(int(ready[s].isna().sum().sum()) == 0 for s in SPLITS), "-"),
        ("Aucune colonne d'explication du label", not set(LEAKAGE_COLUMNS) & set(cols["train"]), "-"),
        ("Catégories inconnues en valid / test (one-hot à 0)", sum(unknown.values()) == 0,
         f"valid {unknown['valid']}, test {unknown['test']}"),
        ("Labels inchangés", all(ready[s]["label"].tolist() == gold_split.loc[gold_split["split"] == s, "label"]
                                 .astype(int).tolist() for s in SPLITS), "-"),
        ("Aucun rééquilibrage dans le Gold (pas de SMOTE)", all(len(ready[s]) ==
                                                                 int((gold_split["split"] == s).sum()) for s in SPLITS),
         "lignes identiques au split"),
    ]
    return pd.DataFrame([{"Check": c, "Status": "OK" if ok else "KO", "Detail": det} for c, ok, det in rows])


def drift_table(ready: dict, features: list[str]) -> pd.DataFrame:
    """Médiane des variables mises à l'échelle par partie : 0 en train par construction ; l'écart en valid / test
    mesure le décalage dans le temps (rien n'est réajusté)."""
    return pd.DataFrame({s: ready[s][features].median() for s in SPLITS}).round(3).rename_axis("Feature").reset_index()


def plot_scaled_by_split(ready: dict, features: list[str], out_dir: Path) -> Path:
    """G08 — distributions après mise à l'échelle (réglages du train) par partie."""
    fig, axes = plt.subplots(1, len(features), figsize=(2.2 * len(features), 3.6), sharey=False)
    for ax, f in zip(np.atleast_1d(axes), features):
        _style(ax)
        data = [ready[s][f].to_numpy() for s in SPLITS]
        bp = ax.boxplot(data, patch_artist=True, widths=0.6, showfliers=False,
                        medianprops={"color": INK, "lw": 1.2}, whiskerprops={"color": INK_2},
                        capprops={"color": INK_2})
        for patch, s in zip(bp["boxes"], SPLITS):
            patch.set_facecolor(SPLIT_COLORS[s])
            patch.set_edgecolor("white")
        ax.axhline(0, color=INK_2, lw=0.8, ls=":")
        ax.set_xticks([1, 2, 3], SPLITS, fontsize=7)
        ax.set_title(f, fontsize=7, color=INK)
        ax.grid(axis="y", color=GRID, lw=0.6)
    fig.suptitle("Après mise à l'échelle (médiane / IQR du train) : la médiane vaut 0 en train ; un décalage en "
                 "valid / test = évolution dans le temps", x=0.01, ha="left", fontsize=9)
    return _save(fig, out_dir, "G08_echelle_par_partie.png")


def write_preprocessing_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = {p.stem: p.relative_to(out_dir).as_posix() for p in r["figures"]}
    p, ready = r["params"], r["ready"]
    sample = pd.DataFrame({"Feature": list(p["numeric"]["robust_center_median"])[:12],
                           "Median (train)": [round(v, 4) for v in list(p["numeric"]["robust_center_median"].values())[:12]],
                           "IQR (train)": [round(v, 4) for v in list(p["numeric"]["robust_scale_iqr"].values())[:12]]})
    lines = [
        "# Gold — Phase 6 : encodage et mise à l'échelle", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Fitted On: train ({p['fitted_rows']} lignes) — Output Columns: {len(p['output_columns'])}",
        f"- Status: **{r['status']}**", "",
        "## 1. Deux niveaux de Gold", "",
        "| Niveau | Contenu | Pour quoi |",
        "|--------|---------|-----------|",
        "| Canonique | variables **brutes** + label + `split` | relire, auditer, refaire un autre prétraitement |",
        "| Prêt pour le modèle | variables **encodées et mises à l'échelle** avec les réglages du **train**, "
        "une table par partie | entraîner directement |", "",
        "Le document du formateur (§ 8.5) interdit d'ajuster un encodeur ou un scaler sur toutes les données : les "
        "statistiques du test fuiraient dans le train. Ici, **`fit` sur le train, `transform` sur les trois parties**.", "",
        "## 2. Transformations", "",
        "| Colonnes | Transformation | Appris sur le train |",
        "|----------|----------------|---------------------|",
        f"| {len(numeric_features())} variables numériques | imputation médiane (sécurité : 0 valeur dans cette version) "
        "puis `RobustScaler` : (x − médiane) / IQR | médiane, IQR |",
        f"| {', '.join(f'`{c}`' for c in ONE_HOT)} | one-hot ; catégorie inconnue → colonnes à 0 | liste des catégories |",
        "| `criticality` | ordinal LOW = 0 < MEDIUM = 1 < HIGH = 2 | non (ordre métier) |",
        f"| {', '.join(f'`{c}`' for c in BINARY_FEATURES + BOUNDED_FEATURES)} | inchangées (0 / 1 ou [-1 ; 1]) | non |", "",
        "Pourquoi `RobustScaler` : cohérent avec le Silver (médiane / IQR) et peu sensible aux valeurs atypiques, "
        "qui sont conservées (signalées, jamais supprimées). Les modèles à arbres n'en ont pas besoin : ils peuvent "
        "utiliser le niveau canonique.", "",
        "**Rééquilibrage** : aucun dans le Gold. Pour information, rapport négatifs / positifs **du train** : "
        f"{r['neg_pos_ratio']:.1f} (poids de classe possible à l'entraînement).", "",
        "## 3. Contrôles", "",
        *_md(r["checks"]), "",
        "## 4. Réglages appris (extrait) — complet dans `preprocessing.json` (phase 7)", "",
        *_md(sample), "",
        "Catégories one-hot : " + " ; ".join(f"`{c}` : {', '.join(v)}" for c, v in p["one_hot"].items()), "",
        "## 5. Décalage dans le temps (médianes après mise à l'échelle)", "",
        *_md(r["drift"]), "",
        f"![Échelle par partie]({fig.get('G08_echelle_par_partie', '')})", "",
        "## 6. Tables prêtes pour le modèle", "",
        *_md(pd.DataFrame([{"Split": s, "Rows": len(ready[s]), "Columns": ready[s].shape[1],
                            "Label 1": int(ready[s]["label"].sum())} for s in SPLITS])), "",
    ]
    path = out_dir / f"pretraitement_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run_preprocessing(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 6 : ajustement sur le train, transformation des trois parties, contrôles, rapport (export en phase 7)."""
    begin = datetime.now()
    d = read_silver(engine)
    g, ctx = build_split(d)
    ready, pre = model_ready(g)
    train = g[g["split"] == "train"]
    # variables continues (plus de 20 valeurs distinctes en train) : un comptage presque toujours nul ne se lit pas
    top = [f for f in separation(g, top=40)["Feature"]
           if f in numeric_features() and train[f].nunique() > 20][:6]
    r = {"gold": g, "ready": ready, "pre": pre, "params": preprocessing_params(pre, len(train)),
         "checks": preprocessing_checks(g, ready, pre), "drift": drift_table(ready, top),
         "neg_pos_ratio": float((train["label"] == 0).sum() / max(1, (train["label"] == 1).sum()))}
    r["status"] = "OK" if (r["checks"]["Status"] == "OK").all() else "KO"
    fig_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    r["figures"] = [plot_scaled_by_split(ready, top, fig_dir)]
    return r, write_preprocessing_report(r, begin, datetime.now(), project_root)



# =============================================================================================
# Phase 7 — Export parquet (canonique + prêt pour le modèle + réglages), relecture, contrat Gold
# =============================================================================================

GOLD_DIR = Path("data") / "gold"
CANONICAL_FILE = GOLD_DIR / "gold.parquet"
MODEL_DIR = GOLD_DIR / "model"
GOLD_CONTRACT = Path("contracts") / "gold" / "gold.yaml"


def all_features() -> list[str]:
    return [*feature_catalog()["feature"], *imputation_catalog()["feature"]]


def canonical_frame(g: pd.DataFrame) -> pd.DataFrame:
    """Niveau canonique : toutes les lignes, types explicites, ordre stable (t, machine)."""
    feats = [f for f in all_features() if f != "machine_code"]
    cols = [*KEY_COLUMNS, "split", "usable", "observed_days", *TARGET_COLUMNS, *LEAKAGE_COLUMNS, *feats]
    out = g[cols].copy()
    for c in ("machine_code", "split", "label_status", "exclusion_reason", "next_stop_incident_id",
              "model", "production_line", "criticality"):
        out[c] = out[c].astype("string")
    out["usable"] = out["usable"].astype(bool)
    out["observed_days"] = out["observed_days"].astype("int32")
    out["label"] = out["label"].astype("Int8")
    for c in BINARY_FEATURES:
        out[c] = out[c].astype("int8")
    num = [c for c in feats if c not in {"model", "production_line", "criticality", *BINARY_FEATURES}]
    out[num] = out[num].astype("float64")
    return out.sort_values(["predicted_at", "machine_code"]).reset_index(drop=True)


def write_parquet(df: pd.DataFrame, path: Path) -> dict:
    """Écrit (pyarrow, sans index), relit et compare. Retourne la fiche du fichier (lignes, colonnes, md5, taille)."""
    import hashlib
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, engine="pyarrow", index=False)
    back = pd.read_parquet(path, engine="pyarrow")
    same = back.shape == df.shape and back.columns.tolist() == df.columns.tolist() \
        and back.dtypes.astype(str).tolist() == df.dtypes.astype(str).tolist() and back.equals(df)
    return {"File": path.as_posix(), "Rows": len(back), "Columns": back.shape[1],
            "Size KB": round(path.stat().st_size / 1024, 1),
            "MD5": hashlib.md5(path.read_bytes()).hexdigest(), "Re-read Identical": bool(same)}


def export_gold(g: pd.DataFrame, ready: dict, params: dict, project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    import json
    rows = [write_parquet(canonical_frame(g), project_root / CANONICAL_FILE)]
    for s in SPLITS:
        df = ready[s].sort_values(["predicted_at", "machine"]).reset_index(drop=True)
        rows.append(write_parquet(df, project_root / MODEL_DIR / f"{s}.parquet"))
    pj = project_root / MODEL_DIR / "preprocessing.json"
    pj.write_text(json.dumps(params, ensure_ascii=False, indent=1, sort_keys=False), encoding="utf-8")
    rows.append({"File": pj.as_posix(), "Rows": "-", "Columns": len(params["output_columns"]),
                 "Size KB": round(pj.stat().st_size / 1024, 1), "MD5": __import__("hashlib").md5(pj.read_bytes())
                 .hexdigest(), "Re-read Identical": json.loads(pj.read_text(encoding="utf-8")) == params})
    out = pd.DataFrame(rows)
    out["File"] = out["File"].str.replace(project_root.as_posix() + "/", "", regex=False)
    return out


def check_gold_contract(project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """Contrôle les fichiers exportés contre contracts/gold/gold.yaml (relus depuis le disque)."""
    import json

    import yaml
    spec = yaml.safe_load((project_root / GOLD_CONTRACT).read_text(encoding="utf-8"))
    can = pd.read_parquet(project_root / CANONICAL_FILE)
    parts = {s: pd.read_parquet(project_root / MODEL_DIR / f"{s}.parquet") for s in SPLITS}
    params = json.loads((project_root / MODEL_DIR / "preprocessing.json").read_text(encoding="utf-8"))
    feats = [f for f in all_features() if f != "machine_code"]
    u = can[can["usable"]]
    rows = []

    def add(model: str, rule: str, ok: bool, detail: str = "-") -> None:
        rows.append({"Model": model, "Rule": rule, "Status": "OK" if ok else "KO", "Detail": detail})

    for name, f in spec["models"]["gold_canonical"]["fields"].items():
        present = name in can.columns
        add("gold_canonical", f"champ `{name}` présent", present)
        if present and f.get("required"):
            add("gold_canonical", f"`{name}` obligatoire", bool(can[name].notna().all()))
        if present and "enum" in f:
            v = can[name].dropna()
            add("gold_canonical", f"`{name}` dans {f['enum']}", bool(v[v.astype(str) != ""].astype(str)
                                                                    .isin([str(e) for e in f["enum"]]).all()))
        if present and "pattern" in f:
            add("gold_canonical", f"`{name}` motif", bool(can[name].astype(str).str.fullmatch(f["pattern"]).all()))
    add("gold_canonical", "unique (machine_code, day)", not can.duplicated(["machine_code", "day"]).any(),
        f"{len(can)} lignes")
    add("gold_canonical", "usableComplete", bool(u["label"].isin([0, 1]).all() and u["split"].isin(SPLITS).all()),
        f"{len(u)} lignes utilisables")
    add("gold_canonical", "usableNoMissingFeature", int(u[feats].isna().sum().sum()) == 0)
    add("gold_canonical", "excludedHaveReason", bool((can.loc[~can["usable"], "exclusion_reason"].fillna("") != "")
                                                     .all()))
    add("gold_canonical", "noPersonalData", not [c for c in can.columns if "operator" in c or "badge" in c])
    cols = {s: list(p.columns) for s, p in parts.items()}
    add("gold_model_ready", "sameColumns", cols["train"] == cols["valid"] == cols["test"], f"{len(cols['train'])}")
    add("gold_model_ready", "noMissing", all(int(p.isna().sum().sum()) == 0 for p in parts.values()))
    add("gold_model_ready", "noLeakageColumn", not set(LEAKAGE_COLUMNS) & set(cols["train"]))
    add("gold_model_ready", "matchesPreprocessing", cols["train"][4:] == params["output_columns"])
    add("gold_model_ready", "label dans [0, 1]", all(p["label"].isin([0, 1]).all() for p in parts.values()))
    add("gold_model_ready", "lignes = lignes utilisables par partie",
        all(len(parts[s]) == int((can["split"] == s).sum()) for s in SPLITS))
    return pd.DataFrame(rows)


def determinism_check(g: pd.DataFrame, project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """Deux écritures de la même table donnent-elles le même fichier (même empreinte DVC) ?"""
    import hashlib
    import tempfile
    df = canonical_frame(g)
    digests = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(2):
            p = Path(tmp) / f"g{i}.parquet"
            df.to_parquet(p, engine="pyarrow", index=False)
            digests.append(hashlib.md5(p.read_bytes()).hexdigest())
    return pd.DataFrame([{"Check": "Deux écritures identiques → même empreinte (md5)",
                          "Status": "OK" if digests[0] == digests[1] else "KO", "Detail": digests[0]}])


def write_export_report(r: dict, begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "gold" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    can = r["canonical"]
    lines = [
        "# Gold — Phase 7 : export parquet", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Silver Run: {r['silver_run']} — Bornes du split : {r['b1']:%d/%m/%Y} / {r['b2']:%d/%m/%Y}",
        f"- Status: **{r['status']}**", "",
        "## 1. Fichiers", "",
        *_md(r["files"]), "",
        "Écriture `pandas.to_parquet(engine=\"pyarrow\", index=False)`, ordre stable (`predicted_at`, machine), "
        "types explicites ; chaque fichier est **relu et comparé** (forme, colonnes, types, valeurs). Les fichiers "
        "`data/gold/` ne sont **pas** versionnés par Git : ils le seront par DVC (phase 8).", "",
        "## 2. Contrat Gold (`contracts/gold/gold.yaml`)", "",
        *_md(r["contract"]), "",
        "## 3. Reproductibilité", "",
        *_md(r["determinism"]), "",
        "## 4. Contenu du niveau canonique", "",
        *_md(pd.DataFrame([
            {"Population": "lignes (machine × jour)", "Rows": len(can)},
            {"Population": "utilisables", "Rows": int(can["usable"].sum())},
            *[{"Population": f"  dont {s}", "Rows": int((can["split"] == s).sum())} for s in SPLITS],
            {"Population": "non utilisables (motif renseigné)", "Rows": int((~can["usable"]).sum())},
        ])), "",
        "Types :", "",
        *_md(can.dtypes.astype(str).value_counts().rename_axis("Type").reset_index(name="Columns")), "",
        "## 5. Relire le Gold", "",
        "```python",
        "import pandas as pd",
        "gold = pd.read_parquet(\"data/gold/gold.parquet\")                 # canonique",
        "train = pd.read_parquet(\"data/gold/model/train.parquet\")         # prêt pour le modèle",
        "X, y = train.drop(columns=[\"machine\", \"day\", \"predicted_at\", \"label\"]), train[\"label\"]",
        "```", "",
    ]
    path = out_dir / f"export_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run_export(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 7 : phases 2 à 6 enchaînées, export parquet, relecture, contrat Gold, reproductibilité, rapport."""
    begin = datetime.now()
    d = read_silver(engine)
    g, ctx = build_split(d)
    ready, pre = model_ready(g)
    params = preprocessing_params(pre, int((g["split"] == "train").sum()))
    files = export_gold(g, ready, params, project_root)
    contract = check_gold_contract(project_root)
    det = determinism_check(g, project_root)
    r = {"files": files, "contract": contract, "determinism": det, "canonical": canonical_frame(g),
         "silver_run": d["run"]["run_id"].iloc[0], "b1": ctx["b1"], "b2": ctx["b2"]}
    ok = files["Re-read Identical"].all() and (contract["Status"] == "OK").all() and (det["Status"] == "OK").all()
    r["status"] = "OK" if ok else "KO"
    return r, write_export_report(r, begin, datetime.now(), project_root)



# =============================================================================================
# Phase 8 — Versionner avec DVC : fiche de version (docs/medallion/GOLD_VERSIONS.md) générée depuis les fichiers
# =============================================================================================

VERSIONS_DOC = Path("docs") / "medallion" / "GOLD_VERSIONS.md"


def _dvc_md5(path: Path) -> str:
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8"))["outs"][0]["md5"]


def _git(*args: str, project_root: Path = PROJECT_ROOT) -> str:
    import subprocess
    return subprocess.run(["git", *args], cwd=project_root, capture_output=True, text=True, check=True).stdout.strip()


def version_card(version: str, decision: str, project_root: Path = PROJECT_ROOT, run: dict | None = None) -> str:
    """Section Markdown d'une version du Gold, calculée à partir des fichiers versionnés (parquet, .dvc, JSON)."""
    import json

    import yaml
    can = pd.read_parquet(project_root / CANONICAL_FILE)
    params = json.loads((project_root / MODEL_DIR / "preprocessing.json").read_text(encoding="utf-8"))
    sil = yaml.safe_load((project_root / "dictionary" / "silver.yaml").read_text(encoding="utf-8"))
    gdic = yaml.safe_load((project_root / "dictionary" / "gold.yaml").read_text(encoding="utf-8"))
    contracts = {p.stem: yaml.safe_load(p.read_text(encoding="utf-8"))["info"]["version"]
                 for p in sorted((project_root / "contracts").glob("*.yaml"))}
    gold_contract = yaml.safe_load((project_root / GOLD_CONTRACT).read_text(encoding="utf-8"))["info"]["version"]
    u = can[can["usable"]]
    parts = pd.DataFrame([{
        "Partie": s, "Période (t)": f"{p['predicted_at'].min():%d/%m/%Y} → {p['predicted_at'].max():%d/%m/%Y}",
        "Lignes": len(p), "Label 0": int((p["label"] == 0).sum()), "Label 1": int((p["label"] == 1).sum()),
        "Positifs %": round(100 * float(p["label"].mean()), 2), "Arrêts": int(p["next_stop_incident_id"].nunique())}
        for s in SPLITS for p in [u[u["split"] == s]]])
    excl = can[~can["usable"]]["exclusion_reason"].str.split(" :").str[0].value_counts()
    run = run or {}
    lines = [
        f"## {version} — {datetime.now():%d/%m/%Y}", "",
        f"**Décision** : {decision}", "",
        "| Élément | Valeur |", "|---------|--------|",
        f"| Tag Git | `{version.lower()}` |",
        f"| Code (commit qui a produit les données) | `{_git('rev-parse', '--short', 'HEAD', project_root=project_root)}` |",
        f"| `data/gold/gold.parquet` (DVC md5) | `{_dvc_md5(project_root / GOLD_DIR / 'gold.parquet.dvc')}` |",
        f"| `data/gold/model/` (DVC md5) | `{_dvc_md5(project_root / GOLD_DIR / 'model.dvc')}` |",
        f"| Exécution Silver | `{run.get('silver_run', '?')}` |",
        f"| Dictionnaire Silver / Gold | {sil['version']} / {gdic['version']} |",
        "| Contrats | " + ", ".join(f"{k} {v}" for k, v in contracts.items()) + f", gold {gold_contract} |",
        f"| Cible | arrêt non planifié (dernier incident de la même machine ≤ {LINK_MAX_DELAY_HOURS} h avant une "
        f"maintenance réactive) dans les {HORIZON_DAYS} jours ; une ligne par machine et par jour |",
        f"| Période couverte (t) | {can['predicted_at'].min():%d/%m/%Y} → {can['predicted_at'].max():%d/%m/%Y} |",
        f"| Limite de maturité des labels | {run['cutoff']:%d/%m/%Y %H:%M} UTC |" if "cutoff" in run else
        "| Limite de maturité des labels | voir rapport de phase 2 |",
        f"| Bornes du split | {run['b1']:%d/%m/%Y} et {run['b2']:%d/%m/%Y} (purge {HORIZON_DAYS} j) |" if "b1" in run else
        "| Bornes du split | voir rapport de phase 5 |",
        f"| Lignes | {len(can)} dont {len(u)} utilisables ; exclues : "
        + ", ".join(f"{k} {v}" for k, v in excl.items()) + " |",
        f"| Variables | {len(all_features())} (canonique) ; {len(params['output_columns'])} après encodage "
        f"(réglages appris sur {params['fitted_rows']} lignes de train) |", "",
        *_md(parts), "",
        "**Questions et décisions intégrées** : Q02–Q11 (Silver), D5, G-Q1, G-Q2, G-Q3 (client, 30/11/2026).", "",
        "**Limites connues** : peu d'arrêts (16 / 3 / 5 par partie : métriques à lire par arrêt) ; décalage "
        "saisonnier de la température entre le train (été-automne) et le test (hiver-printemps) ; limite de "
        "maturité recalculée à chaque version ; une empreinte DVC prouve l'identité du contenu, pas sa justesse.", "",
        "**Retrouver cette version** : `git switch --detach " + version.lower() + "` puis `uv run dvc checkout` "
        "(ou `uv run dvc pull` si le cache est vide).", "",
    ]
    return "\n".join(lines)


def write_versions_doc(card: str, project_root: Path = PROJECT_ROOT) -> Path:
    """Ajoute la fiche en tête de docs/medallion/GOLD_VERSIONS.md (version la plus récente en premier)."""
    path = project_root / VERSIONS_DOC
    path.parent.mkdir(parents=True, exist_ok=True)
    head = ("# Versions du Gold\n\n_Une section par version, la plus récente en premier. Chaque version = un commit "
            "Git avec les pointeurs `data/gold/*.dvc` + un tag `gold-vN` ; les octets sont dans le cache DVC et la "
            "réserve `../dvc_gold_store` (`dvc push`). Fiches générées par `gold.version_card`._\n\n")
    old = path.read_text(encoding="utf-8")[len(head):] if path.exists() else ""
    path.write_text(head + card + ("\n" + old if old else ""), encoding="utf-8")
    return path
