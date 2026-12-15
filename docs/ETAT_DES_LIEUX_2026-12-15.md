# État des lieux — travail du 15/12/2026

_Projet indusense — point arrêté le 15/12/2026, fin de journée. Modules traités : **B6 (partie 1) — préparation des
données images** (consigne `b6_deep_learning_donnees.md`) et **B6 (partie 2) — auto-encodeur et détection
d'anomalies** (consigne `b6_deep_learning_auto_encodeur.md`, section 10)._

## En bref

| Phase | Contenu | Statut | Commit |
|---|---|---|---|
| Plan, formulaire, B6-0 | Plan d'action, 12 questions, groupe de dépendances `dl`, sorties réseau cachées coupées | ✅ | `ee60e43` |
| B6-1 | Téléchargement de MVTec AD `metal_nut` (révision figée, manifeste md5, DVC) | ✅ | `35b1542` |
| B6-2 | Chargement, normalisation, split, géométrie des pièces | ✅ | `fcd3791` |
| B6-3 | Augmentation Albumentations des saines d'entraînement | ✅ | `d7e7f0f` |
| B6-4 | Synthèse, README, livraison | ✅ | `0aefd9f` |

- **Travail séparé du reste**, comme demandé : nouvelle branche, nouveau jeu de données (des images), nouveau
  notebook, code isolé dans `src/indusense/vision/`.
- **Branche** `feature/b6-vision-donnees`, créée depuis `feature/b7-optimisation-explicabilite`, **poussée** et à
  jour (dernier commit `eaa374d`). **Tag** `mvtec-metal-nut-v1` poussé.
- **Tests** : **86 OK** (`uv run pytest -q`), contre 75 le 14/12.
- **Notebook** `IA_B6_Vision_Donnees.ipynb` : parties 1 et 2, 26 cellules, exécuté sans erreur en 24 s.
- **Les 4 livrables de la consigne sont faits** (voir section 6).

> **Partie 2 en une phrase** : la chaîne auto-encodeur est complète, reproductible et versionnée, mais le modèle
> **ne détecte pas les défauts réels** (AUROC image 0,30 sur le test, sous le hasard). Voir section 10.

Problème posé : repérer les défauts visuels des pièces sans défauts annotés. On prépare les images pour un
auto-encodeur (partie 2) qui n'apprendra que des pièces saines.

---

## 1. Cadrage (plan, formulaire, B6-0)

- **Livrables** : plan [docs/PLAN_B6.md](PLAN_B6.md), formulaire [docs/FORMULAIRE_B6.md](FORMULAIRE_B6.md) (Q1 à
  Q12, toutes les recommandations retenues).
- **Décisions principales** :
  - images en 128 × 128 ;
  - 20 % des saines réservées à la validation ;
  - images versionnées avec DVC ;
  - partie 2 en **PyTorch**, car TensorFlow n'existe pas pour Python 3.15.
- **Environnement** : nouveau groupe de dépendances `dl`. Python 3.15 sous Windows, sans compilateur C++, impose deux
  écarts :
  - albumentations **1.4.18** au lieu de la 2.x : les versions récentes dépendent de paquets sans version
    précompilée ;
  - scikit-image **0.27.0rc1** : seule version précompilée.
  - Aucune version déjà installée n'a changé (verrou comparé paquet par paquet).
- **Sorties réseau cachées coupées** : albumentations contactait `pypi.org` à chaque import. Cette vérification et la
  télémétrie Hugging Face sont coupées dans `indusense.vision` ; un test le vérifie.

## 2. Données (B6-1)

- **Source** : MVTec AD, catégorie `metal_nut`, miroir Hugging Face `MSherbinii/mvtec-ad-metal-nut`, à une
  **révision figée** (`8db7371c…`).
- **Taille** : 166 Mo, et non ~90 Mo comme l'annonce la consigne.
- **Contenu** :

| Ensemble | Images |
|---|---|
| Saines d'entraînement | 220 |
| Saines de test | 22 |
| Défauts de test | 93 : `bent` 25, `color` 22, `flip` 23, `scratch` 23 |
| Masques des défauts | 93 |

- **Intégrité** : manifeste md5 de 428 fichiers dans Git ; `scripts/download_data.py --mvtec` ne retélécharge rien
  si tout est conforme ; `--check` vérifie sans réseau.
