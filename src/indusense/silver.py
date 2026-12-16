"""Silver — Phase 3 : les 6 gestes du guide (Bronze -> Silver). Plan : docs/medallion/PLAN_SILVER.md.

1. Convertir   : règles du dictionnaire (`dictionary/silver.yaml`) ; un échec = NULL + valeur d'origine + motif.
2. Harmoniser  : renommages du dictionnaire (machine_code, measured_at, occurred_at…).
3. Copies / conflits : même clé + même hash = copie (une seule ligne gardée) ; même clé + contenu différent =
                 règle `duplicate_rule` du dictionnaire si elle existe (telemetry, Q03 : double transmission, 1re ligne
                 gardée, les autres tracées comme copies), sinon conflit (tout le groupe en attente de règle).
4. Qualifier   : règles des data contracts (error -> quarantaine, warning -> drapeau) ; valeurs atypiques de la
                 télémétrie (saturation, médiane / MAD, IQR, Local Outlier Factor) -> drapeaux, jamais de suppression.
5. Manquants   : aucune imputation ; colonnes absentes listées dans `_missing`.
6. Contrôler   : rapprochement Bronze -> Silver par lot et par statut (retenue / copie / conflit / quarantaine).

Le Bronze n'est jamais modifié. Chaque ligne Silver et chaque ligne écartée garde son lien Bronze (`_bronze_hash`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import LocalOutlierFactor
from sqlalchemy import Engine, text

from indusense.contracts import load_contracts
from indusense.db import PROJECT_ROOT
from indusense.dictionary import load_dictionary, sources_of
from indusense.reception import PLATEAU_MIN_REPEAT

SCHEMA = "silver"
TABLE_ORDER = ("machine", "releves_incidents", "maintenance", "telemetry")   # référentiel d'abord
STATUSES = ("retenue", "copie", "conflit", "quarantaine")                    # mutuellement exclusifs

# Paramètres de détection des valeurs atypiques (à valider : docs/medallion/CHOIX_SILVER.md)
OUTLIER_TABLE = "telemetry"
OUTLIER_GROUP = "machine_code"
OUTLIER_COLUMNS = ["temperature_c", "pressure_bar", "voltage_mean_v", "rotation_mean_rpm", "pieces_produced"]
MAD_THRESHOLD = 3.5        # |score robuste| > 3,5 (Iglewicz & Hoaglin)
IQR_FACTOR = 1.5           # moustaches de Tukey
LOF_NEIGHBORS = 20
LOF_THRESHOLD = 1.5        # facteur LOF > 1,5 (seuil par défaut de scikit-learn, contamination="auto")
CONTEXT_HOURS = 24         # fenêtre « incident dans les 24 h qui suivent »


# ---------------------------------------------------------------------------------------------
# Registres de l'exécution
# ---------------------------------------------------------------------------------------------


@dataclass
class Registry:
    """Tout ce que l'exécution décide, pour la traçabilité (tables `silver._*` et rapport)."""

    run_id: str
    dictionary_version: str
    transformations: list[dict] = field(default_factory=list)
    conversion_failures: list[dict] = field(default_factory=list)
    quarantine: list[dict] = field(default_factory=list)
    copies: list[dict] = field(default_factory=list)
    conflicts: list[dict] = field(default_factory=list)
    anomalies: list[pd.DataFrame] = field(default_factory=list)

    def log(self, step: str, table: str, column: str, rule: str, rows_in: int, rows_affected: int,
            detail: str = "") -> None:
        self.transformations.append({
            "run_id": self.run_id, "step": step, "table_name": table, "column_name": column, "rule": rule,
            "rule_version": self.dictionary_version, "rows_in": int(rows_in), "rows_affected": int(rows_affected),
            "detail": detail})


@dataclass
class SilverTable:
    name: str
    spec: dict                         # entrée du dictionnaire
    data: pd.DataFrame                 # colonnes Silver typées + colonnes communes, toutes lignes Bronze
    status: pd.Series                  # statut par ligne (STATUSES)
    flags: pd.Series                   # liste de drapeaux par ligne


def new_run_id(now: datetime | None = None) -> str:
    return f"{(now or datetime.now()):%Y%m%d_%H%M%S}"


def read_bronze_table(engine: Engine, table: str) -> pd.DataFrame:
    return pd.read_sql(text(f"SELECT * FROM bronze.{table} ORDER BY _source_line"), engine)


# ---------------------------------------------------------------------------------------------
# Gestes 1 et 2 — Convertir et harmoniser
# ---------------------------------------------------------------------------------------------


def absent_mask(values: pd.Series, absent_texts: list[str]) -> pd.Series:
    return values.isna() | values.astype("string").str.strip().isin(absent_texts).fillna(False).astype(bool)


