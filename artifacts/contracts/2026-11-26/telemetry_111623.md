# Contrôle du contrat — telemetry

## Étape 1 — Contrat

- Contract: contracts/telemetry.yaml
- Id: indusense-telemetry
- Version: 1.0.0
- Owner: Équipe production InduSense
- Source: C:\hber\6 - Formation\IA\TP\indusense\datas\telemetry.csv

## Étape 2 — Traitement

- ProcessBeginAt: 11:16:21
- ProcessEndAt: 11:16:23

## Étape 3 — Synthèse

- Status: **CONFORME AVEC AVERTISSEMENTS**
- Rules Number: 34
- OK: 32
- WARN: 2
- KO: 0

| Model | Rows Number |
| --- | --- |
| telemetry | 135626 |

## Étape 4 — Règles en défaut

| Model | Colname | Rule | Severity | Status | Failed | Checked | Examples |
| --- | --- | --- | --- | --- | --- | --- | --- |
| telemetry | machine_id, timestamp | noDuplicates | warning | WARN | 1346 | 135626 | ligne 3: 'MACH-01 \| 01/06/2025 00:00'<br>ligne 58: 'MACH-01 \| 03/06/2025 06:00'<br>ligne 526: 'MACH-01 \| 22/06/2025 17:00' |
| telemetry | pieces_produced | pieces_produced <= machine.max_hourly_capacity_pieces | warning | WARN | 37136 | 135626 | ligne 33: 'MACH-01 \| 49'<br>ligne 34: 'MACH-01 \| 49'<br>ligne 38: 'MACH-01 \| 50' |

## Étape 5 — Détail des règles

| Model | Colname | Rule | Severity | Status | Failed | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| telemetry | machine_id | present | error | OK | 0 | 1 |
| telemetry | machine_id | required | error | OK | 0 | 135626 |
| telemetry | machine_id | pattern ^MACH-\d{2}$ | error | OK | 0 | 135626 |
| telemetry | machine_id | references machine.machine_code | error | OK | 0 | 135626 |
| telemetry | timestamp | present | error | OK | 0 | 1 |
| telemetry | timestamp | required | error | OK | 0 | 135626 |
| telemetry | timestamp | type=timestamp | error | OK | 0 | 135626 |
| telemetry | temperature_c | present | error | OK | 0 | 1 |
| telemetry | temperature_c | type=number | error | OK | 0 | 134732 |
| telemetry | temperature_c | minimum 0 | error | OK | 0 | 134732 |
| telemetry | temperature_c | maximum 100 | error | OK | 0 | 134732 |
| telemetry | pressure_bar | present | error | OK | 0 | 1 |
| telemetry | pressure_bar | type=number | error | OK | 0 | 134631 |
| telemetry | pressure_bar | minimum 100 | error | OK | 0 | 134631 |
| telemetry | pressure_bar | maximum 250 | error | OK | 0 | 134631 |
| telemetry | voltage_mean_v | present | error | OK | 0 | 1 |
| telemetry | voltage_mean_v | required | error | OK | 0 | 135626 |
| telemetry | voltage_mean_v | type=number | error | OK | 0 | 135626 |
| telemetry | voltage_mean_v | minimum 200 | error | OK | 0 | 135626 |
| telemetry | voltage_mean_v | maximum 260 | error | OK | 0 | 135626 |
| telemetry | rotation_mean_rpm | present | error | OK | 0 | 1 |
| telemetry | rotation_mean_rpm | type=number | error | OK | 0 | 134668 |
| telemetry | rotation_mean_rpm | minimum 0 | error | OK | 0 | 134668 |
| telemetry | rotation_mean_rpm | maximum 2500 | error | OK | 0 | 134668 |
| telemetry | pieces_produced | present | error | OK | 0 | 1 |
| telemetry | pieces_produced | required | error | OK | 0 | 135626 |
| telemetry | pieces_produced | type=integer | error | OK | 0 | 135626 |
| telemetry | pieces_produced | minimum 0 | error | OK | 0 | 135626 |
| telemetry | * | rowCount [100000 ; ∞] | error | OK | 0 | 1 |
| telemetry | machine_id, timestamp | noDuplicates | warning | WARN | 1346 | 135626 |
| telemetry | temperature_c | maxNullRatio 1.00% | warning | OK | 0 | 1 |
| telemetry | pressure_bar | maxNullRatio 1.00% | warning | OK | 0 | 1 |
| telemetry | rotation_mean_rpm | maxNullRatio 1.00% | warning | OK | 0 | 1 |
| telemetry | pieces_produced | pieces_produced <= machine.max_hourly_capacity_pieces | warning | WARN | 37136 | 135626 |
