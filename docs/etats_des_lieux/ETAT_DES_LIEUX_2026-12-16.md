# État des lieux — travail du 16/12/2026

_Projet indusense — point arrêté le 16/12/2026. Travaux du jour :_
- _B6 « pour aller plus loin » : PatchCore contre l'auto-encodeur (consigne `b6_deep_learning_auto_encodeur.md`,
  section « Pour aller plus loin ») ;_
- _rangement du dossier `docs/` par TP ;_
- _B8 : model card de `model-v2` au format Hugging Face (consigne `b8_modelcard.md`)._

## En bref

- **PatchCore est fait, commité, poussé et versionné** (`model-patchcore-v1`). Sur le même test que l'auto-encodeur,
  lu une seule fois et avec la même règle de seuil, il détecte **91 défauts sur 93** (AUROC image **0,998**). Pour
  comparaison, l'auto-encodeur en détectait 1 (AUROC 0,30).
- **Prix à payer** : un téléchargement unique (`torchvision` et les poids d'un réseau ImageNet), autorisé
  explicitement (Q28), et 195 Mo à déployer au lieu de 0,75 Mo.
- **`docs/` est rangé par TP** : 5 dossiers au lieu de 47 fichiers à plat, avec un index `docs/README.md`.
- **B8 est fait, commité et poussé** : la model card de `model-v2` suit le template officiel Hugging Face. Elle
  s'ouvre sur un encadré « Quand faire confiance / quand se méfier » et elle est **générée par le code** à partir
  des sources versionnées. La **décision SHAP de B7 est confirmée** : `model-v2` reste la référence, gold-v2 est une
  piste.
- **Tests** : **125 OK** (`uv run pytest -q`), contre 105 le 15/12 (112 après PatchCore, 13 tests de model card
  ensuite).
- **Notebooks** : `IA_B6_PatchCore.ipynb` (26 cellules) et `IA_B8_ModelCard.ipynb` (22 cellules), exécutés sans
  erreur.
- **Git** : toutes les branches sont à jour sur GitHub ; tag `model-patchcore-v1` poussé ; nouvelle branche
  `feature/b8-modelcard` poussée.

| Phase | Contenu | Commit |
|---|---|---|
| Plan, formulaire | Plan d'action, 12 questions (Q27 à Q38), toutes les recommandations retenues | `92dd351` |
| B6-11 | `torchvision` 0.29.2, poids WideResNet-50-2 téléchargés une fois, DVC, chargement hors ligne | `374abab` |
| B6-12 | Caractéristiques des patchs, coreset 10 %, banque de mémoire, contrôle sur faux défauts | `1a3db1f` |
| B6-13 | Seuil sur la validation, lecture unique du test, comparaison avec l'auto-encodeur | `12561cc` |
| B6-14 | Pipeline `--method patchcore`, DVC `model-patchcore-v1`, synthèse, README | `8281713` |
| Rangement | `docs/` par TP, liens et chemins mis à jour | `0fe2d1d` |
| B8 plan, formulaire | Plan d'action, 10 questions (B8-Q1 à Q10), toutes les recommandations + notebook + oral | `5d4f09e` |
| B8-0 | Collecte : chaque fait de la fiche et sa source ; `model-v2` relu ; décision SHAP confirmée | `0256178` |
| B8-1 | `modelcard.py` + `build_model_card.py` : template HF local, sections factuelles | `4559d7c` |
| B8-2 | Usages, biais, risques, limites, recommandations, encadré de confiance | `4b76402` |
| B8-3 | Évaluation par arrêt, examen SHAP, impact CO₂ (mesuré + estimé), `model-index` | `042e153` |
| B8-4 | Notebook `IA_B8_ModelCard.ipynb`, support pour l'oral, liens | `49591bd` |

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

Un sixième dossier, `b8_modelcard/`, a été créé ensuite pour B8 (section 7).

- `MODEL_VERSIONS.md` reste à la racine (registre commun, le code y écrit les fiches). Index :
  [docs/README.md](../README.md).
- Liens et mentions mis à jour dans 70 fichiers : documents, code, notebooks, README, skills, journal. Les rapports
  datés de `artifacts/` sont laissés tels quels.
- Le code qui génère des documents (dictionnaires Silver et Gold, versions du Gold) écrit dans `docs/medallion/`.
- Vérifié : aucun lien cassé par le déplacement ; 112 tests OK.
- Le rangement n'existe que sur `feature/b6-patchcore` ; les branches plus anciennes gardent `docs/` à plat.

## 7. B8 — Model card de `model-v2`

**Le besoin** : une fiche de référence du modèle validé, lisible par le client comme par un auditeur, au format du
template officiel Hugging Face.

**Choix (formulaire B8-Q1 à Q10, toutes les recommandations retenues)** :
- documenter `model-v2` seul (la logistique produite le 09/12 par l'optimisation Optuna, confirmée en B7) ;
- ranger la fiche dans `docs/b8_modelcard/`. Si on l'ajoutait dans `models/logreg_v2/`, l'empreinte DVC du tag
  `model-v2` changerait ;
- licence `other` (données de formation, licence non précisée) ;
- auteur « équipe projet indusense » ; contact « issues du dépôt GitHub », **sans URL ni e-mail** ;
- titres du template en anglais, contenu en français ;
- CO₂ de l'étude Optuna du 09/12 : **estimation étiquetée**, car il n'avait pas été mesuré.

**La fiche** [MODEL_CARD_MODEL_V2.md](../b8_modelcard/MODEL_CARD_MODEL_V2.md) :

| Section | Contenu |
|---|---|
| Encadré de tête | 3 pannes sur 5 annoncées, environ 4 jours avant ; environ 9 alertes sur 10 sans panne ; 2 pannes manquées (1 et 2 jours d'observation seulement) ; jamais de décision automatique ; méfiance si quelque chose change |
| Uses | direct : liste quotidienne des machines à inspecter ; en aval : tableau de bord GMAO, référence pour gold-v2 ; 7 usages hors périmètre |
| Bias, Risks, Limitations | signal faible (PR-AUC 0,072 contre 0,015 pour le hasard), 24 arrêts, faux négatifs, fausses alertes, SHAP (incidents 10 %, qualité des données 11 %), risques socio-techniques ; 7 recommandations |
| Evaluation | test lu une fois ; résultats **par arrêt** (pas par machine : 5 arrêts sur 15 machines) ; seuil 0,1950 (F2 sur la validation) ; comparaison avec XGBoost (non départagés) |
| Environmental Impact | environ 0,19 gCO₂eq au total : **0,0033 g mesurés** (CodeCarbon, B7) + **environ 0,19 g estimés** pour l'étude du 09/12 (29 W × 563 s, ordre de grandeur) |

- **Générée par le code** (`src/indusense/modelcard.py`, `scripts/build_model_card.py --check`) : aucun chiffre
  recopié à la main ; la fiche se régénère à l'identique, réseau coupé.
- **Vérifié** :
  - l'exemple de code de la fiche redonne exactement les scores du modèle ;
  - les chiffres de la fiche sont égaux à ceux de la fiche technique du modèle ;
  - aucun e-mail ni nom de compte ;
  - seuls Funded by, Paper et Demo restent vides, par décision.
- **Autres livrables** :
  - fiche de collecte [COLLECTE_B8.md](../b8_modelcard/COLLECTE_B8.md) ;
  - notebook `IA_B8_ModelCard.ipynb` ;
  - support pour l'oral [SUPPORT_ORAL_B8.md](../b8_modelcard/SUPPORT_ORAL_B8.md) ;
  - liens dans `MODEL_VERSIONS.md`, le README et l'index de `docs/`.
- **Écarts relevés, sans rien modifier** : la fiche technique `card.json` de `model-v2` (sous DVC, dans le tag)
  cite des chemins `docs/` d'avant le rangement ; la model card donne les chemins actuels.

## 8. Où se trouvent les résultats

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
| `src/indusense/modelcard.py`, `scripts/build_model_card.py` | génération de la model card | oui |
| `docs/b8_modelcard/` | plan, formulaire, collecte, model card, support pour l'oral | oui |
| `IA_B8_ModelCard.ipynb` | les 4 étapes de la consigne B8 | oui (sans sorties) |

## 9. État de Git

| Branche | Créée depuis | Sur GitHub |
|---|---|---|
| `feature/b8-modelcard` | `feature/b6-patchcore` | **à jour** (nouvelle) |
| `feature/b6-patchcore` | `feature/b6-auto-encodeur` | à jour (`8fc4845`) |
| `feature/b6-auto-encodeur` | `feature/b6-vision-donnees` | à jour (`5ed66bb`) |
| `feature/b6-vision-donnees` | `feature/b7-optimisation-explicabilite` | à jour (`a62af51`) |

- Liens pour le formateur : https://github.com/BerryHussein/indusense/tree/feature/b6-patchcore (PatchCore) et
  https://github.com/BerryHussein/indusense/tree/feature/b8-modelcard (B8).
- Tags : `gold-v1`, `model-v1`, `model-v2`, `mvtec-metal-nut-v1`, `model-ae-v1` et **`model-patchcore-v1`**
  (nouveau, poussé).
- Aucune PR ouverte : elles attendent la validation du formateur.

## 10. Reste à faire

1. Après validation du formateur : ouvrir les PR de B8, de B6 (données, auto-encodeur, PatchCore), de B7 et des
   branches précédentes.
2. Si PatchCore devait servir pour de vrai : mesurer les fausses alertes sur beaucoup plus de pièces saines, et
   vérifier les défauts les plus discrets.
3. ~~Confirmer la décision SHAP~~ : **fait** le 16/12 (B8-Q2).
4. ~~B8 : model card~~ : **faite**. La **note d'arbitrage** citée en B7 n'est pas demandée par la consigne B8 ; à
   faire si le formateur la demande.
5. Piste ouverte par la model card : gold-v2 (variables relatives à chaque machine et à la saison), puis un nouveau
   modèle à comparer à `model-v2`.
