# Formulaire — choix du modèle (B5, maintenance prédictive)

_Projet `indusense` — version du 07/12/2026. Plan : [PLAN_ML.md](PLAN_ML.md). Référence des algorithmes :
[ALGORITHMES_ML.md](ALGORITHMES_ML.md). Consigne : `../b5_maintenance_ml_regression.md`._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf mention « plusieurs choix ».
3. Compléter les `____` si besoin, et la ligne **Commentaire** librement.
4. Quand c'est rempli, demander à Claude de « reporter les réponses du formulaire » : elles seront recopiées dans
   `CHOIX_ML.md` et le plan sera ajusté avant de lancer la phase 0.

Repère : **(recommandé)** = proposition argumentée dans le plan.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 07/12/2026 — réponses reportées dans `PLAN_ML.md` (section « Décisions ») le même jour

---

## A. Données

### M1 — Jeu de données ⭐ prioritaire

La consigne cite le Gold du formateur (Hugging Face, machine × heure, `label_failure_next_24h`, `split_set`). Notre
Gold (gold-v1) est machine × jour, label à 7 jours, split `split`.

- [x] Notre **gold-v1** (suite logique Bronze → Silver → Gold) **(recommandé)**
- [ ] Le Gold du **formateur** (Hugging Face)
- [ ] Les deux : gold-v1 en principal, Gold du formateur en comparaison

Commentaire : ____

### M2 — Horizon de prédiction

gold-v1 ne contient que l'horizon de 7 jours (décision client G-Q1). Un autre horizon demande un gold-v2.

