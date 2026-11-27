# Silver — Phase 1 : réception du Bronze

> Lecture seule du schéma `bronze` : aucune transformation. Question : **qu'avons-nous reçu ?**

- ProcessBeginAt: 27/11/2026 16:41:47
- ProcessEndAt: 27/11/2026 16:42:16
- Hash Rule: v1 — sha256(JSON compact des colonnes sources, ordre du fichier, après pseudonymisation) ; colonnes `_type` et techniques exclues
- Absence Texts: '', 'nan', 'NaN', 'NULL', 'null', 'NA', 'N/A'
- Decision: **GO SILVER AVEC RÉSERVES — volumes et colonnes conformes ; anomalies non bloquantes à qualifier (registre des questions)**

## 1. Manifeste de lot

| Batch | Table | Source | Ingested At | Expected | Read | Loaded | In Base | Columns | Anonymized | Source SHA256 | Source Unchanged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20261126_153438 | releves_incidents | datas/releves_incidents.csv | 26/11/2026 15:34 | 1245 | 1245 | 1245 | 1245 | 18 | operator_name, operator_badge | ddb17f5549b4… | oui |
| 20261126_153438 | telemetry | datas/telemetry.csv | 26/11/2026 15:34 | 135626 | 135626 | 135626 | 135626 | 7 | - | db4674d60f50… | oui |
| 20261126_153438 | machine | datas/machine.sql.txt | 26/11/2026 15:34 | 15 | 15 | 15 | 15 | 11 | - | 9eb877ae8065… | oui |
| 20261126_153438 | maintenance | datas/machine.sql.txt | 26/11/2026 15:34 | 115 | 115 | 115 | 115 | 11 | - | 9eb877ae8065… | oui |

## 2. Portrait du Bronze

### 2.1 Valeurs absentes par colonne

| Table | Colname | Infered Type | Rows | Null | Absent Text | Absent Text Values | Absent | Absent % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| telemetry | temperature_c | FLOAT | 135626 | 0 | 894 | 'nan'×894 | 894 | 0.66 |
| telemetry | pressure_bar | FLOAT | 135626 | 0 | 995 | 'nan'×995 | 995 | 0.73 |
| telemetry | rotation_mean_rpm | FLOAT | 135626 | 0 | 958 | 'nan'×958 | 958 | 0.71 |
| machine | is_active | NO DATA | 15 | 0 | 15 | 'nan'×15 | 15 | 100.0 |
| machine | created_at | NO DATA | 15 | 0 | 15 | 'nan'×15 | 15 | 100.0 |
| machine | updated_at | NO DATA | 15 | 0 | 15 | 'nan'×15 | 15 | 100.0 |
| maintenance | related_incident_id | IDENTITY | 115 | 0 | 90 | 'nan'×90 | 90 | 78.26 |
| maintenance | created_at | NO DATA | 115 | 0 | 115 | 'nan'×115 | 115 | 100.0 |
| maintenance | updated_at | NO DATA | 115 | 0 | 115 | 'nan'×115 | 115 | 100.0 |

![Absences par colonne](figures_164147/01_absences_par_colonne.png)

Colonnes sans aucune absence : releves_incidents.incident_id, releves_incidents.date, releves_incidents.time, releves_incidents.operator_name, releves_incidents.machine_id, releves_incidents.severity, releves_incidents.operator_badge, releves_incidents.comment, releves_incidents.shift, releves_incidents.type_surchauffe, releves_incidents.type_baisse_pression, releves_incidents.type_vibration, releves_incidents.type_bruit_mecanique, releves_incidents.type_surconsommation, releves_incidents.type_blocage_mecanique, releves_incidents.type_alarme_capteur, releves_incidents.type_arret_urgence, releves_incidents.type_defaut_qualite, telemetry.machine_id, telemetry.timestamp, telemetry.voltage_mean_v, telemetry.pieces_produced, machine.machine_code, machine.commissioning_date, machine.max_daily_capacity, machine.max_hourly_capacity_pieces, machine.model, machine.production_line, machine.location, machine.criticality, maintenance.maintenance_id, maintenance.machine_code, maintenance.maintenance_at, maintenance.maintenance_type, maintenance.action_type, maintenance.component, maintenance.description, maintenance.duration_hours.