def convert_values(raw: pd.Series, col: dict, absent_texts: list[str]) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Convertit une colonne texte selon le dictionnaire. Retourne (valeurs typées, absentes, échecs)."""
    kind = col["convert"]
    absent = absent_mask(raw, absent_texts)
    txt = raw.astype("string").str.strip().where(~absent)
    if kind in ("text", "code"):
        out = txt.astype(object)
    elif kind == "integer":
        num = pd.to_numeric(txt, errors="coerce")
        out = num.where(num.isna() | (num % 1 == 0)).astype("Int64")
    elif kind == "decimal":
        out = pd.to_numeric(txt, errors="coerce").astype("Float64")
    elif kind == "boolean_01":
        out = txt.map({"1": True, "0": False}).astype("boolean")
    elif kind == "boolean_text":
        out = txt.str.lower().map({"true": True, "t": True, "false": False, "f": False}).astype("boolean")
    elif kind == "date":
        out = pd.to_datetime(txt, format=col["format"], errors="coerce").dt.date
    elif kind in ("timestamp", "datetime_concat"):
        out = pd.to_datetime(txt, format=col["format"], errors="coerce")
        if col.get("timezone"):   # Q07 : horodatages saisis en UTC
            out = out.dt.tz_localize(col["timezone"])
    elif kind == "timestamptz":
        out = pd.to_datetime(txt, format="ISO8601", utc=True, errors="coerce")
    elif kind == "pseudonym":
        out = txt.where(txt.str.fullmatch(r"[0-9a-f]{64}").fillna(False).astype(bool)).astype(object)
    else:
        raise ValueError(f"Conversion inconnue : {kind}")
    failed = ~absent & pd.Series(out, index=raw.index).isna()
    return pd.Series(out, index=raw.index), absent, failed


def convert_table(name: str, bronze_df: pd.DataFrame, spec: dict, absent_texts: list[str],
                  reg: Registry) -> pd.DataFrame:
    """Gestes 1 et 2 : une colonne Silver par entrée du dictionnaire + colonnes communes."""
    out = pd.DataFrame(index=bronze_df.index)
    missing = pd.Series([[] for _ in range(len(bronze_df))], index=bronze_df.index, dtype=object)
    for silver_col, col in spec["columns"].items():
        src = sources_of(col)
        if len(src) > 1:   # datetime_concat : absent si l'une des sources est absente
            parts = [bronze_df[s] for s in src]
            any_absent = np.logical_or.reduce([absent_mask(p, absent_texts) for p in parts])
            raw = parts[0].astype("string").str.strip() + " " + parts[1].astype("string").str.strip()
            raw = raw.where(~any_absent)
        else:
            raw = bronze_df[src[0]]
        values, absent, failed = convert_values(raw, col, absent_texts)
        out[silver_col] = values
        for i in absent[absent].index:
            missing[i] = missing[i] + [silver_col]
        shown = "<pseudonyme>" if col.get("pii") else None
        for i in failed[failed].index:
            reg.conversion_failures.append({
                "run_id": reg.run_id, "table_name": name, "column_name": silver_col,
                "bronze_hash": bronze_df.at[i, "hash"], "source_line": int(bronze_df.at[i, "_source_line"]),
                "batch_id": bronze_df.at[i, "_batch_id"], "raw_value": shown or str(raw[i]),
                "reason": f"conversion {col['convert']} impossible"})
        rule = col["convert"] + (f" {col['format']}" if col.get("format") else "")
        rename = f"{' + '.join(src)} -> {silver_col}" if src != [silver_col] else "-"
        reg.log("1-convertir", name, silver_col, rule, len(raw), int(failed.sum()),
                f"{int((~absent).sum())} converties, {int(failed.sum())} échecs, {int(absent.sum())} absentes"
                + (f" ; renommage {rename}" if rename != "-" else ""))
    for c, why in (spec.get("excluded") or {}).items():
        reg.log("2-harmoniser", name, c, "colonne non reprise", len(bronze_df), len(bronze_df), why)
    out["_bronze_hash"] = bronze_df["hash"]
    out["_source_line"] = bronze_df["_source_line"].astype(int)
    out["_batch_id"] = bronze_df["_batch_id"]
    out["_missing"] = missing
    return out


# ---------------------------------------------------------------------------------------------
# Geste 3 — Copies et conflits
# ---------------------------------------------------------------------------------------------


def copies_and_conflicts(name: str, df: pd.DataFrame, key: list[str], reg: Registry,
                         duplicate_rule: dict | None = None) -> pd.Series:
    """Statut par ligne : 'copie' (même clé, même hash, pas la 1re ligne) ; même clé et hash différents :
    'copie' aussi si `duplicate_rule` = keep_first (1re ligne gardée, motif tracé), sinon 'conflit'."""
    status = pd.Series("retenue", index=df.index, dtype=object)
    dup = df[df.duplicated(key, keep=False)]
    if dup.empty:
        reg.log("3-copies-conflits", name, ", ".join(key), "clé métier unique", len(df), 0, "aucun doublon de clé")
        return status
    groups = dup.groupby(key, sort=True)
    nhash = groups["_bronze_hash"].transform("nunique")
    conflict_idx = dup.index[nhash > 1]
    copy_rows = dup[nhash == 1]
    data_cols = [c for c in df.columns if not c.startswith("_")]

    # Copies strictes : on garde la 1re ligne source, les autres sont tracées.
    for _, g in copy_rows.groupby(key, sort=False):
        g = g.sort_values("_source_line")
        kept = g.iloc[0]
        for i, r in g.iloc[1:].iterrows():
            status[i] = "copie"
            reg.copies.append({"run_id": reg.run_id, "table_name": name,
                               "business_key": json.dumps([str(kept[k]) for k in key]),
                               "kept_hash": kept["_bronze_hash"], "kept_line": int(kept["_source_line"]),
                               "discarded_hash": r["_bronze_hash"], "discarded_line": int(r["_source_line"]),
                               "batch_id": r["_batch_id"], "rule": "copie stricte (même hash)",
                               "differing_columns": "", "kept_data": None, "discarded_data": None})
    conflicts = dup.loc[conflict_idx]
    if duplicate_rule and duplicate_rule.get("rule") == "keep_first":
        # Règle métier connue (Q03) : 1re ligne source gardée, les autres tracées avec leur contenu.
        for _, g in conflicts.groupby(key, sort=True):
            g = g.sort_values("_source_line")
            kept = g.iloc[0]
            diff = [c for c in data_cols if c not in key and g[c].astype(str).nunique() > 1]
            for i, r in g.iloc[1:].iterrows():
                status[i] = "copie"
                reg.copies.append({"run_id": reg.run_id, "table_name": name,
                                   "business_key": json.dumps([str(kept[k]) for k in key]),
                                   "kept_hash": kept["_bronze_hash"], "kept_line": int(kept["_source_line"]),
                                   "discarded_hash": r["_bronze_hash"], "discarded_line": int(r["_source_line"]),
                                   "batch_id": r["_batch_id"], "rule": duplicate_rule.get("reason", "keep_first"),
                                   "differing_columns": ", ".join(diff), "kept_data": row_json(kept, data_cols),
                                   "discarded_data": row_json(r, data_cols)})
        reg.log("3-copies-conflits", name, ", ".join(key), "même clé + hash différents = " + duplicate_rule["rule"],
                len(df), len(conflicts) - conflicts.groupby(key).ngroups,
                f"{conflicts.groupby(key).ngroups} groupes : 1re ligne gardée ({duplicate_rule.get('reason', '')})")
        conflicts = conflicts.iloc[0:0]
    # Conflits sans règle : tout le groupe attend une décision ; on note les colonnes qui diffèrent.
    for gid, (_, g) in enumerate(conflicts.groupby(key, sort=True), start=1):
        diff = [c for c in data_cols if c not in key and g[c].astype(str).nunique() > 1]
        for i, r in g.iterrows():
            status[i] = "conflit"
            reg.conflicts.append({"run_id": reg.run_id, "table_name": name, "group_id": gid,
                                  "business_key": json.dumps([str(r[k]) for k in key]),
                                  "bronze_hash": r["_bronze_hash"], "source_line": int(r["_source_line"]),
                                  "batch_id": r["_batch_id"], "differing_columns": ", ".join(diff),
                                  "row_data": row_json(r, data_cols), "decision": "en attente de règle métier"})
    reg.log("3-copies-conflits", name, ", ".join(key), "même clé + même hash = copie", len(df),
            len(copy_rows) - copy_rows.groupby(key).ngroups if len(copy_rows) else 0,
            f"{copy_rows.groupby(key).ngroups if len(copy_rows) else 0} groupes de copies strictes")
    reg.log("3-copies-conflits", name, ", ".join(key), "même clé + hash différents = conflit", len(df),
            int((status == "conflit").sum()), f"{conflicts.groupby(key).ngroups} groupes en conflit, en attente")
    return status


def row_json(row: pd.Series, columns: list[str]) -> str:
    def plain(v):
        if v is None or (not isinstance(v, (list, str)) and pd.isna(v)):
            return None
        if isinstance(v, (pd.Timestamp, datetime)):
            return v.isoformat()
        if hasattr(v, "isoformat"):
            return v.isoformat()
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.floating,)):
            return float(v)
        return v
    return json.dumps({c: plain(row[c]) for c in columns}, ensure_ascii=False)


# ---------------------------------------------------------------------------------------------
# Geste 4 — Qualifier : règles des data contracts
# ---------------------------------------------------------------------------------------------


def silver_column_index(dic: dict) -> dict[tuple[str, str], tuple[str, str]]:
    """(modèle de contrat, colonne source) -> (table Silver, colonne Silver)."""
    return {(t, s): (t, c) for t, spec in dic["tables"].items()
            for c, col in spec["columns"].items() for s in sources_of(col)}


def contract_violations(name: str, df: pd.DataFrame, dic: dict, contracts: dict,
                        tables: dict[str, pd.DataFrame]) -> list[tuple[str, str, str, pd.Series, str]]:
    """Règles de contrat évaluées sur les valeurs typées : (colonne, règle, sévérité, masque, motif)."""
    spec = dic["tables"][name]
    model = contracts[spec["contract"]]["models"][name]
    fields = model.get("fields") or {}
    index = silver_column_index(dic)
    out = []
    for silver_col, col in spec["columns"].items():
        for src in sources_of(col):
            f = fields.get(src) or {}
            sev = (f.get("config") or {}).get("severity", "error")
            v = df[silver_col]
            present = v.notna()
            if f.get("required"):
                out.append((silver_col, "required", sev, ~present, f"{src} obligatoire mais absent ou non convertible"))
            if col.get("pii"):
                continue   # contraintes source non applicables à un pseudonyme
            if "pattern" in f:
                bad = present & ~v.astype("string").str.fullmatch(f["pattern"]).fillna(False).astype(bool)
                out.append((silver_col, f"pattern {f['pattern']}", sev, bad, "motif non respecté"))
            if "enum" in f:
                bad = present & ~v.astype(str).isin([str(e) for e in f["enum"]])
                out.append((silver_col, "enum", sev, bad, f"valeur hors liste {f['enum']}"))
            if "maxLength" in f:
                bad = present & (v.astype(str).str.len() > f["maxLength"])
                out.append((silver_col, f"maxLength {f['maxLength']}", sev, bad, "texte trop long"))
            num = pd.to_numeric(v, errors="coerce") if col["convert"] in ("integer", "decimal") else None
            if num is not None:
                for key, test in (("minimum", num < f.get("minimum", 0)), ("maximum", num > f.get("maximum", 0)),
                                  ("exclusiveMinimum", num <= f.get("exclusiveMinimum", 0)),
                                  ("exclusiveMaximum", num >= f.get("exclusiveMaximum", 0))):
                    if key in f:
                        out.append((silver_col, f"{key} {f[key]}", sev, present & test.fillna(False).astype(bool),
                                    f"valeur hors borne ({key} {f[key]})"))
            if "references" in f:
                ref_model, ref_src = f["references"].split(".")
                ref_table, ref_col = index[(ref_model, ref_src)]
                keys = set(tables[ref_table][ref_col].dropna().astype(str))
                bad = present & ~v.astype(str).isin(keys)
                out.append((silver_col, f"references {f['references']}", sev, bad, "référence introuvable"))

    def col_of(src: str) -> str:
        return index[(name, src)][1]

    for q in model.get("quality") or []:
        impl = q.get("implementation") or {}
        rule, sev = impl.get("rule"), impl.get("severity", "error")
        if rule == "atLeastOneTrue":
            cols = [col_of(c) for c in impl["columns"]]
            out.append(("type_*", rule, sev, ~df[cols].fillna(False).astype(bool).any(axis=1), q["description"]))
        elif rule == "functionalDependency":
            det, dep = col_of(impl["determinant"]), col_of(impl["dependent"])
            n = df.groupby(det)[dep].transform("nunique")
            out.append((f"{det} -> {dep}", rule, sev, (n > 1).fillna(False), q["description"]))
        elif rule == "lessOrEqualReference":
            c, k = col_of(impl["column"]), col_of(impl["key"])
            ref_model, ref_src = impl["reference"].split(".")
            ref_table, ref_col = index[(ref_model, ref_src)]
            ref_key = index[(ref_model, impl["referenceKey"])][1]
            limit = df[k].map(tables[ref_table].set_index(ref_key)[ref_col])
            out.append((c, f"{c} <= {ref_table}.{ref_col}", sev, (df[c] > limit).fillna(False).astype(bool),
                        q["description"]))
        elif rule == "equalsReference":
            c, k = col_of(impl["column"]), col_of(impl["key"])
            ref_model, ref_src = impl["reference"].split(".")
            ref_table, ref_col = index[(ref_model, ref_src)]
            ref_key = index[(ref_model, impl["referenceKey"])][1]
            expected = df[k].map(tables[ref_table].set_index(ref_key)[ref_col])
            bad = (df[k].notna() & expected.notna() & (df[c].astype(str) != expected.astype(str))).fillna(False)
            out.append((c, f"{c} = {ref_table}.{ref_col}", sev, bad.astype(bool), q["description"]))
        elif rule == "lessOrEqualColumn":
            c, o = col_of(impl["column"]), col_of(impl["otherColumn"])
            bad = (df[c] > df[o] * impl.get("factor", 1)).fillna(False).astype(bool)
            out.append((c, f"{c} <= {impl.get('factor', 1)} × {o}", sev, bad, q["description"]))
        elif rule in ("requiredIf", "nullIf"):
            c, ic = col_of(impl["column"]), col_of(impl["ifColumn"])
            cond = df[ic].astype(str).eq(str(impl["ifValue"]))
            bad = cond & (df[c].isna() if rule == "requiredIf" else df[c].notna())
            out.append((c, f"{rule} {ic}={impl['ifValue']}", sev, bad, q["description"]))
        # rowCount, maxNullRatio : règles de table (rapport) ; noDuplicates : geste 3.
    return out


def apply_contract_rules(t: SilverTable, dic: dict, contracts: dict, tables: dict[str, pd.DataFrame],
                         reg: Registry) -> None:
    """error -> quarantaine (si la ligne n'est pas déjà en conflit) ; warning -> drapeau, ligne conservée."""
    data_cols = [c for c in t.data.columns if not c.startswith("_")]
    for column, rule, sev, mask, reason in contract_violations(t.name, t.data, dic, contracts, tables):
        mask = mask.reindex(t.data.index, fill_value=False)
        n = int(mask.sum())
        reg.log("4-qualifier", t.name, column, f"contrat {rule} ({sev})", len(mask), n,
                "quarantaine" if sev == "error" else "drapeau")
        if not n:
            continue
        for i in mask[mask].index:
            if sev == "error":
                if t.status[i] in ("retenue", "copie"):
                    t.status[i] = "quarantaine"
                reg.quarantine.append({
                    "run_id": reg.run_id, "table_name": t.name, "bronze_hash": t.data.at[i, "_bronze_hash"],
                    "source_line": int(t.data.at[i, "_source_line"]), "batch_id": t.data.at[i, "_batch_id"],
                    "column_name": column, "rule": rule, "reason": reason,
                    "row_data": row_json(t.data.loc[i], [c for c in data_cols if not dic["tables"][t.name]["columns"][c].get("pii")])})
            else:
                t.flags[i] = t.flags[i] + [f"contrat:{rule}"]


# ---------------------------------------------------------------------------------------------
# Geste 4 — Qualifier : valeurs atypiques (télémétrie)
# ---------------------------------------------------------------------------------------------


def robust_z(x: pd.Series) -> pd.Series:
    """Score robuste 0,6745 × (x − médiane) / MAD ; NaN si MAD = 0."""
    med = x.median()
    mad = (x - med).abs().median()
    return 0.6745 * (x - med) / mad if mad else pd.Series(np.nan, index=x.index)


def detect_outliers(df: pd.DataFrame, run_id: str) -> pd.DataFrame:
    """Candidats atypiques par machine : saturation, MAD, IQR (par colonne) et LOF (multivarié)."""
    rows = []
    base = df[["_bronze_hash", "_source_line", OUTLIER_GROUP, "measured_at"]]

    def emit(mask: pd.Series, method: str, column: str, value, score, threshold: str, detail) -> None:
        if not mask.any():
            return
        part = base[mask].copy()
        part["column_name"], part["method"], part["threshold"] = column, method, threshold
        part["value"] = value[mask] if isinstance(value, pd.Series) else value
        part["score"] = score[mask] if isinstance(score, pd.Series) else score
        part["detail"] = detail[mask] if isinstance(detail, pd.Series) else detail
        rows.append(part)

    for col in OUTLIER_COLUMNS:
        x = df[col].astype("float64")
        # Saturation : extrême global atteint au moins PLATEAU_MIN_REPEAT fois
        for bound, value in (("max", x.max()), ("min", x.min())):
            hit = x == value
            if hit.sum() >= PLATEAU_MIN_REPEAT and col != "pieces_produced":
                emit(hit, "saturation", col, x, np.nan, f"{bound} répété ≥ {PLATEAU_MIN_REPEAT}",
                     f"valeur {bound} du fichier atteinte {int(hit.sum())} fois")
        g = df.groupby(OUTLIER_GROUP)[col]
        med = g.transform("median")
        z = g.transform(lambda s: robust_z(s.astype("float64")))
        emit(z.abs() > MAD_THRESHOLD, "mad", col, x, z.round(2), f"|z| > {MAD_THRESHOLD}",
             "médiane machine " + med.round(3).astype(str))
        q1, q3 = g.transform(lambda s: s.quantile(0.25)), g.transform(lambda s: s.quantile(0.75))
        lo, hi = q1 - IQR_FACTOR * (q3 - q1), q3 + IQR_FACTOR * (q3 - q1)
        emit((x < lo) | (x > hi), "iqr", col, x, np.nan, f"hors [Q1 − {IQR_FACTOR} IQR ; Q3 + {IQR_FACTOR} IQR]",
             "[" + lo.round(3).astype(str) + " ; " + hi.round(3).astype(str) + "]")

    # LOF multivarié, par machine, sur les lignes complètes ; mise à l'échelle robuste (médiane / IQR) par machine
    for machine, g in df.groupby(OUTLIER_GROUP):
        complete = g[OUTLIER_COLUMNS].astype("float64").dropna()
        if len(complete) <= LOF_NEIGHBORS:
            continue
        iqr = (complete.quantile(0.75) - complete.quantile(0.25)).replace(0, 1)
        scaled = (complete - complete.median()) / iqr
        lof = LocalOutlierFactor(n_neighbors=LOF_NEIGHBORS).fit(scaled.to_numpy())
        score = pd.Series(-lof.negative_outlier_factor_, index=complete.index)
        top = scaled.abs().idxmax(axis=1)
        mask = pd.Series(False, index=df.index)
        mask[score.index[score > LOF_THRESHOLD]] = True
        emit(mask, "lof", "*", np.nan, score.reindex(df.index).round(3), f"LOF > {LOF_THRESHOLD}",
             ("colonne la plus éloignée : " + top).reindex(df.index))
    out = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if not out.empty:
        out.insert(0, "run_id", run_id)
        out.insert(1, "table_name", OUTLIER_TABLE)
    return out


def incident_context(anomalies: pd.DataFrame, retained: pd.DataFrame, incidents: pd.DataFrame,
                     hours: int = CONTEXT_HOURS) -> pd.DataFrame:
    """Part des lignes suivies d'un incident (même machine, dans les `hours` heures) : anomalies vs toutes lignes."""
    inc = incidents[["machine_code", "occurred_at"]].dropna().sort_values("occurred_at")

    def followed(rows: pd.DataFrame) -> pd.Series:
        rows = rows[["machine_code", "measured_at"]].dropna().sort_values("measured_at")
        merged = pd.merge_asof(rows.reset_index(), inc.rename(columns={"occurred_at": "next_incident"}),
                               left_on="measured_at", right_on="next_incident", by="machine_code",
                               direction="forward")
        delta = (merged["next_incident"] - merged["measured_at"]).dt.total_seconds() / 3600
        return pd.Series((delta <= hours).fillna(False).to_numpy(), index=merged["index"])

    base = followed(retained)
    out = [{"Population": "toutes les lignes retenues", "Rows": len(base), "Followed By Incident": int(base.sum()),
            "Rate %": round(100 * base.mean(), 1)}]
    for method, g in anomalies.groupby("method"):
        rows = g.drop_duplicates("_bronze_hash").rename(columns={"measured_at": "measured_at"})
        f = followed(rows)
        out.append({"Population": f"anomalies {method}", "Rows": len(f), "Followed By Incident": int(f.sum()),
                    "Rate %": round(100 * f.mean(), 1) if len(f) else 0.0})
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------------------------
# Geste 6 — Contrôler
# ---------------------------------------------------------------------------------------------


def reconciliation(tables: dict[str, SilverTable]) -> pd.DataFrame:
    rows = []
    for t in tables.values():
        for batch, st in t.status.groupby(t.data["_batch_id"]):
            counts = st.value_counts()
            row = {"Table": t.name, "Batch": batch, "Bronze Rows": len(st),
                   **{s.capitalize(): int(counts.get(s, 0)) for s in STATUSES}}
            row["Check"] = "OK" if sum(row[s.capitalize()] for s in STATUSES) == len(st) else "KO"
            rows.append(row)
    return pd.DataFrame(rows)


def silver_checks(tables: dict[str, SilverTable], dic: dict) -> pd.DataFrame:
    """Contrôles après rangement, sur les lignes retenues."""
    rows = []
    for t in tables.values():
        kept = t.data[t.status == "retenue"]
        key = dic["tables"][t.name]["key"]
        rows.append({"Table": t.name, "Check": f"clé {', '.join(key)} unique",
                     "Status": "OK" if not kept.duplicated(key).any() else "KO",
                     "Detail": f"{int(kept.duplicated(key).sum())} doublons"})
        for c, col in dic["tables"][t.name]["columns"].items():
            if col.get("pii"):
                bad = kept[c].notna() & ~kept[c].astype("string").str.fullmatch(r"[0-9a-f]{64}").fillna(False).astype(bool)
                rows.append({"Table": t.name, "Check": f"{c} pseudonymisé (64 hex)",
                             "Status": "OK" if not bad.any() else "KO", "Detail": f"{int(bad.sum())} valeurs en clair"})
        flagged = int(t.flags[t.status == "retenue"].map(bool).sum())
        rows.append({"Table": t.name, "Check": "lignes retenues avec drapeau (comptées une seule fois)",
                     "Status": "INFO", "Detail": f"{flagged} / {len(kept)}"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------
# Chargement PostgreSQL
# ---------------------------------------------------------------------------------------------

REGISTER_DDL = {
    "_run_log": """run_id TEXT PRIMARY KEY, started_at TIMESTAMPTZ, ended_at TIMESTAMPTZ, dictionary_version TEXT,
        contract_versions TEXT, bronze_batches TEXT, parameters JSONB, status TEXT""",
    "_transformations": """run_id TEXT, step TEXT, table_name TEXT, column_name TEXT, rule TEXT, rule_version TEXT,
        rows_in INTEGER, rows_affected INTEGER, detail TEXT""",
    "_conversion_failures": """run_id TEXT, table_name TEXT, column_name TEXT, bronze_hash CHAR(64), source_line INTEGER,
        batch_id TEXT, raw_value TEXT, reason TEXT""",
    "_quarantine": """run_id TEXT, table_name TEXT, bronze_hash CHAR(64), source_line INTEGER, batch_id TEXT,
        column_name TEXT, rule TEXT, reason TEXT, row_data JSONB""",
    "_copies": """run_id TEXT, table_name TEXT, business_key TEXT, kept_hash CHAR(64), kept_line INTEGER,
        discarded_hash CHAR(64), discarded_line INTEGER, batch_id TEXT, rule TEXT, differing_columns TEXT,
        kept_data JSONB, discarded_data JSONB""",
    "_conflicts": """run_id TEXT, table_name TEXT, group_id INTEGER, business_key TEXT, bronze_hash CHAR(64),
        source_line INTEGER, batch_id TEXT, differing_columns TEXT, row_data JSONB, decision TEXT""",
    "_anomalies": """run_id TEXT, table_name TEXT, bronze_hash CHAR(64), source_line INTEGER, machine_code TEXT,
        measured_at TIMESTAMPTZ, column_name TEXT, method TEXT, value DOUBLE PRECISION, score DOUBLE PRECISION,
        threshold TEXT, detail TEXT""",
}


def _plain(v):
    if v is None:
        return None
    if isinstance(v, list):
        return v
    if pd.isna(v) if not isinstance(v, (str, bytes)) else False:
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        return float(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def _copy(engine: Engine, table: str, df: pd.DataFrame) -> None:
    if df.empty:
        return
    cols = ", ".join(f'"{c}"' for c in df.columns)
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cur:
            with cur.copy(f"COPY {SCHEMA}.{table} ({cols}) FROM STDIN") as cp:
                for row in df.itertuples(index=False, name=None):
                    cp.write_row([_plain(v) for v in row])
        conn.commit()
    finally:
        conn.close()


def table_ddl(name: str, spec: dict, dic: dict) -> str:
    cols = [f'"{c}" {col["type"]}' for c, col in spec["columns"].items()]
    cols += [f'"{c}" {v["type"]}' for c, v in dic["common_columns"].items()]
    return f"CREATE TABLE {SCHEMA}.{name} ({', '.join(cols)}, PRIMARY KEY ({', '.join(spec['key'])}))"


def load(engine: Engine, tables: dict[str, SilverTable], reg: Registry, dic: dict, run_meta: dict) -> pd.DataFrame:
    """Recrée les tables Silver (lignes retenues) et les registres, puis compte les lignes en base."""
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        for name in [*TABLE_ORDER, *REGISTER_DDL]:
            conn.execute(text(f"DROP TABLE IF EXISTS {SCHEMA}.{name}"))
        for name in TABLE_ORDER:
            conn.execute(text(table_ddl(name, dic["tables"][name], dic)))
        for name, ddl in REGISTER_DDL.items():
            conn.execute(text(f"CREATE TABLE {SCHEMA}.{name} ({ddl})"))
    for name in TABLE_ORDER:
        t = tables[name]
        kept = t.data[t.status == "retenue"].copy()
        kept["_silver_run_id"] = reg.run_id
        kept["_quality_flags"] = t.flags[t.status == "retenue"]
        cols = [*dic["tables"][name]["columns"], *dic["common_columns"]]
        _copy(engine, name, kept[cols])
    _copy(engine, "_transformations", pd.DataFrame(reg.transformations))
    _copy(engine, "_conversion_failures", pd.DataFrame(reg.conversion_failures))
    _copy(engine, "_quarantine", pd.DataFrame(reg.quarantine))
    _copy(engine, "_copies", pd.DataFrame(reg.copies))
    _copy(engine, "_conflicts", pd.DataFrame(reg.conflicts))
    anomalies = pd.concat(reg.anomalies, ignore_index=True) if reg.anomalies else pd.DataFrame()
    if not anomalies.empty:
        _copy(engine, "_anomalies", anomalies[["run_id", "table_name", "_bronze_hash", "_source_line", "machine_code",
                                               "measured_at", "column_name", "method", "value", "score", "threshold",
                                               "detail"]].rename(columns={"_bronze_hash": "bronze_hash",
                                                                          "_source_line": "source_line"}))
    _copy(engine, "_run_log", pd.DataFrame([run_meta]))
    with engine.connect() as conn:
        counts = [{"Table": f"{SCHEMA}.{n}", "Rows In Base": conn.execute(text(f"SELECT count(*) FROM {SCHEMA}.{n}")).scalar_one()}
                  for n in [*TABLE_ORDER, *REGISTER_DDL]]
    return pd.DataFrame(counts)


# ---------------------------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------------------------


def build(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict[str, SilverTable], Registry, dict]:
    """Gestes 1 à 5 en mémoire (aucune écriture en base)."""
    dic = load_dictionary(project_root / "dictionary" / "silver.yaml")
    contracts = load_contracts(project_root / "contracts")
    reg = Registry(new_run_id(), dic["version"])
    tables: dict[str, SilverTable] = {}
    for name in TABLE_ORDER:
        spec = dic["tables"][name]
        bronze_df = read_bronze_table(engine, name)
        data = convert_table(name, bronze_df, spec, dic["absent_texts"], reg)
        status = copies_and_conflicts(name, data, spec["key"], reg, spec.get("duplicate_rule"))
        flags = pd.Series([[] for _ in range(len(data))], index=data.index, dtype=object)
        tables[name] = SilverTable(name, spec, data, status, flags)
    typed = {n: t.data for n, t in tables.items()}
    for t in tables.values():
        apply_contract_rules(t, dic, contracts, typed, reg)
    # Valeurs atypiques : sur les lignes retenues de la télémétrie
    tel = tables[OUTLIER_TABLE]
    retained = tel.data[tel.status == "retenue"]
    anomalies = detect_outliers(retained, reg.run_id)
    reg.anomalies.append(anomalies)
    for (method, column), g in anomalies.groupby(["method", "column_name"]):
        reg.log("4-qualifier", OUTLIER_TABLE, column, f"atypique {method} ({g['threshold'].iloc[0]})",
                len(retained), g["_bronze_hash"].nunique(), "drapeau, ligne conservée")
    flag_map = anomalies.assign(flag="atypique_" + anomalies["method"] + ":" + anomalies["column_name"]) \
        .groupby("_bronze_hash")["flag"].agg(lambda s: sorted(set(s)))
    hit = tel.data["_bronze_hash"].map(flag_map)
    for i in hit.dropna().index:
        tel.flags[i] = tel.flags[i] + hit[i]
    # Geste 5 : aucune imputation
    for t in tables.values():
        n_missing = int(t.data["_missing"].map(bool).sum())
        reg.log("5-manquants", t.name, "*", "aucune imputation (absence conservée, colonne `_missing`)",
                len(t.data), n_missing, "lignes avec au moins une absence")
    return tables, reg, {"dictionary": dic, "contracts": contracts}


def run_metadata(reg: Registry, ctx: dict, tables: dict[str, SilverTable], begin: datetime, end: datetime) -> dict:
    return {
        "run_id": reg.run_id, "started_at": begin.astimezone(timezone.utc), "ended_at": end.astimezone(timezone.utc),
        "dictionary_version": reg.dictionary_version,
        "contract_versions": ", ".join(f"{n} {c['info']['version']}" for n, c in ctx["contracts"].items()),
        "bronze_batches": ", ".join(sorted({b for t in tables.values() for b in t.data["_batch_id"].unique()})),
        "parameters": json.dumps({"MAD_THRESHOLD": MAD_THRESHOLD, "IQR_FACTOR": IQR_FACTOR,
                                  "LOF_NEIGHBORS": LOF_NEIGHBORS, "LOF_THRESHOLD": LOF_THRESHOLD,
                                  "PLATEAU_MIN_REPEAT": PLATEAU_MIN_REPEAT, "CONTEXT_HOURS": CONTEXT_HOURS}),
        "status": "OK",
    }


# ---------------------------------------------------------------------------------------------
# Graphiques de preuve et rapport
# ---------------------------------------------------------------------------------------------


def _fig_save(fig, out_dir: Path, name: str) -> Path:
    import matplotlib.pyplot as plt
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    path = out_dir / name
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def plot_reconciliation(rec: pd.DataFrame, out_dir: Path) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data = rec.groupby("Table")[[s.capitalize() for s in STATUSES]].sum()
    pct = data.div(data.sum(axis=1), axis=0) * 100
    fig, ax = plt.subplots(figsize=(10, 3.2))
    left = np.zeros(len(pct))
    colors = {"Retenue": "#4c9a2a", "Copie": "#9ecae1", "Conflit": "#e6550d", "Quarantaine": "#756bb1"}
    for s in pct.columns:
        ax.barh(pct.index, pct[s], left=left, color=colors[s], label=s)
        for i, (v, n) in enumerate(zip(pct[s], data[s])):
            if n:
                ax.text(left[i] + max(v, 3) / 2, i, f"{n}", ha="center", va="center", fontsize=8,
                        color="white" if v > 5 else "black")
        left += pct[s].to_numpy()
    ax.set(xlabel="% des lignes Bronze", title="Rapprochement Bronze → Silver par statut (catégories exclusives)")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.28), frameon=False)
    return _fig_save(fig, out_dir, "06_rapprochement.png")


def plot_anomalies(anomalies: pd.DataFrame, out_dir: Path) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    counts = anomalies.replace({"column_name": {"*": "* (LOF multivarié)"}}).groupby(["column_name", "method"])["_bronze_hash"].nunique().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    sns.heatmap(counts, annot=True, fmt="d", cmap="Blues", cbar=False, ax=ax)
    ax.set(title="Lignes signalées par méthode et par colonne (télémétrie, lignes retenues)",
           xlabel="méthode", ylabel="colonne")
    return _fig_save(fig, out_dir, "07_anomalies_methode_colonne.png")


def plot_incident_context(ctx: pd.DataFrame, out_dir: Path) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 3.2))
    colors = ["#999999"] + ["#e6550d"] * (len(ctx) - 1)
    ax.barh(ctx["Population"], ctx["Rate %"], color=colors)
    for i, r in ctx.iterrows():
        ax.text(r["Rate %"] + 1, i, f"{r['Rate %']} % ({r['Followed By Incident']}/{r['Rows']})", va="center",
                fontsize=8)
    ax.set_xlim(0, 130)
    ax.set(xlabel=f"% de lignes suivies d'un incident (même machine, ≤ {CONTEXT_HOURS} h)",
           title="Les valeurs atypiques précèdent-elles des incidents ?")
    return _fig_save(fig, out_dir, "08_contexte_incidents.png")


