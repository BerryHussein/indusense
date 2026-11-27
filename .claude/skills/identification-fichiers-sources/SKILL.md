---
name: identification-fichiers-sources
description: Automatise l'identification des fichiers de données d'un projet (CSV, SQL) : analyse de datas/, notebook générant une fiche Markdown par fichier, test, README, journal et Git.
---

# Identification des fichiers sources (exercice InduSense)

Reproduit tout l'exercice fait sur le projet `indusense` : à partir des données brutes d'un dossier `datas/`,
créer un notebook Python qui génère, pour chaque fichier, une **fiche d'identité Markdown**
dans `artifacts/ingestion/identities/<AAAA-MM-JJ>/<nom>_HHMMSS.md`, puis documenter et pousser sur Git.

Suivre les étapes dans l'ordre. Tenir une liste de tâches. Si le skill `journal-de-bord` est disponible,
l'utiliser pour journaliser chaque étape.

## Règles des fiches d'identité (validées par l'utilisateur)

Plan de chaque fiche :

```markdown
# Fiche d'identité — <nom>

## Étape 1 — Fichier source
- Source: <chemin complet du fichier>
- Filesize: 9999.99 [octets | Ko | Mo | Go]      (base 1024, 2 décimales)
- Charset: UTF-8 | UTF-8-BOM | UTF-16 | Windows-1252 | ISO-8859-1   (un fichier ASCII pur est déclaré UTF-8)

## Étape 2 — Traitement
- ProcessBeginAt: HH:MM:SS
- ProcessEndAt: HH:MM:SS

## Étape 3 — Volumétrie
- Rows Number: 9999
- Cols Number: 9999
(SQL : `Tables Number` + tableau | Table | Rows Number | Cols Number |)

## Étape 4 — Colonnes et types inférés
| Colname | Infered Type |          (SQL : | Colname | Declared Type | Infered Type |, un ### par table)

## Étape 5 — Statistiques (colonnes numériques et dates)
| Colname | Min value | Max value | Mean value | Median value |
```

- Types inférés, première règle qui s'applique : IDENTITY (nom `id`/`*_id`/`id_*` ou valeurs type `MACH-06`,
  `OP0000`), BOOLEAN (≤ 2 valeurs parmi 0/1, true/false, oui/non, yes/no), DATETIME, DATE, TIME, INTEGER, FLOAT,
  CATEGORY (≤ 20 valeurs distinctes ou < 5 % des lignes), TEXT. SQL : `NO DATA` pour une colonne déclarée mais
  jamais alimentée par un INSERT.
- Statistiques : colonnes INTEGER, FLOAT, DATE, DATETIME, TIME. Min/max pour toutes ; moyenne/médiane pour
  les numériques seulement (`-` sinon). IDENTITY et BOOLEAN exclus. 3 décimales max, sans zéros inutiles.
  Dates affichées en JJ/MM/AAAA (et HH:MM pour DATETIME).
- Un même `HHMMSS` pour toutes les fiches d'une exécution. Dossier du jour au format `AAAA-MM-JJ`.
- SQL lu avec **sqlglot** (dialecte postgres) : `CREATE TABLE` → colonnes + type déclaré ; `INSERT ... VALUES` → données ;
  `NULL` = valeur vide.

Si l'utilisateur donne d'autres règles, elles priment : adapter le notebook et mettre à jour cette section
(proposer une mise à jour du skill).

## Étape 1 — Repérer le projet

- Le projet est en général un dossier connecté de l'ordinateur de l'utilisateur : travailler avec le shell
  de l'appareil (device_bash), dans `$HOME/mnt/<dossier>`.
- Lister : `datas/`, `pyproject.toml`, `.venv/`, `.git/`, notebook existant, `README.md`, `.gitignore`.
- **Attention** : si le shell est une VM Linux alors que le projet est sous Windows (`.venv\Scripts\python.exe`,
  `pyvenv.cfg` avec `home = C:\...`), ne jamais lancer `uv sync`, `uv add` ni `pip install` dans le projet :
  cela casserait le `.venv` Windows. Faire installer les dépendances par l'utilisateur, et tester avec un Python
  isolé hors du projet (`pip install --target $HOME/gen/libs pandas sqlglot`).

