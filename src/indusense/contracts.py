"""Validation des données sources contre des data contracts (Data Contract Specification 1.1.0).

Chaque contrat YAML de `contracts/` décrit une source (`servers.local`) et un ou plusieurs modèles
(tables). Les données sont lues en texte (comme en couche Bronze), puis chaque règle est vérifiée :

- règles de champ : required, type, unique, pattern, enum, minimum/maximum, exclusiveMinimum/Maximum,
  minLength/maxLength, references (clé étrangère vers `modele.colonne` d'un autre contrat) ;
- règles de qualité `type: custom, engine: indusense` : rowCount, noDuplicates, maxNullRatio,
  atLeastOneTrue, functionalDependency, requiredIf, nullIf, lessOrEqualColumn, lessOrEqualReference, equalsReference.

Un rapport Markdown est écrit par contrat dans `artifacts/contracts/<AAAA-MM-JJ>/<nom>_HHMMSS.md`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd
import sqlglot
import yaml
from sqlglot import exp

SEVERITIES = ("error", "warning")
MAX_EXAMPLES = 3
PII_MASK = "<donnée personnelle masquée>"


# --------------------------------------------------------------------------------------------
# Structures
# --------------------------------------------------------------------------------------------


@dataclass
class RuleResult:
    model: str
    column: str
    rule: str
    severity: str
    checked: int
    failed: int
    examples: list[str] = field(default_factory=list)
    description: str = ""

    @property
    def status(self) -> str:
        if self.failed == 0:
            return "OK"
        return "KO" if self.severity == "error" else "WARN"


@dataclass
class ContractResult:
    name: str
    path: Path
    contract: dict
    begin: datetime
    end: datetime | None = None
    rows: dict[str, int] = field(default_factory=dict)
    results: list[RuleResult] = field(default_factory=list)

    @property
    def status(self) -> str:
        statuses = {r.status for r in self.results}
        if "KO" in statuses:
            return "NON CONFORME"
        if "WARN" in statuses:
            return "CONFORME AVEC AVERTISSEMENTS"
        return "CONFORME"


# --------------------------------------------------------------------------------------------
# Lecture des contrats et des données
# --------------------------------------------------------------------------------------------


def load_contracts(contracts_dir: Path) -> dict[str, dict]:
    """{nom du fichier sans extension: contrat}, triés par nom."""
    return {
        p.stem: yaml.safe_load(p.read_text(encoding="utf-8"))
        for p in sorted(contracts_dir.glob("*.yaml"))
    }


def _sql_value(node: exp.Expression) -> str:
    """Valeur d'un VALUES (...) convertie en texte, comme si elle venait d'un CSV (NULL -> '')."""
    if isinstance(node, exp.Null):
        return ""
    if isinstance(node, exp.Literal):
        return node.this
    if isinstance(node, exp.Boolean):
        return "true" if node.this else "false"
    if isinstance(node, exp.Neg):
        return "-" + _sql_value(node.this)
    if isinstance(node, exp.Cast):
        return _sql_value(node.this)
    return node.sql(dialect="postgres")


def read_sql_tables(path: Path, encoding: str = "utf-8", dialect: str = "postgres") -> dict[str, pd.DataFrame]:
    """{table: DataFrame de textes} à partir des CREATE TABLE / INSERT INTO d'un script SQL."""
    declared: dict[str, list[str]] = {}
    frames: dict[str, list[pd.DataFrame]] = {}
    for statement in sqlglot.parse(path.read_text(encoding=encoding), read=dialect):
        if isinstance(statement, exp.Create) and statement.kind == "TABLE":
            schema = statement.this
            name = schema.this.name
            declared[name] = [c.name for c in schema.expressions if isinstance(c, exp.ColumnDef)]
            frames.setdefault(name, [])
        elif isinstance(statement, exp.Insert) and isinstance(statement.expression, exp.Values):
            target = statement.this
            if isinstance(target, exp.Schema):
                name, columns = target.this.name, [c.name for c in target.expressions]
            else:
                name, columns = target.name, declared.get(target.name, [])
            rows = [[_sql_value(v) for v in row.expressions] for row in statement.expression.expressions]
            frames.setdefault(name, []).append(pd.DataFrame(rows, columns=columns[: len(rows[0])] if rows else columns))

    tables = {}
    for name, parts in frames.items():
        df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        for col in declared.get(name, []):  # colonnes jamais alimentées -> vides
            if col not in df.columns:
                df[col] = ""
        tables[name] = df.fillna("").astype(str)
    return tables


