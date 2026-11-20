# Fiche d'identité — machine

## Étape 1 — Fichier source

- Source: C:\hber\6 - Formation\IA\TP\indusense\datas\machine.sql.txt
- Filesize: 22.41 Ko
- Charset: UTF-8

## Étape 2 — Traitement

- ProcessBeginAt: 16:21:50
- ProcessEndAt: 16:21:50

## Étape 3 — Volumétrie

- Tables Number: 2

| Table | Rows Number | Cols Number |
| --- | --- | --- |
| machine | 15 | 11 |
| maintenance | 115 | 11 |

## Étape 4 — Colonnes et types inférés

### Table: machine

| Colname | Declared Type | Infered Type |
| --- | --- | --- |
| machine_code | VARCHAR(16) | IDENTITY |
| commissioning_date | DATE | DATE |
| max_daily_capacity | INT | INTEGER |
| max_hourly_capacity_pieces | INT | INTEGER |
| model | VARCHAR(32) | CATEGORY |
| production_line | VARCHAR(16) | CATEGORY |
| location | VARCHAR(16) | CATEGORY |
| criticality | VARCHAR(8) | CATEGORY |
| is_active | BOOLEAN | NO DATA |
| created_at | TIMESTAMPTZ | NO DATA |
| updated_at | TIMESTAMPTZ | NO DATA |

### Table: maintenance

| Colname | Declared Type | Infered Type |
| --- | --- | --- |
| maintenance_id | INT | IDENTITY |
| machine_code | VARCHAR(16) | IDENTITY |
| maintenance_at | TIMESTAMPTZ | DATETIME |
| maintenance_type | VARCHAR(16) | CATEGORY |
| action_type | VARCHAR(32) | CATEGORY |
| component | VARCHAR(64) | CATEGORY |
| description | TEXT | TEXT |
| related_incident_id | VARCHAR(16) | IDENTITY |
| duration_hours | DECIMAL(6, 2) | FLOAT |
| created_at | TIMESTAMPTZ | NO DATA |
| updated_at | TIMESTAMPTZ | NO DATA |

## Étape 5 — Statistiques (colonnes numériques et dates)

### Table: machine

| Colname | Min value | Max value | Mean value | Median value |
| --- | --- | --- | --- | --- |
| commissioning_date | 23/07/2019 | 25/05/2025 | - | - |
| max_daily_capacity | 750 | 1428 | 1054.867 | 1027 |
| max_hourly_capacity_pieces | 47 | 89 | 65.867 | 64 |

### Table: maintenance

| Colname | Min value | Max value | Mean value | Median value |
| --- | --- | --- | --- | --- |
| maintenance_at | 09/02/2025 20:00 | 04/12/2026 00:00 | - | - |
| duration_hours | 1 | 8 | 2.943 | 2.64 |
