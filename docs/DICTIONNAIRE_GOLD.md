# Dictionnaire Gold

> **Document généré** depuis `src/indusense/gold.py` (`feature_catalog`) — ne pas modifier à la main.

- Grain : 1 ligne = 1 machine × 1 jour ; t = 00:00 UTC du lendemain
- Règle : toute variable n'utilise que des données strictement antérieures à t (fenêtres se terminant à t)

## Rôles des colonnes

| Rôle | Colonnes |
|------|----------|
| Clé | `machine_code`, `day`, `predicted_at` |
| Cible | `label`, `label_status`, `exclusion_reason` |
| Explication du label — **interdite comme variable** | `next_stop_incident_id`, `next_stop_at`, `hours_to_next_stop` |
| Filtre d'apprentissage (phase 4) — **pas une variable** | `usable` (label mûr et historique ≥ 8 jours), `observed_days` |

## Variables (122)

### mesures glissantes (75)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| temperature_c_mean_24h | telemetry.temperature_c | 24h | moyenne des heures présentes | °C |
| temperature_c_std_24h | telemetry.temperature_c | 24h | écart-type (n − 1) | °C |
| temperature_c_min_24h | telemetry.temperature_c | 24h | minimum | °C |
| temperature_c_max_24h | telemetry.temperature_c | 24h | maximum | °C |
| temperature_c_slope_24h | telemetry.temperature_c | 24h | pente des moindres carrés (valeur ~ heure) | °C / h |
| temperature_c_mean_72h | telemetry.temperature_c | 72h | moyenne des heures présentes | °C |
| temperature_c_std_72h | telemetry.temperature_c | 72h | écart-type (n − 1) | °C |
| temperature_c_min_72h | telemetry.temperature_c | 72h | minimum | °C |
| temperature_c_max_72h | telemetry.temperature_c | 72h | maximum | °C |
| temperature_c_slope_72h | telemetry.temperature_c | 72h | pente des moindres carrés (valeur ~ heure) | °C / h |
| temperature_c_mean_7d | telemetry.temperature_c | 7d | moyenne des heures présentes | °C |
| temperature_c_std_7d | telemetry.temperature_c | 7d | écart-type (n − 1) | °C |
| temperature_c_min_7d | telemetry.temperature_c | 7d | minimum | °C |
| temperature_c_max_7d | telemetry.temperature_c | 7d | maximum | °C |
| temperature_c_slope_7d | telemetry.temperature_c | 7d | pente des moindres carrés (valeur ~ heure) | °C / h |
| pressure_bar_mean_24h | telemetry.pressure_bar | 24h | moyenne des heures présentes | bar |
| pressure_bar_std_24h | telemetry.pressure_bar | 24h | écart-type (n − 1) | bar |
| pressure_bar_min_24h | telemetry.pressure_bar | 24h | minimum | bar |
| pressure_bar_max_24h | telemetry.pressure_bar | 24h | maximum | bar |
| pressure_bar_slope_24h | telemetry.pressure_bar | 24h | pente des moindres carrés (valeur ~ heure) | bar / h |
| pressure_bar_mean_72h | telemetry.pressure_bar | 72h | moyenne des heures présentes | bar |
| pressure_bar_std_72h | telemetry.pressure_bar | 72h | écart-type (n − 1) | bar |
| pressure_bar_min_72h | telemetry.pressure_bar | 72h | minimum | bar |
| pressure_bar_max_72h | telemetry.pressure_bar | 72h | maximum | bar |
| pressure_bar_slope_72h | telemetry.pressure_bar | 72h | pente des moindres carrés (valeur ~ heure) | bar / h |
| pressure_bar_mean_7d | telemetry.pressure_bar | 7d | moyenne des heures présentes | bar |
| pressure_bar_std_7d | telemetry.pressure_bar | 7d | écart-type (n − 1) | bar |
| pressure_bar_min_7d | telemetry.pressure_bar | 7d | minimum | bar |
| pressure_bar_max_7d | telemetry.pressure_bar | 7d | maximum | bar |
| pressure_bar_slope_7d | telemetry.pressure_bar | 7d | pente des moindres carrés (valeur ~ heure) | bar / h |
| voltage_mean_v_mean_24h | telemetry.voltage_mean_v | 24h | moyenne des heures présentes | V |
| voltage_mean_v_std_24h | telemetry.voltage_mean_v | 24h | écart-type (n − 1) | V |
| voltage_mean_v_min_24h | telemetry.voltage_mean_v | 24h | minimum | V |
| voltage_mean_v_max_24h | telemetry.voltage_mean_v | 24h | maximum | V |
| voltage_mean_v_slope_24h | telemetry.voltage_mean_v | 24h | pente des moindres carrés (valeur ~ heure) | V / h |
| voltage_mean_v_mean_72h | telemetry.voltage_mean_v | 72h | moyenne des heures présentes | V |
| voltage_mean_v_std_72h | telemetry.voltage_mean_v | 72h | écart-type (n − 1) | V |
| voltage_mean_v_min_72h | telemetry.voltage_mean_v | 72h | minimum | V |
| voltage_mean_v_max_72h | telemetry.voltage_mean_v | 72h | maximum | V |
| voltage_mean_v_slope_72h | telemetry.voltage_mean_v | 72h | pente des moindres carrés (valeur ~ heure) | V / h |
| voltage_mean_v_mean_7d | telemetry.voltage_mean_v | 7d | moyenne des heures présentes | V |
| voltage_mean_v_std_7d | telemetry.voltage_mean_v | 7d | écart-type (n − 1) | V |
| voltage_mean_v_min_7d | telemetry.voltage_mean_v | 7d | minimum | V |
| voltage_mean_v_max_7d | telemetry.voltage_mean_v | 7d | maximum | V |
| voltage_mean_v_slope_7d | telemetry.voltage_mean_v | 7d | pente des moindres carrés (valeur ~ heure) | V / h |
| rotation_mean_rpm_mean_24h | telemetry.rotation_mean_rpm | 24h | moyenne des heures présentes | tr/min |
| rotation_mean_rpm_std_24h | telemetry.rotation_mean_rpm | 24h | écart-type (n − 1) | tr/min |
| rotation_mean_rpm_min_24h | telemetry.rotation_mean_rpm | 24h | minimum | tr/min |
| rotation_mean_rpm_max_24h | telemetry.rotation_mean_rpm | 24h | maximum | tr/min |
| rotation_mean_rpm_slope_24h | telemetry.rotation_mean_rpm | 24h | pente des moindres carrés (valeur ~ heure) | tr/min / h |
| rotation_mean_rpm_mean_72h | telemetry.rotation_mean_rpm | 72h | moyenne des heures présentes | tr/min |
| rotation_mean_rpm_std_72h | telemetry.rotation_mean_rpm | 72h | écart-type (n − 1) | tr/min |
| rotation_mean_rpm_min_72h | telemetry.rotation_mean_rpm | 72h | minimum | tr/min |
| rotation_mean_rpm_max_72h | telemetry.rotation_mean_rpm | 72h | maximum | tr/min |
| rotation_mean_rpm_slope_72h | telemetry.rotation_mean_rpm | 72h | pente des moindres carrés (valeur ~ heure) | tr/min / h |
| rotation_mean_rpm_mean_7d | telemetry.rotation_mean_rpm | 7d | moyenne des heures présentes | tr/min |
| rotation_mean_rpm_std_7d | telemetry.rotation_mean_rpm | 7d | écart-type (n − 1) | tr/min |
| rotation_mean_rpm_min_7d | telemetry.rotation_mean_rpm | 7d | minimum | tr/min |
| rotation_mean_rpm_max_7d | telemetry.rotation_mean_rpm | 7d | maximum | tr/min |
| rotation_mean_rpm_slope_7d | telemetry.rotation_mean_rpm | 7d | pente des moindres carrés (valeur ~ heure) | tr/min / h |
| pieces_produced_mean_24h | telemetry.pieces_produced | 24h | moyenne des heures présentes | pièces / h |
| pieces_produced_std_24h | telemetry.pieces_produced | 24h | écart-type (n − 1) | pièces / h |
| pieces_produced_min_24h | telemetry.pieces_produced | 24h | minimum | pièces / h |
| pieces_produced_max_24h | telemetry.pieces_produced | 24h | maximum | pièces / h |
| pieces_produced_slope_24h | telemetry.pieces_produced | 24h | pente des moindres carrés (valeur ~ heure) | pièces / h / h |
| pieces_produced_mean_72h | telemetry.pieces_produced | 72h | moyenne des heures présentes | pièces / h |
| pieces_produced_std_72h | telemetry.pieces_produced | 72h | écart-type (n − 1) | pièces / h |
| pieces_produced_min_72h | telemetry.pieces_produced | 72h | minimum | pièces / h |
| pieces_produced_max_72h | telemetry.pieces_produced | 72h | maximum | pièces / h |
| pieces_produced_slope_72h | telemetry.pieces_produced | 72h | pente des moindres carrés (valeur ~ heure) | pièces / h / h |
| pieces_produced_mean_7d | telemetry.pieces_produced | 7d | moyenne des heures présentes | pièces / h |
| pieces_produced_std_7d | telemetry.pieces_produced | 7d | écart-type (n − 1) | pièces / h |
| pieces_produced_min_7d | telemetry.pieces_produced | 7d | minimum | pièces / h |
| pieces_produced_max_7d | telemetry.pieces_produced | 7d | maximum | pièces / h |
| pieces_produced_slope_7d | telemetry.pieces_produced | 7d | pente des moindres carrés (valeur ~ heure) | pièces / h / h |

