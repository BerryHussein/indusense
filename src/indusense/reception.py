"""Silver — Phase 1 : réception du Bronze (« qu'avons-nous reçu ? »). Plan : docs/medallion/PLAN_SILVER.md.

Lecture seule du schéma `bronze` : aucune transformation, aucune écriture en base. Produit les 4 artefacts du guide :
manifeste de lot, portrait du Bronze (avec graphiques), registre des questions au métier, bilan de réception.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # génération de fichiers PNG, sans fenêtre
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402
from sqlalchemy import Engine, text  # noqa: E402

from indusense import bronze  # noqa: E402
from indusense.contracts import load_contracts, parse_values, pii_columns, validate_all  # noqa: E402
from indusense.db import PROJECT_ROOT  # noqa: E402

SCHEMA = "bronze"
TABLES = ("releves_incidents", "telemetry", "machine", "maintenance")
CONTRACT_OF = {"releves_incidents": "releves_incidents", "telemetry": "telemetry",
               "machine": "machine", "maintenance": "machine"}       # table -> fichier de contrat
IDENTITY_OF = {"releves_incidents": "releves_incidents", "telemetry": "telemetry",
               "machine": "machine", "maintenance": "machine"}       # table -> fiche d'identité
# Textes interprétés comme « absence » pour le portrait. 'nan' : constat du 27/11, les vides des sources ont été
# chargés en Bronze sous ce texte (pandas 3) au lieu de NULL.
ABSENT_TEXTS = ("", "nan", "NaN", "NULL", "null", "NA", "N/A")
MEASURES = ["temperature_c", "pressure_bar", "voltage_mean_v", "rotation_mean_rpm", "pieces_produced"]
HASH_RULE = ("v1 — sha256(JSON compact des colonnes sources, ordre du fichier, après pseudonymisation) ; "
             "colonnes `_type` et techniques exclues")
PLATEAU_MIN_REPEAT = 10   # une valeur extrême répétée au moins N fois = plafond / plancher suspect


# ---------------------------------------------------------------------------------------------
# Lecture du Bronze
# ---------------------------------------------------------------------------------------------


@dataclass
class BronzeSnapshot:
    """Une table Bronze lue telle quelle."""

    name: str
    data: pd.DataFrame            # toutes les colonnes Bronze
    columns: list[str]            # colonnes sources, ordre du fichier
    types: dict[str, str]         # colonne -> type inféré (<col>_type)
    pii: set[str]                 # colonnes personnelles (contrat `pii: true`)


def source_columns(all_columns: list[str]) -> list[str]:
    """Colonnes sources = colonnes suivies de leur `<col>_type` (hors `hash` et colonnes techniques `_*`)."""
    cols = set(all_columns)
    return [c for c in all_columns if f"{c}_type" in cols and not c.startswith("_")]


def read_bronze(engine: Engine, contracts: dict[str, dict]) -> dict[str, BronzeSnapshot]:
    snaps = {}
    for name in TABLES:
        df = pd.read_sql(text(f"SELECT * FROM {SCHEMA}.{name} ORDER BY _source_line"), engine)
        cols = source_columns(list(df.columns))
        types = {c: df[f"{c}_type"].dropna().iloc[0] if df[f"{c}_type"].notna().any() else None for c in cols}
        spec = contracts[CONTRACT_OF[name]]["models"][name]
        snaps[name] = BronzeSnapshot(name, df, cols, types, pii_columns(spec))
    return snaps


def is_absent(values: pd.Series) -> pd.Series:
    """Vrai si la valeur est NULL ou un texte d'absence (`ABSENT_TEXTS`)."""
    return values.isna() | values.astype("string").str.strip().isin(ABSENT_TEXTS).fillna(False)


# ---------------------------------------------------------------------------------------------
# Artefact 1 — Manifeste de lot
# ---------------------------------------------------------------------------------------------