def load_data(contract: dict, project_root: Path) -> dict[str, pd.DataFrame]:
    """{modèle: DataFrame de textes} pour la source `servers.local` du contrat."""
    server = contract["servers"]["local"]
    path = project_root / server["path"]
    encoding = server.get("encoding", "utf-8")
    fmt = server.get("format", "csv")
    if fmt == "csv":
        df = pd.read_csv(path, sep=server.get("delimiter", ","), encoding=encoding,
                         dtype=str, keep_default_na=False)
        (model,) = contract["models"]  # un fichier CSV = un modèle
        return {model: df}
    if fmt == "sql":
        return read_sql_tables(path, encoding, server.get("dialect", "postgres"))
    raise ValueError(f"Format de source non géré : {fmt}")


# --------------------------------------------------------------------------------------------
# Conversion des valeurs selon le type du contrat
# --------------------------------------------------------------------------------------------


def parse_values(values: pd.Series, spec: dict) -> pd.Series:
    """Convertit des textes non vides vers le type du champ. Valeur invalide -> NaN / NaT / None."""
    kind = spec.get("type", "string")
    config = spec.get("config") or {}
    if kind in ("integer", "long", "int"):
        ok = values.str.fullmatch(r"[+-]?\d+")
        return pd.to_numeric(values.where(ok), errors="coerce")
    if kind in ("number", "decimal", "float", "double", "numeric"):
        return pd.to_numeric(values.str.replace(",", ".", regex=False), errors="coerce")
    if kind in ("date", "timestamp", "timestamp_tz", "timestamp_ntz", "time"):
        fmt = config.get("inputFormat", "ISO8601")
        parsed = pd.to_datetime(values, format=fmt, errors="coerce", utc=(fmt == "ISO8601"))
        return parsed
    if kind == "boolean":
        true_values = [str(v) for v in config.get("trueValues", ["true"])]
        false_values = [str(v) for v in config.get("falseValues", ["false"])]
        mapping = {**{v: True for v in true_values}, **{v: False for v in false_values}}
        return values.map(mapping)
    return values  # string


def pii_columns(spec: dict) -> set[str]:
    """Colonnes marquées `pii: true` dans le contrat : jamais affichées en clair dans un rapport."""
    return {col for col, f in (spec.get("fields") or {}).items() if (f or {}).get("pii")}


def _examples(df: pd.DataFrame, mask: pd.Series, columns: list[str], offset: int,
              pii: set[str] | frozenset[str] = frozenset()) -> list[str]:
    """Quelques lignes en défaut : `ligne N: valeur` (N = numéro de ligne dans la source).

    Les valeurs des colonnes personnelles (`pii`) sont remplacées par PII_MASK."""
    out = []
    for idx, row in df.loc[mask, columns].head(MAX_EXAMPLES).iterrows():
        value = " | ".join(PII_MASK if col in pii else str(v) for col, v in zip(columns, row.tolist()))
        out.append(f"ligne {idx + offset}: {value!r}" if value else f"ligne {idx + offset}: <vide>")
    return out


# --------------------------------------------------------------------------------------------
# Règles de champ
# --------------------------------------------------------------------------------------------


