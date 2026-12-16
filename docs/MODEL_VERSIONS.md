# Versions du modèle

_Une section par version, la plus récente en premier. Chaque version = un commit Git avec le pointeur `models/*.dvc` + un tag `model-vN` ; les octets (modèle + fiche JSON) sont dans le cache DVC et la réserve `../dvc_gold_store`. Fiches générées par `ml.model_version_doc`._

## MODEL-PATCHCORE-V1 — 16/12/2026 (vision, B6 « pour aller plus loin »)

**Décision** : **méthode retenue** pour détecter les défauts de `metal_nut`. Réglages de l'article, figés avant le
test ; test lu une seule fois (B6-13). Sur le même test et à règle de seuil égale, elle détecte 91 défauts sur 93
contre 1 pour `model-ae-v1`. **Utilisable pour une démonstration** ; avant un usage réel, mesurer les fausses alertes
sur beaucoup plus de pièces saines (22 seulement au test). Rapport : `docs/b6_deep_learning/B6_PATCHCORE.md`, notebook
`IA_B6_PatchCore.ipynb`.

| Élément | Valeur |
|---|---|
| Tag Git | `model-patchcore-v1` |
| Code (commit qui a produit la banque) | `1a3db1f` (B6-12) |
| `models/patchcore_v1/` (DVC md5) | `0d2712cc2702470ad16c6524d3b3064d.dir` ; `bank.pt` md5 `5eb0cf834a0a0a8158edfbde9316822b` |
| Réseau pré-entraîné | WideResNet-50-2, ImageNet (torchvision `IMAGENET1K_V1`, licence BSD-3) ; `models/backbones/` (DVC `models/backbones.dvc`), SHA-256 `95faca4d…` ; 68 883 240 paramètres, **figés** |
| Données | `mvtec-metal-nut-v1` ; banque construite sur les 176 saines d'entraînement (sans augmentation), seuil sur les 44 saines de validation, 115 images de test |
| Méthode | PatchCore (Roth et al., 2022) : caractéristiques `layer2` + `layer3` (voisinage 3 × 3, 1 024 valeurs), 224 × 224 ; 137 984 patchs → coreset 10 % = **13 798** patchs (56,5 Mo) |
| Score | distance de chaque patch à son plus proche voisin dans la banque ; carte agrandie et lissée (sigma 4) ; score d'image = pire patch |
| Seuil de décision | 1,7118 (99e centile des 44 saines de validation) |
| Construction | 3,6 min sur processeur, 1,8 Wh, 0,08 gCO₂eq ; reproductible à l'octet (même md5) |
| Environnement | Python 3.15.2, torch 2.15.0 et torchvision 0.29.2 (CPU), 6 threads, algorithmes déterministes |

| Mesure | Validation (faux défauts, contrôle) | Test (défauts réels) |
|---|---|---|
| AUROC image | 0,994 | **0,998** (IC 90 % 0,994 – 1,00) |
| AUROC pixel | 0,988 | 0,990 |
| Défauts détectés au seuil | — | **91 / 93** |
| Fausses alertes au seuil | — | 1 / 22 |
| AUROC par défaut | rayure 1,00, tache 1,00, déformation 0,98 | `bent` 1,00, `color` 0,996, `flip` 1,00, `scratch` 0,996 |

**Limites connues** : les 3 erreurs du test sont au ras du seuil (une petite tache sombre, une rayure diffuse, une
saine) ; taux de fausses alertes mesuré sur 22 saines seulement ; une seule catégorie testée ; dépend d'un réseau
appris sur ImageNet (usage de recherche) et d'un téléchargement unique ; 195 Mo à déployer (réseau + banque).

**Utilisation** : `bank, card = indusense.vision.patchcore.load("models/patchcore_v1")` ;
`s = patchcore.score(bank, x)` ; alerte si `s["scores"] >= 1.7118`. Images (n, 224, 224, 3) en float32 dans [0, 1],
préparées par `dataset.prepare(img_size=224)`. Le réseau est lu dans `models/backbones/`, sans réseau.

**Retrouver cette version** : `git switch --detach model-patchcore-v1` puis
`uv run dvc pull models/backbones.dvc models/patchcore_v1.dvc`. Régénérer :
`uv run python scripts/run_vision_pipeline.py --method patchcore` (même md5).

## MODEL-AE-V1 — 15/12/2026 (vision, B6)