### 2.2 Concentration des absences (telemetry, par machine et par mois)

![Absences par machine et mois](figures_164147/02_absences_machine_mois.png)

### 2.3 Indice de complétude par ligne

Indice = part des colonnes sources renseignées (calculé ici, absent du Bronze).

| Table | Rows | Columns In Index | Excluded (NO DATA) | Complete Rows | Incomplete Rows | Min Index | Mean Index |
| --- | --- | --- | --- | --- | --- | --- | --- |
| releves_incidents | 1245 | 18 | - | 1245 | 0 | 1.0 | 1.0 |
| telemetry | 135626 | 7 | - | 132798 | 2828 | 0.7143 | 0.997 |
| machine | 15 | 8 | is_active, created_at, updated_at | 15 | 0 | 1.0 | 1.0 |
| maintenance | 115 | 9 | created_at, updated_at | 25 | 90 | 0.8889 | 0.9131 |

![Indice de complétude](figures_164147/03_indice_completude.png)

### 2.4 Textes et types

| Table | Colname | Infered Type | Contract Type | Examples | Decimal Comma | Not Convertible | Not Convertible Examples |
| --- | --- | --- | --- | --- | --- | --- | --- |
| releves_incidents | incident_id | IDENTITY | string | 'INC-000001', 'INC-000002', 'INC-000003' | 0 | 0 | - |
| releves_incidents | date | DATE | date (%d/%m/%Y) | '01/06/2025', '02/06/2025', '03/06/2025' | 0 | 0 | - |
| releves_incidents | time | TIME | time (%H:%M) | '05:42', '21:08', '05:43' | 0 | 0 | - |
| releves_incidents | operator_name | SHA256 | string | <donnée personnelle pseudonymisée> | 0 | 0 | - |
| releves_incidents | machine_id | IDENTITY | string | 'MACH-06', 'MACH-15', 'MACH-10' | 0 | 0 | - |
| releves_incidents | severity | INTEGER | integer | '4', '3', '2' | 0 | 0 | - |
| releves_incidents | operator_badge | SHA256 | string | <donnée personnelle pseudonymisée> | 0 | 0 | - |
| releves_incidents | comment | CATEGORY | string | 'chauffe anormale', 'micro-fuite / baisse pression', 'défaut capteur confirmé' | 0 | 0 | - |
| releves_incidents | shift | CATEGORY | string | 'nuit', 'apres-midi', 'matin' | 0 | 0 | - |
| releves_incidents | type_surchauffe | BOOLEAN | boolean | '1', '0' | 0 | 0 | - |
| releves_incidents | type_baisse_pression | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| releves_incidents | type_vibration | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| releves_incidents | type_bruit_mecanique | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| releves_incidents | type_surconsommation | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| releves_incidents | type_blocage_mecanique | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| releves_incidents | type_alarme_capteur | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| releves_incidents | type_arret_urgence | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| releves_incidents | type_defaut_qualite | BOOLEAN | boolean | '0', '1' | 0 | 0 | - |
| telemetry | machine_id | IDENTITY | string | 'MACH-01', 'MACH-02', 'MACH-03' | 0 | 0 | - |
| telemetry | timestamp | DATETIME | timestamp (%d/%m/%Y %H:%M) | '01/06/2025 00:00', '01/06/2025 01:00', '01/06/2025 02:00' | 0 | 0 | - |
| telemetry | temperature_c | FLOAT | number | '46.348', '46.332', '48.762' | 0 | 0 | - |
| telemetry | pressure_bar | FLOAT | number | '198.203', '198.206', '198.295' | 0 | 0 | - |
| telemetry | voltage_mean_v | FLOAT | number | '227.568', '227.57', '227.48' | 0 | 0 | - |
| telemetry | rotation_mean_rpm | FLOAT | number | '1541.787', '1541.76', '1537.86' | 0 | 0 | - |
| telemetry | pieces_produced | INTEGER | integer | '4', '13', '10' | 0 | 0 | - |
| machine | machine_code | IDENTITY | string | 'MACH-01', 'MACH-02', 'MACH-03' | 0 | 0 | - |
| machine | commissioning_date | DATE | date (%Y-%m-%d) | '2021-05-12', '2024-09-07', '2019-07-23' | 0 | 0 | - |
| machine | max_daily_capacity | INTEGER | integer | '770', '800', '1405' | 0 | 0 | - |
| machine | max_hourly_capacity_pieces | INTEGER | integer | '48', '50', '88' | 0 | 0 | - |
| machine | model | CATEGORY | string | 'InduPress-X2', 'InduPress-X1', 'InduPress-Z1' | 0 | 0 | - |
| machine | production_line | CATEGORY | string | 'Ligne-A', 'Ligne-B', 'Ligne-C' | 0 | 0 | - |
| machine | location | CATEGORY | string | 'Atelier-2', 'Atelier-1', 'Atelier-3' | 0 | 0 | - |
| machine | criticality | CATEGORY | string | 'MEDIUM', 'LOW', 'HIGH' | 0 | 0 | - |
| machine | is_active | NO DATA | boolean |  | 0 | 0 | - |
| machine | created_at | NO DATA | string |  | 0 | 0 | - |
| machine | updated_at | NO DATA | string |  | 0 | 0 | - |
| maintenance | maintenance_id | IDENTITY | integer | '1', '2', '3' | 0 | 0 | - |
| maintenance | machine_code | IDENTITY | string | 'MACH-01', 'MACH-02', 'MACH-03' | 0 | 0 | - |
| maintenance | maintenance_at | DATETIME | timestamp (ISO8601) | '2025-06-15 10:00:00+00', '2025-08-14 10:00:00+00', '2025-10-13 08:00:00+00' | 0 | 0 | - |
| maintenance | maintenance_type | CATEGORY | string | 'proactive', 'reactive' | 0 | 0 | - |
| maintenance | action_type | CATEGORY | string | 'changement_programme', 'changement_suite_panne' | 0 | 0 | - |
| maintenance | component | CATEGORY | string | 'capteur température', 'filtre hydraulique', 'variateur vitesse' | 0 | 0 | - |
| maintenance | description | TEXT | string | 'Remplacement programmé capteur température', 'Remplacement programmé filtre hydraulique', 'Remplacement programmé variateur vitesse' | 0 | 0 | - |
| maintenance | related_incident_id | IDENTITY | string | 'INC-000037', 'INC-000042', 'INC-000068' | 0 | 0 | - |
| maintenance | duration_hours | FLOAT | number | '2.24', '2.76', '1.74' | 0 | 0 | - |
| maintenance | created_at | NO DATA | string |  | 0 | 0 | - |
| maintenance | updated_at | NO DATA | string |  | 0 | 0 | - |

