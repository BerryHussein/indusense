# Plan d'action — B6 (partie 1) : préparation des données images (MVTec AD, `metal_nut`)

_Projet `indusense`, 15/12/2026. Consigne : `../b6_deep_learning_donnees.md`. Plan validé ; les choix
ouverts ont été tranchés par le formulaire `docs/b6_deep_learning/FORMULAIRE_B6.md` (section 5 bis)._

---

## 1. La consigne en clair

Le Product Owner veut **repérer automatiquement les défauts visuels** sur les pièces produites, sans disposer
d'images de défauts annotées.

- **Approche retenue par la consigne** : un **auto-encodeur** (partie 2). On lui apprend à reconstruire **uniquement
  des pièces saines** ; ce qu'il reconstruit mal devient suspect. Aucun défaut annoté n'est nécessaire pour
  apprendre.
- **Cette partie 1 prépare les données** : sans images propres, bien normalisées et une augmentation réfléchie, la
  partie 2 ne peut pas fonctionner.

| Étape | Ce qui est demandé | Livrable |
|---|---|---|
| 1. Préparer | Télécharger `metal_nut`, charger, redimensionner (256 ou 128), normaliser dans [0, 1], réserver des saines pour la validation | Figure : saines et défauts après chargement |
| 2. Augmenter | Pipeline Albumentations sur les **saines d'entraînement** seulement | Figure : original contre versions augmentées ; paragraphe justifiant les transformations retenues **et écartées** |

**Point de réflexion imposé** : une augmentation géométrique forte est-elle pertinente sur un objet **centré** ? Le
défaut `flip` (écrou retourné) montre le piège : retourner une pièce saine en augmentation fabrique une image proche
d'un défaut, et apprend au modèle à la trouver « normale ».

## 2. Ce qui change par rapport aux TP précédents

| | TP B5 à B7 (maintenance) | B6 (vision) |
|---|---|---|
| Données | tableau (Gold parquet, 5 000 lignes), issu de notre pipeline médaillon | **images** MVTec AD, jeu académique **externe** à télécharger |
| Volume | quelques Mo | environ 90 Mo (une seule catégorie) |
| Apprentissage | supervisé (label « arrêt dans 7 jours ») | **non supervisé** : on n'apprend que des saines |
| Modèle (partie 2) | logistique, arbres | **auto-encodeur CNN** |
| Bibliothèques | scikit-learn, xgboost, shap | **albumentations, opencv, scikit-image, pillow** ; puis un framework DL |

C'est pourquoi on **sépare** ce travail du reste : nouvelle branche, code dans `src/indusense/vision/` (déjà amorcé en
B7-7), notebook, données, rapports et dépendances à part.

## 3. Constats techniques (vérifiés le 15/12)

