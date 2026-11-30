# Gold — Phase 3 : feature engineering

- ProcessBeginAt: 30/11/2026 17:49:07
- ProcessEndAt: 30/11/2026 17:49:16
- Rows: 5595 — Variables: 118 — Status: **OK**
- Dictionnaire : `dictionary/gold.yaml`, `docs/DICTIONNAIRE_GOLD.md`

## 1. Principe

Une variable à l'instant `t` (fin du jour) n'utilise que des données **strictement antérieures à `t`** : télémétrie des heures se terminant au plus tard à `t`, incidents et maintenances antérieurs à `t`. Fenêtres 24 h (le jour), 72 h et 7 jours, toutes se terminant à `t`. Une fenêtre incomplète (début de série) donne une valeur vide : rien n'est estimé ici (phase 4). Les catégories restent brutes (encodage en phase 6, ajusté sur le train). Aucune donnée opérateur.

## 2. Familles de variables

| family | Variables | Exemples |
| --- | --- | --- |
| mesures glissantes | 75 | temperature_c_mean_24h, temperature_c_std_24h, temperature_c_min_24h |
| variations | 5 | temperature_c_delta_24h_vs_prev7d, pressure_bar_delta_24h_vs_prev7d, voltage_mean_v_delta_24h_vs_prev7d |
| qualité Silver | 10 | missing_hours_24h, atypical_hours_24h, physical_limit_hours_24h |
| production | 2 | production_ratio_24h, production_ratio_7d |
| maintenance | 5 | days_since_maintenance, days_since_proactive, days_since_reactive |
| incidents | 13 | incidents_7d, incidents_30d, max_severity_7d |
| calendrier | 2 | dow_sin, dow_cos |
| machine | 2 | machine_age_days, max_hourly_capacity_pieces |
| machine (catégorie) | 4 | machine_code, model, production_line |

## 3. Contrôles

| Check | Status | Detail |
| --- | --- | --- |
| Même lignes que la table de cible | OK | 5595 lignes |
| Aucune colonne d'explication du label parmi les variables | OK | next_stop_incident_id, next_stop_at, hours_to_next_stop |
| Chaque variable est décrite (dictionnaire Gold) | OK | 118 variables |
| Non-fuite : variables identiques avec les seules données antérieures à t | OK | 3 dates testées |
| Aucune donnée personnelle (pseudonymes opérateur) parmi les colonnes | OK | - |

### Preuve de non-fuite

Pour chaque date, toutes les variables sont recalculées avec les seules données antérieures à `t` puis comparées à celles calculées sur toute la période :

| Date (jour observé) | Machines | Variables | Valeurs différentes | Status |
| --- | --- | --- | --- | --- |
| 2025-07-15 | 15 | 114 | 0 | OK |
| 2025-11-20 | 15 | 114 | 0 | OK |
| 2026-04-10 | 15 | 114 | 0 | OK |

## 4. Valeurs manquantes (traitées en phase 4)