**Décision** : modèle de **référence pédagogique** de B6 partie 2, choisi en B6-8 sur des faux défauts de validation,
**avant** la lecture du test. **Non utilisable pour trier des pièces** : sur le test, il ne détecte pas les défauts
réels (AUROC image 0,30, sous le hasard). Il est versionné pour que le résultat soit reproductible et vérifiable.
Rapport : `docs/b6_deep_learning/B6_AUTOENCODEUR.md`, notebook `IA_B6_AutoEncodeur.ipynb`.

| Élément | Valeur |
|---|---|
| Tag Git | `model-ae-v1` |
| Code (commit qui a produit le modèle) | `5148b72` (entraînement B6-7) |
| `models/ae_v1/` (DVC md5) | `b280cd056c7ce1816b3f19846205c282.dir` ; `model.pt` md5 `25c76d150b37a122c528529bdc49718a` |
| Données | `mvtec-metal-nut-v1` (MVTec AD `metal_nut`, miroir Hugging Face, révision `8db7371c`) ; 176 saines d'entraînement, 44 de validation, 115 images de test |
| Tâche | détection d'anomalies non supervisée par reconstruction (appris sur des pièces saines seulement) |
| Modèle | auto-encodeur convolutif PyTorch, 3 conv (32, 64, 128 canaux, pas 2) / 3 déconv, sortie sigmoïde ; 186 371 paramètres ; goulot 16 × 16 × 128 (ratio de compression 1,5) |
| Entraînement | perte SSIM, Adam 1e-3, lots de 32, 200 époques (meilleure : 198), augmentation (rotation 0–360°, translation / échelle ± 5 %, luminosité / contraste ± 10 %), graine 0 |
| Score | carte d'erreur MSE ; score d'image = moyenne du 1 % des pixels les plus mal reconstruits |
| Seuil de décision | 0,0210 (99e centile des 44 saines de validation) |
| Environnement | Python 3.15.2, torch 2.15.0 (CPU), 6 threads, algorithmes déterministes |

| Mesure | Validation (faux défauts) | Test (défauts réels) |
|---|---|---|
| AUROC image | 0,798 | **0,300** (IC 90 % 0,183 – 0,431) |
| AUROC pixel | 0,831 | 0,717 |
| Défauts détectés au seuil | 37 / 132 | 1 / 93 |
| Fausses alertes au seuil | 1 / 44 | 1 / 22 |

**Limites connues** : recopie les défauts réels (piège de l'identité ; `flip` 0,12) ; score dominé par la luminosité
et les reflets du métal ; bord de 5 pixels jamais appris (perte SSIM calculée sans les bords) ; faux défauts de
validation trop contrastés, donc choix trompeur (0,80 contre 0,30).

**Utilisation** : `net, card = indusense.vision.train.load("models/ae_v1")` ;
`maps = anomaly.error_map(x, train.reconstruct(net, x), "mse")` ; alerte si `anomaly.image_scores(maps) >= 0.0210`.
Images (n, 128, 128, 3) en float32 dans [0, 1], préparées par `dataset.prepare`.

**Retrouver cette version** : `git switch --detach model-ae-v1` puis `uv run dvc checkout models/ae_v1.dvc` (ou
`uv run dvc pull models/ae_v1.dvc`). Régénérer : `uv run python scripts/run_vision_pipeline.py` (même md5).

## MODEL-V2 — 09/12/2026

**Décision** : **remplace `model-v1` comme modèle de référence** (règle O8 : meilleur en validation croisée et sur la validation, décidé avant le test ; confirmé en tendance sur le test, sans significativité). Logistique optimisée par Optuna (essai 31 sur 200). Rapport : `docs/b5_ml/OPTIMISATION_ML.md`, notebook `IA_ML_Optimisation.ipynb`.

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

**Model card (B8, 16/12/2026)** : [b8_modelcard/MODEL_CARD_MODEL_V2.md](b8_modelcard/MODEL_CARD_MODEL_V2.md), au format Hugging Face (usages, limites, évaluation par arrêt, impact environnemental). Générée par `scripts/build_model_card.py` à partir de la fiche de ce modèle : ne pas la modifier à la main.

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
découpage. Le rapport complet est dans [COMPARAISON_ML.md](b5_ml/COMPARAISON_ML.md).

Sur le test, `model-v1` obtient la meilleure PR-AUC (0,055, contre 0,042 et 0,023) et 10 fois moins de fausses alertes.
**`model-v1` reste donc le modèle de référence.** Aucune nouvelle version n'est produite.

_Mise à jour du même jour : après l'optimisation des hyperparamètres (Optuna), `model-v2` remplace `model-v1`
comme modèle de référence (fiche MODEL-V2 ci-dessus)._