- [x] **7 jours** (gold-v1, tel quel) **(recommandé)**
- [ ] 24 h → produire un gold-v2 avec ce label (grain jour : peu de positifs)
- [ ] Plusieurs horizons (24 h / 72 h / 7 j) → gold-v2
- [ ] `label_failure_next_24h` du Gold du formateur (si M1 l'inclut)

Commentaire : ____

### M3 — Entrée du modèle

La consigne demande un `Pipeline` imputation → standardisation → modèle.

- [x] Gold **canonique** + `Pipeline` complet ajusté sur le train (reprend le `ColumnTransformer` du Gold : médiane,
      mise à l'échelle, one-hot) **(recommandé)**
- [ ] Gold **prêt pour le modèle** (`model/*.parquet`, déjà transformé) + logistique seule
- [ ] Canonique + `Pipeline` minimal de la consigne (`SimpleImputer(median)` → `StandardScaler`, numériques seulement)

**Mise à l'échelle :**

- [x] `RobustScaler` (médiane / IQR, cohérent avec le Gold) **(recommandé)**
- [ ] `StandardScaler` (moyenne / écart-type, lettre de la consigne)

Commentaire : ____

## B. Déséquilibre

### M4 — Compensation du déséquilibre (4,2 % de positifs dans le train)

- [x] `class_weight="balanced"` **(recommandé)**
- [ ] Aucune compensation (le seuil seul corrige)
- [ ] Comparer les deux, puis garder le meilleur en PR-AUC de validation
- [ ] Poids personnalisé : positifs × ____

Commentaire : ____

## C. Modèle

### M5 — Régularisation de la régression logistique

- [x] L2, `C` choisi sur la validation parmi {0,001 ; 0,01 ; 0,1 ; 1 ; 10} **(recommandé)**
- [ ] L2, `C = 1` (valeur par défaut, aucun réglage)
- [ ] L1 (sélection de variables), `C` choisi sur la validation
- [ ] Elastic-net (L1 + L2), `C` et `l1_ratio` choisis sur la validation

Commentaire : ____

### M10 — Modèles de référence à battre (plusieurs choix)

- [x] Toujours 0 (montre le piège de l'accuracy) **(recommandé)**
- [ ] Hasard stratifié **(recommandé)**
- [ ] Règle métier simple : alerte si la dernière maintenance réactive date de moins de ____ jours **(recommandé)**
- [ ] Aucun

Commentaire : ____

### M11 — XGBoost (`scale_pos_weight`) cité dans la consigne

- [x] Non, régression logistique seule dans B5 ; XGBoost en B7 (optimisation) **(recommandé)**
- [ ] Oui, en comparaison dès B5 (ajoute la dépendance `xgboost`)

Commentaire : ____

## D. Évaluation

### M6 — Métrique principale (choix du modèle et de `C`)

- [x] **PR-AUC** (`average_precision_score`), adaptée aux classes rares **(recommandé)**
- [ ] ROC-AUC
- [ ] F2 au seuil choisi (rappel favorisé)
- [ ] Rappel à précision minimale de ____ %

Commentaire : ____

### M7 — Choix du seuil de décision (sur la validation)

Un faux négatif est une panne non anticipée ; un faux positif est une inspection inutile.

- [x] Seuil qui maximise le **F2** (le rappel pèse deux fois plus) **(recommandé)**
- [ ] Seuil qui maximise le F1 (équilibre)
- [ ] Rappel minimal visé : ____ % (seuil le plus haut qui l'atteint)
- [ ] Budget d'alertes : au plus ____ alertes par semaine pour le parc
- [ ] 0,5 (valeur par défaut, déconseillé avec des poids équilibrés)

**Coût relatif d'un faux négatif par rapport à un faux positif (si connu) :** ____ fois

Commentaire : ____

### M8 — Unité d'évaluation

- [x] Par ligne (machine × jour) **et par arrêt** (arrêt détecté = au moins une alerte dans les 7 jours qui le
      précèdent ; délai d'anticipation) **(recommandé)**
- [ ] Par ligne uniquement (lettre de la consigne)

Commentaire : ____

### M9 — Usage du test et modèle final

- [x] Modèle ajusté sur le **train seul** ; validation pour `C` et le seuil ; test évalué **une seule fois**
      **(recommandé)**
- [ ] Après réglage, réajuster sur train + valid, puis évaluer une fois sur le test (plus de données, mais seuil moins
      bien calibré)

**Incertitude (5 arrêts dans le test) :**

- [x] Donner les métriques avec un intervalle bootstrap par arrêt **(recommandé)**
- [ ] Valeurs ponctuelles seulement

Commentaire : ____

## E. Livraison

### M12 — Sauvegarde du modèle

- [x] `models/logreg_v1.joblib` + fiche JSON, versionnés avec **DVC**, tag `model-v1` **(recommandé)**
- [ ] Fichier local non versionné
- [ ] Pas de sauvegarde (notebook seulement)

Commentaire : ____

### M13 — Livrables attendus (plusieurs choix)

- [x] Notebook `IA_ML.ipynb` **(recommandé)**
- [ ] Rapports datés `artifacts/ml/` (métriques, courbe PR, matrice de confusion) **(recommandé)**
- [ ] `docs/METHODO_ML.md` + `docs/CHOIX_ML.md` **(recommandé)**
- [ ] Tests `tests/test_ml.py` **(recommandé)**
- [ ] Autre : ____

Commentaire : ____

---

## F. Ajouts après la phase 3 (08/12/2026)

_Réponses reportées dans `PLAN_ML.md` (section « Décisions ») le 08/12/2026 : M14 retrait du one-hot machine,
M15 toutes les variables gardées._

Constat de la phase 3 (`PLAN_ML.md`) : avec `C = 1`, le modèle **sur-apprend**.

| Partie | PR-AUC | Plancher | ROC-AUC |
|---|---|---|---|
| Train | 0,635 | 0,042 | 0,98 |
| Valid | 0,027 | 0,028 | 0,47 |

Les coefficients les plus forts sont des **machines** : MACH-02 et MACH-03 n'ont aucun arrêt dans le train et sont
jugées « sûres », alors que 2 des 3 arrêts de validation les touchent.

### M14 — Place de la machine parmi les variables ⭐ prioritaire

- [x] **Retirer le one-hot machine** ; garder modèle, ligne et criticité (caractéristiques partagées entre machines)
      et l'historique propre à chaque machine (incidents, maintenances, jours depuis la dernière réactive)
      **(recommandé)**
- [ ] Garder le one-hot machine (tel que le Gold) et compter sur la régularisation (`C`)
- [ ] Comparer les deux en phase 4, puis garder le meilleur en PR-AUC de validation (avec seulement 3 arrêts, le
      choix sera fragile)

Commentaire : ____

### M15 — Variables sensibles à la saison (température en niveau absolu)

La validation (décembre-janvier) est plus froide que le train (juin-décembre). Les niveaux absolus de température
se décalent, alors que les variations (pente, écart à la semaine précédente, écart-type) restent comparables.

- [x] Garder toutes les variables et laisser la régularisation trier ; analyser le décalage en phase 6
      **(recommandé pour B5)**
- [ ] Retirer les niveaux absolus de température (moyenne, min, max) ; garder les variations
- [ ] Reporter à B7 (optimisation) : variables relatives à la machine ou à la saison dans un gold-v2

Commentaire : ____

