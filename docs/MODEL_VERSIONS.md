# Versions du modèle

_Une section par version, la plus récente en premier. Chaque version = un commit Git avec le pointeur `models/*.dvc` + un tag `model-vN` ; les octets (modèle + fiche JSON) sont dans le cache DVC et la réserve `../dvc_gold_store`. Fiches générées par `ml.model_version_doc`._

## MODEL-V2 — 09/12/2026

**Décision** : **remplace `model-v1` comme modèle de référence** (règle O8 : meilleur en validation croisée et sur la validation, décidé avant le test ; confirmé en tendance sur le test, sans significativité). Logistique optimisée par Optuna (essai 31 sur 200). Rapport : `docs/OPTIMISATION_ML.md`, notebook `IA_ML_Optimisation.ipynb`.

| Élément | Valeur |
|---|---|
| Tag Git | `model-v2` |
| Code (commit qui a produit le modèle) | `baf7bda` |
| `models/logreg_v2/` (DVC md5) | `afdca506e25e85b7dc706d4e2a5d9f9b.dir` |
| Gold d'entraînement | `gold-v1` (md5 `d415e3c38428b7ccffa3806276a068a4`) |
| Tâche | classification binaire : arrêt non planifié dans les 7 jours, une prédiction par machine et par jour (t = 00:00 UTC du lendemain) |
| Modèle | régression logistique elastic net (`l1_ratio` = 0.0100, solveur `saga`), `C` = 0.014785195463659837, `class_weight` = `{'0': 1.0, '1': 1.8354087831446961}`, sans one-hot machine |
| Entrées | 122 colonnes du Gold canonique → 126 après prétraitement (appris sur 2685 lignes de train, 112 positives) |
| Seuil de décision | 0,1950 (F2 maximal sur la validation (M7), à égalité le seuil le plus haut) |
| Environnement | Python 3.15.2, scikit-learn 1.9.1 |

| Mesure | Validation | Test |
|---|---|---|
| PR-AUC (IC 90 %) | 0,105 (0,050 – 0,176) | 0,072 (0,033 – 0,137) |
| Plancher (taux de positifs) | 0,027 | 0,015 |
| ROC-AUC | 0,53 | 0,80 |
| Précision / rappel (lignes) | 0,139 / 0,238 | 0,078 / 0,250 |
| Arrêts annoncés | 3 / 3 | 3 / 5 |
| Anticipation médiane | 1,5 j | 4,4 j |
| Fausses alertes par semaine (parc) | 4,3 | 4,7 |

**Limites connues** : 24 arrêts au total (16 / 3 / 5) : larges intervalles ; gain sur model-v1 non significatif (bootstrap apparié sur le test : +0,018, IC 90 % −0,004 ; +0,051), mais de même sens en validation croisée, en validation et sur le test ; réglage retenu = pic isolé de la recherche (écart-type entre plis 0,029) ; alertes souvent fondées sur des incidents déjà survenus ; probabilités non calibrées ; 2 arrêts du test tronqués par la limite de maturité.

**Utilisation** : proba = model.predict_proba(X)[:, 1] ; alerte si proba >= decision_threshold. X = colonnes input_columns du Gold canonique (lignes usable). Score non calibré (poids des arrêts 1,8) : ce n'est pas une probabilité réelle de panne. joblib = pickle : ne charger que des fichiers de confiance.

**Retrouver cette version** : `git switch --detach model-v2` puis `uv run dvc checkout` (ou `uv run dvc pull` si le cache est vide) ; `joblib.load("models/logreg_v2/model.joblib")`.

## MODEL-V1 — 08/12/2026

**Décision** : premier modèle (B5) : régression logistique pondérée, sans one-hot machine, C et seuil réglés sur la validation, test évalué une seule fois ; contrôles des phases 1 à 7 OK.

| Élément | Valeur |
|---|---|
| Tag Git | `model-v1` |
| Code (commit qui a produit le modèle) | `94b8243` |
| `models/logreg_v1/` (DVC md5) | `14d00df5d13cde42fb2cfefeca8740ff.dir` |
| Gold d'entraînement | `gold-v1` (md5 `d415e3c38428b7ccffa3806276a068a4`) |
| Tâche | classification binaire : arrêt non planifié dans les 7 jours, une prédiction par machine et par jour (t = 00:00 UTC du lendemain) |
| Modèle | régression logistique L2, `C` = 0.001, `class_weight` = `balanced`, sans one-hot machine |
| Entrées | 122 colonnes du Gold canonique → 126 après prétraitement (appris sur 2685 lignes de train, 112 positives) |
| Seuil de décision | 0,5957 (F2 maximal sur la validation (M7), à égalité le seuil le plus haut) |
| Environnement | Python 3.15.2, scikit-learn 1.9.1 |

| Mesure | Validation | Test |
|---|---|---|
| PR-AUC (IC 90 %) | 0,095 (0,038 – 0,166) | 0,055 (0,025 – 0,113) |
| Plancher (taux de positifs) | 0,028 | 0,015 |
| ROC-AUC | 0,52 | 0,79 |
| Précision / rappel (lignes) | 0,119 / 0,238 | 0,064 / 0,292 |
| Arrêts annoncés | 3 / 3 | 3 / 5 |
| Anticipation médiane | 1,5 j | 5,4 j |
| Fausses alertes par semaine (parc) | 5,1 | 6,7 |

**Limites connues** : 24 arrêts au total (16 / 3 / 5) : larges intervalles ; alertes souvent fondées sur des incidents déjà survenus ; probabilités non calibrées ; C en bord de grille ; 2 arrêts du test tronqués par la limite de maturité.

**Utilisation** : proba = model.predict_proba(X)[:, 1] ; alerte si proba >= decision_threshold. X = colonnes input_columns du Gold canonique (lignes usable). Score non calibré (class_weight balanced) : ce n'est pas une probabilité réelle de panne. joblib = pickle : ne charger que des fichiers de confiance.

**Retrouver cette version** : `git switch --detach model-v1` puis `uv run dvc checkout` (ou `uv run dvc pull` si le cache est vide) ; `joblib.load("models/logreg_v1/model.joblib")`.

## Comparaison avec d'autres modèles (09/12/2026)

`model-v1` a été comparé à une forêt aléatoire et à un gradient boosting : mêmes données, même préprocesseur, même
découpage. Le rapport complet est dans [COMPARAISON_ML.md](COMPARAISON_ML.md).

Sur le test, `model-v1` obtient la meilleure PR-AUC (0,055, contre 0,042 et 0,023) et 10 fois moins de fausses alertes.
**`model-v1` reste donc le modèle de référence.** Aucune nouvelle version n'est produite.

_Mise à jour du même jour : après l'optimisation des hyperparamètres (Optuna), `model-v2` remplace `model-v1`
comme modèle de référence (fiche MODEL-V2 ci-dessus)._
