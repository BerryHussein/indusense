# État des lieux — travail du 15/12/2026

_Projet indusense — point arrêté le 15/12/2026, fin de journée. Module traité : **B6 — deep learning sur images**,
en deux parties :_
- _partie 1, préparation des données images (consigne `b6_deep_learning_donnees.md`) ;_
- _partie 2, auto-encodeur et détection d'anomalies (consigne `b6_deep_learning_auto_encodeur.md`)._

## En bref

- **Les deux parties de B6 sont faites, commitées et poussées.** Tous les livrables des deux consignes sont produits
  (sections 5 et 10).
- **Résultat principal** : la chaîne auto-encodeur est complète, reproductible et versionnée, mais le modèle **ne
  détecte pas les défauts réels**. Son AUROC image est de 0,30 sur le test, sous le hasard. L'échec est expliqué dans
  l'analyse critique (section 9).
- **Tests** : **105 OK** (`uv run pytest -q`), contre 75 le 14/12.
- **Notebooks** exécutés sans erreur : `IA_B6_Vision_Donnees.ipynb` (26 cellules) et `IA_B6_AutoEncodeur.ipynb`
  (52 cellules).
- **Travail séparé du reste**, comme demandé : branches dédiées, nouveau jeu de données (des images), nouveaux
  notebooks, code isolé dans `src/indusense/vision/`.

| Partie | Phase | Contenu | Commit |
|---|---|---|---|
| 1 | Plan, formulaire, B6-0 | 12 questions, groupe de dépendances `dl`, sorties réseau cachées coupées | `ee60e43` |
| 1 | B6-1 | Téléchargement de MVTec AD `metal_nut` (révision figée, manifeste md5, DVC) | `35b1542` |
| 1 | B6-2 | Chargement, normalisation, split, géométrie des pièces | `fcd3791` |
| 1 | B6-3 | Augmentation Albumentations des saines d'entraînement | `d7e7f0f` |
| 1 | B6-4 | Synthèse, README, livraison | `0aefd9f` |
| 2 | Plan, formulaire | 14 questions (Q13 à Q26) | `c95b844` |
| 2 | B6-5 | PyTorch 2.15 CPU, reproductibilité, aucune sortie réseau | `3e12e99` |
| 2 | B6-6 | Auto-encodeur 3 conv / 3 déconv, `summary`, SSIM | `033b9ca` |
| 2 | B6-7 | 4 variantes entraînées (2 goulots × MSE / SSIM), 200 époques, MLflow, CodeCarbon | `5148b72` |
| 2 | B6-8 | Faux défauts de validation, seuil, choix figé avant le test | `fd7dcef` |
| 2 | B6-9 | Test lu une fois, heatmaps, AUROC, analyse critique | `9d53f21` |
| 2 | B6-10 | Pipeline DL idempotent, modèle versionné (`model-ae-v1`), synthèse | `d633186` |

Toutes les phases sont terminées (✅).

Problème posé : repérer les défauts visuels de pièces métalliques sans exemples de défauts annotés. Un auto-encodeur
n'apprend que des pièces saines ; ce qu'il reconstruit mal est suspect.

---

# Partie 1 — Préparation des données

## 1. Cadrage (plan, formulaire, B6-0)

