"""Ingestion Bronze : sources brutes -> PostgreSQL (schéma `bronze`). Méthodologie : docs/medallion/METHODO_BRONZE.md.

Chaque table Bronze reprend les colonnes sources à l'identique (TEXT), chacune suivie de `<col>_type`
(type issu de la fiche d'identité), puis `hash` (SHA-256 de la ligne) et les colonnes techniques `_*`.
Les colonnes opérateur sont pseudonymisées (sha256 + sel) avant d'entrer en base.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from indusense.contracts import read_sql_tables
from indusense.db import PROJECT_ROOT, load_settings

SCHEMA = "bronze"
SOURCES = {  # nom de la fiche d'identité -> fichier source
    "releves_incidents": "datas/releves_incidents.csv",
    "telemetry": "datas/telemetry.csv",
    "machine": "datas/machine.sql.txt",
}
PERSONAL_COLUMNS = {"releves_incidents": ["operator_name", "operator_badge"]}
ANONYMIZED_TYPE = "SHA256"
TECH_COLUMNS = {
    "hash": "CHAR(64) NOT NULL",
    "_source_file": "TEXT NOT NULL",
    "_source_line": "INTEGER NOT NULL",
    "_batch_id": "TEXT NOT NULL",
    "_ingested_at": "TIMESTAMPTZ NOT NULL",
}


@dataclass
class BronzeTable:
    """Une table source prête à être chargée."""

    name: str                       # nom de la table Bronze
    identity: str                   # fiche d'identité d'origine
    source_file: str                # chemin relatif
    columns: list[str]              # colonnes sources, ordre du fichier
    types: dict[str, str]           # colonne -> type (fiche d'identité)
    data: pd.DataFrame              # valeurs texte (None = absent)
    lines: list[int]                # n° de ligne / d'enregistrement source
    expected_rows: int | None = None
    anonymized: list[str] = field(default_factory=list)
    bronze: pd.DataFrame | None = None


# ---------------------------------------------------------------------------------------------
# Étape 1 — Configuration
# ---------------------------------------------------------------------------------------------


def new_batch_id(now: datetime | None = None) -> str:
    return f"{(now or datetime.now()):%Y%m%d_%H%M%S}"


def get_salt() -> str:
    """Sel d'anonymisation (ANONYMISATION_SALT). Jamais affiché."""
    load_settings()
    salt = os.getenv("ANONYMISATION_SALT", "")
    if len(salt) < 16:
        raise RuntimeError("ANONYMISATION_SALT absent ou trop court (16 caractères minimum) : ingestion interdite.")
    return salt


# ---------------------------------------------------------------------------------------------
# Étape 2 — Types depuis les fiches d'identité
# ---------------------------------------------------------------------------------------------


def latest_identity(name: str, identities_root: Path) -> Path:
    files = sorted(identities_root.glob(f"*/{name}_*.md"), key=lambda p: (p.parent.name, p.stem))
    if not files:
        raise FileNotFoundError(f"Aucune fiche d'identité pour '{name}' : exécuter d'abord IA_Ident_files.ipynb.")
    return files[-1]


def read_identity(path: Path) -> dict[str, dict]:
    """{table: {"rows": int, "types": {col: type}}} à partir d'une fiche d'identité Markdown."""
    default = path.stem.rsplit("_", 1)[0]
    tables: dict[str, dict] = {}
    current, section = default, ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line
        if m := re.match(r"###\s+Table:\s*(\S+)", line):
            current = m.group(1)
        t = tables.setdefault(current, {"rows": None, "types": {}})
        if m := re.match(r"- Rows Number:\s*(\d+)", line):
            t["rows"] = int(m.group(1))
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if "Volumétrie" in section and len(cells) == 3 and cells[1].isdigit():
            tables.setdefault(cells[0], {"rows": None, "types": {}})["rows"] = int(cells[1])
        if "Colonnes" in section and cells and cells[0] not in ("Colname", "---"):
            t["types"][cells[0]] = cells[-1]
    return {k: v for k, v in tables.items() if v["types"]}


# ---------------------------------------------------------------------------------------------
# Étape 3 — Lecture des sources en texte brut
# ---------------------------------------------------------------------------------------------


def read_sources(identities_root: Path, project_root: Path = PROJECT_ROOT) -> list[BronzeTable]:
    tables = []
    for identity, rel in SOURCES.items():
        path = project_root / rel
        fiche = read_identity(latest_identity(identity, identities_root))
        if path.suffix == ".csv":
            df = pd.read_csv(path, sep=";", dtype=str, keep_default_na=False, encoding="utf-8")
            frames = {identity: (df, list(range(2, len(df) + 2)))}  # en-tête = ligne 1
        else:
            frames = {n: (d, list(range(1, len(d) + 1))) for n, d in read_sql_tables(path).items()}
        for name, (df, lines) in frames.items():
            if name not in fiche:
                raise KeyError(f"Table '{name}' absente de la fiche d'identité de '{identity}'.")
            missing = [c for c in df.columns if c not in fiche[name]["types"]]
            if missing:
                raise KeyError(f"{name} : colonnes sans type dans la fiche d'identité : {missing}")
            df = df.astype(str).where(df.astype(str).ne(""), None)  # vide / NULL -> None
            tables.append(BronzeTable(name, identity, rel, list(df.columns), fiche[name]["types"],
                                      df.reset_index(drop=True), lines, fiche[name]["rows"]))
    return tables


