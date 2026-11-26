---
name: data-contracts
description: Crée, met à jour et contrôle les data contracts (Data Contract Specification 1.1.0, YAML) des fichiers sources de datas/ : un contrat par source dans contracts/, validation par src/indusense/contracts.py, rapports Markdown, notebook IA_Contracts.ipynb, tests pytest. Use when: contrat, data contract, contrat de données, valider les données, règles qualité.
---

# Data contracts (exercice InduSense)

Un **data contract** définit ce qu'une source **doit** contenir (la fiche d'identité, elle, constate ce qu'elle contient).
Dans ce projet :

| Élément | Emplacement |
| --- | --- |
| Contrats (un par fichier source) | `contracts/<nom>.yaml` |
| Validateur | `src/indusense/contracts.py` (`uv run python -m indusense.contracts`) |
| Notebook | `IA_Contracts.ipynb` (5 étapes, même style que `IA_Ident_files.ipynb`) |
| Rapports | `artifacts/contracts/<AAAA-MM-JJ>/<nom>_HHMMSS.md` |
| Tests | `tests/test_contracts.py` (`uv run pytest`) |

Tenir une liste de tâches. Si le skill `journal-de-bord` est disponible, journaliser à la fin.

## Format d'un contrat (Data Contract Specification 1.1.0)

```yaml
dataContractSpecification: 1.1.0
id: indusense-<nom>
info: { title: ..., version: 1.0.0, status: active, owner: ..., description: ... }
servers:
  local: { type: local, path: datas/<fichier>, format: csv | sql, delimiter: ";", dialect: postgres, encoding: UTF-8 }
models:
  <table>:                        # CSV : un seul modèle ; SQL : un modèle par CREATE TABLE
    type: table
    fields:
      <colonne>:
        type: string | integer | number | boolean | date | timestamp | time
        required: true
        primaryKey: true          # implique unique
        unique: true
        pattern: "^MACH-\\d{2}$"
        enum: [a, b]
        minimum: 0 / maximum: 100 / exclusiveMinimum: 0 / exclusiveMaximum
        minLength / maxLength
        references: <modele>.<colonne>       # clé étrangère, éventuellement vers un autre contrat
        config:
          inputFormat: "%d/%m/%Y"            # format strptime, ou ISO8601 (dates / timestamps / heures)
          trueValues: ["1"] / falseValues: ["0"]   # booléens
          severity: warning                  # par défaut error
    quality:
      - type: custom
        engine: indusense
        description: <phrase lisible>
        implementation: { rule: <règle>, ..., severity: error | warning }
```

Règles de qualité disponibles (`implementation.rule`) :

| Règle | Paramètres |
| --- | --- |
| `rowCount` | `min`, `max` |
| `noDuplicates` | `columns` |
| `maxNullRatio` | `column`, `max` (ex. 0.01) |
| `atLeastOneTrue` | `columns`, `trueValue` |
| `functionalDependency` | `determinant`, `dependent` (une valeur → une seule valeur) |
| `requiredIf` / `nullIf` | `column`, `ifColumn`, `ifValue` |
| `lessOrEqualColumn` | `column`, `otherColumn`, `factor` |
| `lessOrEqualReference` | `column`, `key`, `reference: modele.colonne`, `referenceKey` |

Une nouvelle règle = une branche `elif rule == ...` dans `check_quality` + un test.

## Créer ou mettre à jour un contrat

1. Partir de la dernière fiche d'identité (`artifacts/ingestion/identities/`) : colonnes, types inférés, min/max.
   Correspondance : IDENTITY → `string` + `pattern` (+ `unique` si clé) ; CATEGORY → `string` + `enum` si liste fermée ;
   BOOLEAN → `boolean` + `trueValues/falseValues` ; DATE/DATETIME/TIME → `date/timestamp/time` + `inputFormat` ;
   INTEGER/FLOAT → `integer/number` + bornes ; NO DATA → `required: false`. Pour le SQL, reprendre aussi les
   contraintes du script (`NOT NULL`, `CHECK`, `REFERENCES`, `VARCHAR(n)` → `maxLength`).
2. Profiler les données réelles (valeurs distinctes, vides, doublons, cohérence entre fichiers) avant de fixer une règle.
3. Bornes : choisir des bornes **métier plausibles**, pas le min/max observé (sinon le contrat ne détecte rien de nouveau).
4. Anomalie réelle mais tolérée → `severity: warning` ; règle qui doit bloquer le chargement → `error`.
5. **Faire valider par l'utilisateur** les règles métier ambiguës (plages, listes de valeurs, sévérités).
6. Incrémenter `info.version` (mineure : règle ajoutée ; majeure : règle cassante ou schéma modifié).

## Contrôler

1. `uv run python -m indusense.contracts` (ou **Run All** sur `IA_Contracts.ipynb`).
2. Statuts : `CONFORME`, `CONFORME AVEC AVERTISSEMENTS` (warning en défaut), `NON CONFORME` (error en défaut, code retour 1).
3. `uv run pytest` : les vraies données ne doivent pas être NON CONFORME et les données corrompues doivent l'être.
4. Résumer à l'utilisateur les règles en défaut (nombre, exemples) et proposer : corriger la donnée, ajuster la règle
   ou la passer en `warning`. Ne jamais assouplir une règle sans son accord.

## Lien avec le médaillon

Les contrats sont la règle de passage **Bronze → Silver** (voir skill `medallion-postgres`) : règle `error` en défaut →
ligne dans `silver._rejects` ; règle `warning` → ligne conservée et anomalie comptée.