def check_fields(model: str, df: pd.DataFrame, spec: dict, data: dict[str, dict[str, pd.DataFrame]],
                 offset: int) -> list[RuleResult]:
    results: list[RuleResult] = []
    pii = pii_columns(spec)
    for col, fspec in (spec.get("fields") or {}).items():
        fspec = fspec or {}
        severity = (fspec.get("config") or {}).get("severity", "error")

        def add(rule: str, mask: pd.Series, checked: int, description: str = "") -> None:
            results.append(RuleResult(model, col, rule, severity, checked, int(mask.sum()),
                                      _examples(df, mask, [col], offset, pii), description))

        if col not in df.columns:
            results.append(RuleResult(model, col, "present", "error", 1, 1, ["colonne absente"]))
            continue

        raw = df[col].astype(str).str.strip()
        empty = raw.eq("")
        filled = ~empty
        total = len(df)

        add("present", pd.Series(False, index=df.index), 1)
        if fspec.get("required"):
            add("required", empty, total)

        kind = fspec.get("type", "string")
        parsed = parse_values(raw.where(filled), fspec)
        if kind != "string":
            add(f"type={kind}", filled & parsed.isna(), int(filled.sum()))
        valid = filled & parsed.notna() if kind != "string" else filled

        if fspec.get("unique") or fspec.get("primaryKey"):
            add("unique", filled & raw.duplicated(keep=False), int(filled.sum()))
        if "pattern" in fspec:
            add(f"pattern {fspec['pattern']}", filled & ~raw.str.fullmatch(fspec["pattern"]), int(filled.sum()))
        if "enum" in fspec:
            allowed = [str(v) for v in fspec["enum"]]
            add(f"enum {allowed}", filled & ~raw.isin(allowed), int(filled.sum()))
        if "minLength" in fspec:
            add(f"minLength {fspec['minLength']}", filled & (raw.str.len() < fspec["minLength"]), int(filled.sum()))
        if "maxLength" in fspec:
            add(f"maxLength {fspec['maxLength']}", filled & (raw.str.len() > fspec["maxLength"]), int(filled.sum()))

        bounds = {
            "minimum": lambda s, b: s < b,
            "maximum": lambda s, b: s > b,
            "exclusiveMinimum": lambda s, b: s <= b,
            "exclusiveMaximum": lambda s, b: s >= b,
        }
        for key, is_out in bounds.items():
            if key in fspec:
                bound = fspec[key]
                if kind in ("date", "timestamp", "time"):
                    bound = parse_values(pd.Series([str(bound)]), fspec).iloc[0]
                out = valid & is_out(parsed.where(valid), bound).fillna(False).astype(bool)
                add(f"{key} {fspec[key]}", out, int(valid.sum()))

        if "references" in fspec:
            ref_model, ref_col = fspec["references"].split(".")
            ref_df = next((models[ref_model] for models in data.values() if ref_model in models), None)
            if ref_df is None or ref_col not in ref_df.columns:
                results.append(RuleResult(model, col, f"references {fspec['references']}", "error", 1, 1,
                                          ["référence introuvable (contrat ou colonne absent)"]))
            else:
                keys = set(ref_df[ref_col].astype(str).str.strip())
                add(f"references {fspec['references']}", filled & ~raw.isin(keys), int(filled.sum()))
    return results


# --------------------------------------------------------------------------------------------
# Règles de qualité (type: custom, engine: indusense)
# --------------------------------------------------------------------------------------------


def _number(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col].astype(str).str.replace(",", ".", regex=False), errors="coerce")