# ---------------------------------------------------------------------------------------------
# Étape 4 — Anonymisation
# ---------------------------------------------------------------------------------------------


def pseudonymize(value: str | None, salt: str) -> str | None:
    if value is None:
        return None
    return hashlib.sha256((salt + value).encode("utf-8")).hexdigest()


def anonymize(table: BronzeTable, salt: str) -> None:
    for col in PERSONAL_COLUMNS.get(table.name, []):
        cache: dict[str, str | None] = {}
        table.data[col] = table.data[col].map(lambda v: cache.setdefault(v, pseudonymize(v, salt)))
        table.types[col] = ANONYMIZED_TYPE
        table.anonymized.append(col)


# ---------------------------------------------------------------------------------------------
# Étape 5 — Construction (colonnes + _type + hash + techniques)
# ---------------------------------------------------------------------------------------------


def row_hash(values: list[str | None]) -> str:
    payload = json.dumps(values, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def bronze_columns(table: BronzeTable) -> list[str]:
    cols = []
    for c in table.columns:
        cols += [c, f"{c}_type"]
    return cols + list(TECH_COLUMNS)


def build(table: BronzeTable, batch_id: str, ingested_at: datetime) -> pd.DataFrame:
    data = table.data[table.columns]
    out = {}
    for c in table.columns:
        out[c] = data[c]
        out[f"{c}_type"] = table.types[c]
    out["hash"] = [row_hash(list(r)) for r in data.itertuples(index=False, name=None)]
    out["_source_file"] = table.source_file
    out["_source_line"] = table.lines
    out["_batch_id"] = batch_id
    out["_ingested_at"] = ingested_at
    table.bronze = pd.DataFrame(out, index=data.index)[bronze_columns(table)]
    return table.bronze


# ---------------------------------------------------------------------------------------------
# Étape 6 — Chargement PostgreSQL
# ---------------------------------------------------------------------------------------------


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def create_table_sql(table: BronzeTable) -> str:
    defs = []
    for c in table.columns:
        defs += [f"{_q(c)} TEXT", f"{_q(c + '_type')} TEXT NOT NULL"]
    defs += [f"{_q(c)} {t}" for c, t in TECH_COLUMNS.items()]
    return f"CREATE TABLE {SCHEMA}.{_q(table.name)} (\n  " + ",\n  ".join(defs) + "\n)"


LOG_DDL = f"""
CREATE TABLE IF NOT EXISTS {SCHEMA}._ingestion_log (
  batch_id           TEXT NOT NULL,
  table_name         TEXT NOT NULL,
  source_file        TEXT NOT NULL,
  source_file_sha256 CHAR(64) NOT NULL,
  rows_read          INTEGER NOT NULL,
  rows_loaded        INTEGER NOT NULL,
  anonymized_columns TEXT,
  started_at         TIMESTAMPTZ NOT NULL,
  ended_at           TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (batch_id, table_name)
)"""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(engine: Engine, tables: list[BronzeTable], batch_id: str,
         project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """DROP + CREATE + COPY de chaque table dans une transaction par table ; journalise dans _ingestion_log."""
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        conn.execute(text(LOG_DDL))
    logs = []
    for t in tables:
        started = datetime.now(timezone.utc)
        raw = engine.raw_connection()
        try:
            with raw.cursor() as cur:
                cur.execute(f"DROP TABLE IF EXISTS {SCHEMA}.{_q(t.name)}")
                cur.execute(create_table_sql(t))
                cols = ", ".join(_q(c) for c in t.bronze.columns)
                with cur.copy(f"COPY {SCHEMA}.{_q(t.name)} ({cols}) FROM STDIN") as copy:
                    for row in t.bronze.itertuples(index=False, name=None):
                        copy.write_row(row)
                cur.execute(f"SELECT count(*) FROM {SCHEMA}.{_q(t.name)}")
                loaded = cur.fetchone()[0]
                log = {
                    "batch_id": batch_id, "table_name": t.name, "source_file": t.source_file,
                    "source_file_sha256": file_sha256(project_root / t.source_file),
                    "rows_read": len(t.bronze), "rows_loaded": loaded,
                    "anonymized_columns": ", ".join(t.anonymized) or None,
                    "started_at": started, "ended_at": datetime.now(timezone.utc),
                }
                cur.execute(
                    f"INSERT INTO {SCHEMA}._ingestion_log VALUES (%(batch_id)s, %(table_name)s, %(source_file)s, "
                    "%(source_file_sha256)s, %(rows_read)s, %(rows_loaded)s, %(anonymized_columns)s, "
                    "%(started_at)s, %(ended_at)s)", log)
            raw.commit()
        except Exception:
            raw.rollback()
            raise
        finally:
            raw.close()
        logs.append(log)
    return pd.DataFrame(logs)


# ---------------------------------------------------------------------------------------------
# Étape 7 — Contrôles post-chargement
# ---------------------------------------------------------------------------------------------


def controls(engine: Engine, tables: list[BronzeTable]) -> pd.DataFrame:
    """Une ligne par (table, contrôle) : Status OK / KO / WARN."""
    out = []

    def add(table: str, check: str, status: str, detail: str) -> None:
        out.append({"Table": table, "Check": check, "Status": status, "Detail": detail})

    with engine.connect() as conn:
        for t in tables:
            q = f"{SCHEMA}.{_q(t.name)}"
            n, distinct, null_hash = conn.execute(text(
                f"SELECT count(*), count(DISTINCT hash), count(*) FILTER (WHERE hash IS NULL) FROM {q}")).one()
            exp_rows = t.expected_rows
            add(t.name, "Volumétrie = fiche d'identité",
                "OK" if exp_rows == n else "KO", f"{n} en base / {exp_rows} attendues")
            add(t.name, "Volumétrie = lignes lues", "OK" if n == len(t.bronze) else "KO", f"{n} / {len(t.bronze)}")
            add(t.name, "hash renseigné", "OK" if null_hash == 0 else "KO", f"{null_hash} vides")
            add(t.name, "hash unique (doublons exacts)", "OK" if distinct == n else "WARN",
                f"{n - distinct} doublon(s) exact(s), conservés en Bronze")
            cols = [r[0] for r in conn.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = :s AND table_name = :t "
                "ORDER BY ordinal_position"), {"s": SCHEMA, "t": t.name})]
            add(t.name, "Colonnes = source + _type + techniques",
                "OK" if cols == bronze_columns(t) else "KO", f"{len(cols)} colonnes")
            for col in t.anonymized:  # toute valeur doit être un sha256 hexadécimal
                bad = conn.execute(text(
                    f"SELECT count(*) FROM {q} WHERE {_q(col)} IS NOT NULL AND {_q(col)} !~ '^[0-9a-f]{{64}}$'"
                )).scalar_one()
                add(t.name, f"{col} anonymisé", "OK" if bad == 0 else "KO", f"{bad} valeur(s) non pseudonymisée(s)")
    return pd.DataFrame(out)


