# Rapport d'ingestion Bronze

## Étape 1 — Exécution

- BatchId: 20261126_153438
- Schema: bronze
- ProcessBeginAt: 15:34:38
- ProcessEndAt: 15:34:44
- Status: **OK**

## Étape 2 — Tables chargées

| Table | Source | Rows Read | Rows Loaded | Anonymized |
| --- | --- | --- | --- | --- |
| releves_incidents | datas/releves_incidents.csv | 1245 | 1245 | operator_name, operator_badge |
| telemetry | datas/telemetry.csv | 135626 | 135626 | - |
| machine | datas/machine.sql.txt | 15 | 15 | - |
| maintenance | datas/machine.sql.txt | 115 | 115 | - |

## Étape 3 — Colonnes et types

### Table: bronze.releves_incidents

| Colname | Type |
| --- | --- |
| incident_id | IDENTITY |
| date | DATE |
| time | TIME |
| operator_name | SHA256 |
| machine_id | IDENTITY |
| severity | INTEGER |
| operator_badge | SHA256 |
| comment | CATEGORY |
| shift | CATEGORY |
| type_surchauffe | BOOLEAN |
| type_baisse_pression | BOOLEAN |
| type_vibration | BOOLEAN |
| type_bruit_mecanique | BOOLEAN |
| type_surconsommation | BOOLEAN |
| type_blocage_mecanique | BOOLEAN |
| type_alarme_capteur | BOOLEAN |
| type_arret_urgence | BOOLEAN |
| type_defaut_qualite | BOOLEAN |

### Table: bronze.telemetry

| Colname | Type |
| --- | --- |
| machine_id | IDENTITY |
| timestamp | DATETIME |
| temperature_c | FLOAT |
| pressure_bar | FLOAT |
| voltage_mean_v | FLOAT |
| rotation_mean_rpm | FLOAT |
| pieces_produced | INTEGER |

### Table: bronze.machine

| Colname | Type |
| --- | --- |
| machine_code | IDENTITY |
| commissioning_date | DATE |
| max_daily_capacity | INTEGER |
| max_hourly_capacity_pieces | INTEGER |
| model | CATEGORY |
| production_line | CATEGORY |
| location | CATEGORY |
| criticality | CATEGORY |
| is_active | NO DATA |
| created_at | NO DATA |
| updated_at | NO DATA |

### Table: bronze.maintenance

| Colname | Type |
| --- | --- |
| maintenance_id | IDENTITY |
| machine_code | IDENTITY |
| maintenance_at | DATETIME |
| maintenance_type | CATEGORY |
| action_type | CATEGORY |
| component | CATEGORY |
| description | TEXT |
| related_incident_id | IDENTITY |
| duration_hours | FLOAT |
| created_at | NO DATA |
| updated_at | NO DATA |

## Étape 4 — Contrôles

| Table | Check | Status | Detail |
| --- | --- | --- | --- |
| releves_incidents | Volumétrie = fiche d'identité | OK | 1245 en base / 1245 attendues |
| releves_incidents | Volumétrie = lignes lues | OK | 1245 / 1245 |
| releves_incidents | hash renseigné | OK | 0 vides |
| releves_incidents | hash unique (doublons exacts) | OK | 0 doublon(s) exact(s), conservés en Bronze |
| releves_incidents | Colonnes = source + _type + techniques | OK | 41 colonnes |
| releves_incidents | operator_name anonymisé | OK | 0 valeur(s) non pseudonymisée(s) |
| releves_incidents | operator_badge anonymisé | OK | 0 valeur(s) non pseudonymisée(s) |
| telemetry | Volumétrie = fiche d'identité | OK | 135626 en base / 135626 attendues |
| telemetry | Volumétrie = lignes lues | OK | 135626 / 135626 |
| telemetry | hash renseigné | OK | 0 vides |
| telemetry | hash unique (doublons exacts) | OK | 0 doublon(s) exact(s), conservés en Bronze |
| telemetry | Colonnes = source + _type + techniques | OK | 19 colonnes |
| machine | Volumétrie = fiche d'identité | OK | 15 en base / 15 attendues |
| machine | Volumétrie = lignes lues | OK | 15 / 15 |
| machine | hash renseigné | OK | 0 vides |
| machine | hash unique (doublons exacts) | OK | 0 doublon(s) exact(s), conservés en Bronze |
| machine | Colonnes = source + _type + techniques | OK | 27 colonnes |
| maintenance | Volumétrie = fiche d'identité | OK | 115 en base / 115 attendues |
| maintenance | Volumétrie = lignes lues | OK | 115 / 115 |
| maintenance | hash renseigné | OK | 0 vides |
| maintenance | hash unique (doublons exacts) | OK | 0 doublon(s) exact(s), conservés en Bronze |
| maintenance | Colonnes = source + _type + techniques | OK | 27 colonnes |
| releves_incidents | operator_name : aucune valeur en clair en base | OK | 0 valeur(s) en clair trouvée(s) |
| releves_incidents | operator_badge : aucune valeur en clair en base | OK | 0 valeur(s) en clair trouvée(s) |
