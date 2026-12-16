# État des lieux — travail du 16/12/2026

_Projet indusense — point arrêté le 16/12/2026. Travaux du jour :_
- _B6 « pour aller plus loin » : PatchCore contre l'auto-encodeur (consigne `b6_deep_learning_auto_encodeur.md`,
  section « Pour aller plus loin ») ;_
- _rangement du dossier `docs/` par TP._

## En bref

- **PatchCore est fait, commité, poussé et versionné** (`model-patchcore-v1`). Sur le même test que l'auto-encodeur,
  lu une seule fois et avec la même règle de seuil, il détecte **91 défauts sur 93** (AUROC image **0,998**). Pour
  comparaison, l'auto-encodeur en détectait 1 (AUROC 0,30).
- **Prix à payer** : un téléchargement unique (`torchvision` et les poids d'un réseau ImageNet), autorisé
  explicitement (Q28), et 195 Mo à déployer au lieu de 0,75 Mo.
- **`docs/` est rangé par TP** : 5 dossiers au lieu de 47 fichiers à plat, avec un index `docs/README.md`.
- **Tests** : **112 OK** (`uv run pytest -q`), contre 105 le 15/12.
- **Notebook** `IA_B6_PatchCore.ipynb` : 26 cellules, exécuté sans erreur.
- **Git** : toutes les branches sont à jour sur GitHub ; tag `model-patchcore-v1` poussé.

| Phase | Contenu | Commit |
|---|---|---|
| Plan, formulaire | Plan d'action, 12 questions (Q27 à Q38), toutes les recommandations retenues | `92dd351` |
| B6-11 | `torchvision` 0.29.2, poids WideResNet-50-2 téléchargés une fois, DVC, chargement hors ligne | `374abab` |
| B6-12 | Caractéristiques des patchs, coreset 10 %, banque de mémoire, contrôle sur faux défauts | `1a3db1f` |
| B6-13 | Seuil sur la validation, lecture unique du test, comparaison avec l'auto-encodeur | `12561cc` |
| B6-14 | Pipeline `--method patchcore`, DVC `model-patchcore-v1`, synthèse, README | `8281713` |
| Rangement | `docs/` par TP, liens et chemins mis à jour | `0fe2d1d` |

Toutes les phases sont terminées (✅).

---

## 1. Pourquoi PatchCore

L'auto-encodeur de la partie 2 avait échoué sur le test : il **recopiait aussi les défauts** (piège de l'identité).
La consigne propose de le « confronter à PatchCore ». En partie 2, ce n'était pas fait, car PatchCore demande un
réseau pré-entraîné à télécharger (décision Q25).

**Principe** : un réseau entraîné sur ImageNet, **jamais réentraîné ici**, décrit chaque petite zone (patch) de
l'image. On garde en mémoire les zones des pièces saines. Une zone qui ne ressemble à **aucune** zone saine est
suspecte. Rien n'est reconstruit : le piège de l'identité disparaît.

## 2. Cadrage (plan, formulaire, B6-11)

- **Livrables** : plan [PLAN_B6_PATCHCORE.md](../b6_deep_learning/PLAN_B6_PATCHCORE.md), formulaire
  [FORMULAIRE_B6_PATCHCORE.md](../b6_deep_learning/FORMULAIRE_B6_PATCHCORE.md).
- **Décisions principales** :
  - **exception à la règle « aucun modèle téléchargé »** : `torchvision` et les poids d'un seul réseau, une fois ;
  - implémentation dans le projet (`vision/patchcore.py`), pas d'anomalib, dont les dépendances étaient
    incertaines sous Python 3.15 ;
  - réglages de l'article (WideResNet-50-2, images 224 × 224, coreset 10 %), **figés avant le test** ;
  - même seuil que l'auto-encodeur (99e centile des 44 saines de validation), test lu une seule fois.
- **Vérification avant installation** : sur l'index PyPI, `torchvision` 0.29.2 a une version Windows valable pour
  Python 3.15, publiée avec torch 2.15.0. L'installation n'a ajouté que ce paquet au verrou.
