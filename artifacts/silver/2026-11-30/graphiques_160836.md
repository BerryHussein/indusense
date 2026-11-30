# Silver — Phase 4 : graphiques

> Lecture seule des tables `silver.*`. Pour chaque graphique : la question posée (guide, §4), la lecture et l'usage. Les graphiques des absences et de la complétude sont ceux de la phase 1 (`reception_*.md`).

- Silver RunId: 20261130_160807
- ProcessBeginAt: 30/11/2026 16:08:36
- ProcessEndAt: 30/11/2026 16:09:01
- Machine de focus : **MACH-03** (la plus signalée) ; incident de focus : **INC-000949**

## 1. Courbes dans le temps, avec incidents et maintenances

**Question** : le pic est-il isolé ? Suit-il un changement connu ?

![Courbes](figures_160836/09_courbes_annee.png)

**Lecture** : MACH-03 — 373 jours, 200 incidents dont 34 de sévérité ≥ 4, 7 maintenances, 865 heures atypiques (maximum 24 le 27/05/2026).

![Zoom](figures_160836/10_zoom_incident.png)

**Lecture** : incident INC-000949 (sévérité 4, 12/03/2026 01:51), précédé de 22 heures atypiques dans les 24 h ; méthodes dans la fenêtre : iqr 51, mad 44, lof 18 ; 8 incident(s) déclarés dans la fenêtre.

**Usage** : séparer erreur probable et phénomène métier ; proposer des fenêtres de mesures antérieures à l'incident pour le Gold.

## 2. Boîtes à moustaches et histogrammes par groupe comparable

**Question** : comparons-nous des choses de même nature ?

![Boîtes](figures_160836/11_boites_par_modele.png)

![Histogrammes](figures_160836/12_histogrammes_par_modele.png)

Médianes par modèle :

| model | temperature_c | pressure_bar | voltage_mean_v | rotation_mean_rpm | pieces_produced | machines |
| --- | --- | --- | --- | --- | --- | --- |
| InduPress-X1 | 52.22 | 199.63 | 230.89 | 1623.35 | 69.0 | 2 |
| InduPress-X2 | 47.83 | 199.91 | 227.22 | 1590.56 | 50.0 | 7 |
| InduPress-X3 | 48.21 | 199.6 | 228.03 | 1576.28 | 49.0 | 3 |
| InduPress-Z1 | 45.98 | 200.14 | 225.78 | 1581.79 | 47.0 | 3 |

**Usage** : décider du niveau de comparaison des seuils (machine ou modèle) ; aucune suppression.

## 3. Valeurs atypiques : MAD vs LOF

**Question** : les méthodes repèrent-elles les mêmes lignes ?

![MAD vs LOF](figures_160836/13_mad_vs_lof.png)

**Lecture** (MACH-03, 8768 lignes complètes) : aucune 8149, MAD seul 407, LOF seul 134, MAD et LOF 78.

Combinaisons de méthodes, toutes machines :

| Methods | Rows | % |
| --- | --- | --- |
| iqr + mad | 1706 | 23.6 |
| lof | 1642 | 22.7 |
| iqr | 1613 | 22.3 |
| mad | 1120 | 15.5 |
| iqr + lof + mad | 560 | 7.7 |
| iqr + lof | 394 | 5.4 |
| iqr + mad + saturation | 86 | 1.2 |
| iqr + lof + mad + saturation | 67 | 0.9 |
| lof + mad | 45 | 0.6 |

**Usage** : le MAD repère une mesure extrême, le LOF une **combinaison** inhabituelle de mesures individuellement normales ; les deux sont complémentaires (Q11).

## 4. Corrélations entre mesures

**Question** : quelles mesures évoluent ensemble ?

![Corrélations](figures_160836/14_correlations.png)

Pearson :

| index | temperature_c | pressure_bar | voltage_mean_v | rotation_mean_rpm | pieces_produced |
| --- | --- | --- | --- | --- | --- |
| temperature_c | 1.0 | 0.45 | 0.63 | 0.65 | 0.35 |
| pressure_bar | 0.45 | 1.0 | 0.24 | 0.37 | 0.3 |
| voltage_mean_v | 0.63 | 0.24 | 1.0 | 0.54 | 0.45 |
| rotation_mean_rpm | 0.65 | 0.37 | 0.54 | 1.0 | 0.61 |
| pieces_produced | 0.35 | 0.3 | 0.45 | 0.61 | 1.0 |

Spearman :