- **Versionnement** : `data/mvtec/metal_nut.dvc` dans Git, octets dans la réserve DVC locale, tag
  `mvtec-metal-nut-v1`.
- **Licence** : la page du miroir indique « MIT », mais les fichiers livrés sont ceux de MVTec, sous **CC BY-NC-SA
  4.0** (usage non commercial). Fiche : [docs/DONNEES_MVTEC.md](DONNEES_MVTEC.md).

## 3. Préparation (B6-2, étape 1 de la consigne)

- **Chargement** : images redimensionnées en 128 × 128, valeurs en [0, 1] ; masques binaires {0, 1}. 8 contrôles OK.
  Le plus petit défaut garde 71 pixels : les rayures restent visibles.
- **Split** : 176 train / 44 validation / 115 test. La validation ne contient que des saines : elle servira à régler
  le seuil d'alerte en partie 2.
- **Géométrie des pièces mesurée** :
  - les écrous sont centrés à ± 3,5 % près ;
  - l'écrou est presque **symétrique au quart de tour** ;
  - les orientations sont **uniformes** : les écrous sont photographiés dans tous les sens ;
  - le défaut `flip` est l'**image miroir** de la pièce saine.
- **Conséquence** : la rotation légère prévue (± 10°) ne couvrait pas la réalité. **Décision révisée par
  l'utilisateur : rotation de 0 à 360°.**

## 4. Augmentation (B6-3, étape 2 de la consigne)

Appliquée **uniquement aux saines d'entraînement**, reproductible avec une graine ; 6 contrôles OK.

| Transformation | Décision | Raison |
|---|---|---|
| Rotation 0 à 360° | retenue | orientations uniformes dans les vraies photos |
| Translation ± 5 %, échelle ± 5 % | retenues | variations de cadrage réelles et faibles |
| Luminosité / contraste ± 10 % | retenues | petites variations d'éclairage |
| Retournements | écartés | fabriquent le défaut `flip` |
| Teinte / saturation | écartées | imitent le défaut `color` |
| Flou, bruit | écartés | masquent les rayures (`scratch`) |
| Découpe | écartée | imite un manque de matière |

- **Vérification** : sur les images augmentées, les orientations restent uniformes. Les pièces sont un peu plus
  décentrées que dans les vraies photos (± 6 à 8 % contre ± 3,5 %), sans ressembler à un défaut.
- **Point de réflexion (objet contre texture)** : sur un objet orienté, un miroir crée une pièce impossible ; sur une
  texture, retournements et rotations sont sans danger. Le « normal » se vérifie sur les données : la rotation forte,
  écartée par intuition, s'est révélée réaliste une fois mesurée.

## 5. Livraison (B6-4)

- Synthèse [docs/B6_DONNEES.md](B6_DONNEES.md), avec le paragraphe de justification demandé.
- README : arborescence complétée, section « B6 (partie 1) ».
- Le script `scripts/run_vision_pipeline.py` s'arrête toujours proprement. Il indique maintenant que les données et
  l'augmentation sont prêtes et que seuls l'auto-encodeur et l'entraînement manquent.

## 6. Livrables de la consigne

| Livrable | Où |
|---|---|
| Notebook couvrant les étapes 1 et 2 | `IA_B6_Vision_Donnees.ipynb` |
| Figure des saines et des défauts | `reports/vision/figures/b6_saines_defauts.png` |
| Figure de l'original et des versions augmentées | `reports/vision/figures/b6_augmentations.png` |
| Paragraphe de justification des transformations | [docs/B6_DONNEES.md](B6_DONNEES.md), section 2 (aussi dans le notebook) |