def check_quality(model: str, df: pd.DataFrame, spec: dict, data: dict[str, dict[str, pd.DataFrame]],
                  offset: int) -> list[RuleResult]:
    results: list[RuleResult] = []
    total = len(df)
    pii = pii_columns(spec)
    for q in spec.get("quality") or []:
        if q.get("type") != "custom" or q.get("engine") != "indusense":
            continue  # autres moteurs (sql, great-expectations...) non exécutés ici
        impl = q["implementation"]
        rule, severity, desc = impl["rule"], impl.get("severity", "error"), q.get("description", "")

        def add(column: str, label: str, mask: pd.Series, checked: int, cols: list[str]) -> None:
            results.append(RuleResult(model, column, label, severity, checked, int(mask.sum()),
                                      _examples(df, mask, cols, offset, pii), desc))

        if rule == "rowCount":
            lo, hi = impl.get("min", 0), impl.get("max")
            failed = total < lo or (hi is not None and total > hi)
            label = f"rowCount [{lo} ; {hi if hi is not None else '∞'}]"
            results.append(RuleResult(model, "*", label, severity, 1, int(failed),
                                      [f"{total} lignes"] if failed else [], desc))
        elif rule == "noDuplicates":
            cols = impl["columns"]
            add(", ".join(cols), "noDuplicates", df.duplicated(cols, keep="first"), total, cols)
        elif rule == "maxNullRatio":
            col, limit = impl["column"], impl["max"]
            empty = df[col].astype(str).str.strip().eq("")
            ratio = empty.mean() if total else 0
            results.append(RuleResult(model, col, f"maxNullRatio {limit:.2%}", severity, 1, int(ratio > limit),
                                      [f"{int(empty.sum())} vides ({ratio:.2%})"], desc))
        elif rule == "atLeastOneTrue":
            cols, true_value = impl["columns"], str(impl.get("trueValue", "true"))
            mask = ~df[cols].astype(str).eq(true_value).any(axis=1)
            add("type_*", "atLeastOneTrue", mask, total, [cols[0]])
        elif rule == "functionalDependency":
            det, dep = impl["determinant"], impl["dependent"]
            counts = df.groupby(det)[dep].transform("nunique")
            mask = counts > 1
            bad = df.loc[mask].groupby(det)[dep].unique()
            examples = [f"{PII_MASK if det in pii else k} -> "
                        + (f"{len(v)} valeurs distinctes" if dep in pii else str(sorted(v)))
                        for k, v in bad.head(MAX_EXAMPLES).items()]
            results.append(RuleResult(model, f"{det} -> {dep}", "functionalDependency", severity,
                                      total, int(mask.sum()), examples, desc))
        elif rule in ("requiredIf", "nullIf"):
            col, if_col, if_val = impl["column"], impl["ifColumn"], str(impl["ifValue"])
            cond = df[if_col].astype(str).eq(if_val)
            empty = df[col].astype(str).str.strip().eq("")
            mask = cond & (empty if rule == "requiredIf" else ~empty)
            add(col, f"{rule} {if_col}={if_val}", mask, int(cond.sum()), [if_col, col])
        elif rule == "lessOrEqualColumn":
            col, other, factor = impl["column"], impl["otherColumn"], impl.get("factor", 1)
            mask = (_number(df, col) > _number(df, other) * factor).fillna(False)
            add(col, f"{col} <= {factor} x {other}", mask, total, [col, other])
        elif rule == "lessOrEqualReference":
            col, key = impl["column"], impl["key"]
            ref_model, ref_col = impl["reference"].split(".")
            ref_key = impl["referenceKey"]
            ref_df = next((m[ref_model] for m in data.values() if ref_model in m), None)
            if ref_df is None:
                results.append(RuleResult(model, col, rule, "error", 1, 1, ["référence introuvable"], desc))
                continue
            limit = df[key].map(dict(zip(ref_df[ref_key], _number(ref_df, ref_col))))
            mask = (_number(df, col) > limit).fillna(False)
            add(col, f"{col} <= {impl['reference']}", mask, total, [key, col])
        elif rule == "equalsReference":
            # La valeur doit être égale à celle de la ligne référencée (ex. machine de la maintenance = machine de
            # l'incident lié). Évaluée seulement quand la clé de liaison est renseignée.
            col, key = impl["column"], impl["key"]
            ref_model, ref_col = impl["reference"].split(".")
            ref_key = impl["referenceKey"]
            ref_df = next((m[ref_model] for m in data.values() if ref_model in m), None)
            if ref_df is None:
                results.append(RuleResult(model, col, rule, "error", 1, 1, ["référence introuvable"], desc))
                continue
            linked = df[key].astype(str).str.strip().ne("") & df[key].isin(ref_df[ref_key])
            expected = df[key].map(dict(zip(ref_df[ref_key], ref_df[ref_col].astype(str))))
            mask = linked & df[col].astype(str).ne(expected)
            add(col, f"{col} = {impl['reference']}", mask, int(linked.sum()), [key, col])
        else:
            results.append(RuleResult(model, "*", rule, "error", 1, 1, ["règle inconnue"], desc))
    return results


# --------------------------------------------------------------------------------------------
# Orchestration et rapport
# --------------------------------------------------------------------------------------------