### variations (5)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| temperature_c_delta_24h_vs_prev7d | telemetry.temperature_c | 24h vs 7 j précédents | moyenne du jour − moyenne des 7 jours précédents | °C |
| pressure_bar_delta_24h_vs_prev7d | telemetry.pressure_bar | 24h vs 7 j précédents | moyenne du jour − moyenne des 7 jours précédents | bar |
| voltage_mean_v_delta_24h_vs_prev7d | telemetry.voltage_mean_v | 24h vs 7 j précédents | moyenne du jour − moyenne des 7 jours précédents | V |
| rotation_mean_rpm_delta_24h_vs_prev7d | telemetry.rotation_mean_rpm | 24h vs 7 j précédents | moyenne du jour − moyenne des 7 jours précédents | tr/min |
| pieces_produced_delta_24h_vs_prev7d | telemetry.pieces_produced | 24h vs 7 j précédents | moyenne du jour − moyenne des 7 jours précédents | pièces / h |

### qualité Silver (10)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| missing_hours_24h | telemetry._missing | 24h | heures avec au moins une mesure absente | heures |
| atypical_hours_24h | telemetry._quality_flags | 24h | heures signalées atypiques (saturation, MAD, IQR, LOF) | heures |
| physical_limit_hours_24h | telemetry._quality_flags | 24h | heures à une limite physique (drapeau saturation, Q04) | heures |
| missing_hours_72h | telemetry._missing | 72h | heures avec au moins une mesure absente | heures |
| atypical_hours_72h | telemetry._quality_flags | 72h | heures signalées atypiques (saturation, MAD, IQR, LOF) | heures |
| physical_limit_hours_72h | telemetry._quality_flags | 72h | heures à une limite physique (drapeau saturation, Q04) | heures |
| missing_hours_7d | telemetry._missing | 7d | heures avec au moins une mesure absente | heures |
| atypical_hours_7d | telemetry._quality_flags | 7d | heures signalées atypiques (saturation, MAD, IQR, LOF) | heures |
| physical_limit_hours_7d | telemetry._quality_flags | 7d | heures à une limite physique (drapeau saturation, Q04) | heures |
| history_days | telemetry | 7 j | jours de télémétrie disponibles (≤ 7) | jours |