| index | temperature_c | pressure_bar | voltage_mean_v | rotation_mean_rpm | pieces_produced |
| --- | --- | --- | --- | --- | --- |
| temperature_c | 1.0 | 0.64 | 0.62 | 0.69 | 0.36 |
| pressure_bar | 0.64 | 1.0 | 0.32 | 0.55 | 0.38 |
| voltage_mean_v | 0.62 | 0.32 | 1.0 | 0.56 | 0.46 |
| rotation_mean_rpm | 0.69 | 0.55 | 0.56 | 1.0 | 0.65 |
| pieces_produced | 0.36 | 0.38 | 0.46 | 0.65 | 1.0 |

Couples de valeurs présents :

| index | temperature_c | pressure_bar | voltage_mean_v | rotation_mean_rpm | pieces_produced |
| --- | --- | --- | --- | --- | --- |
| temperature_c | 133398 | 132425 | 133398 | 132460 | 133398 |
| pressure_bar | 132425 | 133298 | 133298 | 132350 | 133298 |
| voltage_mean_v | 133398 | 133298 | 134280 | 133332 | 134280 |
| rotation_mean_rpm | 132460 | 132350 | 133332 | 133332 | 133332 |
| pieces_produced | 133398 | 133298 | 134280 | 133332 | 134280 |

**Lecture** : corrélation la plus forte (Pearson) : temperature_c / rotation_mean_rpm = 0.65. Une corrélation n'est pas une causalité.

**Usage** : hypothèses de variables pour le Gold.

## 5. Avant / après

**Question** : le traitement a-t-il changé l'histoire racontée par les données ?

![Avant après](figures_160836/15_avant_apres.png)

| Measure | Layer | Rows | Missing | Mean | P01 | Q1 | Median | Q3 | P99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| temperature_c | Bronze | 134732 | 894 | 48.183 | 37.505 | 44.248 | 48.055 | 52.054 | 59.278 |
| temperature_c | Silver | 133398 | 882 | 48.184 | 37.508 | 44.248 | 48.055 | 52.057 | 59.278 |
| pressure_bar | Bronze | 134631 | 995 | 199.77 | 194.794 | 198.573 | 199.866 | 201.19 | 203.769 |
| pressure_bar | Silver | 133298 | 982 | 199.77 | 194.794 | 198.574 | 199.867 | 201.19 | 203.769 |
| voltage_mean_v | Bronze | 135626 | 0 | 227.631 | 222.8 | 226.03 | 227.42 | 229.15 | 233.24 |
| voltage_mean_v | Silver | 134280 | 0 | 227.63 | 222.8 | 226.03 | 227.42 | 229.15 | 233.24 |
| rotation_mean_rpm | Bronze | 134668 | 958 | 1589.205 | 1487.104 | 1558.994 | 1590.37 | 1620.832 | 1682.69 |
| rotation_mean_rpm | Silver | 133332 | 948 | 1589.213 | 1487.094 | 1559.009 | 1590.378 | 1620.848 | 1682.83 |
| pieces_produced | Bronze | 135626 | 0 | 49.533 | 5.0 | 28.0 | 49.0 | 68.0 | 99.0 |
| pieces_produced | Silver | 134280 | 0 | 49.537 | 5.0 | 28.0 | 49.0 | 68.0 | 99.0 |

**Lecture** : les quantiles Bronze et Silver sont comparés mesure par mesure ; seules les doubles transmissions écartées (Q03 : 1re ligne gardée, ≈ 1 % de la télémétrie) sont absentes du Silver, aucune valeur n'est modifiée ni estimée.

![Écarts des doubles transmissions](figures_160836/16_ecarts_conflits.png)

| Measure | Groups | Median_Gap | Max_Gap | Median_Ratio | Share_Below_0_1_Std |
| --- | --- | --- | --- | --- | --- |
| pieces_produced | 1340 | 0.0 | 0.0 | 0.0 | 100.0 |
| pressure_bar | 1329 | 0.013 | 0.088 | 0.0055 | 100.0 |
| rotation_mean_rpm | 1331 | 0.013 | 0.088 | 0.0003 | 100.0 |
| temperature_c | 1329 | 0.014 | 0.063 | 0.0027 | 100.0 |
| voltage_mean_v | 1340 | 0.014 | 0.064 | 0.0061 | 100.0 |

**Lecture** : taille des écarts entre les lignes d'un même groupe (même machine, même heure), rapportée à la variabilité normale de la mesure — justifie la règle Q03 (doubles transmissions : écarts négligeables, garder la 1re ligne ne change pas l'information).