- **Poids** : 131,8 Mo depuis l'adresse officielle, empreinte SHA-256 vérifiée, rangés dans `models/backbones/` et
  versionnés avec DVC. Le chargement a été testé avec le réseau bloqué : **aucune sortie réseau**.

## 3. Construction de la banque (B6-12)

| Élément | Valeur |
|---|---|
| Réseau | WideResNet-50-2 : 68,9 millions de paramètres, **aucun entraîné** ; seules les couches `layer2` et `layer3` servent |
| Patchs | 28 × 28 = 784 par image, 1 024 valeurs chacun ; 176 saines → 137 984 patchs |
| Banque | coreset 10 % → **13 798 patchs**, 56,5 Mo |
| Coût | 3,6 min sur processeur, 1,8 Wh, 0,08 gCO₂eq (auto-encodeur retenu : 9,6 min, 0,21 gCO₂eq) |
| Reproductibilité | banque reconstruite → même md5, à l'octet près |

**Contrôle sur les faux défauts de validation** (pas un critère de choix) : AUROC image 0,994, contre 0,80 pour
l'auto-encodeur. Ce contrôle avait trompé le choix de l'auto-encodeur ; il ne prouvait donc rien à lui seul.

## 4. Test et comparaison (B6-13)

Seuil fixé à **1,712** sur les 44 saines de validation, **avant** de regarder le test ; test lu une seule fois.

| | Auto-encodeur `model-ae-v1` | PatchCore `model-patchcore-v1` |
|---|---|---|
| AUROC image | 0,300 | **0,998** (IC 90 % 0,994 – 1,00) |
| AUROC pixel | 0,717 | **0,990** |
| Défauts détectés au seuil | 1 / 93 | **91 / 93** |
| Fausses alertes au seuil | 1 / 22 | 1 / 22 |
| Fichiers à déployer | 0,75 Mo | 195 Mo |
| Téléchargement | aucun | une fois |

| Défaut | AUROC auto-encodeur | AUROC PatchCore |
|---|---|---|
| `bent` (ergot tordu) | 0,34 | 1,00 |
| `color` (tache) | 0,43 | 0,996 |
| `flip` (pièce retournée) | 0,12 | 1,00 |
| `scratch` (rayure) | 0,31 | 0,996 |

**Analyse critique** (notebook partie 5, synthèse section 5) :
- les cartes de PatchCore localisent l'ergot tordu, la tache et la rayure ; sur `flip`, toute la pièce ressort ;
- **les 3 erreurs sont au ras du seuil** : une petite tache sombre, une rayure diffuse, une saine ;
- le taux de fausses alertes (1 sur 22) repose sur trop peu de saines pour être précis ;
- une seule catégorie de pièce a été testée ;
- **conclusion** : PatchCore est la méthode à retenir ; l'auto-encodeur reste le baseline pédagogique.

## 5. Livraison (B6-14)

- **Pipeline** : `uv run python scripts/run_vision_pipeline.py --method patchcore` refait tout. Relancé sur les vraies
  données, il redonne la même banque (même md5) et les mêmes résultats. L'auto-encodeur reste la méthode par défaut.
- **Modèle `model-patchcore-v1`** : banque et fiche dans `models/patchcore_v1/` (DVC, réserve locale), section dans
  [MODEL_VERSIONS.md](../MODEL_VERSIONS.md). Fiche : « méthode retenue, utilisable pour une démonstration ».
- **Synthèse** : [B6_PATCHCORE.md](../b6_deep_learning/B6_PATCHCORE.md) ; README : section PatchCore.

