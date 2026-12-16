# Dictionnaire Silver

> **Document généré** depuis `dictionary/silver.yaml` (version 1.1.0, 2026-11-30) et les data contracts `contracts/*.yaml` — ne pas modifier à la main : modifier le YAML puis relancer `IA_Silver.ipynb` (phase 2).

- Statut : validé — réponses du formateur (rôle client) du 30/11/2026 (docs/medallion/QUESTIONS_METIER.md)
- Généré le : 30/11/2026 16:08
- Contrôles de cohérence : **OK** (48/48)
- Textes d'absence (en plus de `NULL`) : `''`, `'nan'`, `'NaN'`, `'NULL'`, `'null'`, `'NA'`, `'N/A'`

## 1. Tables Silver

| Table | Source | Grain | Key | Key Status | Columns |
| --- | --- | --- | --- | --- | --- |
| silver.telemetry | bronze.telemetry | 1 ligne = 1 machine × 1 heure (début de l'heure). | machine_code, measured_at | validée (Q03, 30/11) — les doublons de clé sont des doubles transmissions : 1re ligne gardée, les autres tracées dans silver._copies | 7 |
| silver.releves_incidents | bronze.releves_incidents | 1 ligne = 1 incident. | incident_id | validée (unique, 0 doublon en phase 1) | 17 |
| silver.machine | bronze.machine | 1 ligne = 1 machine. | machine_code | validée | 11 |
| silver.maintenance | bronze.maintenance | 1 ligne = 1 intervention. | maintenance_id | validée | 11 |

## 2. Règles de conversion

Un échec de conversion donne `NULL` + texte d'origine + motif (journal des conversions), jamais une valeur inventée.

| Convert | Rule |
| --- | --- |
| text | Texte nettoyé (espaces de début / fin retirés). |
| code | Identifiant / code : texte nettoyé, casse et zéros conservés. |
| integer | Entier ; refus des décimales non nulles. |
| decimal | Nombre décimal, séparateur « . » (aucune virgule constatée en phase 1). |
| boolean_01 | « 1 » -> vrai, « 0 » -> faux, autre -> échec. |
| boolean_text | « true » / « t » -> vrai, « false » / « f » -> faux, autre -> échec. |
| date | Date au format indiqué par `format`. |
| timestamp | Date-heure, format indiqué par `format` ; fuseau donné par `timezone` (sinon sans fuseau). |
| timestamptz | Date-heure avec fuseau (ISO 8601), conservée en UTC. |
| datetime_concat | Date + heure issues de deux colonnes sources (`source` = liste), format indiqué par `format` ; fuseau donné par `timezone`. |
| pseudonym | Pseudonyme SHA-256 déjà calculé en Bronze : recopié tel quel, jamais affiché. |

## 3. Colonnes communes (lien Bronze et qualité)

| Column | Type | Meaning |
| --- | --- | --- |
| _bronze_hash | CHAR(64) | hash de la ligne Bronze d'origine (lien vers le Bronze). |
| _source_line | INTEGER | N° de ligne / d'enregistrement dans le fichier source. |
| _batch_id | TEXT | Lot d'ingestion Bronze. |
| _silver_run_id | TEXT | Exécution Silver qui a produit la ligne. |
| _quality_flags | TEXT[] | Drapeaux de qualité (anomalies signalées, ligne conservée). |
| _missing | TEXT[] | Colonnes absentes à la source (indicateur was_missing). |

## 4. Colonnes par table

### silver.telemetry

Mesures agrégées d'une machine sur une heure. — grain : 1 ligne = 1 machine × 1 heure (début de l'heure).

