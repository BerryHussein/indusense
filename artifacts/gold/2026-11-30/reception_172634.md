# Gold — Phase 1 : réception du Silver

> Lecture seule du schéma `silver` : aucune transformation, aucune écriture. Question : **qu'avons-nous reçu pour construire le jeu de données de prédiction des arrêts non planifiés ?**

- ProcessBeginAt: 30/11/2026 17:26:34
- ProcessEndAt: 30/11/2026 17:26:39
- Target: arrêt non planifié = incident lié à une maintenance `reactive`, daté par l'incident
- Link (G-Q3): dernier incident de la même machine, au plus 24 h avant la maintenance
- Horizon: 7 jours — Grain: une prédiction par jour et par machine
- Decision: **GO GOLD — Silver conforme et questions décidées ; réserves : peu d'arrêts non planifiés (25), labels non mûrs après le 29/05/2026 ; avertissement : Machine de la maintenance réactive = machine de l'incident lié (contourné par G-Q3)**

## 1. Manifeste Silver → Gold

| Item | Value |
| --- | --- |
| Exécution Silver (run_id) | 20261130_172540 |
| Statut de l'exécution | OK |
| Fin de l'exécution (UTC) | 30/11/2026 16:26 |
| Version du dictionnaire | 1.1.0 |
| Versions des contrats | machine 1.2.0, releves_incidents 1.0.0, telemetry 1.1.0 |
| Lots Bronze | 20261126_153438 |

## 2. Périmètre : seules les lignes retenues entrent dans le Gold

| Table | Bronze | Retenues (→ Gold) | Copie | Conflit | Quarantaine | Check |
| --- | --- | --- | --- | --- | --- | --- |
| telemetry | 135626 | 134280 | 1346 | 0 | 0 | OK |
| releves_incidents | 1245 | 1245 | 0 | 0 | 0 | OK |
| maintenance | 115 | 115 | 0 | 0 | 0 | OK |
| machine | 15 | 15 | 0 | 0 | 0 | OK |

Les lignes non retenues restent tracées dans les registres Silver (`_copies`, `_conflicts`, `_quarantine`) ; elles ne sont jamais reprises dans le Gold.

## 3. Contrôles préalables

| Check | Status | Detail |
| --- | --- | --- |
| Exécution Silver au statut OK | OK | OK |
| Aucun conflit en attente (Q03 résolue) | OK | 0 lignes en conflit |
| Clé (machine, heure) unique en télémétrie | OK | 0 doublons |
| Horodatages en UTC (TIMESTAMPTZ, Q07) | OK | telemetry.measured_at = timestamp with time zone, releves_incidents.occurred_at = timestamp with time zone, maintenance.maintenance_at = timestamp with time zone |
| Machines connues du référentiel (télémétrie, incidents, maintenance) | OK | 15 machines au référentiel |
| Maintenance réactive toujours liée à un incident retenu | OK | 25 maintenances réactives |
| Machine de la maintenance réactive = machine de l'incident lié | WARN | 24 / 25 maintenances réactives sur une autre machine que l'incident lié (`related_incident_id` non utilisé, G-Q3) |
| Maintenance réactive précédée d'un incident de la même machine (≤ 24 h, G-Q3) | OK | 25 / 25 ; délai 0.1 à 3.9 h |

## 4. Lien incident ↔ maintenance réactive (G-Q3)

Le lien de la source `maintenance.related_incident_id` est incohérent : la maintenance réactive est presque toujours sur une autre machine que l'incident lié, et le délai croît régulièrement avec le n° de maintenance (identifiants liés ≈ 0,7 × l'incident de la même machine : lien probablement décalé à la génération). **Décision du client (G-Q3, 30/11)** : l'arrêt est le **dernier incident de la même machine**, au plus 24 h avant la maintenance réactive ; `related_incident_id` n'est pas utilisé. L'incohérence est signalée dans le Silver (règle de contrat `equalsReference`, `warning`).

| Lien | Même machine | Délai jusqu'à la maintenance |
| --- | --- | --- |
| `related_incident_id` (source) | 1 / 25 | 1.7 à 102.7 j (médiane 35.7 j), croissant avec le n° de maintenance |
| dernier incident de la même machine | 25 / 25 | 0.1 à 3.9 h (médiane 2.7 h) ; sévérité 3 à 5 |

Détail par maintenance réactive :

