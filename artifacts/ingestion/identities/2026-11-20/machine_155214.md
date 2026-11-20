# machine

- Source: C:\hber\6 - Formation\IA\TP\indusense\datas\machine.sql.txt
- Filesize: 22.41 Ko
- ProcessBeginAt: 15:52:16
- ProcessEndAt: 15:52:16
- Charset: UTF-8
- Tables Number: 2

## Table: machine

- Rows Number: 15
- Cols Number: 11

### Column list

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

### Statistics

| Colname | Min value | Max value | Mean value | Median value |
| --- | --- | --- | --- | --- |
| commissioning_date | 23/07/2019 | 25/05/2025 | - | - |
| max_daily_capacity | 750 | 1428 | 1054.867 | 1027 |
| max_hourly_capacity_pieces | 47 | 89 | 65.867 | 64 |

## Table: maintenance

- Rows Number: 115
- Cols Number: 11

### Column list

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

### Statistics

| Colname | Min value | Max value | Mean value | Median value |
| --- | --- | --- | --- | --- |
| maintenance_at | 09/02/2025 20:00 | 04/12/2026 00:00 | - | - |
| duration_hours | 1 | 8 | 2.943 | 2.64 |