| Silver Column | Source | Bronze Type | Convert | Silver Type | Unit | Contract Constraints | Meaning | Questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| machine_code | machine_id | IDENTITY | code | TEXT | - | obligatoire, motif `^MACH-\d{2}$`, réf. `machine.machine_code` | Machine mesurée ; renommée pour correspondre à machine.machine_code. | - |
| measured_at | timestamp | DATETIME | timestamp `%d/%m/%Y %H:%M` | TIMESTAMPTZ | - | obligatoire | Début de l'heure de mesure, en UTC (Q07) — instant de l'événement, distinct de l'ingestion. | Q07 (décidée) |
| temperature_c | temperature_c | FLOAT | decimal | DOUBLE PRECISION | °C | ≥ 0, ≤ 100 | Température moyenne sur l'heure (Q08 confirmé). | Q02 (décidée), Q04 (décidée), Q08 (décidée) |
| pressure_bar | pressure_bar | FLOAT | decimal | DOUBLE PRECISION | bar | ≥ 100, ≤ 250 | Pression moyenne sur l'heure (Q08 confirmé). | Q02 (décidée), Q08 (décidée) |
| voltage_mean_v | voltage_mean_v | FLOAT | decimal | DOUBLE PRECISION | V | obligatoire, ≥ 200, ≤ 260 | Tension moyenne sur l'heure (Q08 confirmé). | Q04 (décidée), Q08 (décidée) |
| rotation_mean_rpm | rotation_mean_rpm | FLOAT | decimal | DOUBLE PRECISION | tr/min | ≥ 0, ≤ 2500 | Vitesse de rotation moyenne sur l'heure (Q08 confirmé). | Q02 (décidée), Q04 (décidée), Q08 (décidée) |
| pieces_produced | pieces_produced | INTEGER | integer | INTEGER | pièces / heure | obligatoire, ≥ 0 | Pièces produites pendant l'heure (peut dépasser la cadence nominale, Q05). | Q05 (décidée), Q08 (décidée) |

### silver.releves_incidents

Incident déclaré par un opérateur sur une machine. — grain : 1 ligne = 1 incident.