| Point | Constat | Conséquence |
|---|---|---|
| Python du projet | 3.15.2 | — |
| albumentations, opencv-python-headless, scikit-image, pillow | résolus pour Python 3.15 (2.0.8 ; 5.1 ; 0.26 ; 13.0) — **corrigé en B6-0** : albumentations 2.0.8 et scikit-image 0.26 n'ont pas de version précompilée sous Windows ; retenus : 1.4.18 et 0.27.0rc1 | la partie 1 se fait dans le projet |
| TensorFlow | **indisponible** pour Python 3.15 (roues jusqu'à 3.14) | ne concerne que la **partie 2** ; décision à prendre maintenant pour ne pas devoir tout refaire (Q3) |
| PyTorch | disponible (2.15) | alternative à TensorFlow pour la partie 2 |
| `huggingface_hub` | disponible (2.7) | téléchargement du miroir sans écrire de code réseau à la main |
| Squelette B7-7 | `vision/dataset.py` (inventaire, contrôles, split) et `vision/anomaly.py` **déjà codés et testés** | on complète `dataset.py` (téléchargement, chargement, normalisation, masques) et `augment.py` |
| Licence MVTec AD | **CC BY-NC-SA 4.0** (usage non commercial, citation) | compatible avec un TP ; à citer dans la fiche des données ; images **jamais dans Git** |

## 4. Phases proposées

Chaque phase se termine par des contrôles **GO / NO GO**, une entrée de journal et un commit avec votre accord.

### Phase B6-0 — Cadrage, branche et environnement — ✅ 15/12
- Créer la branche `feature/b6-vision-donnees` (point de départ : Q1).
- Isoler l'environnement selon Q2 et Q3 :
  - recommandé : groupe de dépendances **`dl`** dans le projet (albumentations, opencv-python-headless,
    scikit-image, pillow, huggingface_hub), **sans** TensorFlow pour l'instant ;
  - le framework de la partie 2 est choisi maintenant (Q3) mais installé en partie 2.
- `config.py` : `MVTEC_CATEGORY = "metal_nut"`, chemins `data/mvtec/`, `reports/vision/`, taille d'image.
- `.gitignore` déjà prêt (`data/mvtec/`, `models/vision/`).

**Résultats (15/12)** :

- Branche `feature/b6-vision-donnees` créée depuis `feature/b7-optimisation-explicabilite`.
- Groupe `dl` installé, ajouté aux groupes par défaut (comme `ml`) : `albumentations==1.4.18`,
  `scikit-image>=0.27.0rc1`, `opencv-python-headless` 5.1, `pillow` 13.0, `huggingface_hub` 2.7. **Aucune version
  existante modifiée** (verrou comparé paquet par paquet : 14 ajouts, 0 changement, 0 retrait).
- **Deux écarts imposés par Python 3.15 sous Windows** (aucun compilateur C++ sur le poste) :
  - albumentations **1.4.18** au lieu de la 2.0.8 : les versions récentes (≥ 1.4.24) et AlbumentationsX dépendent
    de paquets compilés (`simsimd`, `stringzilla`, `numkong`) sans version précompilée pour 3.15. La 1.4.18 contient
    toutes les transformations retenues en Q8. Elle n'accepte pas de graine dans `Compose` : la reproductibilité
    passera par `random.seed` et `np.random.seed` (B6-3).
  - scikit-image **0.27.0rc1** (version préliminaire) : seule version précompilée pour 3.15 sous Windows ; exigée
    par albumentations 1.4.18. Non utilisée directement en partie 1.
- **Sorties réseau cachées coupées** : albumentations interrogeait `pypi.org` à l'import (constaté avec un garde qui
  bloque les connexions). `indusense.vision` positionne `NO_ALBUMENTATIONS_UPDATE=1`, `HF_HUB_DISABLE_TELEMETRY=1`
  et `HF_HUB_DISABLE_IMPLICIT_TOKEN=1` avant tout import : **0 tentative de connexion** ensuite.
- `config.py` : `MVTEC_CATEGORY = "metal_nut"`, `MVTEC_HF_REPO`, `MVTEC_HF_REVISION` (à figer en B6-1),
  `IMG_SIZE = 128`.
- Tests : 76 passed (test de la catégorie par défaut et test « aucune sortie réseau cachée » ajoutés).

### Phase B6-1 — Téléchargement et inventaire — ✅ 15/12
- `scripts/download_data.py --mvtec` (nom imposé par la consigne) :
  - télécharge le miroir Hugging Face `MSherbinii/mvtec-ad-metal-nut` dans `data/mvtec/metal_nut/` ;
  - **révision figée** (identifiant de commit du dépôt Hugging Face) : la même commande redonne les mêmes fichiers ;
  - **idempotent** : si les fichiers sont déjà là et que leurs empreintes correspondent, rien n'est retéléchargé ;
  - écrit un **manifeste** (chemin, taille, md5 de chaque image) pour vérifier l'intégrité ;
  - ce téléchargement est **la seule sortie réseau** du TP ; il demande votre accord (Q5).
- Inventaire (fonction `dataset.inventory` existante) : nombre d'images par partie et par défaut, contrôles :
  220 saines d'entraînement, 4 défauts (`bent`, `color`, `flip`, `scratch`), un masque par image défectueuse.
- Versionnement des images : selon Q6 (recommandé : **DVC**, comme le Gold, avec la réserve locale).
- Fiche des données `docs/b6_deep_learning/DONNEES_MVTEC.md` : source, licence, citation, structure, effectifs, révision, manifeste.

**Résultats (15/12)** — fiche [DONNEES_MVTEC.md](DONNEES_MVTEC.md) :