### 2.5 Copies strictes (`hash`)

| Table | Rows | Batches | Distinct Hash | Rows Dup In Batch | Hash In Several Batches |
| --- | --- | --- | --- | --- | --- |
| releves_incidents | 1245 | 1 | 1245 | 0 | 0 |
| telemetry | 135626 | 1 | 135626 | 0 | 0 |
| machine | 15 | 1 | 15 | 0 | 0 |
| maintenance | 115 | 1 | 115 | 0 | 0 |

Contrôle de la règle de hash (lignes incomplètes) : {'Checked': 200, 'Match Documented (null)': 0, 'Match NaN': 200}

### 2.6 Clés métier répétées

| Table | Key | Groups | Rows | Identical Groups | Divergent Groups | Group Sizes |
| --- | --- | --- | --- | --- | --- | --- |
| releves_incidents | incident_id | 0 | 0 | 0 | 0 | - |
| telemetry | machine_id, timestamp | 1340 | 2686 | 0 | 1340 | 2 lignes ×1334, 3 lignes ×6 |
| machine | machine_code | 0 | 0 | 0 | 0 | - |
| maintenance | maintenance_id | 0 | 0 | 0 | 0 | - |

Exemples de conflits `telemetry` :

| _source_line | machine_id | timestamp | temperature_c | pressure_bar | voltage_mean_v | rotation_mean_rpm | pieces_produced |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | MACH-01 | 01/06/2025 00:00 | 46.348 | 198.203 | 227.568 | 1541.787 | 4 |
| 3 | MACH-01 | 01/06/2025 00:00 | 46.332 | 198.206 | 227.57 | 1541.76 | 4 |
| 57 | MACH-01 | 03/06/2025 06:00 | 53.404 | 201.99 | 228.31 | 1671.548 | 50 |
| 58 | MACH-01 | 03/06/2025 06:00 | 53.422 | 202.009 | 228.3 | 1671.56 | 50 |
| 525 | MACH-01 | 22/06/2025 17:00 | 41.062 | 197.187 | 226.07 | 1505.46 | 11 |
| 526 | MACH-01 | 22/06/2025 17:00 | 41.055 | 197.171 | 226.039 | 1505.423 | 11 |

