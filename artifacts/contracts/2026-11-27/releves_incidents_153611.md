# Contrôle du contrat — releves_incidents

## Étape 1 — Contrat

- Contract: contracts/releves_incidents.yaml
- Id: indusense-releves-incidents
- Version: 1.0.0
- Owner: Équipe maintenance InduSense
- Source: C:\hber\6 - Formation\IA\TP\indusense\datas\releves_incidents.csv

## Étape 2 — Traitement

- ProcessBeginAt: 15:36:09
- ProcessEndAt: 15:36:09

## Étape 3 — Synthèse

- Status: **CONFORME AVEC AVERTISSEMENTS**
- Rules Number: 59
- OK: 58
- WARN: 1
- KO: 0

| Model | Rows Number |
| --- | --- |
| releves_incidents | 1245 |

## Étape 4 — Règles en défaut

| Model | Colname | Rule | Severity | Status | Failed | Checked | Examples |
| --- | --- | --- | --- | --- | --- | --- | --- |
| releves_incidents | operator_badge -> operator_name | functionalDependency | warning | WARN | 698 | 1245 | <donnée personnelle masquée> -> 2 valeurs distinctes<br><donnée personnelle masquée> -> 2 valeurs distinctes<br><donnée personnelle masquée> -> 2 valeurs distinctes |

## Étape 5 — Détail des règles

| Model | Colname | Rule | Severity | Status | Failed | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| releves_incidents | incident_id | present | error | OK | 0 | 1 |
| releves_incidents | incident_id | required | error | OK | 0 | 1245 |
| releves_incidents | incident_id | unique | error | OK | 0 | 1245 |
| releves_incidents | incident_id | pattern ^INC-\d{6}$ | error | OK | 0 | 1245 |
| releves_incidents | date | present | error | OK | 0 | 1 |
| releves_incidents | date | required | error | OK | 0 | 1245 |
| releves_incidents | date | type=date | error | OK | 0 | 1245 |
| releves_incidents | time | present | error | OK | 0 | 1 |
| releves_incidents | time | required | error | OK | 0 | 1245 |
| releves_incidents | time | type=time | error | OK | 0 | 1245 |
| releves_incidents | operator_name | present | error | OK | 0 | 1 |
| releves_incidents | operator_name | required | error | OK | 0 | 1245 |
| releves_incidents | machine_id | present | error | OK | 0 | 1 |
| releves_incidents | machine_id | required | error | OK | 0 | 1245 |
| releves_incidents | machine_id | pattern ^MACH-\d{2}$ | error | OK | 0 | 1245 |
| releves_incidents | machine_id | references machine.machine_code | error | OK | 0 | 1245 |
| releves_incidents | severity | present | error | OK | 0 | 1 |
| releves_incidents | severity | required | error | OK | 0 | 1245 |
| releves_incidents | severity | type=integer | error | OK | 0 | 1245 |
| releves_incidents | severity | minimum 1 | error | OK | 0 | 1245 |
| releves_incidents | severity | maximum 5 | error | OK | 0 | 1245 |
| releves_incidents | operator_badge | present | error | OK | 0 | 1 |
| releves_incidents | operator_badge | required | error | OK | 0 | 1245 |
| releves_incidents | operator_badge | pattern ^OP\d{4}$ | error | OK | 0 | 1245 |
| releves_incidents | comment | present | error | OK | 0 | 1 |
| releves_incidents | comment | required | error | OK | 0 | 1245 |
| releves_incidents | shift | present | error | OK | 0 | 1 |
| releves_incidents | shift | required | error | OK | 0 | 1245 |
| releves_incidents | shift | enum ['matin', 'apres-midi', 'nuit'] | error | OK | 0 | 1245 |
| releves_incidents | type_surchauffe | present | error | OK | 0 | 1 |
| releves_incidents | type_surchauffe | required | error | OK | 0 | 1245 |
| releves_incidents | type_surchauffe | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_baisse_pression | present | error | OK | 0 | 1 |
| releves_incidents | type_baisse_pression | required | error | OK | 0 | 1245 |
| releves_incidents | type_baisse_pression | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_vibration | present | error | OK | 0 | 1 |
| releves_incidents | type_vibration | required | error | OK | 0 | 1245 |
| releves_incidents | type_vibration | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_bruit_mecanique | present | error | OK | 0 | 1 |
| releves_incidents | type_bruit_mecanique | required | error | OK | 0 | 1245 |
| releves_incidents | type_bruit_mecanique | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_surconsommation | present | error | OK | 0 | 1 |
| releves_incidents | type_surconsommation | required | error | OK | 0 | 1245 |
| releves_incidents | type_surconsommation | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_blocage_mecanique | present | error | OK | 0 | 1 |
| releves_incidents | type_blocage_mecanique | required | error | OK | 0 | 1245 |
| releves_incidents | type_blocage_mecanique | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_alarme_capteur | present | error | OK | 0 | 1 |
| releves_incidents | type_alarme_capteur | required | error | OK | 0 | 1245 |
| releves_incidents | type_alarme_capteur | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_arret_urgence | present | error | OK | 0 | 1 |
| releves_incidents | type_arret_urgence | required | error | OK | 0 | 1245 |
| releves_incidents | type_arret_urgence | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | type_defaut_qualite | present | error | OK | 0 | 1 |
| releves_incidents | type_defaut_qualite | required | error | OK | 0 | 1245 |
| releves_incidents | type_defaut_qualite | type=boolean | error | OK | 0 | 1245 |
| releves_incidents | * | rowCount [1000 ; ∞] | error | OK | 0 | 1 |
| releves_incidents | type_* | atLeastOneTrue | error | OK | 0 | 1245 |
| releves_incidents | operator_badge -> operator_name | functionalDependency | warning | WARN | 698 | 1245 |