| Silver Column | Source | Bronze Type | Convert | Silver Type | Unit | Contract Constraints | Meaning | Questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| incident_id | incident_id | IDENTITY | code | TEXT | - | obligatoire, unique, motif `^INC-\d{6}$` | Identifiant de l'incident. | - |
| occurred_at | date + time | DATE + TIME | datetime_concat `%d/%m/%Y %H:%M` | TIMESTAMPTZ | - | obligatoire ; obligatoire | Instant de l'incident (date + heure sources réunies), en UTC (Q07). | Q07 (décidée) |
| operator_pseudo | operator_name | SHA256 | pseudonym | CHAR(64) | - | pseudonyme SHA-256 (64 car. hexadécimaux) — contrainte source non applicable | Pseudonyme de l'opérateur (sha256 + sel, calculé en Bronze). | Q06 (décidée) |
| badge_pseudo | operator_badge | SHA256 | pseudonym | CHAR(64) | - | pseudonyme SHA-256 (64 car. hexadécimaux) — contrainte source non applicable | Pseudonyme du badge (sha256 + sel, calculé en Bronze). | Q06 (décidée) |
| machine_code | machine_id | IDENTITY | code | TEXT | - | obligatoire, motif `^MACH-\d{2}$`, réf. `machine.machine_code` | Machine concernée ; renommée pour correspondre à machine.machine_code. | - |
| severity | severity | INTEGER | integer | SMALLINT | niveau 1 (faible) à 5 (critique) | obligatoire, ≥ 1, ≤ 5 | Sévérité déclarée. | - |
| comment | comment | CATEGORY | text | TEXT | - | obligatoire | Commentaire libre (vérifié en Bronze : aucun nom d'opérateur). | - |
| shift | shift | CATEGORY | code | TEXT | - | obligatoire, valeurs `matin` / `apres-midi` / `nuit` | Équipe : matin (6 h–14 h), apres-midi (14 h–22 h), nuit (22 h–6 h) — tranches constatées. | - |
| type_surchauffe | type_surchauffe | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type surchauffe. | - |
| type_baisse_pression | type_baisse_pression | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type baisse de pression. | - |
| type_vibration | type_vibration | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type vibration. | - |
| type_bruit_mecanique | type_bruit_mecanique | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type bruit mécanique. | - |
| type_surconsommation | type_surconsommation | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type surconsommation. | - |
| type_blocage_mecanique | type_blocage_mecanique | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type blocage mécanique. | - |
| type_alarme_capteur | type_alarme_capteur | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type alarme capteur. | - |
| type_arret_urgence | type_arret_urgence | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type arrêt d'urgence. | - |
| type_defaut_qualite | type_defaut_qualite | BOOLEAN | boolean_01 | BOOLEAN | - | obligatoire | Incident de type défaut qualité. | - |

### silver.machine

Référentiel des machines de production. — grain : 1 ligne = 1 machine.

| Silver Column | Source | Bronze Type | Convert | Silver Type | Unit | Contract Constraints | Meaning | Questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| machine_code | machine_code | IDENTITY | code | TEXT | - | obligatoire, unique, motif `^MACH-\d{2}$`, ≤ 16 car. | Identifiant de la machine. | - |
| commissioning_date | commissioning_date | DATE | date `%Y-%m-%d` | DATE | - | obligatoire | Date de mise en service. | - |
| max_daily_capacity | max_daily_capacity | INTEGER | integer | INTEGER | pièces / jour | obligatoire, ≥ 1 | Capacité journalière déclarée. | Q05 (décidée) |
| max_hourly_capacity_pieces | max_hourly_capacity_pieces | INTEGER | integer | INTEGER | pièces / heure | obligatoire, ≥ 1 | Cadence horaire nominale (Q05) : la production peut la dépasser. | Q05 (décidée) |
| model | model | CATEGORY | code | TEXT | - | obligatoire, ≤ 32 car. | Modèle de machine (groupe de comparaison des mesures). | - |
| production_line | production_line | CATEGORY | code | TEXT | - | obligatoire, motif `^Ligne-[A-Z]$`, ≤ 16 car. | Ligne de production. | - |
| location | location | CATEGORY | code | TEXT | - | obligatoire, motif `^Atelier-\d+$`, ≤ 16 car. | Atelier. | - |
| criticality | criticality | CATEGORY | code | TEXT | - | obligatoire, valeurs `LOW` / `MEDIUM` / `HIGH` | Criticité : LOW, MEDIUM, HIGH. | - |
| is_active | is_active | NO DATA | boolean_text | BOOLEAN | - | - | Machine active — non fourni par la source : NULL (C5). | - |
| created_at | created_at | NO DATA | timestamptz | TIMESTAMPTZ | - | - | Création de l'enregistrement — non fourni par la source : NULL (C5). | - |
| updated_at | updated_at | NO DATA | timestamptz | TIMESTAMPTZ | - | - | Mise à jour de l'enregistrement — non fourni par la source : NULL (C5). | - |

### silver.maintenance

Intervention de maintenance sur une machine. — grain : 1 ligne = 1 intervention.

| Silver Column | Source | Bronze Type | Convert | Silver Type | Unit | Contract Constraints | Meaning | Questions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| maintenance_id | maintenance_id | IDENTITY | integer | INTEGER | - | obligatoire, unique | Identifiant de l'intervention. | - |
| machine_code | machine_code | IDENTITY | code | TEXT | - | obligatoire, réf. `machine.machine_code` | Machine concernée. | - |
| maintenance_at | maintenance_at | DATETIME | timestamptz | TIMESTAMPTZ | - | obligatoire | Début de l'intervention, en UTC (fuseau +00 dans la source, Q07). | Q07 (décidée) |
| maintenance_type | maintenance_type | CATEGORY | code | TEXT | - | obligatoire, valeurs `proactive` / `reactive` | proactive (planifiée) ou reactive (suite à incident). | - |
| action_type | action_type | CATEGORY | code | TEXT | - | obligatoire, valeurs `changement_programme` / `changement_suite_panne` | Type d'action. | - |
| component | component | CATEGORY | text | TEXT | - | obligatoire, ≤ 64 car. | Composant concerné. | - |
| description | description | TEXT | text | TEXT | - | obligatoire | Description de l'intervention. | - |
| related_incident_id | related_incident_id | IDENTITY | code | TEXT | - | motif `^INC-\d{6}$`, réf. `releves_incidents.incident_id` | Incident à l'origine (vide attendu si proactive). | - |
| duration_hours | duration_hours | FLOAT | decimal | NUMERIC(5,2) | heures | obligatoire, > 0, ≤ 24 | Durée de l'intervention. | - |
| created_at | created_at | NO DATA | timestamptz | TIMESTAMPTZ | - | - | Création de l'enregistrement — non fourni par la source : NULL (C5). | - |
| updated_at | updated_at | NO DATA | timestamptz | TIMESTAMPTZ | - | - | Mise à jour de l'enregistrement — non fourni par la source : NULL (C5). | - |

## 5. Questions ouvertes liées au dictionnaire

| Id | Subject | Status |
| --- | --- | --- |
| Q02 | Mesures de télémétrie absentes (≈ 0,7 % par mesure) | décidée |
| Q03 | 1 340 conflits `(machine_id, timestamp)` en télémétrie | décidée |
| Q04 | Valeurs extrêmes répétées (limites physiques) | décidée |
| Q05 | Production horaire > capacité déclarée (27 %) | décidée |
| Q06 | Badge opérateur porté par plusieurs noms | décidée |
| Q07 | Fuseau horaire des dates | décidée |
| Q08 | Unités, agrégation et cadence de la télémétrie | décidée |

## 6. Contrôles de cohérence

| Table | Check | Status | Detail |
| --- | --- | --- | --- |
| telemetry | Table Bronze présente | OK | - |
| telemetry | Chaque colonne Bronze est reprise ou exclue avec motif | OK | - |
| telemetry | Aucune colonne Bronze reprise deux fois ou à la fois reprise et exclue | OK | - |
| telemetry | Les sources existent dans le Bronze | OK | - |
| telemetry | Les sources sont décrites dans le contrat | OK | - |
| telemetry | Conversion connue | OK | - |
| telemetry | Format présent pour les dates | OK | - |
| telemetry | Type PostgreSQL renseigné | OK | - |
| telemetry | Noms Silver sans préfixe réservé `_` | OK | - |
| telemetry | Clé métier composée de colonnes Silver | OK | - |
| telemetry | Données personnelles : pii du contrat = pii du dictionnaire, conversion `pseudonym` | OK | - |
| telemetry | Questions référencées présentes dans le registre | OK | - |
| releves_incidents | Table Bronze présente | OK | - |
| releves_incidents | Chaque colonne Bronze est reprise ou exclue avec motif | OK | - |
| releves_incidents | Aucune colonne Bronze reprise deux fois ou à la fois reprise et exclue | OK | - |
| releves_incidents | Les sources existent dans le Bronze | OK | - |
| releves_incidents | Les sources sont décrites dans le contrat | OK | - |
| releves_incidents | Conversion connue | OK | - |
| releves_incidents | Format présent pour les dates | OK | - |
| releves_incidents | Type PostgreSQL renseigné | OK | - |
| releves_incidents | Noms Silver sans préfixe réservé `_` | OK | - |
| releves_incidents | Clé métier composée de colonnes Silver | OK | - |
| releves_incidents | Données personnelles : pii du contrat = pii du dictionnaire, conversion `pseudonym` | OK | - |
| releves_incidents | Questions référencées présentes dans le registre | OK | - |
| machine | Table Bronze présente | OK | - |
| machine | Chaque colonne Bronze est reprise ou exclue avec motif | OK | - |
| machine | Aucune colonne Bronze reprise deux fois ou à la fois reprise et exclue | OK | - |
| machine | Les sources existent dans le Bronze | OK | - |
| machine | Les sources sont décrites dans le contrat | OK | - |
| machine | Conversion connue | OK | - |
| machine | Format présent pour les dates | OK | - |
| machine | Type PostgreSQL renseigné | OK | - |
| machine | Noms Silver sans préfixe réservé `_` | OK | - |
| machine | Clé métier composée de colonnes Silver | OK | - |
| machine | Données personnelles : pii du contrat = pii du dictionnaire, conversion `pseudonym` | OK | - |
| machine | Questions référencées présentes dans le registre | OK | - |
| maintenance | Table Bronze présente | OK | - |
| maintenance | Chaque colonne Bronze est reprise ou exclue avec motif | OK | - |
| maintenance | Aucune colonne Bronze reprise deux fois ou à la fois reprise et exclue | OK | - |
| maintenance | Les sources existent dans le Bronze | OK | - |
| maintenance | Les sources sont décrites dans le contrat | OK | - |
| maintenance | Conversion connue | OK | - |
| maintenance | Format présent pour les dates | OK | - |
| maintenance | Type PostgreSQL renseigné | OK | - |
| maintenance | Noms Silver sans préfixe réservé `_` | OK | - |
| maintenance | Clé métier composée de colonnes Silver | OK | - |
| maintenance | Données personnelles : pii du contrat = pii du dictionnaire, conversion `pseudonym` | OK | - |
| maintenance | Questions référencées présentes dans le registre | OK | - |

## 7. Historique

| version | date | change |
| --- | --- | --- |
| 1.0.0 | 2026-11-27 | Création (phase 2). |
| 1.1.0 | 2026-11-30 | Réponses du formateur : Q03 doubles transmissions (1re ligne gardée), Q07 horodatages en UTC, Q08 unités confirmées, Q05 capacité = cadence nominale, C5 is_active / created_at / updated_at repris NULL. |