### 2.7 Couverture horaire de la télémétrie

| machine_id | First | Last | Rows | Distinct Hours | Expected Hours | Missing Hours | Extra Rows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MACH-01 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9033 | 8952 | 8952 | 0 | 81 |
| MACH-02 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9042 | 8952 | 8952 | 0 | 90 |
| MACH-03 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9054 | 8952 | 8952 | 0 | 102 |
| MACH-04 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9042 | 8952 | 8952 | 0 | 90 |
| MACH-05 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9033 | 8952 | 8952 | 0 | 81 |
| MACH-06 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9049 | 8952 | 8952 | 0 | 97 |
| MACH-07 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9034 | 8952 | 8952 | 0 | 82 |
| MACH-08 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9053 | 8952 | 8952 | 0 | 101 |
| MACH-09 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9048 | 8952 | 8952 | 0 | 96 |
| MACH-10 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9043 | 8952 | 8952 | 0 | 91 |
| MACH-11 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9040 | 8952 | 8952 | 0 | 88 |
| MACH-12 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9031 | 8952 | 8952 | 0 | 79 |
| MACH-13 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9043 | 8952 | 8952 | 0 | 91 |
| MACH-14 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9044 | 8952 | 8952 | 0 | 92 |
| MACH-15 | 01/06/2025 00:00 | 08/06/2026 23:00 | 9037 | 8952 | 8952 | 0 | 85 |

### 2.8 Valeurs extrêmes répétées (saturation possible)

| Colname | Bound | Value | Count | Machines | Suspect |
| --- | --- | --- | --- | --- | --- |
| temperature_c | min | 32.0 | 2 | 1 | non |
| temperature_c | max | 80.0 | 24 | 7 | oui |
| pressure_bar | min | 159.982 | 1 | 1 | non |
| pressure_bar | max | 215.814 | 1 | 1 | non |
| voltage_mean_v | min | 220.9 | 1 | 1 | non |
| voltage_mean_v | max | 242.0 | 12 | 4 | oui |
| rotation_mean_rpm | min | 1100.0 | 27 | 5 | oui |
| rotation_mean_rpm | max | 1900.0 | 93 | 11 | oui |

![Exemple de plafond](figures_164147/05_exemple_plafond.png)

### 2.9 Production vs capacité horaire