- **Livrables** : plan [docs/b6_deep_learning/PLAN_B6.md](../b6_deep_learning/PLAN_B6.md), formulaire [docs/b6_deep_learning/FORMULAIRE_B6.md](../b6_deep_learning/FORMULAIRE_B6.md) (Q1 à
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

  Aucune version déjà installée n'a changé (verrou comparé paquet par paquet).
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
  4.0** (usage non commercial). Fiche : [docs/b6_deep_learning/DONNEES_MVTEC.md](../b6_deep_learning/DONNEES_MVTEC.md).

## 3. Préparation (B6-2)

- **Chargement** : images redimensionnées en 128 × 128, valeurs en [0, 1] ; masques binaires {0, 1}. 8 contrôles OK.
  Le plus petit défaut garde 71 pixels : les rayures restent visibles.
- **Split** : 176 train / 44 validation / 115 test. La validation ne contient que des saines : elle sert à régler le
  seuil d'alerte.
- **Géométrie des pièces mesurée** :
  - les écrous sont centrés à ± 3,5 % près ;
  - l'écrou est presque **symétrique au quart de tour** ;
  - les orientations sont **uniformes** : les écrous sont photographiés dans tous les sens ;
  - le défaut `flip` est l'**image miroir** de la pièce saine.
- **Conséquence** : la rotation légère prévue (± 10°) ne couvrait pas la réalité. **Décision révisée par
  l'utilisateur : rotation de 0 à 360°.**

## 4. Augmentation (B6-3)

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

## 5. Livrables de la partie 1

| Livrable | Où |
|---|---|
| Notebook couvrant les étapes 1 et 2 | `IA_B6_Vision_Donnees.ipynb` |
| Figure des saines et des défauts | `reports/vision/figures/b6_saines_defauts.png` |
| Figure de l'original et des versions augmentées | `reports/vision/figures/b6_augmentations.png` |
| Paragraphe de justification des transformations | [docs/b6_deep_learning/B6_DONNEES.md](../b6_deep_learning/B6_DONNEES.md), section 2 (aussi dans le notebook) |

Figures en plus : `b6_geometrie.png` (cadrage et orientations) et `b6_transformations_ecartees.png` (chaque
transformation écartée à côté du défaut qu'elle imite). Synthèse : [docs/b6_deep_learning/B6_DONNEES.md](../b6_deep_learning/B6_DONNEES.md).

---

# Partie 2 — Auto-encodeur et détection d'anomalies

## 6. Cadrage et modèle (plan, formulaire, B6-5, B6-6)

- **Livrables** : plan [docs/b6_deep_learning/PLAN_B6_AE.md](../b6_deep_learning/PLAN_B6_AE.md), formulaire [docs/b6_deep_learning/FORMULAIRE_B6_AE.md](../b6_deep_learning/FORMULAIRE_B6_AE.md)
  (Q13 à Q26, toutes les recommandations retenues ; Q17 révisée ensuite, voir section 7).
- **Environnement** : torch **2.15.0 CPU** ajouté au groupe `dl`. C'est le seul téléchargement de la partie 2. Aucun
  modèle pré-entraîné n'a été téléchargé.
- **Reproductibilité** : graines fixées, algorithmes déterministes, 6 threads. Deux entraînements identiques donnent
  les mêmes poids, à l'octet près.
- **Écarts avec la consigne** : PyTorch au lieu de Keras (TensorFlow absent pour Python 3.15) ; `summary` écrit dans
  le projet (PyTorch n'en a pas) ; notebook nommé `IA_B6_AutoEncodeur.ipynb`.
- **Architecture** : 3 convolutions puis 3 déconvolutions, sortie sigmoïde, images 128 × 128 × 3. Deux goulots
  comparés :

| Variante | Filtres | Paramètres | Taille du goulot | Ratio de compression |
|---|---|---|---|---|
| A (large) | 32 / 64 / 128 | 186 371 | 32 768 valeurs | 1,5 |
| B (étroit) | 32 / 64 / 8 | 48 011 | 2 048 valeurs | 24 |

- **SSIM** codée dans le projet et vérifiée contre scikit-image (écart 3·10⁻¹⁶).

## 7. Entraînement (B6-7)

- 176 saines d'entraînement augmentées à la volée ; Adam, lots de 32 ; meilleure époque de validation gardée.
- **200 époques au lieu de 30** : à 30 époques, les modèles n'avaient pas convergé. Décision de l'utilisateur.
- Suivi : MLflow local (télémétrie coupée), CodeCarbon hors ligne.

| Modèle | MSE validation | SSIM validation | Durée | gCO₂eq |
|---|---|---|---|---|
| A-MSE | 0,00087 | 0,884 | 6,2 min | 0,137 |
| A-SSIM | 0,00071 | 0,934 | 9,6 min | 0,214 |
| B-MSE | 0,00148 | 0,816 | 5,1 min | 0,113 |
| B-SSIM | 0,00141 | 0,847 | 8,2 min | 0,182 |

Total : 29 min sur CPU, 15,6 Wh, 0,65 gCO₂eq.

## 8. Choix du modèle et seuil, sans regarder le test (B6-8)

- **Score d'une image** : moyenne des 1 % de pixels les plus mal reconstruits.
- **Seuil** : 99ᵉ centile des scores des 44 saines de validation, soit **0,0210**.
- **Choix** : des faux défauts (rayure, tache, déformation) ont été dessinés sur les saines de validation. Huit
  combinaisons ont été comparées : 4 modèles × 2 cartes d'erreur, MSE ou SSIM. La comparaison est passée à 8 sur
  décision de l'utilisateur, après avoir vu que la carte SSIM était piégée par le fond noir.
- **Retenu : modèle A entraîné en SSIM, noté avec la carte MSE** (AUROC de validation 0,798). Il est figé dans le
  code (`model.CHOSEN`) avant la lecture du test.
- **Compromis rappel / fausses alertes** sur les faux défauts :

| Fausses alertes acceptées | Faux défauts détectés |
|---|---|
| 1 sur 44 (seuil retenu) | 37 sur 132 (28 %) |
| 5 % | 44 % |
| 10 % | 52 % |
| 20 % | 63 % |
| 30 % | 79 % |

## 9. Évaluation sur le test et analyse critique (B6-9)

- **Le test a été lu une seule fois**, avec le seuil de validation.
- **Résultats** :
  - AUROC image **0,300**, avec un intervalle de confiance à 90 % de 0,18 à 0,43, **sous le hasard** ;
  - AUROC pixel 0,717 ;
  - **1 défaut détecté sur 93**, 1 fausse alerte sur 22 saines.

| Type de défaut | AUROC image |
|---|---|
| `bent` | 0,34 |
| `color` | 0,43 |
| `flip` | 0,12 |
| `scratch` | 0,31 |

- **Les 8 combinaisons** vont de 0,25 à 0,61 sur le test : aucune n'est exploitable.
- **Pourquoi ça échoue** :
  - le modèle **recopie aussi les défauts**. C'est le piège de l'identité annoncé par la consigne : l'ergot tordu,
    la rayure et la pièce retournée sont reconstruits ;
  - le score suit surtout la **luminosité** de la pièce, et les pièces défectueuses sont un peu plus sombres ;
  - les **faux défauts de validation, trop contrastés**, ont fait croire à un bon modèle (0,80 en validation contre
    0,30 au test) ;
  - la perte SSIM ignorait le bord de l'image : c'est une erreur de conception, mais son effet est faible (0,300 sans
    correction, 0,303 sans le bord).
- **Ce qui marche** : la chaîne complète est reproductible. Les heatmaps localisent en partie, surtout les taches de
  couleur.
- **Pistes** :
  - méthodes à base de caractéristiques pré-entraînées (PatchCore, PaDiM) ;
  - score limité à la pièce ;
  - normalisation de la luminosité ;
  - validation sur de vrais défauts réservés.

## 10. Industrialisation et livrables de la partie 2 (B6-10)

- **Pipeline en une commande** : `uv run python scripts/run_vision_pipeline.py`.
  - Il enchaîne prérequis, données, entraînement, test, tableaux, heatmaps et fiche du run.
  - Il est **idempotent** : relancé, il redonne les mêmes poids que l'étude (md5 `25c76d15…`), les mêmes métriques,
    et un seul run MLflow.
  - Ses sorties vont dans `reports/vision/pipeline/`.
- **Modèle versionné `model-ae-v1`** : poids et fiche dans `models/ae_v1/`, octets avec DVC dans la réserve locale.
  - La fiche le déclare **« NON utilisable »**, chiffres à l'appui.
  - Section dans [docs/MODEL_VERSIONS.md](../MODEL_VERSIONS.md).
- **Synthèse** : [docs/b6_deep_learning/B6_AUTOENCODEUR.md](../b6_deep_learning/B6_AUTOENCODEUR.md). Le README a une section « B6 (partie 2) ».

| Livrable de la consigne | Où |
|---|---|
| Notebook exécuté de bout en bout | `IA_B6_AutoEncodeur.ipynb` (52 cellules) |
| `summary()` du modèle commenté | notebook partie 1 ; [docs/b6_deep_learning/B6_AUTOENCODEUR.md](../b6_deep_learning/B6_AUTOENCODEUR.md), section 2 |
| Heatmaps sur des défauts réels | `reports/vision/figures/b6_ae_heatmaps_test.png` |
| AUROC image (et pixel) + matrice de confusion | `reports/vision/evaluation/`, `b6_ae_confusion_test.png` |
| Paragraphe d'analyse critique | notebook partie 4 ; [docs/b6_deep_learning/B6_AUTOENCODEUR.md](../b6_deep_learning/B6_AUTOENCODEUR.md), section 6 |

Figures en plus, toutes dans `reports/vision/figures/` :
- `b6_ae_goulot.png` ;
- `b6_ae_courbes.png` ;
- `b6_ae_reconstructions.png` ;
- `b6_ae_faux_defauts.png` ;
- `b6_ae_scores_validation.png` ;
- `b6_ae_seuil_validation.png` ;
- `b6_ae_scores_test.png`.

---

## 11. Où se trouvent les données et les résultats

| Emplacement | Contenu | Dans Git ? |
|---|---|---|
| `data/mvtec/metal_nut/` | images et masques MVTec AD | non (DVC, pointeur `metal_nut.dvc` dans Git) |
| `data/manifests/mvtec_metal_nut.csv` | manifeste md5 des 428 fichiers | oui |
| `src/indusense/vision/` | `dataset`, `augment`, `model`, `train`, `anomaly`, `synthetic`, `figures` | oui |
| `reports/vision/figures/` | figures des deux parties | oui |
| `reports/vision/entrainement/`, `evaluation/`, `pipeline/` | historiques, émissions, tableaux du test, sorties du pipeline | oui |
| `models/ae_v1/` | modèle retenu (`model-ae-v1`) | non (DVC, pointeur `ae_v1.dvc` dans Git) |
| `models/vision/` | les 4 modèles de l'étude et celui du pipeline | non (régénérés par le notebook ou le script) |
| `mlflow.db` | runs MLflow (`indusense-vision`, `indusense-vision-pipeline`) | non |

## 12. État de Git

| Branche | Créée depuis | Sur GitHub |
|---|---|---|
| `feature/b6-auto-encodeur` | `feature/b6-vision-donnees` | **à jour** |
| `feature/b6-vision-donnees` | `feature/b7-optimisation-explicabilite` | à jour (`a62af51`) |
| `feature/b7-optimisation-explicabilite` | `feature/ml-optimisation` | à jour (`6134576`) |

- Liens pour le formateur :
  - partie 1 : https://github.com/BerryHussein/indusense/tree/feature/b6-vision-donnees
  - partie 2 : https://github.com/BerryHussein/indusense/tree/feature/b6-auto-encodeur
- Tags : `gold-v1`, `model-v1`, `model-v2`, et deux nouveaux tags poussés aujourd'hui : **`mvtec-metal-nut-v1`** et
  **`model-ae-v1`**.
- Aucune PR ouverte : elles attendent la validation du formateur.

## 13. Reste à faire

1. Après validation du formateur : ouvrir les PR de B6 (parties 1 et 2), de B7 et des branches précédentes.
2. Si la détection doit vraiment fonctionner : essayer PatchCore ou PaDiM. Ces méthodes demandent un modèle
   pré-entraîné, donc un téléchargement, à valider avant.
3. Toujours en attente du 14/12 :
   - confirmer la décision SHAP (garder `model-v2`, puis gold-v2) ;
   - B8 : note d'arbitrage et model card.