| Maintenance | Machine | Maintenance At | Related Incident | Related Machine | Related Delay (d) | Same Machine | Nearest Same-Machine Incident | Nearest Delay (h) | Nearest Severity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 91 | MACH-05 | 16/06/2025 03:00 | INC-000037 | MACH-01 | 1.7 | False | INC-000051 | 1.3 | 4 |
| 92 | MACH-01 | 17/06/2025 04:00 | INC-000042 | MACH-04 | 2.3 | False | INC-000055 | 3.9 | 4 |
| 93 | MACH-15 | 27/06/2025 15:00 | INC-000068 | MACH-06 | 4.6 | False | INC-000091 | 0.2 | 4 |
| 94 | MACH-10 | 11/07/2025 11:00 | INC-000099 | MACH-08 | 8.8 | False | INC-000148 | 2.0 | 4 |
| 95 | MACH-15 | 27/07/2025 21:00 | INC-000136 | MACH-10 | 18.5 | False | INC-000206 | 0.2 | 3 |
| 96 | MACH-09 | 29/07/2025 02:00 | INC-000138 | MACH-05 | 19.2 | False | INC-000211 | 2.9 | 4 |
| 97 | MACH-09 | 21/08/2025 23:00 | INC-000200 | MACH-15 | 26.2 | False | INC-000280 | 0.5 | 4 |
| 98 | MACH-08 | 02/09/2025 20:00 | INC-000225 | MACH-09 | 31.4 | False | INC-000312 | 3.1 | 4 |
| 99 | MACH-06 | 08/09/2025 17:00 | INC-000239 | MACH-15 | 34.3 | False | INC-000334 | 2.9 | 4 |
| 100 | MACH-15 | 21/09/2025 08:00 | INC-000268 | MACH-05 | 34.2 | False | INC-000383 | 3.5 | 4 |
| 101 | MACH-11 | 05/10/2025 17:00 | INC-000305 | MACH-08 | 35.0 | False | INC-000440 | 3.4 | 4 |
| 102 | MACH-01 | 05/10/2025 20:00 | INC-000306 | MACH-08 | 34.1 | False | INC-000441 | 3.5 | 4 |
| 103 | MACH-12 | 09/10/2025 05:00 | INC-000317 | MACH-13 | 35.7 | False | INC-000469 | 2.5 | 4 |
| 104 | MACH-04 | 15/11/2025 05:00 | INC-000400 | MACH-03 | 50.8 | False | INC-000548 | 0.1 | 4 |
| 105 | MACH-08 | 22/11/2025 03:00 | INC-000412 | MACH-11 | 53.6 | False | INC-000568 | 3.3 | 4 |
| 106 | MACH-10 | 27/11/2025 21:00 | INC-000426 | MACH-10 | 54.6 | True | INC-000593 | 3.8 | 4 |
| 107 | MACH-02 | 18/12/2025 13:00 | INC-000478 | MACH-01 | 66.8 | False | INC-000667 | 0.8 | 4 |
| 108 | MACH-03 | 26/12/2025 20:00 | INC-000495 | MACH-05 | 62.8 | False | INC-000690 | 3.6 | 4 |
| 109 | MACH-11 | 14/01/2026 14:00 | INC-000537 | MACH-15 | 63.1 | False | INC-000755 | 1.2 | 4 |
| 110 | MACH-04 | 12/04/2026 00:00 | INC-000747 | MACH-11 | 89.5 | False | INC-001051 | 0.5 | 5 |
| 111 | MACH-05 | 13/04/2026 03:00 | INC-000749 | MACH-09 | 90.1 | False | INC-001058 | 3.4 | 4 |
| 112 | MACH-09 | 24/04/2026 10:00 | INC-000779 | MACH-03 | 90.0 | False | INC-001098 | 1.6 | 4 |
| 113 | MACH-07 | 27/05/2026 18:00 | INC-000865 | MACH-13 | 102.3 | False | INC-001206 | 3.4 | 4 |
| 114 | MACH-12 | 28/05/2026 04:00 | INC-000868 | MACH-09 | 102.5 | False | INC-001209 | 2.7 | 4 |
| 115 | MACH-05 | 30/05/2026 22:00 | INC-000875 | MACH-11 | 102.7 | False | INC-001216 | 2.0 | 5 |

Conséquences des deux liens sur la cible :