| machine_id | Capacity/h | Median | P95 | Max | Rows > Capacity | Rows | % > Capacity | Median / Capacity | Max / Capacity | Model |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MACH-01 | 48 | 44.0 | 53.0 | 61 | 2443 | 9033 | 27.0 | 0.92 | 1.27 | InduPress-X2 |
| MACH-02 | 50 | 46.0 | 56.0 | 67 | 2478 | 9042 | 27.4 | 0.92 | 1.34 | InduPress-X2 |
| MACH-03 | 88 | 80.0 | 99.0 | 114 | 2495 | 9054 | 27.6 | 0.91 | 1.3 | InduPress-X1 |
| MACH-04 | 47 | 43.0 | 53.0 | 61 | 2402 | 9042 | 26.6 | 0.91 | 1.3 | InduPress-Z1 |
| MACH-05 | 86 | 79.0 | 96.0 | 112 | 2486 | 9033 | 27.5 | 0.92 | 1.3 | InduPress-X2 |
| MACH-06 | 84 | 77.0 | 94.0 | 110 | 2540 | 9049 | 28.1 | 0.92 | 1.31 | InduPress-X3 |
| MACH-07 | 89 | 82.0 | 99.0 | 114 | 2494 | 9034 | 27.6 | 0.92 | 1.28 | InduPress-Z1 |
| MACH-08 | 72 | 66.0 | 80.0 | 93 | 2484 | 9053 | 27.4 | 0.92 | 1.29 | InduPress-X1 |
| MACH-09 | 66 | 61.0 | 74.0 | 87 | 2526 | 9048 | 27.9 | 0.92 | 1.32 | InduPress-X2 |
| MACH-10 | 49 | 45.0 | 55.0 | 64 | 2357 | 9043 | 26.1 | 0.92 | 1.31 | InduPress-X3 |
| MACH-11 | 62 | 57.0 | 70.0 | 79 | 2543 | 9040 | 28.1 | 0.92 | 1.27 | InduPress-X2 |
| MACH-12 | 52 | 48.0 | 58.0 | 67 | 2430 | 9031 | 26.9 | 0.92 | 1.29 | InduPress-Z1 |
| MACH-13 | 57 | 52.0 | 64.0 | 74 | 2420 | 9043 | 26.8 | 0.91 | 1.3 | InduPress-X3 |
| MACH-14 | 74 | 68.0 | 83.0 | 94 | 2539 | 9044 | 28.1 | 0.92 | 1.27 | InduPress-X2 |
| MACH-15 | 64 | 59.0 | 71.0 | 83 | 2499 | 9037 | 27.7 | 0.92 | 1.3 | InduPress-X2 |

![Production vs capacité](figures_164147/04_production_vs_capacite.png)

### 2.10 Règles de contrat en défaut (sources)

| Contract | Model | Colname | Rule | Severity | Failed | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| releves_incidents | releves_incidents | operator_badge -> operator_name | functionalDependency | warning | 698 | 1245 |
| telemetry | telemetry | machine_id, timestamp | noDuplicates | warning | 1346 | 135626 |
| telemetry | telemetry | pieces_produced | pieces_produced <= machine.max_hourly_capacity_pieces | warning | 37136 | 135626 |

## 3. Registre des questions au métier