def validate_all(project_root: Path, contracts_dir: Path | None = None) -> list[ContractResult]:
    """Valide toutes les sources contre leur contrat. Les références croisées utilisent toutes les sources."""
    contracts_dir = contracts_dir or project_root / "contracts"
    contracts = load_contracts(contracts_dir)
    data = {name: load_data(c, project_root) for name, c in contracts.items()}

    out = []
    for name, contract in contracts.items():
        res = ContractResult(name, contracts_dir / f"{name}.yaml", contract, datetime.now())
        csv_source = contract["servers"]["local"].get("format", "csv") == "csv"
        offset = 2 if csv_source else 1  # n° de ligne dans le CSV (en-tête = ligne 1) / n° d'enregistrement SQL
        for model, spec in contract["models"].items():
            df = data[name].get(model)
            if df is None:
                res.results.append(RuleResult(model, "*", "modèle présent dans la source", "error", 1, 1))
                continue
            res.rows[model] = len(df)
            res.results += check_fields(model, df, spec, data, offset)
            res.results += check_quality(model, df, spec, data, offset)
        res.end = datetime.now()
        out.append(res)
    return out


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_report(res: ContractResult, project_root: Path) -> str:
    c, server = res.contract, res.contract["servers"]["local"]
    counts = {s: sum(r.status == s for r in res.results) for s in ("OK", "WARN", "KO")}
    lines = [
        f"# Contrôle du contrat — {res.name}",
        "",
        "## Étape 1 — Contrat",
        "",
        f"- Contract: {res.path.relative_to(project_root).as_posix()}",
        f"- Id: {c.get('id')}",
        f"- Version: {c['info'].get('version')}",
        f"- Owner: {c['info'].get('owner')}",
        f"- Source: {(project_root / server['path'])}",
        "",
        "## Étape 2 — Traitement",
        "",
        f"- ProcessBeginAt: {res.begin:%H:%M:%S}",
        f"- ProcessEndAt: {res.end:%H:%M:%S}",
        "",
        "## Étape 3 — Synthèse",
        "",
        f"- Status: **{res.status}**",
        f"- Rules Number: {len(res.results)}",
        f"- OK: {counts['OK']}",
        f"- WARN: {counts['WARN']}",
        f"- KO: {counts['KO']}",
        "",
        "| Model | Rows Number |",
        "| --- | --- |",
        *[f"| {m} | {n} |" for m, n in res.rows.items()],
        "",
        "## Étape 4 — Règles en défaut",
        "",
    ]
    failed = [r for r in res.results if r.failed]
    if failed:
        lines += ["| Model | Colname | Rule | Severity | Status | Failed | Checked | Examples |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in sorted(failed, key=lambda r: (r.status != "KO", r.model)):
            lines.append(f"| {r.model} | {_cell(r.column)} | {_cell(r.rule)} | {r.severity} | {r.status} "
                         f"| {r.failed} | {r.checked} | {_cell('<br>'.join(r.examples))} |")
    else:
        lines.append("Aucune règle en défaut.")
    lines += ["", "## Étape 5 — Détail des règles", "",
              "| Model | Colname | Rule | Severity | Status | Failed | Checked |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in res.results:
        lines.append(f"| {r.model} | {_cell(r.column)} | {_cell(r.rule)} | {r.severity} | {r.status} "
                     f"| {r.failed} | {r.checked} |")
    return "\n".join(lines) + "\n"


def write_reports(results: list[ContractResult], project_root: Path, output_root: Path | None = None) -> list[Path]:
    """Un rapport par contrat, même HHMMSS pour toute l'exécution."""
    now = datetime.now()
    out_dir = (output_root or project_root / "artifacts" / "contracts") / f"{now:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for res in results:
        path = out_dir / f"{res.name}_{now:%H%M%S}.md"
        path.write_text(render_report(res, project_root), encoding="utf-8")
        paths.append(path)
    return paths


def main(project_root: Path | None = None) -> int:
    """Valide les contrats et écrit les rapports. Code retour 1 si un contrat est NON CONFORME."""
    root = project_root or Path.cwd()
    results = validate_all(root)
    for res, path in zip(results, write_reports(results, root)):
        print(f"{res.name:<20} {res.status:<30} -> {path.relative_to(root)}")
    return int(any(r.status == "NON CONFORME" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