Figures en plus : `b6_geometrie.png` (cadrage et orientations) et `b6_transformations_ecartees.png` (chaque
transformation écartée à côté du défaut qu'elle imite).

## 7. Où se trouvent les données et les résultats

| Emplacement | Contenu | Dans Git ? |
|---|---|---|
| `data/mvtec/metal_nut/` | images et masques MVTec AD | non (DVC, pointeur `metal_nut.dvc` dans Git) |
| `data/manifests/mvtec_metal_nut.csv` | manifeste md5 des 428 fichiers | oui |
| `reports/vision/figures/` | les 4 figures de B6 | oui |
| `src/indusense/vision/` | `dataset.py`, `augment.py`, `figures.py`, `model.py`, `train.py`, `anomaly.py`, `synthetic.py` | oui |

Pour la partie 2, voir la section 10.

## 8. État de Git

| Branche | Créée depuis | Sur GitHub |
|---|---|---|
| `feature/b6-auto-encodeur` | `feature/b6-vision-donnees` | **à jour** (`d633186`) |
| `feature/b6-vision-donnees` | `feature/b7-optimisation-explicabilite` | **à jour** (`eaa374d`) |
| `feature/b7-optimisation-explicabilite` | `feature/ml-optimisation` | à jour (`6134576`) |

- Lien pour le formateur : https://github.com/BerryHussein/indusense/tree/feature/b6-vision-donnees
- Lien pour la partie 2 : https://github.com/BerryHussein/indusense/tree/feature/b6-auto-encodeur
- Tags : `gold-v1`, `model-v1`, `model-v2`, **`mvtec-metal-nut-v1`** (nouveau, poussé) et
  **`model-ae-v1`** (nouveau, poussé).
- Aucune PR ouverte : elles attendent la validation du formateur.

## 9. Reste à faire

1. **B6 partie 2 faite et poussée** (section 10) : PR après validation du formateur.
   Si la détection doit fonctionner : essayer PatchCore / PaDiM (nécessite un modèle pré-entraîné, donc un accord
   pour le téléchargement).
2. Après validation du formateur : ouvrir les PR de B6, de B7 et des branches précédentes.
3. Toujours en attente du 14/12 : confirmer la décision SHAP (garder `model-v2`, puis gold-v2) ; B8 (note
   d'arbitrage et model card).

---

## 10. B6 (partie 2) — auto-encodeur et détection d'anomalies

| Phase | Contenu | Statut | Commit |
|---|---|---|---|
| Plan, formulaire | Plan `docs/PLAN_B6_AE.md`, Q13 à Q26 (toutes les recommandations) | ✅ | `c95b844` |
| B6-5 | PyTorch 2.15 CPU, reproductibilité, aucune sortie réseau | ✅ | `3e12e99` |
| B6-6 | Auto-encodeur 3 conv / 3 déconv, `summary`, SSIM | ✅ | `033b9ca` |
| B6-7 | 4 variantes (2 goulots × MSE / SSIM), 200 époques, MLflow, CodeCarbon | ✅ | `5148b72` |
| B6-8 | Faux défauts de validation, seuil, choix figé avant le test | ✅ | `fd7dcef` |
| B6-9 | Test lu une fois, heatmaps, AUROC, analyse critique | ✅ | `9d53f21` |
| B6-10 | Pipeline DL idempotent, DVC `model-ae-v1`, synthèse, README | ✅ | ce commit |

- **Branche** `feature/b6-auto-encodeur`, créée depuis `feature/b6-vision-donnees`, **poussée** avec le tag `model-ae-v1`.
- **Notebook** `IA_B6_AutoEncodeur.ipynb` : 52 cellules, exécuté sans erreur. **Tests : 105 OK.**
- **Modèles** : A (filtres 32/64/128, 186 371 paramètres, ratio 1,5) et B (32/64/8, 48 011 paramètres, ratio 24).
  Entraînement : 29 min en tout sur CPU, 0,65 gCO₂eq.
- **Choix avant le test** (faux défauts dessinés sur les 44 saines de validation) : A entraîné en SSIM, noté en carte
  MSE, AUROC validation 0,798 ; seuil 0,0210 (99ᵉ centile des saines de validation).
- **Test (lu une fois)** : AUROC image **0,300** (IC 90 % 0,18 – 0,43), AUROC pixel 0,717 ; matrice
  [[21, 1], [92, 1]] : 1 défaut détecté sur 93.
- **Pourquoi** : le modèle recopie aussi les défauts (piège de l'identité), le score suit la luminosité des pièces,
  et les faux défauts de validation, trop contrastés, ont trompé le choix. Pistes : PatchCore / PaDiM, score limité à
  la pièce, normalisation de luminosité, validation sur de vrais défauts réservés.
- **Industrialisation** : `uv run python scripts/run_vision_pipeline.py` refait tout et redonne les mêmes poids
  (md5 `25c76d15…`) ; `models/ae_v1` en DVC avec une fiche « NON utilisable » ; tag `model-ae-v1` poussé.
- Synthèse : [docs/B6_AUTOENCODEUR.md](B6_AUTOENCODEUR.md) ; version : [docs/MODEL_VERSIONS.md](MODEL_VERSIONS.md).
