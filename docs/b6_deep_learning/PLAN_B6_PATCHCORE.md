# Plan d'action — B6 (pour aller plus loin) : PatchCore contre l'auto-encodeur

_Consigne : `b6_deep_learning_auto_encodeur.md`, section « Pour aller plus loin » (dossier du TP). Prérequis fait :
B6 partie 2 ([B6_AUTOENCODEUR.md](B6_AUTOENCODEUR.md)), branche `feature/b6-auto-encodeur`, modèle `model-ae-v1`.
Formulaire : [FORMULAIRE_B6_PATCHCORE.md](FORMULAIRE_B6_PATCHCORE.md)._

## 1. La demande en clair

La consigne présente l'auto-encodeur comme un **baseline pédagogique**. Elle propose de le « confronter à
PatchCore ». En partie 2, ce n'était pas fait (décision Q25 : PatchCore demande un réseau pré-entraîné à
télécharger). Notre auto-encodeur a échoué sur le test : **AUROC image 0,30**, car il recopie aussi les défauts.

**But** : mesurer si une méthode à base de **caractéristiques pré-entraînées** détecte les défauts que
l'auto-encodeur rate, sur **les mêmes données et le même test**, avec le même seuil et les mêmes métriques.

**Principe de PatchCore** (Roth et al., 2022) :
1. Un réseau entraîné sur ImageNet, **jamais réentraîné ici**, décrit chaque petite zone (patch) de l'image par un
   vecteur. On utilise ses couches intermédiaires, qui décrivent des textures et des formes locales.
2. On range les vecteurs des patchs de toutes les **pièces saines** dans une **banque de mémoire**. On n'en garde
   qu'un échantillon représentatif (le **coreset**), pour réduire la taille sans perdre la diversité.
3. Pour une nouvelle image, chaque patch reçoit un score : **la distance à son plus proche voisin sain** dans la
   banque. Cela donne une carte d'anomalie ; le score de l'image est le pire patch.

**Différence clé avec l'auto-encodeur** : rien n'est reconstruit, donc le piège de l'identité disparaît. Un patch
qui ne ressemble à aucun patch sain est suspect, même si un réseau saurait le recopier.

## 2. Constats avant de commencer

- **Téléchargements nécessaires (contraires à la règle actuelle, accord explicite demandé en Q28)** :
  - le paquet `torchvision`, qui fournit l'architecture du réseau ; il doit exister pour torch 2.15.0, Python 3.15
    et Windows, ce qui sera **vérifié en B6-11 avant toute installation** ;
  - les **poids pré-entraînés** du réseau : WideResNet-50-2 environ 130 Mo, ResNet-18 environ 45 Mo (tailles
    publiées par torchvision, vérifiées au téléchargement).

  Après ces deux téléchargements, tout tourne **hors ligne**.
- **anomalib** (la bibliothèque citée par la consigne) entraîne beaucoup de dépendances (Lightning, etc.). Leur
  disponibilité pour Python 3.15 n'est pas garantie : c'est le même problème qu'avec TensorFlow. Une
  implémentation dans le projet tient en environ 150 lignes et reste lisible (Q29).
- **Pas de GPU**. Le réseau ne sert qu'à extraire des caractéristiques, une seule fois par image (335 images) : pas
  d'entraînement. La durée sera **mesurée** en B6-12, pas devinée.