- Miroir inspecté avant téléchargement (métadonnées seules) : structure MVTec conforme, **166 Mo** (et non ~90 Mo
  comme l'annonce la consigne), révision `8db7371c…` (13/11/2025) figée dans `config.MVTEC_HF_REVISION`.
- `scripts/download_data.py --mvtec` (briques `dataset.download`, `build_manifest`, `verify`) : téléchargement
  limité à `metal_nut/` ; **manifeste md5** `data/manifests/mvtec_metal_nut.csv` (428 images et masques, dans Git) ;
  relance → « rien à télécharger » ; `--check` réseau coupé → 0 tentative de connexion.
- Inventaire : 220 saines d'entraînement, 22 saines de test, 93 défauts (bent 25, color 22, flip 23, scratch 23),
  93 / 93 masques ; images RVB 700 × 700, masques en niveaux de gris ; 4 contrôles OK. Split à graine fixe :
  176 train / 44 validation / 115 test.
- **Licence** : la page du miroir indique « MIT », mais les fichiers livrés (`license.txt`, `readme.txt`) sont ceux de
  MVTec : **CC BY-NC-SA 4.0** retenue, citation Bergmann et al. (CVPR 2019).
- **DVC** : `data/mvtec/metal_nut.dvc` (430 fichiers, 165,9 Mo), poussé dans la réserve locale ; `.gitignore` ajusté
  pour garder le pointeur dans Git. Tag `mvtec-metal-nut-v1` posé au commit.
- Tests : 79 passed (manifeste et vérification, révision figée, options du script).

### Phase B6-2 — Chargement, normalisation, split (étape 1 de la consigne) — ✅ 15/12
- `dataset.load_images` : lecture (pillow ou opencv), conversion RVB, **redimensionnement** à la taille retenue (Q4)
  avec une interpolation adaptée (aire pour réduire), valeurs **float32 dans [0, 1]**.
- Masques : même redimensionnement mais en **plus proche voisin** (un masque doit rester binaire 0 / 1).
- **Split** (fonction `dataset.split` existante, graine fixée) :
  - train : saines de `train/good` moins une part réservée ;
  - **validation : 20 % des saines d'entraînement** (Q7), servira à calibrer le seuil en partie 2 ;
  - test : `test/good` et les 4 défauts, **non utilisé** avant l'évaluation finale de la partie 2.
- Contrôles : formes identiques, valeurs dans [0, 1], aucune image défectueuse en train ou validation, train et
  validation disjoints, même split d'une exécution à l'autre, masques binaires.
- **Figure 1** : grille de saines et de défauts (un exemple par type), avec le masque superposé.
- Statistiques utiles pour la suite : moyenne et écart-type des pixels, variation de position et d'orientation des
  écrous (mesure l'invariance réelle de la scène, utile pour l'étape 2).

**Résultats (15/12)** — notebook `IA_B6_Vision_Donnees.ipynb`, partie 1 (16 cellules) :

- `dataset.load_images` (pillow + opencv, interpolation « aire », float32 dans [0, 1]), `load_masks` (plus proche
  voisin, {0, 1}), `prepare`, `prepare_checks` (8 contrôles OK), `pixel_stats` ; chargement en 9 s.
- Split : 176 train / 44 validation / 115 test. Plus petit défaut après réduction : 71 pixels (les rayures restent
  visibles en 128 × 128).
- Figure 1 `reports/vision/figures/b6_saines_defauts.png` (saines, un exemple par défaut, contour des masques).
- **Géométrie mesurée** (`dataset.geometry`, `orientations`, figure `b6_geometrie.png`) :
  - pièces centrées à ± 3,5 % près → la translation de ± 5 % suffit ;
  - écrou presque **symétrique au quart de tour** (auto-corrélation 0,91 à 90°) ;
  - orientations **uniformes** entre −45° et +45° (écart médian 23°, 34 % à ± 15° : valeurs d'une répartition
    uniforme) ; méthode vérifiée sur des rotations connues (erreur ≤ 1°).
  - les ergots ont un sens de rotation (roue à ailettes) ; la pièce `flip` montre l'**image miroir** → un
    retournement fabrique exactement ce défaut (argument supplémentaire pour l'écarter).
- **Point de vigilance Q8 déclenché** : la rotation légère (± 10°) ne couvre qu'une petite partie de la variation
  réelle ; une rotation quelconque reproduirait une variation présente dans les photos. Décision soumise à
  l'utilisateur avant B6-3.
- Tests : 83 passed (chargement, masques binaires, orientation sur rotation connue, géométrie, données réelles).

### Phase B6-3 — Augmentation (étape 2 de la consigne) — ✅ 15/12
- `augment.make_augmenter` : pipeline Albumentations appliqué **uniquement** aux saines d'entraînement, graine
  fixée (reproductible).
- Choix **justifiés par les défauts de `metal_nut`** (proposition, à arbitrer en Q8) :

  | Transformation | Proposition | Raison |
  |---|---|---|
  | Retournement horizontal / vertical | **écarté** | un écrou retourné ressemble au défaut `flip` : le modèle apprendrait à le juger normal |
  | Rotation légère (quelques degrés) | retenue, faible amplitude | l'écrou est centré, mais sa position varie un peu d'une photo à l'autre (mesuré en B6-2) |
  | Rotation forte (90°, 180°) | à décider selon la mesure de B6-2 | si les écrous sont photographiés dans toutes les orientations, elle reproduit une variation réelle ; sinon elle invente des cas |
  | Petite translation / échelle | retenue, faible | variation réelle de cadrage |
  | Luminosité / contraste légers | retenus | variation réelle d'éclairage |
  | Teinte / saturation | **écarté** | le défaut `color` est une tache de couleur : changer les couleurs des saines brouillerait ce signal |
  | Flou, bruit, découpe (« cutout ») | **écartés** | ressemblent à des rayures (`scratch`) ou à des manques de matière |

- **Figure 2** : une image originale et 8 versions augmentées.
- **Comparaison objet / texture** (point de réflexion) : sur une texture (tapis, bois), retournements et rotations
  ne changent pas la nature de l'image et sont sans danger ; sur un objet orienté comme l'écrou, ils peuvent
  fabriquer un défaut. Paragraphe rédigé, sans télécharger de texture (Q9).
- Contrôle : une augmentation garde la forme et la plage [0, 1] ; deux appels avec la même graine donnent la même
  image ; aucune transformation écartée n'est présente dans le pipeline.

**Résultats (15/12)** — notebook, partie 2 (26 cellules au total, exécuté sans erreur) :

- `vision/augment.py` : `make_augmenter` (Albumentations : `Affine` rotation 0–360°, translation ± 5 %, échelle
  ± 5 %, coins remplis par la couleur médiane du fond ; `RandomBrightnessContrast` ± 10 %), `augment_images`
  (graine via `random` et `numpy`), `augmentation_checks` (6 contrôles OK), liste `EXCLUDED`.
- Figures `b6_augmentations.png` (originale + 8 versions) et `b6_transformations_ecartees.png` (retournement contre
  `flip`, teinte contre `color`, bruit + flou contre `scratch`).
- Géométrie remesurée sur les images augmentées : orientations toujours uniformes ; décentrage jusqu'à ± 6 à 8 %
  (réel : ± 3,5 %), un peu plus large que le réel, sans aspect de défaut.
- Paragraphe de justification (tableau retenues / écartées) et comparaison objet / texture dans le notebook.
- Tests : 86 passed (reproductibilité, aucune transformation écartée, plage, fond).

### Phase B6-4 — Livraison — ✅ 15/12
- Notebook `IA_B6_Vision_Donnees.ipynb` (Q10) : parties 1 et 2, uniquement des appels au package et des figures.
- Figures enregistrées dans `reports/vision/figures/`.
- Tests pytest `tests/test_vision.py` complétés (chargement, normalisation, masques, split, augmentation).
- Synthèse courte `docs/b6_deep_learning/B6_DONNEES.md` (paragraphe de justification des transformations, demandé par la consigne),
  README, journal, `CONTEXTE.md`, push avec votre accord.

**Résultats (15/12)** :

- Synthèse [B6_DONNEES.md](B6_DONNEES.md) : ce qui a été fait, paragraphe de justification des transformations
  (livrable 4), tableau retenues / écartées, réflexion objet / texture, écarts et limites, suite.
- README : arborescence (`vision/`, `data/mvtec/`, `data/manifests/`, `reports/vision/`, `download_data.py`,
  notebook) et section « B6 (partie 1) » (téléchargement, vérification, notebook).
- `scripts/run_vision_pipeline.py` : message d'arrêt mis à jour (données et augmentation prêtes ; restent
  `model.py` et `train.py`).
- Vérifications : pytest **86 passed** ; notebook ré-exécuté (26 cellules, 24 s), figures régénérées identiques.

## 5. Questions pour le formulaire

| # | Question | Recommandation |
|---|---|---|
| Q1 | Point de départ de la nouvelle branche | depuis `feature/b7-optimisation-explicabilite` : on garde `config.py`, le squelette `vision/` et ses tests ; le reste du projet n'est pas touché |
| Q2 | Niveau de séparation | même dépôt et même projet uv, mais tout le DL dans `vision/`, un groupe `dl`, un notebook et des dossiers `data/mvtec/`, `reports/vision/` à part |
| Q3 | Framework de la partie 2 | **PyTorch** (disponible pour Python 3.15) ; sinon un environnement séparé en Python 3.14 pour TensorFlow (deux environnements à maintenir) |
| Q4 | Taille des images | **128 × 128** : entraînement rapide sur processeur ; 256 si la partie 2 dispose d'un GPU |
| Q5 | Téléchargement | accord pour télécharger `metal_nut` depuis le miroir Hugging Face (~90 Mo), révision figée |
| Q6 | Versionnement des images | **DVC** avec la réserve locale, comme le Gold ; sinon simple manifeste md5 |
| Q7 | Part des saines gardée pour la validation | **20 %** (44 images) |
| Q8 | Transformations retenues / écartées | tableau ci-dessus |
| Q9 | Comparaison objet / texture | paragraphe argumenté, sans télécharger de texture ; option : télécharger aussi une texture (`carpet`) |
| Q10 | Nom du notebook | `IA_B6_Vision_Donnees.ipynb` (cohérent avec les autres) ; ou `tp_deep_learning.ipynb` comme la consigne |
| Q11 | Mise en cache des images prétraitées | non (recalcul en quelques secondes) ; option : un fichier `.npz` hors Git |
| Q12 | Livrables écrits | notebook, paragraphe de justification, fiche des données, tests ; support pour l'oral en option |

## 5 bis. Décisions (formulaire rempli le 15/12/2026)

Toutes les propositions recommandées sont retenues ; aucun commentaire libre.

| # | Décision |
|---|---|
| Q1 | Branche `feature/b6-vision-donnees` créée **depuis `feature/b7-optimisation-explicabilite`** |
| Q2 | Même dépôt et même projet uv ; tout le DL à part : `src/indusense/vision/`, groupe `dl`, notebook dédié, `data/mvtec/`, `reports/vision/`, `models/vision/` |
| Q3 | Partie 2 en **PyTorch**, dans le projet actuel (Python 3.15) ; installé seulement en partie 2 |
| Q4 | Images en **128 × 128** |
| Q5 | **Accord** pour télécharger `metal_nut` (miroir Hugging Face `MSherbinii/mvtec-ad-metal-nut`) avec `scripts/download_data.py --mvtec`, révision figée, manifeste md5 |
| Q6 | Images versionnées par **DVC** avec la réserve locale (tag `mvtec-metal-nut-v1`) |
| Q7 | **20 %** des saines d'entraînement (44 images) réservées à la validation, graine fixe |
| Q8 | **Retenues** : rotation **0 à 360°** (révisée le 15/12 après la mesure de B6-2, voir ci-dessous ; initialement ± 10°), petite translation / échelle (± 5 %), luminosité / contraste légers (± 10 %). **Écartées** : retournements, teinte / saturation, flou, bruit, découpe |
| Q9 | Comparaison objet / texture : **paragraphe argumenté**, sans télécharger de texture |
| Q10 | Notebook **`IA_B6_Vision_Donnees.ipynb`** |
| Q11 | **Pas de cache** : images rechargées à chaque exécution |
| Q12 | Livrables : notebook et figures, paragraphe de justification (`docs/b6_deep_learning/B6_DONNEES.md`), fiche `docs/b6_deep_learning/DONNEES_MVTEC.md`, tests pytest. **Pas** de support pour l'oral |

Point de vigilance (Q8) : la rotation forte était écartée. La mesure de B6-2 a montré que les écrous sont
photographiés dans toutes les orientations (répartition uniforme, symétrie au quart de tour). **Décision révisée par
l'utilisateur le 15/12 : rotation de 0 à 360°.**

## 6. Ordre et durée indicative

B6-0 (30 min) → B6-1 (45 min) → B6-2 (1 h 30) → B6-3 (1 h 30) → B6-4 (45 min).

## 7. Règles maintenues

- Aucun secret dans le code ni la documentation ; images et modèles **jamais dans Git** (DVC pour les octets).
- Une seule sortie réseau : le téléchargement de B6-1, avec votre accord ; aucun modèle téléchargé.
- Le test (`test/`) n'est pas utilisé pour faire des choix ; il sert seulement à l'affichage de contrôle en partie 1
  et à l'évaluation finale en partie 2.
- Graine fixée partout ; pas de commit sur `main` ; push et PR avec votre accord.
