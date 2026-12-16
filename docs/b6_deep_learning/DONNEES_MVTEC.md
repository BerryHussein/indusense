# Fiche des données — MVTec AD, catégorie `metal_nut`

_Projet `indusense`, B6 (partie 1), phase B6-1 — 15/12/2026. Plan : [PLAN_B6.md](PLAN_B6.md)._

## Identité

| | |
|---|---|
| Jeu de données | **MVTec Anomaly Detection (MVTec AD)**, catégorie `metal_nut` (écrous métalliques) |
| Auteurs | MVTec Software GmbH |
| Citation | Paul Bergmann, Michael Fauser, David Sattlegger, Carsten Steger, « A Comprehensive Real-World Dataset for Unsupervised Anomaly Detection », IEEE CVPR 2019 |
| Licence | **CC BY-NC-SA 4.0** (attribution, usage **non commercial**, partage dans les mêmes conditions). Texte complet livré avec les images (`license.txt`) |
| Usage dans le projet | TP de formation (non commercial) ; images **jamais dans Git** |
| Source utilisée | miroir Hugging Face `MSherbinii/mvtec-ad-metal-nut` (jeu de données, pas un modèle), indiqué par la consigne |
| Révision figée | `8db7371c35a94709cbb3e69ac69f80d2716e2f8a` (13/11/2025) — `config.MVTEC_HF_REVISION` |
| Téléchargé le | 15/12/2026, par `uv run python scripts/download_data.py --mvtec` |

> **Licence du miroir** : la page Hugging Face indique « MIT ». C'est inexact : une copie ne change pas la licence
> d'origine, et les fichiers `license.txt` / `readme.txt` livrés dans le miroir sont bien ceux de MVTec
> (CC BY-NC-SA 4.0). On applique la licence d'origine.

## Contenu

| Partie | Classe | Images | Masques | Rôle dans le projet |
|---|---|---|---|---|
| `train` | `good` | 220 | — | apprentissage (176) et validation (44, tirage à graine fixe) |
| `test` | `good` | 22 | — | évaluation finale (partie 2) |
| `test` | `bent` (écrou tordu) | 25 | 25 | évaluation finale |
| `test` | `color` (tache de couleur) | 22 | 22 | évaluation finale |
| `test` | `flip` (écrou retourné) | 23 | 23 | évaluation finale |
| `test` | `scratch` (rayure) | 23 | 23 | évaluation finale |
| **Total** | | **335** | **93** | |

- **Images** : PNG, RVB, **700 × 700** pixels. Elles seront ramenées à 128 × 128 (B6-Q4) en B6-2.
- **Masques** (`ground_truth/<défaut>/<n>_mask.png`) : PNG en niveaux de gris, 700 × 700, zone défectueuse en blanc.
- Aucune pièce défectueuse dans `train` : c'est le principe de l'apprentissage non supervisé (on n'apprend que le
  normal).
- 4 contrôles d'inventaire OK (`vision.dataset.inventory_checks`) : saines pour apprendre, aucun défaut dans le
  train, test avec saines et défauts, un masque par défaut.

## Intégrité et versionnement

| Élément | Emplacement | Dans Git ? |
|---|---|---|
| Images (430 fichiers, 165,9 Mo, avec `license.txt` et `readme.txt`) | `data/mvtec/metal_nut/` | non |
| Pointeur DVC (md5 du dossier `f3c0f188…`) | `data/mvtec/metal_nut.dvc` | oui |
| Copie des octets | réserve DVC locale `../dvc_gold_store` | non |
| **Manifeste md5** (428 images et masques : chemin, taille, md5) | `data/manifests/mvtec_metal_nut.csv` | oui |

- **Reproduire** : `uv run dvc pull` (depuis la réserve locale) ou `uv run python scripts/download_data.py --mvtec`
  (depuis le miroir, même révision). Dans les deux cas, le manifeste permet de vérifier les fichiers.
- **Vérifier sans réseau** : `uv run python scripts/download_data.py --mvtec --check`.
- **Idempotence** : si les fichiers présents sont conformes au manifeste, le script ne télécharge rien (vérifié,
  y compris réseau coupé : aucune tentative de connexion).

## Points d'attention pour la suite

- **Objet centré, orienté** : un écrou a deux faces ; le défaut `flip` est un écrou posé sur l'autre face. Toute
  augmentation qui retourne l'image risque de fabriquer ce défaut (B6-3).
- **Défaut `color`** : une tache de couleur ; une augmentation de teinte brouillerait ce signal.
- **Petits défauts** (`scratch`) : la réduction 700 → 128 divise la résolution par 5,5 ; certaines rayures fines
  peuvent devenir à peine visibles (à regarder en B6-2).
- **Test** : 115 images, réservées à l'évaluation finale de la partie 2 ; en partie 1, elles servent seulement à
  l'affichage de contrôle.
