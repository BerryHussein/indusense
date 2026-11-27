# Silver — Phase 4 : graphiques

> Lecture seule des tables `silver.*`. Pour chaque graphique : la question posée (guide, §4), la lecture et l'usage. Les graphiques des absences et de la complétude sont ceux de la phase 1 (`reception_*.md`).

- Silver RunId: 20261127_170333
- ProcessBeginAt: 27/11/2026 17:11:45
- ProcessEndAt: 27/11/2026 17:12:07
- Machine de focus : **MACH-03** (la plus signalée) ; incident de focus : **INC-000949**

## 1. Courbes dans le temps, avec incidents et maintenances

**Question** : le pic est-il isolé ? Suit-il un changement connu ?

![Courbes](figures_171145/09_courbes_annee.png)

**Lecture** : MACH-03 — 373 jours, 200 incidents dont 34 de sévérité ≥ 4, 7 maintenances, 857 heures atypiques (maximum 24 le 27/05/2026).

![Zoom](figures_171145/10_zoom_incident.png)

**Lecture** : incident INC-000949 (sévérité 4, 12/03/2026 01:51), précédé de 22 heures atypiques dans les 24 h ; méthodes dans la fenêtre : iqr 51, mad 44, lof 18 ; 8 incident(s) déclarés dans la fenêtre.

**Usage** : séparer erreur probable et phénomène métier ; proposer des fenêtres de mesures antérieures à l'incident pour le Gold.

## 2. Boîtes à moustaches et histogrammes par groupe comparable

**Question** : comparons-nous des choses de même nature ?

![Boîtes](figures_171145/11_boites_par_modele.png)

![Histogrammes](figures_171145/12_histogrammes_par_modele.png)

Médianes par modèle :

| model | temperature_c | pressure_bar | voltage_mean_v | rotation_mean_rpm | pieces_produced | machines |
| --- | --- | --- | --- | --- | --- | --- |
| InduPress-X1 | 52.22 | 199.63 | 230.89 | 1623.45 | 69.0 | 2 |
| InduPress-X2 | 47.83 | 199.91 | 227.22 | 1590.57 | 50.0 | 7 |
| InduPress-X3 | 48.2 | 199.6 | 228.02 | 1576.28 | 49.0 | 3 |
| InduPress-Z1 | 45.98 | 200.14 | 225.78 | 1581.79 | 47.0 | 3 |

**Usage** : décider du niveau de comparaison des seuils (machine ou modèle) ; aucune suppression.

## 3. Valeurs atypiques : MAD vs LOF

**Question** : les méthodes repèrent-elles les mêmes lignes ?

![MAD vs LOF](figures_171145/13_mad_vs_lof.png)

**Lecture** (MACH-03, 8668 lignes complètes) : aucune 8053, MAD seul 403, LOF seul 133, MAD et LOF 79.

Combinaisons de méthodes, toutes machines :

| Methods | Rows | % |
| --- | --- | --- |
| iqr + mad | 1678 | 23.1 |
| lof | 1627 | 22.4 |
| iqr | 1594 | 22.0 |
| mad | 1192 | 16.4 |
| iqr + lof + mad | 548 | 7.5 |
| iqr + lof | 389 | 5.4 |
| iqr + mad + saturation | 96 | 1.3 |
| iqr + lof + mad + saturation | 87 | 1.2 |
| lof + mad | 49 | 0.7 |

**Usage** : le MAD repère une mesure extrême, le LOF une **combinaison** inhabituelle de mesures individuellement normales ; les deux sont complémentaires (Q11).

## 4. Corrélations entre mesures

**Question** : quelles mesures évoluent ensemble ?

![Corrélations](figures_171145/14_correlations.png)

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
| temperature_c | 132069 | 131108 | 132069 | 131140 | 132069 |
| pressure_bar | 131108 | 131970 | 131970 | 131031 | 131970 |
| voltage_mean_v | 132069 | 131970 | 132940 | 132001 | 132940 |
| rotation_mean_rpm | 131140 | 131031 | 132001 | 132001 | 132001 |
| pieces_produced | 132069 | 131970 | 132940 | 132001 | 132940 |

**Lecture** : corrélation la plus forte (Pearson) : temperature_c / rotation_mean_rpm = 0.65. Une corrélation n'est pas une causalité.

**Usage** : hypothèses de variables pour le Gold.

## 5. Avant / après

**Question** : le traitement a-t-il changé l'histoire racontée par les données ?

![Avant après](figures_171145/15_avant_apres.png)

| Measure | Layer | Rows | Missing | Mean | P01 | Q1 | Median | Q3 | P99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| temperature_c | Bronze | 134732 | 894 | 48.183 | 37.505 | 44.248 | 48.055 | 52.054 | 59.278 |
| temperature_c | Silver | 132069 | 871 | 48.185 | 37.51 | 44.248 | 48.052 | 52.058 | 59.274 |
| pressure_bar | Bronze | 134631 | 995 | 199.77 | 194.794 | 198.573 | 199.866 | 201.19 | 203.769 |
| pressure_bar | Silver | 131970 | 970 | 199.77 | 194.794 | 198.574 | 199.868 | 201.191 | 203.769 |
| voltage_mean_v | Bronze | 135626 | 0 | 227.631 | 222.8 | 226.03 | 227.42 | 229.15 | 233.24 |
| voltage_mean_v | Silver | 132940 | 0 | 227.63 | 222.8 | 226.03 | 227.42 | 229.15 | 233.24 |
| rotation_mean_rpm | Bronze | 134668 | 958 | 1589.205 | 1487.104 | 1558.994 | 1590.37 | 1620.832 | 1682.69 |
| rotation_mean_rpm | Silver | 132001 | 939 | 1589.22 | 1487.081 | 1559.026 | 1590.394 | 1620.86 | 1682.867 |
| pieces_produced | Bronze | 135626 | 0 | 49.533 | 5.0 | 28.0 | 49.0 | 68.0 | 99.0 |
| pieces_produced | Silver | 132940 | 0 | 49.541 | 5.0 | 28.0 | 49.0 | 68.0 | 99.0 |

**Lecture** : les quantiles Bronze et Silver sont comparés mesure par mesure ; seules les lignes en conflit (2 % de la télémétrie) sont absentes du Silver, aucune valeur n'est modifiée ni estimée.

![Écarts des conflits](figures_171145/16_ecarts_conflits.png)

| Measure | Groups | Median_Gap | Max_Gap | Median_Ratio | Share_Below_0_1_Std |
| --- | --- | --- | --- | --- | --- |
| pieces_produced | 1340 | 0.0 | 0.0 | 0.0 | 100.0 |
| pressure_bar | 1329 | 0.013 | 0.088 | 0.0055 | 100.0 |
| rotation_mean_rpm | 1331 | 0.013 | 0.088 | 0.0003 | 100.0 |
| temperature_c | 1329 | 0.014 | 0.063 | 0.0027 | 100.0 |
| voltage_mean_v | 1340 | 0.014 | 0.064 | 0.0061 | 100.0 |

**Lecture** : taille des écarts entre les lignes d'un même groupe en conflit, rapportée à la variabilité normale de la mesure — élément de réponse pour Q03.