| Lien | Arrêts | Machines | Délai médian | Limite de maturité | Jours-machine mûrs | Positifs | Taux % | Dernier arrêt | Mois sans arrêt connu (fin de période) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **dernier incident de la même machine (≤ 24 h) — retenu (G-Q3)** | 25 | 13 | 2.7 h | 29/05/2026 | 5325 | 157 | 2.9 | 30/05/2026 | 2026-06 |
| `related_incident_id` (source) — écarté | 25 | 11 | 35.7 j | 17/02/2026 | 3810 | 154 | 4.0 | 17/02/2026 | 2026-03, 2026-04, 2026-05, 2026-06 |

![Lien retenu](figures_172634/G01_arrets_non_planifies.png)

![Lien de la source, écarté](figures_172634/G03_lien_source_ecarte.png)

## 4 bis. Événements cibles (lien retenu)

**25 arrêts** sur 13 machines (maintenances réactives précédées d'un incident de la même machine). Maintenances proactives (arrêts planifiés) : 90 — ce ne sont **pas** des positifs.

| machine_code | model | criticality | Stops | First | Last | Median_Delay_Days |
| --- | --- | --- | --- | --- | --- | --- |
| MACH-01 | InduPress-X2 | MEDIUM | 2 | 17/06/2025 | 05/10/2025 | 0.2 |
| MACH-02 | InduPress-X2 | LOW | 1 | 18/12/2025 | 18/12/2025 | 0.0 |
| MACH-03 | InduPress-X1 | HIGH | 1 | 26/12/2025 | 26/12/2025 | 0.1 |
| MACH-04 | InduPress-Z1 | LOW | 2 | 15/11/2025 | 11/04/2026 | 0.0 |
| MACH-05 | InduPress-X2 | HIGH | 3 | 16/06/2025 | 30/05/2026 | 0.1 |
| MACH-06 | InduPress-X3 | LOW | 1 | 08/09/2025 | 08/09/2025 | 0.1 |
| MACH-07 | InduPress-Z1 | MEDIUM | 1 | 27/05/2026 | 27/05/2026 | 0.1 |
| MACH-08 | InduPress-X1 | HIGH | 2 | 02/09/2025 | 21/11/2025 | 0.1 |
| MACH-09 | InduPress-X2 | MEDIUM | 3 | 28/07/2025 | 24/04/2026 | 0.1 |
| MACH-10 | InduPress-X3 | LOW | 2 | 11/07/2025 | 27/11/2025 | 0.1 |
| MACH-11 | InduPress-X2 | MEDIUM | 2 | 05/10/2025 | 14/01/2026 | 0.1 |
| MACH-12 | InduPress-Z1 | MEDIUM | 2 | 09/10/2025 | 28/05/2026 | 0.1 |
| MACH-13 | InduPress-X3 | MEDIUM | 0 | - | - | - |
| MACH-14 | InduPress-X2 | LOW | 0 | - | - | - |
| MACH-15 | InduPress-X2 | MEDIUM | 3 | 27/06/2025 | 21/09/2025 | 0.0 |

| Month | Stops | Labels |
| --- | --- | --- |
| 2025-06 | 3 | mûrs |
| 2025-07 | 3 | mûrs |
| 2025-08 | 1 | mûrs |
| 2025-09 | 3 | mûrs |
| 2025-10 | 3 | mûrs |
| 2025-11 | 3 | mûrs |
| 2025-12 | 2 | mûrs |
| 2026-01 | 1 | mûrs |
| 2026-02 | 0 | mûrs |
| 2026-03 | 0 | mûrs |
| 2026-04 | 3 | mûrs |
| 2026-05 | 3 | en partie mûrs |
| 2026-06 | 0 | non mûrs |

## 5. Maturité des labels

- Maintenance connue jusqu'au **30/05/2026 22:00** (UTC).
- Délai incident → maintenance réactive (lien retenu) : 0.0 h au minimum, **2.4 h en médiane** ; délai maximal de la règle : **24 h** (G-Q3).
- Limite de maturité = fin de la maintenance − 24 h = **29/05/2026 22:00** ; dernier arrêt connu : 30/05/2026 19:57 ; arrêts après la limite : 1.
- **31 incidents** postérieurs à la limite pourraient encore être suivis d'une maintenance réactive non enregistrée : leur label est **inconnu** (pas 0). Un jour de prédiction `t` est mûr si `t + horizon` ≤ limite.

Pour mémoire, avec le lien de la source (écarté), les délais allaient de 2 à 103 jours et la limite tombait au 17/02/2026 :

![Délais du lien de la source](figures_172634/G02_delai_incident_maintenance.png)

Aperçu des labels (définition de la phase 2, calculée ici pour vérifier la faisabilité) :

| Population | Rows | Positive | Rate % |
| --- | --- | --- | --- |
| jours-machine possibles | 5595 | - | - |
| jours-machine mûrs | 5325 | 157 | 2.9 |
| jours-machine exclus (label non mûr) | 270 | inconnu | - |

## 6. Couverture de la télémétrie (base des fenêtres glissantes)

| machine_code | First | Last | Expected Hours | Hours | Coverage % | Hours With Missing | Complete % | Hours Flagged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MACH-01 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 174 | 98.06 | 620 |
| MACH-02 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 168 | 98.12 | 592 |
| MACH-03 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 184 | 97.94 | 865 |
| MACH-04 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 207 | 97.69 | 477 |
| MACH-05 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 172 | 98.08 | 607 |
| MACH-06 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 185 | 97.93 | 371 |
| MACH-07 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 204 | 97.72 | 328 |
| MACH-08 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 171 | 98.09 | 359 |
| MACH-09 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 214 | 97.61 | 530 |
| MACH-10 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 206 | 97.7 | 343 |
| MACH-11 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 200 | 97.77 | 322 |
| MACH-12 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 150 | 98.32 | 418 |
| MACH-13 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 198 | 97.79 | 585 |
| MACH-14 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 159 | 98.22 | 304 |
| MACH-15 | 01/06/2025 00:00 | 08/06/2026 23:00 | 8952 | 8952 | 100.0 | 201 | 97.75 | 512 |

Absences (Q02) conservées en Silver ; elles seront comptées et comblées dans le Gold (phase 4, réglages calculés sur le train).

## 7. Questions et décisions

| Id | Sujet | Statut |
| --- | --- | --- |
| Q01 | Vides des sources stockés `'nan'` en Bronze | décidée |
| Q02 | Mesures de télémétrie absentes (≈ 0,7 % par mesure) | décidée |
| Q03 | 1 340 conflits `(machine_id, timestamp)` en télémétrie | décidée |
| Q04 | Valeurs extrêmes répétées (limites physiques) | décidée |
| Q05 | Production horaire > capacité déclarée (27 %) | décidée |
| Q06 | Badge opérateur porté par plusieurs noms | décidée |
| Q07 | Fuseau horaire des dates | décidée |
| Q08 | Unités, agrégation et cadence de la télémétrie | décidée |
| Q09 | Règle de `hash` du Bronze (NaN au lieu de null) | décidée |
| Q10 | Heures à production très faible (0 à 9 pièces) | décidée |
| Q11 | Seuils de détection des valeurs atypiques | décidée |

| Id | Sujet | Décision |
| --- | --- | --- |
| D5 | Cible | arrêts non planifiés = maintenances réactives uniquement |
| G-Q1 | Horizon, grain, cible | 7 jours ; une prédiction par jour et par machine ; cible gardée malgré le faible nombre d'arrêts |
| G-Q2 | Instant de l'arrêt | l'incident lié (`occurred_at`) — la mention « délai de plusieurs semaines normal » reposait sur le lien erroné, remplacée par G-Q3 |
| G-Q3 | Lien incident ↔ maintenance | dernier incident de la même machine, au plus 24 h avant la maintenance réactive ; incohérence signalée dans le Silver (règle de contrat `warning`) |

## 8. Bilan de réception

| Point | Result |
| --- | --- |
| Contrôles préalables | 7 / 8 OK |
| Questions métier ouvertes | aucune |
| Période des labels mûrs | 02/06/2025 → 22/05/2026 (limite 29/05/2026) |
| Jours-machine mûrs / positifs (aperçu) | 5325 / 157 (2.9 %) |
| Jours-machine exclus (label non mûr) | 270 |

**Décision : GO GOLD — Silver conforme et questions décidées ; réserves : peu d'arrêts non planifiés (25), labels non mûrs après le 29/05/2026 ; avertissement : Machine de la maintenance réactive = machine de l'incident lié (contourné par G-Q3)**
