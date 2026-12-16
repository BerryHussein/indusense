"""Silver — Phase 2 : dictionnaire Silver (contrat de transformation Bronze -> Silver). Plan : docs/medallion/PLAN_SILVER.md.

Le dictionnaire (`dictionary/silver.yaml`) dit, pour chaque colonne Silver : colonne(s) source, règle de conversion,
type PostgreSQL, unité, sens et questions ouvertes. Les contraintes de valeurs restent dans les data contracts :
elles sont relues ici pour la documentation, jamais recopiées.

Ce module : charge le dictionnaire, contrôle sa cohérence (Bronze, contrats, registre des questions) et génère
`docs/medallion/DICTIONNAIRE_SILVER.md`.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import yaml
from sqlalchemy import Engine, text

from indusense.db import PROJECT_ROOT

DICTIONARY_PATH = PROJECT_ROOT / "dictionary" / "silver.yaml"
QUESTIONS_PATH = PROJECT_ROOT / "docs" / "medallion" / "QUESTIONS_METIER.md"
DOC_PATH = PROJECT_ROOT / "docs" / "medallion" / "DICTIONNAIRE_SILVER.md"
FORMAT_REQUIRED = {"date", "timestamp", "datetime_concat"}


def load_dictionary(path: Path = DICTIONARY_PATH) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def sources_of(col: dict) -> list[str]:
    src = col["source"]
    return list(src) if isinstance(src, list) else [src]


def bronze_columns(engine: Engine, tables: list[str]) -> dict[str, dict[str, str]]:
    """{table: {colonne source: type inféré Bronze}} — lu dans le catalogue, sans charger les données."""
    out: dict[str, dict[str, str]] = {}
    with engine.connect() as conn:
        for table in tables:
            cols = [r[0] for r in conn.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = 'bronze' "
                "AND table_name = :t ORDER BY ordinal_position"), {"t": table})]
            names = set(cols)
            source = [c for c in cols if f"{c}_type" in names and not c.startswith("_")]
            if not source:
                out[table] = {}
                continue
            row = conn.execute(text(
                "SELECT " + ", ".join(f'"{c}_type"' for c in source) + f" FROM bronze.{table} LIMIT 1")).one()
            out[table] = dict(zip(source, row))
    return out


def question_status(path: Path = QUESTIONS_PATH) -> dict[str, tuple[str, str]]:
    """{Qxx: (sujet, statut)} lu dans le tableau de synthèse du registre des questions."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*(Q\d{2})\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|$", line)
        if m:
            out[m.group(1)] = (m.group(2), m.group(4))
    return out


def contract_constraints(field: dict | None) -> str:
    """Résumé lisible des contraintes d'un champ de contrat."""
    if not field:
        return "-"
    parts = []
    if field.get("required"):
        parts.append("obligatoire")
    if field.get("primaryKey") or field.get("unique"):
        parts.append("unique")
    if "pattern" in field:
        parts.append(f"motif `{field['pattern']}`")
    if "enum" in field:
        parts.append("valeurs " + " / ".join(f"`{v}`" for v in field["enum"]))
    for key, sym in (("minimum", "≥"), ("exclusiveMinimum", ">"), ("maximum", "≤"), ("exclusiveMaximum", "<")):
        if key in field:
            parts.append(f"{sym} {field[key]}")
    if "maxLength" in field:
        parts.append(f"≤ {field['maxLength']} car.")
    if "references" in field:
        parts.append(f"réf. `{field['references']}`")
    return ", ".join(parts) or "-"


def referenced_questions(dic: dict) -> list[str]:
    """Questions citées par les colonnes (`questions`) et les clés métier (`key_questions`)."""
    return sorted({q for t in dic["tables"].values()
                   for q in [*t.get("key_questions", []),
                             *(q for c in t["columns"].values() for q in c.get("questions", []))]})


# ---------------------------------------------------------------------------------------------
# Contrôles de cohérence
# ---------------------------------------------------------------------------------------------


def check_dictionary(dic: dict, contracts: dict[str, dict], bronze: dict[str, dict[str, str]],
                     questions: dict[str, tuple[str, str]]) -> pd.DataFrame:
    """Une ligne par contrôle : la règle, la table, le statut (OK / KO) et le détail des écarts."""
    rows = []

    def add(table: str, check: str, problems: list[str]) -> None:
        rows.append({"Table": table, "Check": check, "Status": "KO" if problems else "OK",
                     "Detail": "; ".join(problems) or "-"})

    conversions = set(dic.get("conversions", {}))
    for table, spec in dic["tables"].items():
        cols = spec["columns"]
        excluded = spec.get("excluded") or {}
        fields = contracts[spec["contract"]]["models"][table].get("fields") or {}
        bronze_cols = bronze.get(table, {})

        mapped = [s for c in cols.values() for s in sources_of(c)]
        add(table, "Table Bronze présente", [] if bronze_cols else [f"bronze.{table} introuvable"])
        add(table, "Chaque colonne Bronze est reprise ou exclue avec motif",
            [c for c in bronze_cols if c not in mapped and c not in excluded])
        add(table, "Aucune colonne Bronze reprise deux fois ou à la fois reprise et exclue",
            sorted({s for s in mapped if mapped.count(s) > 1 or s in excluded}))
        add(table, "Les sources existent dans le Bronze",
            [s for s in mapped + list(excluded) if s not in bronze_cols])
        add(table, "Les sources sont décrites dans le contrat",
            [s for s in mapped if s not in fields])
        add(table, "Conversion connue", [f"{n}: {c['convert']}" for n, c in cols.items()
                                         if c.get("convert") not in conversions])
        add(table, "Format présent pour les dates", [n for n, c in cols.items()
                                                     if c.get("convert") in FORMAT_REQUIRED and not c.get("format")])
        add(table, "Type PostgreSQL renseigné", [n for n, c in cols.items() if not c.get("type")])
        add(table, "Noms Silver sans préfixe réservé `_`", [n for n in cols if n.startswith("_")])
        add(table, "Clé métier composée de colonnes Silver", [k for k in spec.get("key", []) if k not in cols])
        pii_contract = {f for f, s in fields.items() if (s or {}).get("pii")}
        pii_dic = {s for c in cols.values() if c.get("pii") for s in sources_of(c)}
        add(table, "Données personnelles : pii du contrat = pii du dictionnaire, conversion `pseudonym`",
            sorted(pii_contract ^ pii_dic) + [n for n, c in cols.items() if c.get("pii") and c["convert"] != "pseudonym"])
        add(table, "Questions référencées présentes dans le registre",
            sorted({q for q in referenced_questions({"tables": {table: spec}}) if q not in questions}))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------