| Id | Table | Colonnes | Constat | Question | Impact Silver | Interlocuteur | Statut |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | machine, maintenance, telemetry | temperature_c, pressure_bar, rotation_mean_rpm, is_active, created_at, updated_at, related_incident_id, created_at, updated_at | 3212 valeurs stockées sous le texte 'nan' au lieu de NULL (vides des sources) | Confirmer qu'un champ vide signifie « mesure non disponible » (capteur absent, transmission) et non 0. | Traitées comme absences (`was_missing`), jamais 0. Correction du Bronze à décider. | Formateur / équipe data | ouverte |
| Q02 | telemetry | temperature_c, pressure_bar, rotation_mean_rpm | Mesures absentes : temperature_c 894 (0.66 %), pressure_bar 995 (0.73 %), rotation_mean_rpm 958 (0.71 %) | Cause des absences (capteur muet, arrêt machine, perte réseau) ? Une durée de trou est-elle acceptable ? | Pas d'imputation ; absence conservée et expliquée. | Maintenance / production | ouverte |
| Q03 | telemetry | machine_id, timestamp | 2686 lignes partagent la même clé (1340 groupes : 2 lignes ×1334, 3 lignes ×6), dont 1340 groupes au contenu différent et 0 identiques | Ces lignes sont-elles des relevés répétés du même instant (lequel est correct ?) ou des sous-mesures à agréger (moyenne) ? La clé (machine, heure) est-elle la bonne granularité ? | Conflits en quarantaine tant que la règle n'est pas donnée. | Production / équipe capteurs | ouverte |
| Q04 | telemetry | rotation_mean_rpm, temperature_c, voltage_mean_v | Valeurs extrêmes répétées : temperature_c=80 ×24, voltage_mean_v=242 ×12, rotation_mean_rpm=1100 ×27, rotation_mean_rpm=1900 ×93 | Ces valeurs sont-elles des limites de mesure du capteur (saturation) ? Quelle plage physique réelle ? | Drapeau « valeur saturée » ; la mesure réelle peut être au-delà. | Équipe capteurs / maintenance | ouverte |
| Q05 | telemetry, machine | pieces_produced, max_hourly_capacity_pieces | 37136 lignes (27.4 %) dépassent la capacité horaire déclarée. La production suit pourtant la capacité de chaque machine (médiane = 0.91 à 0.92 × capacité) et monte jusqu'à 1.34 × capacité | La capacité horaire du référentiel est-elle à jour, et dans quelle unité / période ? La production horaire peut-elle dépasser la capacité ? | Drapeau seulement ; aucun rejet (27 % de la télémétrie serait écartée). | Méthodes / production | ouverte |
| Q06 | releves_incidents | operator_badge, operator_name | 698 lignes : un même badge est porté par plusieurs noms (pseudonymisés) | Un badge est-il personnel ou partagé (badge d'équipe, réattribution) ? Lequel identifie l'opérateur ? | Drapeau ; aucune analyse « par opérateur » tant que la question n'est pas tranchée. | RH / chef d'atelier | ouverte |
| Q07 | telemetry, releves_incidents, maintenance | timestamp, date/time, maintenance_at | telemetry et incidents : heure locale sans fuseau ; maintenance : horodatage avec fuseau (+00) | Dans quel fuseau sont saisis la télémétrie et les incidents ? Heure d'été / d'hiver gérée ? | Sans réponse : heure locale naïve conservée, rapprochement avec maintenance à ±1-2 h près. | Équipe SI | ouverte |
| Q08 | telemetry | temperature_c, pressure_bar, voltage_mean_v, rotation_mean_rpm, pieces_produced | Unités déduites des noms de colonnes (°C, bar, V, tr/min, pièces) ; valeurs agrégées par heure | Confirmer unités, mode d'agrégation (moyenne horaire ?) et cadence de la télémétrie. | Dictionnaire Silver marqué « à confirmer ». | Équipe capteurs | ouverte |
| Q09 | bronze (toutes tables) | hash | Hash des lignes incomplètes calculé avec NaN au lieu de null (200/200 lignes vérifiées) : écart avec la règle documentée (METHODO_BRONZE §6) | Corriger le Bronze (vide → NULL, hash avec null) et recharger, ou documenter la règle réelle ? | Aucun pour la détection des copies (déterministe) ; à corriger pour la conformité. | Formateur / équipe data | ouverte |

## 4. Bilan de réception

| Table | Expected | Received | Gap | Missing Columns | Unexpected Columns | Source Unchanged |
| --- | --- | --- | --- | --- | --- | --- |
| releves_incidents | 1245 | 1245 | 0 | - | - | oui |
| telemetry | 135626 | 135626 | 0 | - | - | oui |
| machine | 15 | 15 | 0 | - | created_at, updated_at | oui |
| maintenance | 115 | 115 | 0 | - | created_at, updated_at | oui |

**Décision : GO SILVER AVEC RÉSERVES — volumes et colonnes conformes ; anomalies non bloquantes à qualifier (registre des questions)**
