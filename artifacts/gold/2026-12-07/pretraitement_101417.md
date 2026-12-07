# Gold — Phase 6 : encodage et mise à l'échelle

- ProcessBeginAt: 07/12/2026 10:14:17
- ProcessEndAt: 07/12/2026 10:14:26
- Fitted On: train (2685 lignes) — Output Columns: 141
- Status: **OK**

## 1. Deux niveaux de Gold

| Niveau | Contenu | Pour quoi |
|--------|---------|-----------|
| Canonique | variables **brutes** + label + `split` | relire, auditer, refaire un autre prétraitement |
| Prêt pour le modèle | variables **encodées et mises à l'échelle** avec les réglages du **train**, une table par partie | entraîner directement |

Le document du formateur (§ 8.5) interdit d'ajuster un encodeur ou un scaler sur toutes les données : les statistiques du test fuiraient dans le train. Ici, **`fit` sur le train, `transform` sur les trois parties**.

## 2. Transformations

| Colonnes | Transformation | Appris sur le train |
|----------|----------------|---------------------|
| 112 variables numériques | imputation médiane (sécurité : 0 valeur dans cette version) puis `RobustScaler` : (x − médiane) / IQR | médiane, IQR |
| `machine_code`, `model`, `production_line` | one-hot ; catégorie inconnue → colonnes à 0 | liste des catégories |
| `criticality` | ordinal LOW = 0 < MEDIUM = 1 < HIGH = 2 | non (ordre métier) |
| `never_maintenance`, `never_proactive`, `never_reactive`, `never_incident`, `dow_sin`, `dow_cos` | inchangées (0 / 1 ou [-1 ; 1]) | non |

Pourquoi `RobustScaler` : cohérent avec le Silver (médiane / IQR) et peu sensible aux valeurs atypiques, qui sont conservées (signalées, jamais supprimées). Les modèles à arbres n'en ont pas besoin : ils peuvent utiliser le niveau canonique.

**Rééquilibrage** : aucun dans le Gold. Pour information, rapport négatifs / positifs **du train** : 23.0 (poids de classe possible à l'entraînement).

## 3. Contrôles

| Check | Status | Detail |
| --- | --- | --- |
| Ajusté sur le train uniquement | OK | 2685 lignes train |
| Train transformé : médiane 0 et IQR 1 (variables numériques) | OK | \|médiane\| max 0.00e+00 |
| Mêmes colonnes, même ordre dans les trois parties | OK | 145 colonnes |
| Aucune valeur manquante après transformation | OK | - |
| Aucune colonne d'explication du label | OK | - |
| Catégories inconnues en valid / test (one-hot à 0) | OK | valid 0, test 0 |
| Labels inchangés | OK | - |
| Aucun rééquilibrage dans le Gold (pas de SMOTE) | OK | lignes identiques au split |

## 4. Réglages appris (extrait) — complet dans `preprocessing.json` (phase 7)

| Feature | Median (train) | IQR (train) |
| --- | --- | --- |
| temperature_c_mean_24h | 49.3536 | 3.4252 |
| temperature_c_std_24h | 4.1869 | 1.2739 |
| temperature_c_min_24h | 42.325 | 3.973 |
| temperature_c_max_24h | 56.415 | 3.797 |
| temperature_c_slope_24h | 0.0612 | 0.6279 |
| temperature_c_mean_72h | 49.2435 | 3.2431 |
| temperature_c_std_72h | 4.4284 | 1.1384 |
| temperature_c_min_72h | 41.031 | 3.708 |
| temperature_c_max_72h | 57.388 | 3.163 |
| temperature_c_slope_72h | 0.0072 | 0.0776 |
| temperature_c_mean_7d | 49.1752 | 3.14 |
| temperature_c_std_7d | 4.4693 | 1.205 |

Catégories one-hot : `machine_code` : MACH-01, MACH-02, MACH-03, MACH-04, MACH-05, MACH-06, MACH-07, MACH-08, MACH-09, MACH-10, MACH-11, MACH-12, MACH-13, MACH-14, MACH-15 ; `model` : InduPress-X1, InduPress-X2, InduPress-X3, InduPress-Z1 ; `production_line` : Ligne-A, Ligne-B, Ligne-C

## 5. Décalage dans le temps (médianes après mise à l'échelle)

| Feature | train | valid | test |
| --- | --- | --- | --- |
| atypical_hours_24h | 0.0 | 0.0 | 0.0 |
| temperature_c_max_24h | 0.0 | -0.464 | -0.785 |
| temperature_c_delta_24h_vs_prev7d | 0.0 | -0.269 | 0.014 |
| temperature_c_mean_24h | 0.0 | -0.502 | -0.926 |
| temperature_c_max_72h | 0.0 | -0.557 | -0.96 |
| temperature_c_slope_72h | 0.0 | -0.046 | -0.026 |

![Échelle par partie](figures_101417/G08_echelle_par_partie.png)

## 6. Tables prêtes pour le modèle

| Split | Rows | Columns | Label 1 |
| --- | --- | --- | --- |
| train | 2685 | 145 | 112 |
| valid | 765 | 145 | 21 |
| test | 1590 | 145 | 24 |