- **Mémoire** : à 224 × 224 avec WideResNet-50, chaque image donne 28 × 28 = 784 patchs ; 176 images donnent donc
  environ 138 000 vecteurs. On les réduit à 1 024 dimensions (choix de l'article), soit environ 560 Mo en float32
  avant le coreset, et environ 56 Mo après (10 %). C'est supportable sur ce poste.
- **Le test a déjà été lu** en B6-9 avec l'auto-encodeur. PatchCore n'a **aucun réglage choisi sur le test** : on
  prend les réglages de l'article, figés avant la lecture (Q36). Le test n'est lu qu'**une fois pour PatchCore**.
- **Les faux défauts de validation ont trompé le choix en B6-8** (0,80 en validation, 0,30 au test). Ils ne servent
  ici que de **contrôle de bon fonctionnement**, pas de critère de choix.
- **Licences** : poids torchvision sous licence BSD, appris sur ImageNet (usage de recherche) ; données MVTec sous
  CC BY-NC-SA 4.0. Usage de formation, non commercial : compatible. À noter dans la fiche du modèle.
- **Ce qui existe déjà et sera réutilisé** :

| Élément | Réutilisé pour |
|---|---|
| `vision/dataset.py` (`prepare`, split 176 / 44 / 115) | mêmes images, même split, autre taille possible |
| `vision/anomaly.py` (seuil, AUROC, bootstrap, confusion, AUROC pixel) | mêmes métriques, comparables à l'AE |
| `vision/figures.py` (heatmaps, confusion, histogrammes) | mêmes figures |
| `vision/train.py` (MLflow, prérequis, `evaluate_test`) | même suivi, même évaluation |
| `models/ae_v1`, tableaux `reports/vision/evaluation/` | ligne de comparaison « auto-encodeur » |

## 3. Ce qui change par rapport à la partie 2

| | Auto-encodeur (partie 2) | PatchCore |
|---|---|---|
| Apprentissage | 200 époques, 10 min par modèle | aucun : extraction + échantillonnage |
| Réseau | 186 371 paramètres, appris sur 176 images | environ 69 millions, figé, appris sur ImageNet |
| Score d'un patch | erreur de reconstruction | distance au plus proche patch sain |
| Réglage | 8 combinaisons choisies sur faux défauts | réglages de l'article, aucun choix |
| Taille d'image | 128 × 128 | 224 × 224 (Q31) |
| Réseau | aucune sortie | 2 téléchargements autorisés, puis hors ligne |

## 4. Phases

### Phase B6-11 — Cadrage et environnement — ✅ 16/12
- Branche (Q27), formulaire reporté.
- **Vérifier sans rien installer** qu'une version de `torchvision` compatible avec torch 2.15.0 existe pour
  Python 3.15 sous Windows. Si non : arrêter et revenir vers vous avec les options (Q28).
- Installer `torchvision` dans le groupe `dl` ; contrôler que le verrou ne change aucune version existante.
- Télécharger les poids **une fois**, dans `models/backbones/` (hors Git), et noter leur md5. Le chargement passe
  ensuite par ce fichier, jamais par Internet (`TORCH_HOME` dans le projet, test « aucune sortie réseau »).
- Versionner les poids avec DVC (Q37) pour pouvoir tout refaire hors ligne.

**Résultats (16/12)**
- Branche `feature/b6-patchcore` créée depuis `feature/b6-auto-encodeur` ; plan et formulaire commités (`92dd351`).
- **Vérification avant installation** (index PyPI) : `torchvision` **0.29.2** a une roue Windows `py3-none`,
  valable pour toute version de Python 3 dont 3.15 ; publiée le même jour que torch 2.15.0 (28/10/2026) ; exige
  `torch>=2.14.0`. Garde-fou de Q28 non déclenché.
- `uv add --group dl torchvision==0.29.2` : verrou comparé paquet par paquet, **1 ajout (torchvision), 0 retrait,
  0 changement**.
- Poids WideResNet-50-2 (`IMAGENET1K_V1`) téléchargés **une fois** depuis l'adresse officielle donnée par
  torchvision : 138 223 492 octets (131,8 Mo), SHA-256 `95faca4d…` vérifiée, en 3 s. Rangés dans
  `models/backbones/`, versionnés avec DVC (`models/backbones.dvc`) et poussés dans la réserve locale.
- `vision/patchcore.py` (début) : `backbone()` construit l'architecture **sans poids** puis charge le fichier
  local (`weights_only=True`), après contrôle de l'empreinte ; réseau figé. `download_backbone()` est la seule
  fonction qui touche au réseau.
- Contrôle **avec le réseau bloqué** : 68 883 240 paramètres (nombre officiel), couches `layer2` 512 × 28 × 28 et
  `layer3` 1 024 × 14 × 14 pour une image 224 ; chargement en 11 s.
- 2 tests ajoutés (empreinte vérifiée, chargement sans réseau) ; **107 passed**.

### Phase B6-12 — PatchCore : caractéristiques, banque, coreset — ✅ 16/12
- Nouveau module `vision/patchcore.py` :
  - `backbone(name)` : réseau figé, mode évaluation, couches 2 et 3 ;
  - `patch_features(net, images)` : sorties des couches 2 et 3, voisinage 3 × 3 moyenné, couche 3 remise à la
    taille de la couche 2, concaténation, réduction à 1 024 dimensions ;
  - `coreset(features, share, seed)` : sélection gloutonne du point le plus éloigné, après projection aléatoire
    (méthode de l'article) ;
  - `fit(images)` → banque de mémoire ; `score(images)` → carte d'anomalie (plus proche voisin, agrandie à la
    taille de l'image, lissée par un flou gaussien de sigma 4) et score de l'image.
- `summary` de l'extracteur (couches utilisées, tailles), nombre de patchs, taille de la banque.
- Durée et énergie mesurées (CodeCarbon) ; run MLflow `patchcore-<réseau>` dans `indusense-vision`.
- Tests : formes, reproductibilité du coreset (graine), une image identique à la banque a un score nul, un patch
  modifié ressort.
- Contrôle de bon fonctionnement sur les faux défauts de validation (**pas un critère de choix**).

**Résultats (16/12)**
- `vision/patchcore.py` complété : `patch_features` (passe avant arrêtée après `layer3`, voisinage 3 × 3,
  réduction à 1 024), `coreset` (glouton k-center, projection aléatoire 128), `fit`, `patch_scores`,
  `anomaly_maps` (agrandissement + flou sigma 4), `score` (pire patch), `summary`, `save` / `load`, `build`
  (CodeCarbon + MLflow), `synthetic_check`. Réglages de l'article en constantes, figés avant le test.
- **Réseau** : 68 883 240 paramètres, **aucun entraînable** ; seules les sorties de `layer2` (28 × 28, 8 px par
  case) et `layer3` (14 × 14) sont gardées ; `layer4` (42 millions de paramètres) n'est jamais calculée.
- **Banque** : 176 × 784 = **137 984 patchs → 13 798 gardés** (10 %), 56,5 Mo (`bank.pt`, md5 `5eb0cf83…`) dans
  `models/vision/metal_nut/patchcore-wrn50-10pc/` (hors Git). Extraction 29 s (0,17 s par image), coreset 187 s ;
  total 216 s, **1,8 Wh, 0,08 gCO₂eq**. Run MLflow `patchcore-wrn50-10pc` (expérience `indusense-vision`),
  émissions dans `reports/vision/patchcore/` (séparées de l'étude de l'auto-encodeur).
- **Reproductible** : banque reconstruite dans un dossier temporaire → même md5 (`5eb0cf83…`), à l'octet près.
- **Contrôle sur les faux défauts** (dessinés à 128 px comme en B6-8, agrandis à 224 ; pas un critère de choix) :
  AUROC image **0,994** (rayure 1,00, tache 1,00, déformation 0,98), AUROC pixel 0,988 ; le pire pixel de la carte
  tombe sur le faux défaut dans 72 % des cas. L'auto-encodeur retenu avait 0,80 sur ces faux défauts : PatchCore
  fonctionne comme prévu, mais **seul le test dira s'il fait mieux** (l'AE était passé de 0,80 à 0,30).
- `figures.heatmaps` accepte l'absence de reconstruction (3 colonnes) ; `figures.score_histogram` a un libellé
  d'axe réglable. Comportement inchangé pour l'auto-encodeur.
- Notebook `IA_B6_PatchCore.ipynb`, parties 0 à 3 (15 cellules), exécuté sans erreur ; figures
  `b6_pc_scores_validation.png`, `b6_pc_faux_defauts.png`.
- Tests : coreset reproductible et couvrant, score quasi nul sur une image de la banque et tache localisée,
  sauvegarde relue, taille 224 imposée, heatmap sans reconstruction ; **110 passed**.

### Phase B6-13 — Seuil, évaluation sur le test, comparaison — ✅ 16/12
- Seuil : même règle que l'auto-encodeur (Q35), calculé sur les 44 saines de validation, **avant** le test.
- **Lecture unique du test** : AUROC image (intervalle de confiance bootstrap 90 %), AUROC pixel, matrice de
  confusion, AUROC par type de défaut.
- **Comparaison avec l'auto-encodeur** : tableau côte à côte (AUROC, détections au seuil, fausses alertes, durée,
  énergie, taille du modèle) ; figure de heatmaps sur les mêmes images (original | carte AE | carte PatchCore |
  masque).