def _md(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["_(aucune ligne)_"]
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in r) + " |"
            for r in df.itertuples(index=False)]
    return [head, sep, *body]


def conflict_summary(reg: Registry, n: int = 3) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Quelques groupes de même clé au contenu différent (conflits en attente, ou doublons résolus par une règle)
    + nombre de groupes où chaque colonne diffère."""
    c = pd.DataFrame(reg.conflicts)
    if not c.empty:
        ex = c[c["group_id"] <= n][["group_id", "business_key", "source_line", "differing_columns", "row_data"]]
        cols = c.drop_duplicates(["table_name", "group_id"])["differing_columns"].str.split(", ").explode()
        return ex, cols.value_counts().rename_axis("Column").reset_index(name="Groups")
    cp = pd.DataFrame(reg.copies)
    if cp.empty or not cp["differing_columns"].astype(bool).any():
        return pd.DataFrame(), pd.DataFrame()
    cp = cp[cp["differing_columns"].astype(bool)]
    ex = cp.head(n)[["business_key", "rule", "kept_line", "discarded_line", "differing_columns", "kept_data",
                     "discarded_data"]]
    cols = cp.drop_duplicates(["table_name", "business_key"])["differing_columns"].str.split(", ").explode()
    return ex, cols.value_counts().rename_axis("Column").reset_index(name="Groups")


def write_report(results: dict, figures: list[Path], begin: datetime, end: datetime,
                 project_root: Path = PROJECT_ROOT) -> Path:
    out_dir = project_root / "artifacts" / "silver" / f"{begin:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = {p.stem: p.relative_to(out_dir).as_posix() for p in figures}
    reg: Registry = results["registry"]
    tr = pd.DataFrame(reg.transformations)
    anomalies = results["anomalies"]
    meta = results["meta"]
    params = json.loads(meta["parameters"])
    contract_rows = tr[(tr["step"] == "4-qualifier") & tr["rule"].str.startswith("contrat")]
    lines = [
        "# Silver — Phase 3 : les 6 gestes", "",
        f"- RunId: {reg.run_id}",
        f"- ProcessBeginAt: {begin:%d/%m/%Y %H:%M:%S}",
        f"- ProcessEndAt: {end:%d/%m/%Y %H:%M:%S}",
        f"- Dictionary Version: {meta['dictionary_version']}",
        f"- Contract Versions: {meta['contract_versions']}",
        f"- Bronze Batches: {meta['bronze_batches']}",
        "- Parameters: " + ", ".join(f"{k}={v}" for k, v in params.items()),
        f"- Status: **{results['status']}**", "",
        "## Geste 6 — Rapprochement Bronze → Silver", "",
        "Chaque ligne Bronze a **un seul** statut : retenue, copie, conflit ou quarantaine. Une ligne retenue qui porte "
        "un drapeau reste retenue (elle n'est pas comptée deux fois).", "",
        *_md(results["reconciliation"]), "",
        f"![Rapprochement]({fig.get('06_rapprochement', '')})", "",
        *_md(results["checks"]), "",
        "Tables en base :", "", *_md(results["counts"]), "",
        "## Geste 1 — Conversions", "",
        *_md(tr[tr["step"] == "1-convertir"][["table_name", "column_name", "rule", "rows_in", "rows_affected", "detail"]]
             .rename(columns={"rows_affected": "failed"})), "",
        f"Échecs de conversion : **{len(reg.conversion_failures)}** (registre `silver._conversion_failures`).", "",
        "## Geste 2 — Harmonisation", "",
        "Renommages : colonne `detail` ci-dessus et `docs/medallion/DICTIONNAIRE_SILVER.md`. Colonnes non reprises :", "",
        *_md(tr[tr["step"] == "2-harmoniser"][["table_name", "column_name", "detail"]]), "",
        "## Geste 3 — Copies et conflits", "",
        *_md(tr[tr["step"] == "3-copies-conflits"][["table_name", "column_name", "rule", "rows_affected", "detail"]]), "",
        "Même clé, contenu différent : règle `duplicate_rule` du dictionnaire si elle existe (telemetry, Q03 : "
        "double transmission → 1re ligne gardée, les autres dans `silver._copies` avec leur contenu), sinon groupe "
        "entier dans `silver._conflicts`. Colonnes qui diffèrent dans ces groupes :", "",
        *_md(results["conflict_columns"]), "",
        "Exemples (`silver._conflicts`, ou `silver._copies` si une règle s'applique) :", "",
        *_md(results["conflict_examples"]), "",
        "## Geste 4 — Qualification", "",
        "### Règles des data contracts", "",
        "`error` → quarantaine (`silver._quarantine`) ; `warning` → drapeau `contrat:<règle>`, ligne conservée.", "",
        *_md(contract_rows[["table_name", "column_name", "rule", "rows_in", "rows_affected", "detail"]]), "",
        "### Valeurs atypiques (télémétrie, par machine)", "",
        "Candidats à examiner, **jamais supprimés** : drapeau `atypique_<méthode>:<colonne>` + détail dans "
        "`silver._anomalies` (valeur, score, seuil, médiane / bornes de la machine).", "",
        *_md(anomalies.groupby(["method", "column_name"]).agg(
            Rows=("_bronze_hash", "nunique"), Machines=("machine_code", "nunique"),
            Min=("value", "min"), Max=("value", "max")).round(3).reset_index()), "",
        f"![Anomalies]({fig.get('07_anomalies_methode_colonne', '')})", "",
        f"Lignes retenues signalées par au moins une méthode : **{anomalies['_bronze_hash'].nunique()}**.", "",
        f"### Contexte : incident sur la même machine dans les {CONTEXT_HOURS} h", "",
        *_md(results["incident_context"]), "",
        f"![Contexte incidents]({fig.get('08_contexte_incidents', '')})", "",
        "## Geste 5 — Valeurs manquantes", "",
        *_md(tr[tr["step"] == "5-manquants"][["table_name", "rule", "rows_in", "rows_affected", "detail"]]), "",
        "Registre d'imputation : **vide** (aucune valeur estimée).", "",
        "## Journal des transformations", "",
        "Table `silver._transformations` : une ligne par règle appliquée (étape, table, colonne, règle, version du "
        "dictionnaire, lignes traitées / concernées).", "",
    ]
    path = out_dir / f"silver_{begin:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run(engine: Engine, project_root: Path = PROJECT_ROOT) -> tuple[dict, Path]:
    """Phase 3 complète : gestes 1 à 6, chargement, graphiques, rapport."""
    begin = datetime.now()
    tables, reg, ctx = build(engine, project_root)
    anomalies = reg.anomalies[0]
    tel = tables[OUTLIER_TABLE]
    rec = reconciliation(tables)
    checks = silver_checks(tables, ctx["dictionary"])
    status = "OK" if (rec["Check"] == "OK").all() and not (checks["Status"] == "KO").any() else "KO"
    meta = run_metadata(reg, ctx, tables, begin, datetime.now())
    meta["status"] = status
    counts = load(engine, tables, reg, ctx["dictionary"], meta)
    examples, conflict_cols = conflict_summary(reg)
    results = {
        "registry": reg, "tables": tables, "reconciliation": rec, "checks": checks, "counts": counts,
        "anomalies": anomalies, "meta": meta, "status": status,
        "incident_context": incident_context(anomalies, tel.data[tel.status == "retenue"],
                                             tables["releves_incidents"].data),
        "conflict_examples": examples, "conflict_columns": conflict_cols,
    }
    fig_dir = project_root / "artifacts" / "silver" / f"{begin:%Y-%m-%d}" / f"figures_{begin:%H%M%S}"
    figures = [plot_reconciliation(rec, fig_dir), plot_anomalies(anomalies, fig_dir),
               plot_incident_context(results["incident_context"], fig_dir)]
    return results, write_report(results, figures, begin, datetime.now(), project_root)