# Vue tabulaire et documentation
# ---------------------------------------------------------------------------------------------


def dictionary_table(dic: dict, contracts: dict[str, dict], bronze: dict[str, dict[str, str]],
                     questions: dict[str, tuple[str, str]]) -> pd.DataFrame:
    rows = []
    for table, spec in dic["tables"].items():
        fields = contracts[spec["contract"]]["models"][table].get("fields") or {}
        for name, col in spec["columns"].items():
            src = sources_of(col)
            qs = col.get("questions", [])
            rows.append({
                "Table": table, "Silver Column": name, "Source": " + ".join(src),
                "Bronze Type": " + ".join(str(bronze.get(table, {}).get(s, "?")) for s in src),
                "Convert": col["convert"] + (f" `{col['format']}`" if col.get("format") else ""),
                "Silver Type": col["type"], "Unit": col.get("unit", "-"),
                "Contract Constraints": (
                    "pseudonyme SHA-256 (64 car. hexadécimaux) — contrainte source non applicable"
                    if col.get("pii") else " ; ".join(contract_constraints(fields.get(s)) for s in src)),
                "Meaning": col.get("meaning", ""),
                "Questions": ", ".join(f"{q} ({questions.get(q, ('', '?'))[1]})" for q in qs) or "-",
            })
    return pd.DataFrame(rows)


def _md(df: pd.DataFrame) -> list[str]:
    head = "| " + " | ".join(df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(str(v).replace("|", "\\|") for v in r) + " |" for r in df.itertuples(index=False)]
    return [head, sep, *body]


def render_markdown(dic: dict, table: pd.DataFrame, checks: pd.DataFrame,
                    questions: dict[str, tuple[str, str]]) -> str:
    status = "OK" if (checks["Status"] == "OK").all() else "KO"
    used = referenced_questions(dic)
    lines = [
        "# Dictionnaire Silver", "",
        f"> **Document généré** depuis `dictionary/silver.yaml` (version {dic['version']}, {dic['date']}) et les "
        "data contracts `contracts/*.yaml` — ne pas modifier à la main : modifier le YAML puis relancer "
        "`IA_Silver.ipynb` (phase 2).", "",
        f"- Statut : {dic['status']}",
        f"- Généré le : {datetime.now():%d/%m/%Y %H:%M}",
        f"- Contrôles de cohérence : **{status}** ({(checks['Status'] == 'OK').sum()}/{len(checks)})",
        "- Textes d'absence (en plus de `NULL`) : " + ", ".join(f"`'{t}'`" for t in dic["absent_texts"]), "",
        "## 1. Tables Silver", "",
        *_md(pd.DataFrame([{"Table": f"silver.{t}", "Source": s["source"], "Grain": s["grain"],
                            "Key": ", ".join(s["key"]), "Key Status": s["key_status"],
                            "Columns": len(s["columns"])} for t, s in dic["tables"].items()])), "",
        "## 2. Règles de conversion", "",
        "Un échec de conversion donne `NULL` + texte d'origine + motif (journal des conversions), jamais une valeur "
        "inventée.", "",
        *_md(pd.DataFrame([{"Convert": k, "Rule": v} for k, v in dic["conversions"].items()])), "",
        "## 3. Colonnes communes (lien Bronze et qualité)", "",
        *_md(pd.DataFrame([{"Column": k, "Type": v["type"], "Meaning": v["meaning"]}
                           for k, v in dic["common_columns"].items()])), "",
        "## 4. Colonnes par table", "",
    ]
    for t, spec in dic["tables"].items():
        lines += [f"### silver.{t}", "", f"{spec['meaning']} — grain : {spec['grain']}", "",
                  *_md(table[table["Table"] == t].drop(columns="Table")), ""]
        if spec.get("excluded"):
            lines += ["Colonnes Bronze **non reprises** :", "",
                      *[f"- `{c}` : {why}" for c, why in spec["excluded"].items()], ""]
    lines += [
        "## 5. Questions ouvertes liées au dictionnaire", "",
        *_md(pd.DataFrame([{"Id": q, "Subject": questions.get(q, ("?", "?"))[0],
                            "Status": questions.get(q, ("?", "?"))[1]} for q in used])), "",
        "## 6. Contrôles de cohérence", "",
        *_md(checks), "",
        "## 7. Historique", "",
        *_md(pd.DataFrame(dic.get("changelog", []))), "",
    ]
    return "\n".join(lines)


def write_documentation(content: str, path: Path = DOC_PATH) -> Path:
    path.write_text(content, encoding="utf-8")
    return path