def clear_values_absent(engine: Engine, table: str, column: str, clear_values: list[str]) -> int:
    """Nombre de valeurs en clair (liste fournie) retrouvées en base — doit être 0."""
    with engine.connect() as conn:
        return conn.execute(text(
            f"SELECT count(*) FROM {SCHEMA}.{_q(table)} WHERE {_q(column)} = ANY(:v)"), {"v": clear_values}
        ).scalar_one()


# ---------------------------------------------------------------------------------------------
# Étape 8 — Rapport
# ---------------------------------------------------------------------------------------------


def _md_table(df: pd.DataFrame) -> list[str]:
    head = "| " + " | ".join(df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    rows = ["| " + " | ".join(str(v).replace("|", "\\|") for v in r) + " |" for r in df.itertuples(index=False)]
    return [head, sep, *rows]


def write_report(tables: list[BronzeTable], logs: pd.DataFrame, checks: pd.DataFrame, batch_id: str,
                 begin: datetime, end: datetime, project_root: Path = PROJECT_ROOT) -> Path:
    stamp = datetime.strptime(batch_id, "%Y%m%d_%H%M%S")
    out_dir = project_root / "artifacts" / "bronze" / f"{stamp:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    status = "KO" if (checks.Status == "KO").any() else ("OK AVEC AVERTISSEMENTS" if (checks.Status == "WARN").any() else "OK")
    lines = [
        "# Rapport d'ingestion Bronze", "",
        "## Étape 1 — Exécution", "",
        f"- BatchId: {batch_id}",
        f"- Schema: {SCHEMA}",
        f"- ProcessBeginAt: {begin:%H:%M:%S}",
        f"- ProcessEndAt: {end:%H:%M:%S}",
        f"- Status: **{status}**", "",
        "## Étape 2 — Tables chargées", "",
        *_md_table(logs[["table_name", "source_file", "rows_read", "rows_loaded", "anonymized_columns"]]
                   .fillna("-").rename(columns={
                       "table_name": "Table", "source_file": "Source", "rows_read": "Rows Read",
                       "rows_loaded": "Rows Loaded", "anonymized_columns": "Anonymized"})), "",
        "## Étape 3 — Colonnes et types", "",
    ]
    for t in tables:
        lines += [f"### Table: {SCHEMA}.{t.name}", "",
                  *_md_table(pd.DataFrame({"Colname": t.columns, "Type": [t.types[c] for c in t.columns]})), ""]
    lines += ["## Étape 4 — Contrôles", "", *_md_table(checks), ""]
    path = out_dir / f"rapport_{stamp:%H%M%S}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