## Étape 2 — Analyser les données

Pour chaque fichier de `datas/` (`.csv`, `.sql`, `.sql.txt`) : taille, encodage (`file`), séparateur,
nombre de lignes, en-tête et premières lignes ; pour le SQL, les `CREATE TABLE` et `INSERT`.
Résumer à l'utilisateur en quelques lignes et signaler les anomalies (doublons, valeurs vides, formats de date).

## Étape 3 — Dépendances

Dépendances requises : `pandas`, `sqlglot` ; `ipykernel` en dev. Si elles manquent dans `pyproject.toml`,
donner à l'utilisateur, à lancer **à la racine du projet** :

    uv add pandas sqlglot
    uv add --dev ipykernel

Vérifier ensuite dans `.venv/Lib/site-packages` (Windows) ou `.venv/lib/python*/site-packages`.
Signaler un éventuel `.venv/.venv` imbriqué (cause classique de `No module named 'pandas'`).

## Étape 4 — Générer le notebook

Écrire le script ci-dessous dans un dossier de travail **hors du projet** (ex. `$HOME/gen/build_identity_notebook.py`),
puis :

    python3 $HOME/gen/build_identity_notebook.py "$HOME/mnt/<projet>/<Notebook>.ipynb"

Nom du notebook par défaut : `IA_Ident_files.ipynb` (ou celui que l'utilisateur a déjà créé).
Le script remplace les cellules en conservant les sorties des cellules de code inchangées.
Les sources sont détectées automatiquement dans `datas/`.

~~~~python
"""Génère le notebook d'identification des fichiers sources.
Usage : python build_identity_notebook.py <chemin/du/notebook.ipynb>
"""
import json, sys
cells = []
def md(s): cells.append({"cell_type":"markdown","metadata":{},"source":s.strip("\n")})
def code(s): cells.append({"cell_type":"code","execution_count":None,"metadata":{},"outputs":[],"source":s.strip("\n")})

md("""
# InduSense — Identification des fichiers sources

Ce notebook lit les fichiers de `datas/` (CSV et SQL) et écrit une fiche d'identité Markdown pour chacun dans
`artifacts/ingestion/identities/<AAAA-MM-JJ>/<nom>_HHMMSS.md`.

**Étapes du notebook**

1. Configuration : imports, chemins, fichiers sources (détectés automatiquement dans `datas/`)
2. Fonctions utilitaires : taille, encodage, séparateur
3. Inférence des types de colonnes
4. Statistiques par colonne
5. Lecture des fichiers SQL (sqlglot)
6. Construction des fiches d'identité Markdown
7. Exécution : génération des fichiers
""")

md("## Étape 1 — Configuration")

code('''
from pathlib import Path
from datetime import datetime
import csv
import re

import pandas as pd
import sqlglot
from sqlglot import exp

PROJECT_ROOT = Path.cwd()
DATA_DIR = PROJECT_ROOT / "datas"
OUTPUT_ROOT = PROJECT_ROOT / "artifacts" / "ingestion" / "identities"

# nom du fichier markdown -> fichier source
# (tous les .csv, .sql et .sql.txt de datas/ ; le nom = partie avant le premier point)
SOURCES = {
    p.name.split(".")[0]: p
    for p in sorted(DATA_DIR.iterdir())
    if p.is_file() and (p.suffix.lower() == ".csv" or ".sql" in [s.lower() for s in p.suffixes])
}
''')

md("## Étape 2 — Fonctions utilitaires (taille, encodage, séparateur)")

code('''
def human_size(n_bytes: int) -> str:
    """Taille lisible : 9999.99 octets | Ko | Mo | Go | To (base 1024)."""
    size = float(n_bytes)
    units = ["octets", "Ko", "Mo", "Go", "To"]
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.2f} {unit}"
        size /= 1024


# libellé affiché -> codec Python pour la lecture
CHARSETS = {
    "UTF-8-BOM": "utf-8-sig",
    "UTF-16": "utf-16",
    "UTF-8": "utf-8",
    "Windows-1252": "cp1252",
    "ISO-8859-1": "latin-1",
}


def detect_charset(path: Path) -> str:
    """Détecte l'encodage : BOM, puis essais de décodage du plus strict au plus permissif.
    Un fichier en ASCII pur est déclaré UTF-8 (l'ASCII est un sous-ensemble de l'UTF-8)."""
    raw = path.read_bytes()
    if raw.startswith(b"\\xef\\xbb\\xbf"):
        return "UTF-8-BOM"
    if raw.startswith((b"\\xff\\xfe", b"\\xfe\\xff")):
        return "UTF-16"
    for label in ("UTF-8", "Windows-1252"):
        try:
            raw.decode(CHARSETS[label])
            return label
        except UnicodeDecodeError:
            pass
    return "ISO-8859-1"  # décode toujours


def detect_separator(path: Path, encoding: str) -> str:
    """Déduit le séparateur à partir de la ligne d'en-tête."""
    with path.open(encoding=encoding, newline="") as f:
        header = f.readline()
    try:
        return csv.Sniffer().sniff(header, delimiters=";,\\t|").delimiter
    except csv.Error:
        return ","


def is_sql(path: Path) -> bool:
    """machine.sql, machine.sql.txt -> True"""
    return ".sql" in [s.lower() for s in path.suffixes]
''')

md("""
## Étape 3 — Inférence des types

Ordre des règles (la première qui s'applique gagne) :

| Type | Règle |
| --- | --- |
| IDENTITY | nom en `id`, `*_id`, `id_*`, ou toutes les valeurs ressemblent à un code (`MACH-06`, `OP0000`, `INC-000001`) |
| BOOLEAN | au plus 2 valeurs distinctes parmi 0/1, true/false, oui/non, yes/no |
| DATETIME | `JJ/MM/AAAA HH:MM[:SS]` ou `AAAA-MM-JJ HH:MM[:SS][+fuseau]` |
| DATE | `JJ/MM/AAAA` ou `AAAA-MM-JJ` |
| TIME | `HH:MM[:SS]` |
| INTEGER | entiers |
| FLOAT | décimaux (point ou virgule) |
| CATEGORY | texte avec peu de valeurs distinctes (≤ 20 ou < 5 % des lignes) |
| TEXT | tout le reste |

Les valeurs vides (ou `NULL` en SQL) sont ignorées.
""")

code('''
ID_NAME = re.compile(r"(^id$|_id$|^id_)", re.IGNORECASE)
PATTERNS = {
    "IDENTITY": re.compile(r"[A-Z]{2,}[-_]?\\d+"),
    "DATETIME": re.compile(
        r"(\\d{2}/\\d{2}/\\d{4}|\\d{4}-\\d{2}-\\d{2})[ T]\\d{2}:\\d{2}(:\\d{2}(\\.\\d+)?)?([+-]\\d{2}(:?\\d{2})?|Z)?"
    ),
    "DATE": re.compile(r"\\d{2}/\\d{2}/\\d{4}|\\d{4}-\\d{2}-\\d{2}"),
    "TIME": re.compile(r"\\d{2}:\\d{2}(:\\d{2})?"),
    "INTEGER": re.compile(r"[+-]?\\d+"),
    "FLOAT": re.compile(r"[+-]?(\\d+([.,]\\d*)?|[.,]\\d+)([eE][+-]?\\d+)?"),
}
BOOL_VALUES = {"0", "1", "true", "false", "oui", "non", "yes", "no"}


def infer_type(name: str, series: pd.Series) -> str:
    values = series.astype(str).str.strip()
    values = values[values != ""]
    if values.empty:
        return "EMPTY"
    uniques = values.unique()

    def all_match(kind: str) -> bool:
        rx = PATTERNS[kind]
        return all(rx.fullmatch(v) for v in uniques)

    if ID_NAME.search(name) or all_match("IDENTITY"):
        return "IDENTITY"
    if len(uniques) <= 2 and {v.lower() for v in uniques} <= BOOL_VALUES:
        return "BOOLEAN"
    for kind in ("DATETIME", "DATE", "TIME", "INTEGER", "FLOAT"):
        if all_match(kind):
            return kind
    if len(uniques) <= 20 or len(uniques) / len(values) < 0.05:
        return "CATEGORY"
    return "TEXT"
''')

md("""
## Étape 4 — Statistiques par colonne

Calculées pour les colonnes numériques (INTEGER, FLOAT) et temporelles (DATE, DATETIME, TIME) :
min et max pour toutes, moyenne et médiane uniquement pour les numériques (`-` sinon).
Les colonnes IDENTITY et BOOLEAN ne sont pas concernées.
""")

code('''
NUMERIC_TYPES = {"INTEGER", "FLOAT"}
TEMPORAL_TYPES = {"DATE", "DATETIME", "TIME"}
STAT_TYPES = NUMERIC_TYPES | TEMPORAL_TYPES

# formats d'affichage des dates dans le markdown
DATE_OUTPUT_FORMATS = {"DATE": "%d/%m/%Y", "DATETIME": "%d/%m/%Y %H:%M"}
# formats d'entrée essayés dans l'ordre (le premier qui lit toutes les valeurs gagne)
DATE_INPUT_FORMATS = [
    "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M",
    "%d/%m/%Y", "%Y-%m-%d",
]


def fmt_number(value: float) -> str:
    """Au plus 3 décimales, sans zéros inutiles (12.500 -> 12.5, 4.000 -> 4)."""
    return f"{value:.3f}".rstrip("0").rstrip(".")


def parse_dates(values: pd.Series) -> pd.Series:
    for fmt in DATE_INPUT_FORMATS:
        parsed = pd.to_datetime(values, format=fmt, errors="coerce")
        if parsed.notna().all():
            return parsed
    # dates avec fuseau horaire (ex. SQL TIMESTAMPTZ '2025-06-15 10:00:00+00') ou formats mélangés
    return pd.to_datetime(values, dayfirst=True, format="mixed", errors="coerce")


def column_stats(kind: str, series: pd.Series) -> dict:
    values = series.astype(str).str.strip()
    values = values[values != ""]

    if kind in NUMERIC_TYPES:
        nums = pd.to_numeric(values.str.replace(",", ".", regex=False), errors="coerce").dropna()
        return {
            "min": fmt_number(nums.min()),
            "max": fmt_number(nums.max()),
            "mean": fmt_number(nums.mean()),
            "median": fmt_number(nums.median()),
        }

    if kind == "TIME":
        # HH:MM et HH:MM:SS comparés sur une base commune, valeurs d'origine affichées
        ordered = values.where(values.str.len() > 5, values + ":00").sort_values()
        return {"min": values[ordered.index[0]], "max": values[ordered.index[-1]], "mean": "-", "median": "-"}

    dates = parse_dates(values).dropna()
    out = DATE_OUTPUT_FORMATS[kind]
    return {"min": dates.min().strftime(out), "max": dates.max().strftime(out), "mean": "-", "median": "-"}
''')

md("""
## Étape 5 — Lecture des fichiers SQL (sqlglot)

Le script est analysé avec le dialecte PostgreSQL :
- `CREATE TABLE` donne la liste des colonnes et leur type déclaré ;
- `INSERT INTO ... VALUES` donne les lignes de données (une table pandas par table SQL).

Les colonnes déclarées mais jamais alimentées par un `INSERT` (ex. `created_at DEFAULT NOW()`) sont marquées `NO DATA`.
""")

code('''
def sql_value(node: exp.Expression) -> str:
    """Convertit une valeur d'un VALUES (...) en texte, comme si elle venait d'un CSV."""
    if isinstance(node, exp.Null):
        return ""
    if isinstance(node, exp.Literal):
        return node.this
    if isinstance(node, exp.Boolean):
        return "true" if node.this else "false"
    if isinstance(node, exp.Neg):
        return "-" + sql_value(node.this)
    if isinstance(node, exp.Cast):
        return sql_value(node.this)
    return node.sql(dialect="postgres")  # expression non littérale (ex. NOW())


def read_sql_tables(path: Path, encoding: str) -> list[dict]:
    """Retourne [{"name", "declared": {col: type}, "df": DataFrame de textes}] dans l'ordre du script."""
    tables: dict[str, dict] = {}

    def table(name: str) -> dict:
        return tables.setdefault(name, {"name": name, "declared": {}, "frames": []})

    for statement in sqlglot.parse(path.read_text(encoding=encoding), read="postgres"):
        if isinstance(statement, exp.Create) and statement.kind == "TABLE":
            schema = statement.this
            table(schema.this.name)["declared"] = {
                col.name: col.args["kind"].sql(dialect="postgres")
                for col in schema.expressions
                if isinstance(col, exp.ColumnDef)
            }
        elif isinstance(statement, exp.Insert) and isinstance(statement.expression, exp.Values):
            target = statement.this
            if isinstance(target, exp.Schema):  # INSERT INTO t (a, b, c) VALUES ...
                t = table(target.this.name)
                columns = [c.name for c in target.expressions]
            else:  # INSERT INTO t VALUES ... -> ordre du CREATE TABLE
                t = table(target.name)
                columns = list(t["declared"])
            rows = [[sql_value(v) for v in row.expressions] for row in statement.expression.expressions]
            t["frames"].append(pd.DataFrame(rows, columns=columns[: len(rows[0])] if rows else columns))

    result = []
    for t in tables.values():
        df = pd.concat(t["frames"], ignore_index=True) if t["frames"] else pd.DataFrame()
        result.append({"name": t["name"], "declared": t["declared"], "df": df})
    return result
''')

md("""
## Étape 6 — Construction des fiches d'identité

Chaque fiche Markdown suit les mêmes étapes :

1. Fichier source : chemin, taille, encodage
2. Traitement : heures de début et de fin
3. Volumétrie : nombre de lignes et de colonnes (par table pour le SQL)
4. Colonnes et types inférés
5. Statistiques des colonnes numériques et dates
""")

code('''
def describe_table(df: pd.DataFrame, declared: dict | None = None) -> dict:
    """Colonnes, types inférés et statistiques d'une table de textes."""
    names = list(declared or {}) + [c for c in df.columns if c not in (declared or {})]
    columns, stats = [], []
    for col in names:
        kind = infer_type(col, df[col]) if col in df.columns else "NO DATA"
        columns.append({"name": col, "declared": (declared or {}).get(col, "-"), "kind": kind})
        if kind in STAT_TYPES:
            stats.append((col, column_stats(kind, df[col])))
    return {"rows": len(df), "cols": len(names), "columns": columns, "stats": stats}


def build_identity(path: Path) -> dict:
    begin = datetime.now()
    charset = detect_charset(path)
    encoding = CHARSETS[charset]
    if is_sql(path):
        tables = [
            {"name": t["name"], **describe_table(t["df"], t["declared"])}
            for t in read_sql_tables(path, encoding)
        ]
    else:
        sep = detect_separator(path, encoding)
        df = pd.read_csv(path, sep=sep, encoding=encoding, dtype=str, keep_default_na=False)
        tables = [{"name": None, **describe_table(df)}]
    end = datetime.now()
    return {
        "source": str(path.resolve()),
        "filesize": human_size(path.stat().st_size),
        "begin": begin.strftime("%H:%M:%S"),
        "end": end.strftime("%H:%M:%S"),
        "charset": charset,
        "is_sql": is_sql(path),
        "tables": tables,
    }


def columns_table(table: dict, with_declared: bool) -> list[str]:
    if with_declared:
        lines = ["| Colname | Declared Type | Infered Type |", "| --- | --- | --- |"]
        lines += [f"| {c['name']} | {c['declared']} | {c['kind']} |" for c in table["columns"]]
    else:
        lines = ["| Colname | Infered Type |", "| --- | --- |"]
        lines += [f"| {c['name']} | {c['kind']} |" for c in table["columns"]]
    return lines


def stats_table(table: dict) -> list[str]:
    if not table["stats"]:
        return ["_Aucune colonne numérique ou date._"]
    lines = [
        "| Colname | Min value | Max value | Mean value | Median value |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {col} | {st['min']} | {st['max']} | {st['mean']} | {st['median']} |"
        for col, st in table["stats"]
    ]
    return lines


def per_table(identity: dict, render) -> list[str]:
    """CSV : le bloc directement. SQL : un sous-titre ### par table."""
    if not identity["is_sql"]:
        return render(identity["tables"][0])
    lines = []
    for table in identity["tables"]:
        lines += [f"### Table: {table['name']}", ""] + render(table) + [""]
    return lines[:-1]


def to_markdown(title: str, identity: dict) -> str:
    is_sql = identity["is_sql"]
    lines = [
        f"# Fiche d'identité — {title}",
        "",
        "## Étape 1 — Fichier source",
        "",
        f"- Source: {identity['source']}",
        f"- Filesize: {identity['filesize']}",
        f"- Charset: {identity['charset']}",
        "",
        "## Étape 2 — Traitement",
        "",
        f"- ProcessBeginAt: {identity['begin']}",
        f"- ProcessEndAt: {identity['end']}",
        "",
        "## Étape 3 — Volumétrie",
        "",
    ]
    if is_sql:
        lines += [
            f"- Tables Number: {len(identity['tables'])}",
            "",
            "| Table | Rows Number | Cols Number |",
            "| --- | --- | --- |",
        ]
        lines += [f"| {t['name']} | {t['rows']} | {t['cols']} |" for t in identity["tables"]]
    else:
        table = identity["tables"][0]
        lines += [f"- Rows Number: {table['rows']}", f"- Cols Number: {table['cols']}"]
    lines += ["", "## Étape 4 — Colonnes et types inférés", ""]
    lines += per_table(identity, lambda t: columns_table(t, with_declared=is_sql))
    lines += ["", "## Étape 5 — Statistiques (colonnes numériques et dates)", ""]
    lines += per_table(identity, stats_table)
    return "\\n".join(lines) + "\\n"
''')

md("## Étape 7 — Exécution")

code('''
run_at = datetime.now()
out_dir = OUTPUT_ROOT / run_at.strftime("%Y-%m-%d")
out_dir.mkdir(parents=True, exist_ok=True)
stamp = run_at.strftime("%H%M%S")

for name, path in SOURCES.items():
    identity = build_identity(path)
    out_file = out_dir / f"{name}_{stamp}.md"
    out_file.write_text(to_markdown(name, identity), encoding="utf-8")
    print(f"OK  {out_file}")
''')

for c in cells:
    lines = c["source"].split("\n")
    c["source"] = [l + "\n" for l in lines[:-1]] + [lines[-1]]

import os
out_path = sys.argv[1]
if os.path.exists(out_path):
    nb = json.load(open(out_path, encoding="utf-8"))
else:
    nb = {"cells": [], "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
          "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
old = {"".join(c["source"]): c for c in nb["cells"] if c["cell_type"] == "code"}
for c in cells:
    prev = old.get("".join(c["source"]))
    if c["cell_type"] == "code" and prev:
        c["outputs"], c["execution_count"] = prev.get("outputs", []), prev.get("execution_count")
for i, c in enumerate(cells):
    c["id"] = f"cell-{i:02d}"
nb["cells"] = cells
json.dump(nb, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"Notebook écrit : {out_path} ({len(cells)} cellules)")
~~~~

## Étape 5 — Tester

Exécuter les cellules du notebook avec un Python isolé, en redirigeant la sortie vers un dossier temporaire
pour ne pas polluer le projet :

    cd "$HOME/mnt/<projet>" && PYTHONPATH=$HOME/gen/libs python3 - <<'EOF'
    import json
    from pathlib import Path
    nb = json.load(open("IA_Ident_files.ipynb", encoding="utf-8"))
    codes = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    g = {}
    for code in codes[:-1]:
        exec(code, g)
    g["OUTPUT_ROOT"] = Path("/tmp/idtest")
    exec(codes[-1], g)
    EOF

Relire chaque fiche générée : plan en 5 étapes, types cohérents avec les données, statistiques plausibles.
Montrer à l'utilisateur un extrait (tableau des statistiques).

## Étape 6 — Exécution par l'utilisateur

Dire à l'utilisateur, dans VS Code :
1. si le notebook était ouvert : `Ctrl+Shift+P` → **File: Revert File** (sans enregistrer avant) ;
2. **Select Kernel → Python Environments → `.venv`** (`.venv\Scripts\python.exe`) ;
3. **Run All**. Les fiches apparaissent dans `artifacts/ingestion/identities/<date du jour>/`.

Si le shell tourne nativement sur la même machine que le projet, on peut exécuter directement :
`uv run --with nbconvert jupyter nbconvert --to notebook --execute --inplace IA_Ident_files.ipynb`.

## Étape 7 — Documentation

Écrire ou mettre à jour `README.md` (en français) :
- présentation du projet et arborescence (`datas/`, `artifacts/...`, `src/`, notebook, `pyproject.toml`, `journal/`) ;
- Étape 1 Prérequis (uv, Git, VS Code + extensions Python et Jupyter) ; Étape 2 `uv sync` ; Étape 3 choix du kernel ;
  Étape 4 exécution (les 7 étapes du notebook ; ajouter un fichier = le déposer dans `datas/`) ;
  Étape 5 lecture des fiches (tableau du plan et des types) ; Étape 6 Git ;
- section **Dépannage** : pandas introuvable (mauvais kernel, `.venv\.venv`), « not a git repository »
  (`cd` dans le projet, `git init`, `safe.directory`), notebook pas à jour (`File: Revert File`),
  fichiers absents de Source Control (`Developer: Reload Window`).

Mettre à jour `journal/AAAA-MM-JJ.md` et `journal/CONTEXTE.md` (skill `journal-de-bord`).

## Étape 8 — Git

1. Vérifier `.gitignore` : `.venv`, `__pycache__/`, `*.py[oc]`. Demander si `artifacts/` doit être versionné.
   Signaler les fichiers parasites (ex. `* - Copie.ipynb`).
2. Identité **locale** au dépôt (demander nom et email à l'utilisateur, jamais de mot de passe ni de token) :

       git config user.name "<Nom>"
       git config user.email "<email>"

3. Proposer un message de commit, par exemple :

       Identification des fichiers sources : notebook, fiches, README et journal

       - Notebook <nom> : fiche d'identité Markdown par fichier de datas/ (source, taille, encodage,
         volumétrie, types inférés, statistiques)
       - CSV (pandas) et SQL (sqlglot)
       - README (installation, exécution, Git, dépannage) et journal de bord

4. Commit et push :
   - par défaut, l'utilisateur le fait dans VS Code : Source Control (`Ctrl+Shift+G`) → **Commit** →
     **Publish Branch** (premier envoi, connexion GitHub dans le navigateur) ou **Sync Changes** ;
   - si un dépôt distant existe déjà : `git remote add origin <url>` puis `git push -u origin main` ;
   - Claude ne lance `git commit`/`git push` lui-même que si le shell a accès aux identifiants Git de l'utilisateur
     et que la suppression de fichiers est autorisée dans le dossier (sinon Git laisse des fichiers `.lock`).

## Fin

Conclure en quelques lignes : fichiers créés ou modifiés, résultat du test (lignes/colonnes par fichier),
ce que l'utilisateur doit faire (Revert, Run All, commit/push).