| Livrable | Où |
|---|---|
| Notebook exécuté de bout en bout | `IA_B6_PatchCore.ipynb` (parties 0 à 5) |
| Comparaison avec l'auto-encodeur | `reports/vision/evaluation/comparaison_ae_patchcore.csv`, `comparaison_par_type.csv` |
| Heatmaps côte à côte | `reports/vision/figures/b6_pc_comparaison_heatmaps.png` |
| Synthèse avec analyse critique | [docs/b6_deep_learning/B6_PATCHCORE.md](../b6_deep_learning/B6_PATCHCORE.md) |
| Tests pytest | `tests/test_vision.py` (coreset, score, sauvegarde, test, pipeline idempotent) |

## 6. Rangement du dossier `docs/`

`docs/` contenait 47 fichiers à plat. Ils sont rangés **par TP, à plat**, noms inchangés :

| Dossier | Fichiers |
|---|---|
| `medallion/` | 17 (Bronze, Silver, Gold) |
| `b5_ml/` | 11 (modèle, comparaison, optimisation) |
| `b7_optimisation_explicabilite/` | 5 |
| `b6_deep_learning/` | 10 (données, auto-encodeur, PatchCore) |
| `etats_des_lieux/` | 4 (avec celui-ci) |

- `MODEL_VERSIONS.md` reste à la racine (registre commun, le code y écrit les fiches). Index :
  [docs/README.md](../README.md).
- Liens et mentions mis à jour dans 70 fichiers : documents, code, notebooks, README, skills, journal. Les rapports
  datés de `artifacts/` sont laissés tels quels.
- Le code qui génère des documents (dictionnaires Silver et Gold, versions du Gold) écrit dans `docs/medallion/`.
- Vérifié : aucun lien cassé par le déplacement ; 112 tests OK.
- Le rangement n'existe que sur `feature/b6-patchcore` ; les branches plus anciennes gardent `docs/` à plat.

## 7. Où se trouvent les résultats

| Emplacement | Contenu | Dans Git ? |
|---|---|---|
| `src/indusense/vision/patchcore.py` | PatchCore : réseau, patchs, coreset, score, test | oui |
| `models/backbones/` | poids WideResNet-50-2 (131,8 Mo) | non (DVC, pointeur `backbones.dvc`) |
| `models/patchcore_v1/` | banque retenue (`model-patchcore-v1`) | non (DVC, pointeur `patchcore_v1.dvc`) |
| `models/vision/metal_nut/patchcore-wrn50-10pc/` | banque de travail du notebook | non (régénérée en 4 min) |
| `reports/vision/patchcore/` | émissions CodeCarbon | oui |
| `reports/vision/evaluation/` | tableaux du test et de la comparaison | oui |
| `reports/vision/figures/b6_pc_*.png` | 6 figures | oui |
| `reports/vision/pipeline/metal_nut/patchcore-wrn50-10pc/` | sorties du pipeline | oui |

## 8. État de Git

| Branche | Créée depuis | Sur GitHub |
|---|---|---|
| `feature/b6-patchcore` | `feature/b6-auto-encodeur` | **à jour** |
| `feature/b6-auto-encodeur` | `feature/b6-vision-donnees` | à jour (`5ed66bb`) |
| `feature/b6-vision-donnees` | `feature/b7-optimisation-explicabilite` | à jour (`a62af51`) |

- Lien pour le formateur : https://github.com/BerryHussein/indusense/tree/feature/b6-patchcore
- Tags : `gold-v1`, `model-v1`, `model-v2`, `mvtec-metal-nut-v1`, `model-ae-v1` et **`model-patchcore-v1`**
  (nouveau, poussé).
- Aucune PR ouverte : elles attendent la validation du formateur.

## 9. Reste à faire

1. Après validation du formateur : ouvrir les PR de B6 (données, auto-encodeur, PatchCore), de B7 et des branches
   précédentes.
2. Si PatchCore devait servir pour de vrai : mesurer les fausses alertes sur beaucoup plus de pièces saines, et
   vérifier les défauts les plus discrets.
3. Toujours en attente du 14/12 :
   - confirmer la décision SHAP (garder `model-v2`, puis gold-v2) ;
   - B8 : note d'arbitrage et model card.