### production (2)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| production_ratio_24h | telemetry.pieces_produced / machine.max_hourly_capacity_pieces | 24h | production horaire moyenne / cadence nominale (Q05 : peut dépasser 1) | - |
| production_ratio_7d | telemetry.pieces_produced / machine.max_hourly_capacity_pieces | 7d | production horaire moyenne / cadence nominale | - |

### maintenance (5)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| days_since_maintenance | maintenance.maintenance_at | passé | jours depuis la dernière maintenance (toutes) ; vide si aucune | jours |
| days_since_proactive | maintenance (proactive) | passé | jours depuis la dernière maintenance proactive ; vide si aucune | jours |
| days_since_reactive | maintenance (reactive) | passé | jours depuis la dernière maintenance réactive ; vide si aucune | jours |
| maintenances_30d | maintenance | 30 j | nombre de maintenances | - |
| maintenance_hours_30d | maintenance.duration_hours | 30 j | durée cumulée des maintenances | heures |

### incidents (13)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| incidents_7d | releves_incidents | 7 j | nombre d'incidents | - |
| incidents_30d | releves_incidents | 30 j | nombre d'incidents | - |
| max_severity_7d | releves_incidents.severity | 7 j | sévérité maximale (0 si aucun incident) | niveau 0–5 |
| days_since_incident | releves_incidents.occurred_at | passé | jours depuis le dernier incident ; vide si aucun | jours |
| type_surchauffe_7d | releves_incidents.type_surchauffe | 7 j | nombre d'incidents surchauffe | - |
| type_baisse_pression_7d | releves_incidents.type_baisse_pression | 7 j | nombre d'incidents baisse_pression | - |
| type_vibration_7d | releves_incidents.type_vibration | 7 j | nombre d'incidents vibration | - |
| type_bruit_mecanique_7d | releves_incidents.type_bruit_mecanique | 7 j | nombre d'incidents bruit_mecanique | - |
| type_surconsommation_7d | releves_incidents.type_surconsommation | 7 j | nombre d'incidents surconsommation | - |
| type_blocage_mecanique_7d | releves_incidents.type_blocage_mecanique | 7 j | nombre d'incidents blocage_mecanique | - |
| type_alarme_capteur_7d | releves_incidents.type_alarme_capteur | 7 j | nombre d'incidents alarme_capteur | - |
| type_arret_urgence_7d | releves_incidents.type_arret_urgence | 7 j | nombre d'incidents arret_urgence | - |
| type_defaut_qualite_7d | releves_incidents.type_defaut_qualite | 7 j | nombre d'incidents defaut_qualite | - |