| Feature | Family | Missing | Missing % |
| --- | --- | --- | --- |
| days_since_reactive | maintenance | 2284 | 40.82 |
| days_since_maintenance | maintenance | 210 | 3.75 |
| days_since_proactive | maintenance | 210 | 3.75 |
| days_since_incident | incidents | 162 | 2.9 |
| pieces_produced_delta_24h_vs_prev7d | variations | 105 | 1.88 |
| pressure_bar_delta_24h_vs_prev7d | variations | 105 | 1.88 |
| temperature_c_delta_24h_vs_prev7d | variations | 105 | 1.88 |
| rotation_mean_rpm_delta_24h_vs_prev7d | variations | 105 | 1.88 |
| voltage_mean_v_delta_24h_vs_prev7d | variations | 105 | 1.88 |
| physical_limit_hours_7d | qualité Silver | 90 | 1.61 |
| missing_hours_7d | qualité Silver | 90 | 1.61 |
| voltage_mean_v_mean_7d | mesures glissantes | 90 | 1.61 |
| pressure_bar_slope_7d | mesures glissantes | 90 | 1.61 |
| temperature_c_mean_7d | mesures glissantes | 90 | 1.61 |
| temperature_c_slope_7d | mesures glissantes | 90 | 1.61 |
| pressure_bar_mean_7d | mesures glissantes | 90 | 1.61 |
| temperature_c_min_7d | mesures glissantes | 90 | 1.61 |
| temperature_c_max_7d | mesures glissantes | 90 | 1.61 |
| voltage_mean_v_slope_7d | mesures glissantes | 90 | 1.61 |
| voltage_mean_v_max_7d | mesures glissantes | 90 | 1.61 |
| pieces_produced_mean_7d | mesures glissantes | 90 | 1.61 |
| rotation_mean_rpm_slope_7d | mesures glissantes | 90 | 1.61 |
| rotation_mean_rpm_min_7d | mesures glissantes | 90 | 1.61 |
| pieces_produced_std_7d | mesures glissantes | 90 | 1.61 |
| pieces_produced_max_7d | mesures glissantes | 90 | 1.61 |
| pieces_produced_min_7d | mesures glissantes | 90 | 1.61 |
| rotation_mean_rpm_max_7d | mesures glissantes | 90 | 1.61 |
| rotation_mean_rpm_std_7d | mesures glissantes | 90 | 1.61 |
| voltage_mean_v_min_7d | mesures glissantes | 90 | 1.61 |
| voltage_mean_v_std_7d | mesures glissantes | 90 | 1.61 |
| pressure_bar_min_7d | mesures glissantes | 90 | 1.61 |
| pressure_bar_max_7d | mesures glissantes | 90 | 1.61 |
| pressure_bar_std_7d | mesures glissantes | 90 | 1.61 |
| temperature_c_std_7d | mesures glissantes | 90 | 1.61 |
| rotation_mean_rpm_mean_7d | mesures glissantes | 90 | 1.61 |
| production_ratio_7d | production | 90 | 1.61 |
| atypical_hours_7d | qualité Silver | 90 | 1.61 |
| pieces_produced_slope_7d | mesures glissantes | 90 | 1.61 |
| temperature_c_std_72h | mesures glissantes | 30 | 0.54 |
| temperature_c_mean_72h | mesures glissantes | 30 | 0.54 |
| voltage_mean_v_mean_72h | mesures glissantes | 30 | 0.54 |
| voltage_mean_v_std_72h | mesures glissantes | 30 | 0.54 |
| temperature_c_max_72h | mesures glissantes | 30 | 0.54 |
| temperature_c_min_72h | mesures glissantes | 30 | 0.54 |
| temperature_c_slope_72h | mesures glissantes | 30 | 0.54 |
| pressure_bar_mean_72h | mesures glissantes | 30 | 0.54 |
| pressure_bar_min_72h | mesures glissantes | 30 | 0.54 |
| pressure_bar_std_72h | mesures glissantes | 30 | 0.54 |
| pressure_bar_slope_72h | mesures glissantes | 30 | 0.54 |
| pressure_bar_max_72h | mesures glissantes | 30 | 0.54 |
| rotation_mean_rpm_mean_72h | mesures glissantes | 30 | 0.54 |
| voltage_mean_v_slope_72h | mesures glissantes | 30 | 0.54 |
| voltage_mean_v_min_72h | mesures glissantes | 30 | 0.54 |
| voltage_mean_v_max_72h | mesures glissantes | 30 | 0.54 |
| pieces_produced_slope_72h | mesures glissantes | 30 | 0.54 |
| rotation_mean_rpm_max_72h | mesures glissantes | 30 | 0.54 |
| rotation_mean_rpm_min_72h | mesures glissantes | 30 | 0.54 |
| rotation_mean_rpm_std_72h | mesures glissantes | 30 | 0.54 |
| rotation_mean_rpm_slope_72h | mesures glissantes | 30 | 0.54 |
| pieces_produced_max_72h | mesures glissantes | 30 | 0.54 |
| pieces_produced_min_72h | mesures glissantes | 30 | 0.54 |
| pieces_produced_std_72h | mesures glissantes | 30 | 0.54 |
| pieces_produced_mean_72h | mesures glissantes | 30 | 0.54 |
| physical_limit_hours_72h | qualité Silver | 30 | 0.54 |
| missing_hours_72h | qualité Silver | 30 | 0.54 |
| atypical_hours_72h | qualité Silver | 30 | 0.54 |

## 5. Lecture descriptive (aucune sélection)

Différence de moyenne standardisée entre jours positifs et négatifs (lignes mûres). Indicatif : la sélection éventuelle de variables se fera **sur le train uniquement** pour éviter une fuite.

| Feature | Std Mean Diff | Mean (label 1) | Mean (label 0) |
| --- | --- | --- | --- |
| atypical_hours_24h | 0.623 | 3.013 | 1.211 |
| temperature_c_max_24h | 0.482 | 56.648 | 54.944 |
| temperature_c_delta_24h_vs_prev7d | 0.439 | 0.705 | -0.031 |
| type_surchauffe_7d | 0.419 | 0.446 | 0.161 |
| days_since_reactive | 0.397 | 121.176 | 93.958 |
| incidents_7d | 0.39 | 2.389 | 1.512 |
| temperature_c_mean_24h | 0.381 | 49.376 | 48.193 |
| type_defaut_qualite_7d | 0.372 | 0.516 | 0.213 |
| temperature_c_max_72h | 0.363 | 57.627 | 56.309 |
| temperature_c_slope_72h | 0.351 | 0.025 | 0.005 |
| maintenance_hours_30d | -0.312 | 1.159 | 1.825 |
| temperature_c_min_24h | 0.284 | 42.417 | 41.495 |
| pressure_bar_max_7d | 0.27 | 204.44 | 204.106 |
| temperature_c_slope_24h | 0.263 | 0.132 | 0.047 |
| days_since_incident | -0.251 | 6.399 | 8.896 |

![Séparation](figures_174907/G06_separation_variables.png)