def manifest(engine: Engine, snaps: dict[str, BronzeSnapshot],
             project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """Une ligne par (lot, table) : provenance, volumes, colonnes, empreinte du fichier, règle de hash."""
    log = pd.read_sql(text(f"SELECT * FROM {SCHEMA}._ingestion_log ORDER BY started_at"), engine)
    identities_root = project_root / "artifacts" / "ingestion" / "identities"
    rows = []
    for r in log.itertuples():
        snap = snaps.get(r.table_name)
        fiche = bronze.read_identity(bronze.latest_identity(IDENTITY_OF[r.table_name], identities_root))
        source = project_root / r.source_file
        current = bronze.file_sha256(source) if source.exists() else None
        in_base = int((snap.data["_batch_id"] == r.batch_id).sum()) if snap is not None else 0
        rows.append({
            "Batch": r.batch_id, "Table": r.table_name, "Source": r.source_file,
            "Ingested At": f"{pd.Timestamp(r.started_at).tz_convert('Europe/Paris'):%d/%m/%Y %H:%M}",
            "Expected": fiche[r.table_name]["rows"], "Read": r.rows_read, "Loaded": r.rows_loaded,
            "In Base": in_base, "Columns": len(snap.columns) if snap else None,
            "Anonymized": r.anonymized_columns if pd.notna(r.anonymized_columns) else "-",
            "Source SHA256": f"{r.source_file_sha256[:12]}…",
            "Source Unchanged": "absent" if current is None else ("oui" if current == r.source_file_sha256 else "NON"),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------
# Artefact 2 — Portrait du Bronze
# ---------------------------------------------------------------------------------------------


def absences_by_column(snaps: dict[str, BronzeSnapshot]) -> pd.DataFrame:
    """Absences par colonne : NULL et textes d'absence séparés (comptes et proportions)."""
    rows = []
    for snap in snaps.values():
        n = len(snap.data)
        for c in snap.columns:
            s = snap.data[c]
            null = int(s.isna().sum())
            absent = int(is_absent(s).sum())
            texts = s[is_absent(s) & s.notna()].astype(str).value_counts().to_dict()
            rows.append({"Table": snap.name, "Colname": c, "Infered Type": snap.types[c], "Rows": n,
                         "Null": null, "Absent Text": absent - null,
                         "Absent Text Values": ", ".join(f"'{k}'×{v}" for k, v in texts.items()) or "-",
                         "Absent": absent, "Absent %": round(100 * absent / n, 2) if n else 0.0})
    return pd.DataFrame(rows)


def fed_columns(snap: BronzeSnapshot) -> list[str]:
    """Colonnes réellement alimentées par la source (type ≠ `NO DATA`)."""
    return [c for c in snap.columns if snap.types[c] != "NO DATA"]


def completeness(snap: BronzeSnapshot) -> pd.Series:
    """Indice de complétude par ligne = part des colonnes sources alimentées qui sont renseignées (1 = complète).

    Les colonnes déclarées mais jamais alimentées (`NO DATA`, ex. `created_at`) sont exclues : leur absence
    est structurelle et pénaliserait toutes les lignes sans rien apprendre."""
    present = ~snap.data[fed_columns(snap)].apply(is_absent)
    return present.mean(axis=1).round(4)


def completeness_summary(snaps: dict[str, BronzeSnapshot]) -> pd.DataFrame:
    rows = []
    for snap in snaps.values():
        idx = completeness(snap)
        rows.append({"Table": snap.name, "Rows": len(idx), "Columns In Index": len(fed_columns(snap)),
                     "Excluded (NO DATA)": ", ".join(c for c in snap.columns if c not in fed_columns(snap)) or "-",
                     "Complete Rows": int((idx == 1).sum()),
                     "Incomplete Rows": int((idx < 1).sum()), "Min Index": idx.min(),
                     "Mean Index": round(idx.mean(), 4)})
    return pd.DataFrame(rows)


def absences_telemetry(snap: BronzeSnapshot) -> pd.DataFrame:
    """Absences des mesures `telemetry` par machine et par mois (concentration éventuelle)."""
    df = snap.data
    month = pd.to_datetime(df["timestamp"], format="%d/%m/%Y %H:%M", errors="coerce").dt.strftime("%Y-%m")
    absent = df[[m for m in MEASURES if m in df.columns]].apply(is_absent).any(axis=1)
    return (pd.DataFrame({"machine_id": df["machine_id"], "month": month, "absent": absent})
            .pivot_table(index="machine_id", columns="month", values="absent", aggfunc="sum", fill_value=0))


def text_formats(snaps: dict[str, BronzeSnapshot], contracts: dict[str, dict]) -> pd.DataFrame:
    """Portrait des textes : type inféré vs type du contrat, exemples, virgules décimales, conversions impossibles."""
    rows = []
    for snap in snaps.values():
        fields = contracts[CONTRACT_OF[snap.name]]["models"][snap.name].get("fields") or {}
        for c in snap.columns:
            spec = fields.get(c) or {}
            s = snap.data[c]
            filled = s[~is_absent(s)].astype(str).str.strip()
            kind = spec.get("type", "string")
            if kind in ("number", "integer", "decimal", "float", "double", "long", "int"):
                failed = filled[pd.to_numeric(filled, errors="coerce").isna()]
            elif kind == "string":
                failed = filled.iloc[0:0]
            else:
                failed = filled[parse_values(filled, spec).isna()]
            sample = "<donnée personnelle pseudonymisée>" if c in snap.pii else \
                ", ".join(f"'{v}'" for v in filled.drop_duplicates().head(3))
            rows.append({"Table": snap.name, "Colname": c, "Infered Type": snap.types[c],
                         "Contract Type": kind + (f" ({spec['config']['inputFormat']})"
                                                  if (spec.get("config") or {}).get("inputFormat") else ""),
                         "Examples": sample, "Decimal Comma": int(filled.str.contains(",", regex=False).sum())
                         if kind != "string" else 0,
                         "Not Convertible": len(failed),
                         "Not Convertible Examples": ", ".join(f"'{v}'" for v in failed.drop_duplicates().head(3)) or "-"})
    return pd.DataFrame(rows)


def hash_duplicates(snaps: dict[str, BronzeSnapshot]) -> pd.DataFrame:
    """`hash` répétés : copies strictes dans un même lot et entre lots."""
    rows = []
    for snap in snaps.values():
        df = snap.data
        within = df.duplicated(["_batch_id", "hash"], keep=False)
        per_hash = df.groupby("hash")["_batch_id"].nunique()
        rows.append({"Table": snap.name, "Rows": len(df), "Batches": df["_batch_id"].nunique(),
                     "Distinct Hash": df["hash"].nunique(), "Rows Dup In Batch": int(within.sum()),
                     "Hash In Several Batches": int((per_hash > 1).sum())})
    return pd.DataFrame(rows)


def business_keys(contracts: dict[str, dict]) -> dict[str, list[list[str]]]:
    """Clés métier déclarées dans les contrats : `primaryKey` / `unique`, règle `noDuplicates`."""
    keys: dict[str, list[list[str]]] = {}
    for table in TABLES:
        spec = contracts[CONTRACT_OF[table]]["models"][table]
        found = [[c] for c, f in (spec.get("fields") or {}).items()
                 if (f or {}).get("primaryKey") or (f or {}).get("unique")]
        for q in spec.get("quality") or []:
            impl = q.get("implementation") or {}
            if impl.get("rule") == "noDuplicates":
                found.append(list(impl["columns"]))
        keys[table] = found
    return keys


def key_duplicates(snaps: dict[str, BronzeSnapshot], keys: dict[str, list[list[str]]]) -> pd.DataFrame:
    """Même clé métier : copies (contenu identique = même hash) ou conflits (contenu différent)."""
    rows = []
    for table, key_list in keys.items():
        df = snaps[table].data
        for key in key_list:
            dup = df[df.duplicated(key, keep=False)]
            groups = dup.groupby(key)["hash"].nunique() if len(dup) else pd.Series(dtype=int)
            sizes = dup.groupby(key).size() if len(dup) else pd.Series(dtype=int)
            rows.append({"Table": table, "Key": ", ".join(key), "Groups": len(groups), "Rows": len(dup),
                         "Identical Groups": int((groups == 1).sum()), "Divergent Groups": int((groups > 1).sum()),
                         "Group Sizes": ", ".join(f"{k} lignes ×{v}" for k, v in sizes.value_counts().sort_index().items()) or "-"})
    return pd.DataFrame(rows)


def key_conflict_examples(snap: BronzeSnapshot, key: list[str], n: int = 3) -> pd.DataFrame:
    """Quelques groupes de conflit (même clé, contenu différent), pour illustrer le registre."""
    df = snap.data
    dup = df[df.duplicated(key, keep=False)]
    first = dup.drop_duplicates(key).head(n)[key]
    out = dup.merge(first, on=key)[["_source_line", *snap.columns]]
    return out.sort_values(key + ["_source_line"]).reset_index(drop=True)


def telemetry_coverage(snap: BronzeSnapshot) -> pd.DataFrame:
    """Couverture horaire par machine : heures attendues (min → max), heures distinctes, lignes en trop."""
    df = snap.data
    ts = pd.to_datetime(df["timestamp"], format="%d/%m/%Y %H:%M", errors="coerce")
    g = pd.DataFrame({"machine_id": df["machine_id"], "ts": ts}).groupby("machine_id")["ts"]
    out = pd.DataFrame({"First": g.min(), "Last": g.max(), "Rows": g.size(), "Distinct Hours": g.nunique()})
    out["Expected Hours"] = ((out["Last"] - out["First"]).dt.total_seconds() // 3600 + 1).astype(int)
    out["Missing Hours"] = out["Expected Hours"] - out["Distinct Hours"]
    out["Extra Rows"] = out["Rows"] - out["Distinct Hours"]
    out["First"] = out["First"].dt.strftime("%d/%m/%Y %H:%M")
    out["Last"] = out["Last"].dt.strftime("%d/%m/%Y %H:%M")
    return out.reset_index()


def plateaus(snap: BronzeSnapshot, columns: list[str] | None = None) -> pd.DataFrame:
    """Valeurs extrêmes répétées (min ou max atteint ≥ PLATEAU_MIN_REPEAT fois) : saturation de capteur possible."""
    rows = []
    for c in columns or [m for m in MEASURES if m != "pieces_produced"]:
        x = pd.to_numeric(snap.data[c].where(~is_absent(snap.data[c])), errors="coerce")
        for label, value in (("min", x.min()), ("max", x.max())):
            count = int((x == value).sum())
            rows.append({"Colname": c, "Bound": label, "Value": value, "Count": count,
                         "Machines": snap.data.loc[x == value, "machine_id"].nunique(),
                         "Suspect": "oui" if count >= PLATEAU_MIN_REPEAT else "non"})
    return pd.DataFrame(rows)


def production_vs_capacity(tel: BronzeSnapshot, machine: BronzeSnapshot) -> pd.DataFrame:
    """Pièces produites par heure comparées à la capacité horaire déclarée, par machine."""
    cap = machine.data.set_index("machine_code")["max_hourly_capacity_pieces"].astype(int)
    pieces = pd.to_numeric(tel.data["pieces_produced"], errors="coerce")
    df = pd.DataFrame({"machine_id": tel.data["machine_id"], "pieces": pieces})
    df["capacity"] = df["machine_id"].map(cap)
    g = df.groupby("machine_id")
    out = pd.DataFrame({"Capacity/h": g["capacity"].first(), "Median": g["pieces"].median(),
                        "P95": g["pieces"].quantile(0.95), "Max": g["pieces"].max(),
                        "Rows > Capacity": g.apply(lambda d: int((d.pieces > d.capacity).sum()), include_groups=False),
                        "Rows": g.size()})
    out["% > Capacity"] = (100 * out["Rows > Capacity"] / out["Rows"]).round(1)
    out["Median / Capacity"] = (out["Median"] / out["Capacity/h"]).round(2)
    out["Max / Capacity"] = (out["Max"] / out["Capacity/h"]).round(2)
    out["Model"] = machine.data.set_index("machine_code")["model"]
    return out.reset_index()


def contract_warnings(project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """Règles de contrat en défaut sur les sources (rappel des avertissements à décider)."""
    rows = []
    for res in validate_all(project_root):
        for r in res.results:
            if r.failed:
                rows.append({"Contract": res.name, "Model": r.model, "Colname": r.column, "Rule": r.rule,
                             "Severity": r.severity, "Failed": r.failed, "Checked": r.checked})
    return pd.DataFrame(rows, columns=["Contract", "Model", "Colname", "Rule", "Severity", "Failed", "Checked"])


def hash_rule_check(snap: BronzeSnapshot, n: int = 200) -> dict:
    """Recalcule le hash d'un échantillon de lignes incomplètes : règle documentée (null) vs Bronze réel."""
    df = snap.data
    incomplete = df[df[snap.columns].apply(is_absent).any(axis=1)].head(n)
    if incomplete.empty:
        return {"Checked": 0, "Match Documented (null)": 0, "Match NaN": 0}
    import hashlib

    def h(values: list) -> str:
        return hashlib.sha256(json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()

    doc = nan = 0
    for _, r in incomplete.iterrows():
        vals = r[snap.columns].tolist()
        doc += h([None if is_absent(pd.Series([v])).iloc[0] else v for v in vals]) == r["hash"]
        nan += h([float("nan") if is_absent(pd.Series([v])).iloc[0] else v for v in vals]) == r["hash"]
    return {"Checked": len(incomplete), "Match Documented (null)": int(doc), "Match NaN": int(nan)}


# ---------------------------------------------------------------------------------------------
# Graphiques
# ---------------------------------------------------------------------------------------------


def _save(fig, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def plot_absences(absences: pd.DataFrame, out_dir: Path) -> Path:
    data = absences[absences["Absent"] > 0].sort_values(["Absent %", "Table", "Colname"]).reset_index(drop=True)
    labels = data["Table"] + "." + data["Colname"] + data["Infered Type"].map(
        lambda t: "  (jamais alimentée)" if t == "NO DATA" else "")
    palette = dict(zip(sorted(data["Table"].unique()), sns.color_palette("tab10")))
    fig, ax = plt.subplots(figsize=(10, max(2.5, 0.45 * len(data))))
    ax.barh(labels, data["Absent %"], color=data["Table"].map(palette))
    for i, r in data.iterrows():
        ax.annotate(f"{r['Absent']} / {r['Rows']} ({r['Absent %']} %)", (r["Absent %"], i), xytext=(3, 0),
                    textcoords="offset points", va="center", fontsize=8)
    ax.set_xlim(0, 125)
    ax.set(title="Valeurs absentes par colonne (NULL ou texte d'absence)", xlabel="% de lignes", ylabel="")
    return _save(fig, out_dir, "01_absences_par_colonne.png")


def plot_absences_machine_month(pivot: pd.DataFrame, out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(11, 5))
    sns.heatmap(pivot, cmap="Oranges", annot=True, fmt="d", annot_kws={"size": 7}, cbar_kws={"label": "lignes"}, ax=ax)
    ax.set(title="telemetry — lignes avec au moins une mesure absente, par machine et par mois", xlabel="mois",
           ylabel="machine")
    return _save(fig, out_dir, "02_absences_machine_mois.png")


def plot_completeness(snaps: dict[str, BronzeSnapshot], out_dir: Path) -> Path:
    data = pd.concat([pd.DataFrame({"Table": s.name, "Indice": completeness(s)}) for s in snaps.values()])
    counts = data.groupby(["Table", "Indice"]).size().reset_index(name="Lignes")
    counts = counts.sort_values("Indice")
    order = [f"{v:.3f}" for v in sorted(counts["Indice"].unique())]
    counts["Indice"] = counts["Indice"].map(lambda v: f"{v:.3f}")
    fig, ax = plt.subplots(figsize=(9, 4))
    sns.barplot(data=counts, x="Indice", y="Lignes", hue="Table", order=order, ax=ax)
    for c in ax.containers:
        ax.bar_label(c, fontsize=7)
    ax.set_yscale("log")
    ax.set(title="Distribution de l'indice de complétude par ligne (échelle log)", xlabel="indice (1 = complète)")
    return _save(fig, out_dir, "03_indice_completude.png")


def plot_production_capacity(tel: BronzeSnapshot, machine: BronzeSnapshot, out_dir: Path) -> Path:
    df = pd.DataFrame({"machine_id": tel.data["machine_id"],
                       "pieces": pd.to_numeric(tel.data["pieces_produced"], errors="coerce")})
    cap = machine.data.set_index("machine_code")["max_hourly_capacity_pieces"].astype(int)
    order = sorted(df["machine_id"].unique())
    fig, ax = plt.subplots(figsize=(11, 4.5))
    sns.boxplot(data=df, x="machine_id", y="pieces", order=order, color="#9ecae1", fliersize=1, ax=ax)
    ax.scatter(range(len(order)), [cap[m] for m in order], color="red", marker="_", s=600, linewidths=2.5,
               label="capacité horaire déclarée", zorder=5)
    ax.legend(loc="upper right")
    ax.tick_params(axis="x", rotation=45)
    ax.set(title="Pièces produites par heure vs capacité horaire déclarée", xlabel="machine", ylabel="pièces / heure")
    return _save(fig, out_dir, "04_production_vs_capacite.png")


def plot_plateau_example(tel: BronzeSnapshot, incidents: BronzeSnapshot, out_dir: Path,
                         column: str = "temperature_c", hours: int = 36) -> Path | None:
    """Courbe autour du premier plafond détecté, avec les incidents de la machine (contexte d'un pic)."""
    df = tel.data
    x = pd.to_numeric(df[column].where(~is_absent(df[column])), errors="coerce")
    hits = df[x == x.max()]
    if hits.empty:
        return None
    machine = hits.iloc[0]["machine_id"]
    ts = pd.to_datetime(df["timestamp"], format="%d/%m/%Y %H:%M")
    center = ts[hits.index[0]]
    mask = (df["machine_id"] == machine) & (ts.between(center - pd.Timedelta(hours=hours), center + pd.Timedelta(hours=hours // 2)))
    inc = incidents.data[incidents.data["machine_id"] == machine]
    inc_ts = pd.to_datetime(inc["date"] + " " + inc["time"], format="%d/%m/%Y %H:%M")
    inc_ts = inc_ts[inc_ts.between(ts[mask].min(), ts[mask].max())]
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(ts[mask], x[mask], marker=".", label=column)
    ax.axhline(x.max(), color="red", linestyle=":", label=f"valeur max du fichier ({x.max()})")
    for i, t in enumerate(inc_ts):
        ax.axvline(t, color="black", alpha=0.5, linestyle="--", label="incident déclaré" if i == 0 else None)
    ax.legend(loc="lower left")
    ax.set(title=f"{machine} — {column} autour d'un plafond (contexte avant décision)", xlabel="", ylabel=column)
    return _save(fig, out_dir, "05_exemple_plafond.png")


# ---------------------------------------------------------------------------------------------
# Artefacts 3 et 4 — Questions au métier, bilan de réception
# ---------------------------------------------------------------------------------------------


def questions(findings: dict) -> pd.DataFrame:
    """Registre des questions au métier, construit à partir des constats chiffrés."""
    q = []

    def add(table, cols, constat, question, impact, who="Responsable données / métier"):
        q.append({"Id": f"Q{len(q) + 1:02d}", "Table": table, "Colonnes": cols, "Constat": constat,
                  "Question": question, "Impact Silver": impact, "Interlocuteur": who, "Statut": "ouverte"})

    nan = findings["absences"]
    nan = nan[nan["Absent Text"] > 0]
    if len(nan):
        add(", ".join(sorted(nan["Table"].unique())), ", ".join(nan["Colname"]),
            f"{int(nan['Absent Text'].sum())} valeurs stockées sous le texte 'nan' au lieu de NULL (vides des sources)",
            "Confirmer qu'un champ vide signifie « mesure non disponible » (capteur absent, transmission) et non 0.",
            "Traitées comme absences (`was_missing`), jamais 0. Correction du Bronze à décider.", "Formateur / équipe data")
    tel = findings["absences"].query("Table == 'telemetry' and Absent > 0")
    if len(tel):
        add("telemetry", ", ".join(tel["Colname"]),
            "Mesures absentes : " + ", ".join(f"{r['Colname']} {r['Absent']} ({r['Absent %']} %)" for r in tel.to_dict("records")),
            "Cause des absences (capteur muet, arrêt machine, perte réseau) ? Une durée de trou est-elle acceptable ?",
            "Pas d'imputation ; absence conservée et expliquée.", "Maintenance / production")
    for r in findings["key_duplicates"].to_dict("records"):
        if r["Divergent Groups"]:
            add(r["Table"], r["Key"],
                f"{r['Rows']} lignes partagent la même clé ({r['Groups']} groupes : {r['Group Sizes']}), "
                f"dont {r['Divergent Groups']} groupes au contenu différent et {r['Identical Groups']} identiques",
                "Ces lignes sont-elles des relevés répétés du même instant (lequel est correct ?) ou des sous-mesures "
                "à agréger (moyenne) ? La clé (machine, heure) est-elle la bonne granularité ?",
                "Conflits en quarantaine tant que la règle n'est pas donnée.", "Production / équipe capteurs")
    plat = findings["plateaus"].query("Suspect == 'oui'")
    if len(plat):
        add("telemetry", ", ".join(sorted(plat["Colname"].unique())),
            "Valeurs extrêmes répétées : " + ", ".join(f"{r['Colname']}={r['Value']:g} ×{r['Count']}" for r in plat.to_dict("records")),
            "Ces valeurs sont-elles des limites de mesure du capteur (saturation) ? Quelle plage physique réelle ?",
            "Drapeau « valeur saturée » ; la mesure réelle peut être au-delà.", "Équipe capteurs / maintenance")
    cap = findings["capacity"]
    over = int(cap["Rows > Capacity"].sum())
    if over:
        add("telemetry, machine", "pieces_produced, max_hourly_capacity_pieces",
            f"{over} lignes ({100 * over / cap['Rows'].sum():.1f} %) dépassent la capacité horaire déclarée. "
            f"La production suit pourtant la capacité de chaque machine (médiane = {cap['Median / Capacity'].min():g} "
            f"à {cap['Median / Capacity'].max():g} × capacité) et monte jusqu'à {cap['Max / Capacity'].max():g} × capacité",
            "La capacité horaire du référentiel est-elle à jour, et dans quelle unité / période ? "
            "La production horaire peut-elle dépasser la capacité ?",
            "Drapeau seulement ; aucun rejet (27 % de la télémétrie serait écartée).", "Méthodes / production")
    cw = findings["contract_warnings"]
    fd = cw[cw["Rule"] == "functionalDependency"]
    if len(fd):
        add("releves_incidents", "operator_badge, operator_name",
            f"{int(fd['Failed'].sum())} lignes : un même badge est porté par plusieurs noms (pseudonymisés)",
            "Un badge est-il personnel ou partagé (badge d'équipe, réattribution) ? Lequel identifie l'opérateur ?",
            "Drapeau ; aucune analyse « par opérateur » tant que la question n'est pas tranchée.", "RH / chef d'atelier")
    add("telemetry, releves_incidents, maintenance", "timestamp, date/time, maintenance_at",
        "telemetry et incidents : heure locale sans fuseau ; maintenance : horodatage avec fuseau (+00)",
        "Dans quel fuseau sont saisis la télémétrie et les incidents ? Heure d'été / d'hiver gérée ?",
        "Sans réponse : heure locale naïve conservée, rapprochement avec maintenance à ±1-2 h près.", "Équipe SI")
    add("telemetry", ", ".join(MEASURES),
        "Unités déduites des noms de colonnes (°C, bar, V, tr/min, pièces) ; valeurs agrégées par heure",
        "Confirmer unités, mode d'agrégation (moyenne horaire ?) et cadence de la télémétrie.",
        "Dictionnaire Silver marqué « à confirmer ».", "Équipe capteurs")
    hc = findings["hash_check"]
    if hc["Checked"] and hc["Match Documented (null)"] < hc["Checked"]:
        add("bronze (toutes tables)", "hash",
            f"Hash des lignes incomplètes calculé avec NaN au lieu de null ({hc['Match NaN']}/{hc['Checked']} "
            "lignes vérifiées) : écart avec la règle documentée (METHODO_BRONZE §6)",
            "Corriger le Bronze (vide → NULL, hash avec null) et recharger, ou documenter la règle réelle ?",
            "Aucun pour la détection des copies (déterministe) ; à corriger pour la conformité.", "Formateur / équipe data")
    return pd.DataFrame(q)


def reception_balance(manifest_df: pd.DataFrame, snaps: dict[str, BronzeSnapshot],
                      contracts: dict[str, dict], findings: dict) -> tuple[pd.DataFrame, str]:
    """Attendu vs reçu, colonnes manquantes / inattendues par rapport aux contrats, décision."""
    rows = []
    for name, snap in snaps.items():
        declared = list((contracts[CONTRACT_OF[name]]["models"][name].get("fields") or {}).keys())
        m = manifest_df[manifest_df["Table"] == name].iloc[-1]
        rows.append({"Table": name, "Expected": m["Expected"], "Received": m["In Base"],
                     "Gap": int(m["In Base"]) - int(m["Expected"]),
                     "Missing Columns": ", ".join(c for c in declared if c not in snap.columns) or "-",
                     "Unexpected Columns": ", ".join(c for c in snap.columns if c not in declared) or "-",
                     "Source Unchanged": m["Source Unchanged"]})
    balance = pd.DataFrame(rows)
    blocking = (balance["Gap"] != 0).any() or (balance["Missing Columns"] != "-").any() \
        or (balance["Source Unchanged"] == "NON").any()
    errors = findings["contract_warnings"].query("Severity == 'error'")
    if blocking or len(errors):
        decision = "LOT À ÉTUDIER — écart de volume, de colonnes, de source ou règle bloquante en défaut"
    else:
        decision = ("GO SILVER AVEC RÉSERVES — volumes et colonnes conformes ; anomalies non bloquantes à qualifier "
                    "(registre des questions)")
    return balance, decision


# ---------------------------------------------------------------------------------------------
# Rapport
# ---------------------------------------------------------------------------------------------


def _md_table(df: pd.DataFrame, index: bool = False) -> list[str]:
    if index:
        df = df.reset_index()
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in r) + " |"
            for r in df.itertuples(index=False)]
    return [head, sep, *body]


def write_report(results: dict, figures: list[Path], begin: datetime, end: datetime,
                 project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "silver" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    rel = lambda p: p.relative_to(out_dir).as_posix()  # noqa: E731
    fig = {p.stem: rel(p) for p in figures if p}
    lines = [
        "# Silver — Phase 1 : réception du Bronze", "",
        "> Lecture seule du schéma `bronze` : aucune transformation. Question : **qu'avons-nous reçu ?**", "",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Hash Rule: {HASH_RULE}",
        f"- Absence Texts: {', '.join(repr(t) for t in ABSENT_TEXTS)}",
        f"- Decision: **{results['decision']}**", "",
        "## 1. Manifeste de lot", "",
        *_md_table(results["manifest"]), "",
        "## 2. Portrait du Bronze", "",
        "### 2.1 Valeurs absentes par colonne", "",
        *_md_table(results["absences"].query("Absent > 0")), "",
        f"![Absences par colonne]({fig.get('01_absences_par_colonne', '')})", "",
        "Colonnes sans aucune absence : " + ", ".join(
            results["absences"].query("Absent == 0").apply(lambda r: f"{r.Table}.{r.Colname}", axis=1)) + ".", "",
        "### 2.2 Concentration des absences (telemetry, par machine et par mois)", "",
        f"![Absences par machine et mois]({fig.get('02_absences_machine_mois', '')})", "",
        "### 2.3 Indice de complétude par ligne", "",
        "Indice = part des colonnes sources renseignées (calculé ici, absent du Bronze).", "",
        *_md_table(results["completeness"]), "",
        f"![Indice de complétude]({fig.get('03_indice_completude', '')})", "",
        "### 2.4 Textes et types", "",
        *_md_table(results["formats"]), "",
        "### 2.5 Copies strictes (`hash`)", "",
        *_md_table(results["hash_duplicates"]), "",
        f"Contrôle de la règle de hash (lignes incomplètes) : {results['hash_check']}", "",
        "### 2.6 Clés métier répétées", "",
        *_md_table(results["key_duplicates"]), "",
        "Exemples de conflits `telemetry` :", "",
        *_md_table(results["conflict_examples"]), "",
        "### 2.7 Couverture horaire de la télémétrie", "",
        *_md_table(results["coverage"]), "",
        "### 2.8 Valeurs extrêmes répétées (saturation possible)", "",
        *_md_table(results["plateaus"]), "",
        f"![Exemple de plafond]({fig.get('05_exemple_plafond', '')})", "",
        "### 2.9 Production vs capacité horaire", "",
        *_md_table(results["capacity"]), "",
        f"![Production vs capacité]({fig.get('04_production_vs_capacite', '')})", "",
        "### 2.10 Règles de contrat en défaut (sources)", "",
        *_md_table(results["contract_warnings"]), "",
        "## 3. Registre des questions au métier", "",
        *_md_table(results["questions"]), "",
        "## 4. Bilan de réception", "",
        *_md_table(results["balance"]), "",
        f"**Décision : {results['decision']}**", "",
    ]
    path = out_dir / f"reception_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 1 complète : lecture, artefacts, graphiques, rapport."""
    begin = datetime.now()
    contracts = load_contracts(project_root / "contracts")
    snaps = read_bronze(engine, contracts)
    keys = business_keys(contracts)
    r: dict = {
        "manifest": manifest(engine, snaps, project_root),
        "absences": absences_by_column(snaps),
        "completeness": completeness_summary(snaps),
        "formats": text_formats(snaps, contracts),
        "hash_duplicates": hash_duplicates(snaps),
        "hash_check": hash_rule_check(snaps["telemetry"]),
        "key_duplicates": key_duplicates(snaps, keys),
        "conflict_examples": key_conflict_examples(snaps["telemetry"], ["machine_id", "timestamp"]),
        "coverage": telemetry_coverage(snaps["telemetry"]),
        "plateaus": plateaus(snaps["telemetry"]),
        "capacity": production_vs_capacity(snaps["telemetry"], snaps["machine"]),
        "contract_warnings": contract_warnings(project_root),
    }
    r["questions"] = questions(r)
    r["balance"], r["decision"] = reception_balance(r["manifest"], snaps, contracts, r)
    fig_dir = project_root / "artifacts" / "silver" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    figures = [
        plot_absences(r["absences"], fig_dir),
        plot_absences_machine_month(absences_telemetry(snaps["telemetry"]), fig_dir),
        plot_completeness(snaps, fig_dir),
        plot_production_capacity(snaps["telemetry"], snaps["machine"], fig_dir),
        plot_plateau_example(snaps["telemetry"], snaps["releves_incidents"], fig_dir),
    ]
    r["snaps"], r["figures"] = snaps, [f for f in figures if f]
    return r, write_report(r, r["figures"], begin, datetime.now(), project_root)