### calendrier (2)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| dow_sin | predicted_at | jour | sin(2π × jour de la semaine / 7) du jour observé | - |
| dow_cos | predicted_at | jour | cos(2π × jour de la semaine / 7) du jour observé | - |

### machine (2)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| machine_age_days | machine.commissioning_date | - | jours depuis la mise en service | jours |
| max_hourly_capacity_pieces | machine.max_hourly_capacity_pieces | - | cadence nominale (Q05) | pièces / h |

### machine (catégorie) (4)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| machine_code | clé | - | catégorie brute — encodée en phase 6 (ajustée sur le train) | - |
| model | machine.model | - | catégorie brute — encodée en phase 6 (ajustée sur le train) | - |
| production_line | machine.production_line | - | catégorie brute — encodée en phase 6 (ajustée sur le train) | - |
| criticality | machine.criticality | - | catégorie brute — encodée en phase 6 (ajustée sur le train) | - |

### indicateurs d'absence (4)

| feature | source | window | formula | unit |
| --- | --- | --- | --- | --- |
| never_maintenance | days_since_maintenance (phase 4) | passé | 1 si `days_since_maintenance` était vide (aucun événement depuis le début de l'observation), 0 sinon | - |
| never_proactive | days_since_proactive (phase 4) | passé | 1 si `days_since_proactive` était vide (aucun événement depuis le début de l'observation), 0 sinon | - |
| never_reactive | days_since_reactive (phase 4) | passé | 1 si `days_since_reactive` était vide (aucun événement depuis le début de l'observation), 0 sinon | - |
| never_incident | days_since_incident (phase 4) | passé | 1 si `days_since_incident` était vide (aucun événement depuis le début de l'observation), 0 sinon | - |