- Analyse critique : ce que PatchCore détecte et rate, par type (en particulier `flip`, qui est l'image miroir d'une
  pièce saine), coût en téléchargement et en calcul, dépendance à ImageNet.

**Résultats (16/12)**
- `patchcore.evaluate_test` : même règle et mêmes colonnes que `train.evaluate_test` ; seuil **1,712** = 99e
  centile des 44 saines de validation (scores 1,37 à 1,73), fixé avant le test. Test lu une fois.
- **PatchCore : AUROC image 0,998 (IC 90 % 0,994 – 1,00), AUROC pixel 0,990 ; 91 défauts détectés sur 93,
  1 fausse alerte sur 22** (matrice [[21, 1], [2, 91]]).

| Défaut | AUROC auto-encodeur | AUROC PatchCore | Détectés AE | Détectés PatchCore |
|---|---|---|---|---|
| `bent` (25) | 0,34 | 1,00 | 0 | 25 |
| `color` (22) | 0,43 | 0,996 | 1 | 21 |
| `flip` (23) | 0,12 | 1,00 | 0 | 23 |
| `scratch` (23) | 0,31 | 0,996 | 0 | 22 |

- **Comparaison** (auto-encodeur relu depuis `models/ae_v1`, mêmes chiffres qu'en B6-9) :

| | Auto-encodeur `model-ae-v1` | PatchCore |
|---|---|---|
| AUROC image / pixel | 0,300 / 0,717 | 0,998 / 0,990 |
| Défauts détectés / fausses alertes | 1 / 93 ; 1 / 22 | 91 / 93 ; 1 / 22 |
| Construction | 9,6 min, 0,21 gCO₂eq | 3,6 min, 0,08 gCO₂eq |
| Fichiers à déployer | 0,75 Mo | 195 Mo (réseau 138 + banque 57) |
| Téléchargement | aucun | torchvision + poids, une fois |

- **Les 3 erreurs sont au ras du seuil** : une petite tache sombre près du trou (1,68), une rayure diffuse (1,66),
  une saine à 1,73. Taux de fausses alertes 1 sur 22 (4,5 %) mesuré sur trop peu de saines pour être précis.
- Faux défauts de validation 0,994, test 0,998 : cette fois cohérents (ils avaient trompé l'AE).
- `figures.comparison_heatmaps` (une échelle par méthode). Figures `b6_pc_confusion_test.png`,
  `b6_pc_scores_test.png`, `b6_pc_comparaison_heatmaps.png`, `b6_pc_rates_test.png` ; tableaux
  `reports/vision/evaluation/patchcore_test_*.csv`, `comparaison_ae_patchcore.csv`, `comparaison_par_type.csv`.
- Notebook parties 4 et 5 (analyse critique : PatchCore à retenir, AE baseline pédagogique ; limites : marge
  étroite, 22 saines, une seule catégorie, téléchargement et 195 Mo) ; 26 cellules. Tests : **111 passed**.

### Phase B6-14 — Industrialisation et livraison — ✅ 16/12
- `scripts/run_vision_pipeline.py --method patchcore` (Q38), même idempotence que l'auto-encodeur.
- Banque de mémoire et fiche versionnées avec DVC, tag `model-patchcore-v1` (Q37) ; section dans
  `docs/MODEL_VERSIONS.md`.
- Notebook (Q38), synthèse `docs/b6_deep_learning/B6_PATCHCORE.md`, README, journal, `CONTEXTE.md` ; push avec votre accord.

**Résultats (16/12)**
- `scripts/run_vision_pipeline.py --method patchcore` (auto-encodeur toujours par défaut) : `--coreset`, taille 224
  imposée, prérequis « poids du réseau » (arrêt propre avec `dvc pull models/backbones` sinon), mêmes sorties que
  l'AE ; `run.json` de l'AE inchangé (mêmes clés).
- **Lancé sur les vraies données : même md5 de banque (`5eb0cf83…`)**, AUROC image 0,998, pixel 0,990, 91 / 93,
  1 fausse alerte ; construction 252 s. Sorties dans `reports/vision/pipeline/metal_nut/patchcore-wrn50-10pc/`.
- **`model-patchcore-v1`** : `models/patchcore_v1/` (banque + fiche : décision, réseau, seuil 1,7118, métriques,
  limites, utilisation) versionné avec DVC (`0d2712cc….dir`), poussé dans la réserve locale ; section dans
  `docs/MODEL_VERSIONS.md` ; tag local `model-patchcore-v1`.
- Synthèse [docs/b6_deep_learning/B6_PATCHCORE.md](B6_PATCHCORE.md), README (arborescence, section PatchCore).
- Tests : options du script, pipeline PatchCore de bout en bout et idempotent ; **112 passed**.

## 5. Questions pour le formulaire

| # | Question | Recommandation |
|---|---|---|
| Q27 | Branche | **nouvelle branche `feature/b6-patchcore`** créée depuis `feature/b6-auto-encodeur` |
| Q28 ⭐ | Téléchargements | **autoriser `torchvision` et les poids d'un réseau, une fois**, puis hors ligne |
| Q29 ⭐ | Implémentation | **dans le projet** (`vision/patchcore.py`, torchvision seul) ; sinon anomalib |
| Q30 | Réseau pré-entraîné | **WideResNet-50-2** (réseau de l'article) ; sinon ResNet-18, plus léger |
| Q31 | Taille d'image | **224 × 224, image entière** ; sinon 256 recadré à 224 (article) ou 128 (comme l'AE) |
| Q32 | Images de la banque | **les 176 saines d'entraînement, sans augmentation** (article) ; sinon avec rotations |
| Q33 | Part du coreset | **10 %** ; sinon 1 % (plus rapide) ou 25 % |
| Q34 | Score de l'image | **pire patch (maximum de la carte)** ; sinon avec la repondération de l'article |
| Q35 | Seuil | **même règle que l'AE** : 99ᵉ centile des 44 saines de validation |
| Q36 ⭐ | Protocole de test | **réglages de l'article figés, test lu une fois** ; sinon étude de sensibilité étiquetée |
| Q37 | Versionnement | **DVC pour les poids du réseau et la banque, tag `model-patchcore-v1`** |
| Q38 | Livrables (plusieurs choix) | **notebook `IA_B6_PatchCore.ipynb`, synthèse, comparaison, option du pipeline** |

## 5 bis. Décisions (formulaire rempli le 16/12/2026)

Toutes les recommandations sont retenues, sans commentaire ni question libre.

| # | Décision |
|---|---|
| Q27 | Nouvelle branche `feature/b6-patchcore`, créée depuis `feature/b6-auto-encodeur` |
| Q28 | **Téléchargements autorisés** : `torchvision` (groupe `dl`) et les poids d'un seul réseau, une fois ; ensuite hors ligne |
| Q29 | Implémentation dans le projet : `vision/patchcore.py`, avec torchvision seul (pas d'anomalib) |
| Q30 | WideResNet-50-2 |
| Q31 | Images 224 × 224, image entière (pas de recadrage) |
| Q32 | Banque : les 176 saines d'entraînement, sans augmentation |
| Q33 | Coreset : 10 % |
| Q34 | Score de l'image : le pire patch (maximum de la carte) |
| Q35 | Seuil : 99ᵉ centile des 44 saines de validation, comme l'auto-encodeur |
| Q36 | Réglages de l'article figés avant le test ; test lu une seule fois ; pas d'étude de sensibilité |
| Q37 | DVC pour les poids du réseau et la banque, tag `model-patchcore-v1` |
| Q38 | Notebook `IA_B6_PatchCore.ipynb`, comparaison avec l'AE, synthèse `docs/b6_deep_learning/B6_PATCHCORE.md`, tests pytest, option `--method patchcore` du pipeline ; pas de support pour l'oral |

**Garde-fou de Q28** : si aucune version de `torchvision` compatible avec torch 2.15.0 n'existe pour Python 3.15
sous Windows, la phase B6-11 s'arrête avant toute installation et revient vers l'utilisateur.

## 6. Ordre et durée indicative

B6-11 → B6-12 → B6-13 → B6-14, une phase à la fois, chacune commitée avant la suivante. Durée mesurée au fil des
phases ; l'extraction des caractéristiques est la seule étape longue attendue.

## 7. Règles maintenues

- Aucun secret dans le code, la documentation, le journal ou le terminal ; recherche de secrets avant chaque commit.
- Images, poids et banques de mémoire jamais dans Git : DVC garde les octets.
- **Seules sorties réseau autorisées par ce plan** (si Q28 = oui) : l'installation de `torchvision` et un
  téléchargement de poids. Télémétrie MLflow coupée, CodeCarbon hors ligne.
- Test lu une seule fois pour PatchCore ; aucun réglage choisi sur le test.
- Aucun commit sur `main` ; aucun push, tag poussé ou PR sans accord.
