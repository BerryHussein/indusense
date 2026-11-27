# Contrôle du contrat — machine

## Étape 1 — Contrat

- Contract: contracts/machine.yaml
- Id: indusense-machine
- Version: 1.0.0
- Owner: Équipe maintenance InduSense
- Source: C:\hber\6 - Formation\IA\TP\indusense\datas\machine.sql.txt

## Étape 2 — Traitement

- ProcessBeginAt: 15:36:08
- ProcessEndAt: 15:36:09

## Étape 3 — Synthèse

- Status: **CONFORME**
- Rules Number: 65
- OK: 65
- WARN: 0
- KO: 0

| Model | Rows Number |
| --- | --- |
| machine | 15 |
| maintenance | 115 |

## Étape 4 — Règles en défaut

Aucune règle en défaut.

## Étape 5 — Détail des règles

| Model | Colname | Rule | Severity | Status | Failed | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| machine | machine_code | present | error | OK | 0 | 1 |
| machine | machine_code | required | error | OK | 0 | 15 |
| machine | machine_code | unique | error | OK | 0 | 15 |
| machine | machine_code | pattern ^MACH-\d{2}$ | error | OK | 0 | 15 |
| machine | machine_code | maxLength 16 | error | OK | 0 | 15 |
| machine | commissioning_date | present | error | OK | 0 | 1 |
| machine | commissioning_date | required | error | OK | 0 | 15 |
| machine | commissioning_date | type=date | error | OK | 0 | 15 |
| machine | max_daily_capacity | present | error | OK | 0 | 1 |
| machine | max_daily_capacity | required | error | OK | 0 | 15 |
| machine | max_daily_capacity | type=integer | error | OK | 0 | 15 |
| machine | max_daily_capacity | minimum 1 | error | OK | 0 | 15 |
| machine | max_hourly_capacity_pieces | present | error | OK | 0 | 1 |
| machine | max_hourly_capacity_pieces | required | error | OK | 0 | 15 |
| machine | max_hourly_capacity_pieces | type=integer | error | OK | 0 | 15 |
| machine | max_hourly_capacity_pieces | minimum 1 | error | OK | 0 | 15 |
| machine | model | present | error | OK | 0 | 1 |
| machine | model | required | error | OK | 0 | 15 |
| machine | model | maxLength 32 | error | OK | 0 | 15 |
| machine | production_line | present | error | OK | 0 | 1 |
| machine | production_line | required | error | OK | 0 | 15 |
| machine | production_line | pattern ^Ligne-[A-Z]$ | error | OK | 0 | 15 |
| machine | production_line | maxLength 16 | error | OK | 0 | 15 |
| machine | location | present | error | OK | 0 | 1 |
| machine | location | required | error | OK | 0 | 15 |
| machine | location | pattern ^Atelier-\d+$ | error | OK | 0 | 15 |
| machine | location | maxLength 16 | error | OK | 0 | 15 |
| machine | criticality | present | error | OK | 0 | 1 |
| machine | criticality | required | error | OK | 0 | 15 |
| machine | criticality | enum ['LOW', 'MEDIUM', 'HIGH'] | error | OK | 0 | 15 |
| machine | is_active | present | error | OK | 0 | 1 |
| machine | is_active | type=boolean | error | OK | 0 | 0 |
| machine | * | rowCount [15 ; 15] | error | OK | 0 | 1 |
| machine | max_daily_capacity | max_daily_capacity <= 24 x max_hourly_capacity_pieces | error | OK | 0 | 15 |
| maintenance | maintenance_id | present | error | OK | 0 | 1 |
| maintenance | maintenance_id | required | error | OK | 0 | 115 |
| maintenance | maintenance_id | type=integer | error | OK | 0 | 115 |
| maintenance | maintenance_id | unique | error | OK | 0 | 115 |
| maintenance | machine_code | present | error | OK | 0 | 1 |
| maintenance | machine_code | required | error | OK | 0 | 115 |
| maintenance | machine_code | references machine.machine_code | error | OK | 0 | 115 |
| maintenance | maintenance_at | present | error | OK | 0 | 1 |
| maintenance | maintenance_at | required | error | OK | 0 | 115 |
| maintenance | maintenance_at | type=timestamp | error | OK | 0 | 115 |
| maintenance | maintenance_type | present | error | OK | 0 | 1 |
| maintenance | maintenance_type | required | error | OK | 0 | 115 |
| maintenance | maintenance_type | enum ['proactive', 'reactive'] | error | OK | 0 | 115 |
| maintenance | action_type | present | error | OK | 0 | 1 |
| maintenance | action_type | required | error | OK | 0 | 115 |
| maintenance | action_type | enum ['changement_programme', 'changement_suite_panne'] | error | OK | 0 | 115 |
| maintenance | component | present | error | OK | 0 | 1 |
| maintenance | component | required | error | OK | 0 | 115 |
| maintenance | component | maxLength 64 | error | OK | 0 | 115 |
| maintenance | description | present | error | OK | 0 | 1 |
| maintenance | description | required | error | OK | 0 | 115 |
| maintenance | related_incident_id | present | error | OK | 0 | 1 |
| maintenance | related_incident_id | pattern ^INC-\d{6}$ | error | OK | 0 | 25 |
| maintenance | related_incident_id | references releves_incidents.incident_id | error | OK | 0 | 25 |
| maintenance | duration_hours | present | error | OK | 0 | 1 |
| maintenance | duration_hours | required | error | OK | 0 | 115 |
| maintenance | duration_hours | type=number | error | OK | 0 | 115 |
| maintenance | duration_hours | maximum 24 | error | OK | 0 | 115 |
| maintenance | duration_hours | exclusiveMinimum 0 | error | OK | 0 | 115 |
| maintenance | related_incident_id | requiredIf maintenance_type=reactive | error | OK | 0 | 25 |
| maintenance | related_incident_id | nullIf maintenance_type=proactive | warning | OK | 0 | 90 |
