# Plan d'action — B6 (partie 2) : auto-encodeur et détection d'anomalies

_Consigne : `b6_deep_learning_auto_encodeur.md` (dossier du TP). Prérequis fait : B6 partie 1
([B6_DONNEES.md](B6_DONNEES.md)), sur la branche `feature/b6-vision-donnees`._

## 1. La consigne en clair

On n'a pas d'images de défauts pour apprendre. On entraîne donc un **auto-encodeur** à **reconstruire des pièces
saines**. Une pièce qu'il reconstruit mal est suspecte : l'**erreur de reconstruction** sert de score d'anomalie.

| Étape | Ce qu'on fait | Attendu |
|---|---|---|
| 1. Concevoir | 3 convolutions (encodeur) + 3 déconvolutions (décodeur), sortie sigmoïde | `summary()` commenté : nombre de paramètres, taille du goulot, **ratio de compression** |
| 2. Entraîner | cible = entrée, Adam, perte MSE (et essai SSIM) | courbes train / validation, exemples de reconstruction, run **MLflow** |
| 3. Score et seuil | erreur par image ; seuil réglé **sur les saines de validation** | histogramme saines contre défauts avec le seuil ; réflexion rappel / fausses alertes |
| 4. Heatmaps et évaluation | carte d'erreur par pixel : original, reconstruction, heatmap, masque | **AUROC image** (et pixel), matrice de confusion, **analyse critique des ratés** |

**Livrables** :
- notebook exécuté de bout en bout ;
- `summary()` commenté ;
- figure de heatmaps sur de vrais défauts ;
- métriques chiffrées et matrice de confusion ;
- paragraphe d'analyse critique.

**Le piège central** est donné par la consigne. Si le goulot garde presque autant de valeurs que l'image, le
modèle apprend à recopier son entrée. Il reconstruit alors aussi les défauts, et le signal d'anomalie disparaît.
L'un des objectifs du TP est de **comprendre pourquoi un auto-encodeur simple peut échouer**.

## 2. Constats avant de commencer

- **Framework.** La consigne demande Keras / TensorFlow, mais TensorFlow n'existe pas pour Python 3.15. La décision
  de la partie 1 (Q3) est de passer à **PyTorch**. Une version CPU de PyTorch existe pour Python 3.15 sous Windows
  (torch 2.15.0, 127 Mo). **Écart à noter dans les livrables.**
- **Pas de GPU** (aucune carte NVIDIA détectée) ; 12 threads processeur. Avec des images 128 × 128, 176 images et
  un petit réseau, l'entraînement sur processeur reste raisonnable. La durée sera mesurée à la première phase
  d'entraînement, pas devinée.
- **Ce qui existe déjà** :

| Élément | État |
|---|---|
| `vision/dataset.py`, `augment.py`, `figures.py` | prêts (partie 1) |
| `vision/anomaly.py` | codé et testé (B7-7) : carte d'erreur, score par image (moyenne du 1 % des pixels les plus mal reconstruits), seuil au 99e centile, AUROC, heatmap |
| `vision/model.py`, `train.py` | squelettes à écrire |
| `scripts/run_vision_pipeline.py` | squelette, à rendre exécutable ; certains appels ne correspondent plus aux signatures de la partie 1 |
| MLflow et CodeCarbon | réutilisés tels quels (`maintenance.train.mlflow_setup`, `maintenance.carbon.measure`) : télémétrie coupée, hors ligne |

- **Le piège, chiffré sur l'architecture du squelette.** Entrée 128 × 128 × 3 = 49 152 valeurs. Trois convolutions
  de pas 2 (32, 64 puis 128 canaux) donnent un goulot de 16 × 16 × 128 = **32 768 valeurs**. Le **ratio de
  compression vaut 1,5** : le modèle peut presque recopier l'image. Il faut donc comparer avec un goulot
  **resserré** sans changer la structure 3 + 3. Exemple : 8 canaux au goulot → 2 048 valeurs, ratio 24.
- **Problème de méthode.** La validation ne contient que des saines, donc on ne peut pas y calculer d'AUROC pour
  **choisir** entre deux variantes. Si l'on choisit sur le test, le résultat devient optimiste, et la règle des TP
  précédents est de ne lire le test qu'une fois. Solution proposée (Q6) : de **faux défauts** dessinés sur les
  saines de validation (rayures, taches de couleur) servent à choisir. Le test est lu une seule fois à la fin.
- **Résultats attendus réalistes.** Le défaut `flip` (pièce retournée, même matière, même forme) sera probablement
  **mal détecté** par un auto-encodeur, car rien n'y est « mal reconstructible ». Cela fera partie de l'analyse
  critique.

## 3. Ce qui change par rapport à la partie 1

| | Partie 1 | Partie 2 |
|---|---|---|
| Sujet | données (chargement, augmentation) | modèle (apprentissage, score, évaluation) |
| Nouvelles dépendances | albumentations, opencv… | **torch** (CPU) ; pas de torchvision |
| Sorties | figures | modèle, runs MLflow, émissions, métriques, heatmaps |
| Test | affichage seulement | **lu une seule fois**, pour l'évaluation finale |

## 4. Phases

### Phase B6-5 — Cadrage et environnement — ✅ 15/12
- Branche (Q13).
- Ajouter `torch` au groupe `dl`, puis vérifier par comparaison du verrou qu'aucune version existante ne change.
- Vérifier qu'aucune sortie réseau cachée n'apparaît à l'import de torch.
- Fixer la reproductibilité : graines, algorithmes déterministes, nombre de threads.
- Test rapide : un pas d'entraînement sur des images aléatoires, deux fois → résultats identiques.

**Résultats (15/12)** :

- Branche `feature/b6-auto-encodeur` créée depuis `feature/b6-vision-donnees` ; plan et formulaire commités.
- `torch==2.15.0` ajouté au groupe `dl` : version **CPU** (`2.15.0+cpu`), seuls torch, sympy, mpmath et setuptools
  installés sur le poste.
- **Verrou comparé** : 22 ajouts, 0 retrait, **1 changement** : `nvidia-nccl-cu13` 2.32.7 → 2.30.7. Ce paquet
  (dépendance de xgboost) et les 18 autres `nvidia-*` / `cuda-*` / `triton` ne concernent **que Linux avec GPU** :
  rien n'est installé ni modifié sous Windows.
- **Aucune sortie réseau** à l'import de torch ni pendant un pas d'entraînement (garde qui bloque les connexions :
  0 tentative). Import + 1 pas : 7 s (44 s au tout premier import, fichiers neufs analysés par l'antivirus).
- `model.setup_torch(seed)` : graines random / numpy / torch, algorithmes déterministes, **6 threads fixés** (sur
  processeur, l'ordre des sommes dépend du nombre de threads).
- Tests : 88 passed (même graine → poids identiques à l'octet ; autre graine → différents ; version CPU).
- Le pipeline DL voit désormais torch : seul l'auto-encodeur manque (arrêt propre, code 3).

### Phase B6-6 — L'auto-encodeur (étape 1) — ✅ 15/12
- `vision/model.py` :
  - `make_autoencoder(img_size, channels, bottleneck)` : 3 convolutions de pas 2, puis 3 déconvolutions, sortie
    sigmoïde ;
  - `summary(model)` : tableau des couches (forme de sortie, paramètres), car PyTorch n'a pas de `summary()` comme
    Keras ;
  - `compression_ratio`.
- Perte **SSIM** écrite dans le projet (une vingtaine de lignes), **vérifiée contre `skimage.metrics`** (déjà
  installé) ; pas de nouvelle dépendance.
- Notebook, partie 1 : `summary()` des deux variantes de goulot, nombre de paramètres et ratio commentés.

| Variante | Canaux de l'encodeur | Goulot | Ratio | Paramètres (calculés) |
|---|---|---|---|---|
| A « large » (squelette) | 32, 64, 128 | 16 × 16 × 128 = 32 768 | 1,5 | ≈ 186 000 |
| B « étroit » | 32, 64, 8 | 16 × 16 × 8 = 2 048 | 24 | ≈ 48 000 |

- Tests : formes, sortie dans [0, 1], nombre de paramètres, ratio, SSIM identique à scikit-image.

**Résultats (15/12)** — notebook `IA_B6_AutoEncodeur.ipynb`, partie 1 (18 cellules, exécuté sans erreur) :

- `vision/model.py` : `make_autoencoder(img_size, filters="A"|"B")` (3 Conv2d de pas 2 + ReLU, 3 ConvTranspose2d,
  sigmoïde ; poids initialisés avec la graine), `summary` (équivalent Keras par « hooks »), `parameter_count`,
  `bottleneck` / `compression_ratio`, `describe_variants`, `to_tensor` / `to_numpy`, `ssim_map` / `ssim`,
  `make_loss("mse"|"ssim")`.
- **Mesuré** : A = **186 371** paramètres, goulot 32 768, **ratio 1,5** ; B = **48 011** paramètres, goulot 2 048,
  **ratio 24**. La première convolution agrandit la représentation (49 152 → 131 072 valeurs). Chaque case du goulot
  (grille 16 × 16) décrit un carré de 8 × 8 pixels (192 valeurs) avec un champ de vision de 15 × 15 pixels : A
  dispose de 128 valeurs pour 192, B de 8.
- **SSIM** identique à scikit-image : écart 3e-16 en double précision (même fenêtre gaussienne 11 × 11, σ = 1,5).
- **MSE contre SSIM** sur une pièce saine : une rayure fine (46 pixels) pèse 0,52 fois un éclairage + 0,05 en MSE,
  0,74 fois en SSIM : la SSIM est relativement plus sensible au détail local, mais l'écart est modeste.
- Figure `reports/vision/figures/b6_ae_goulot.png` (valeurs transportées couche par couche, A contre B).
- Prérequis du pipeline DL complétés (« entraînement écrit ») ; il s'arrête maintenant sur la seule absence de
  `train.fit`. Tests : 94 passed.

### Phase B6-7 — Entraînement (étape 2) — ✅ 15/12
- `vision/train.py` :
  - `fit` : Adam ; **augmentation à la volée** sur les saines d'entraînement (nouvelles versions à chaque époque) ;
    perte de validation sur les 44 saines **non augmentées** ; on garde le modèle de la meilleure époque en
    validation ;
  - `reconstruct` ;
  - `save` : `model.pt` et `card.json` dans `models/vision/` (hors Git).
- **MLflow** : expérience `indusense-vision`. Chaque run enregistre les paramètres, les pertes par époque, la
  durée et les émissions **CodeCarbon**.
- **Étude** : 4 entraînements, goulot (A / B) × perte (MSE / SSIM), même graine et même nombre d'époques (Q15, Q16).
- Notebook, partie 2 : courbes d'apprentissage, reconstructions de saines de validation, tableau durée / CO₂.

**Résultats (15/12)** — notebook, partie 2 (28 cellules au total, exécuté sans erreur) :

- `vision/train.py` : `fit` (augmentation à la volée, graine + numéro d'époque ; meilleure époque gardée ; MSE et
  SSIM de validation suivies pour tous), `reconstruct`, `save` / `load` (`model.pt` + `card.json`),
  `train_variant`, `log_run` (MLflow, run remplacé à la relance), `run_study`, `read_study`.
- **Q17 révisée** : à 30 époques (6 pas par époque, 180 en tout), perte de validation encore 3 fois plus haute qu'à
  200 (B-MSE : 0,0043 contre 0,0015). Décision de l'utilisateur : **200 époques** (`config.EPOCHS`).

| Modèle | Paramètres | Meilleure époque | MSE validation | SSIM validation | Durée | gCO₂eq |
|---|---|---|---|---|---|---|
| A-MSE | 186 371 | 200 | 0,00087 | 0,884 | 6,2 min | 0,137 |
| A-SSIM | 186 371 | 198 | **0,00071** | **0,934** | 9,6 min | 0,214 |
| B-MSE | 48 011 | 200 | 0,00148 | 0,816 | 5,1 min | 0,113 |
| B-SSIM | 48 011 | 195 | 0,00141 | 0,847 | 8,2 min | 0,182 |

- Total : 29 min, 15,6 Wh, **0,65 gCO₂eq**. Reproductible : A-MSE et B-MSE redonnent exactement les pertes de
  l'essai de 200 époques fait avant l'étude.
- Lecture : A reconstruit mieux (16 fois plus de valeurs au goulot) et recopie des détails fins (encoche d'un
  ergot) que B lisse : comportement de quasi-copie attendu. Les modèles SSIM ont une MSE plus basse que les modèles
  MSE. Toutes les reconstructions sont floues (grain du métal perdu). Écart train / validation (A-MSE : 0,00057
  contre 0,00090) : le modèle s'habitue un peu aux 176 pièces malgré l'augmentation.
- Figures `b6_ae_courbes.png`, `b6_ae_reconstructions.png` ; tableaux `reports/vision/entrainement/` (étude,
  historiques, émissions) ; modèles dans `models/vision/metal_nut/ae-*/` (hors Git) ; 4 runs MLflow
  (`indusense-vision`).
- **Incident** : la première exécution de l'étude a échoué à l'enregistrement MLflow (apostrophe refusée dans un nom
  de paramètre), après 6 min de calcul. Noms MLflow passés en anglais technique, test qui écrit un vrai run ajouté,
  étude relancée.
- Le pipeline DL attend maintenant la seule variante retenue (`model.CHOSEN`, B6-8). Tests : 97 passed.

### Phase B6-8 — Score, seuil et choix de la variante (étape 3) — ✅ 15/12
- Score par image : `anomaly.image_scores`, sur la carte d'erreur qui correspond à la perte (MSE ou 1 − SSIM).
- **Seuil** réglé sur les 44 saines de validation (Q7).
- **Choix de la variante sans regarder le test** (Q6), sur des faux défauts ajoutés aux saines de validation :
  rayures fines, taches de couleur, petites zones déformées. On calcule une AUROC de validation par variante. La
  variante retenue est **écrite dans le plan avant la phase B6-9**.
- Réflexion rappel / fausses alertes (point de la consigne) : courbe « défauts détectés / fausses alertes » selon
  le seuil, lue avec le coût métier (une pièce défectueuse livrée coûte plus cher qu'un contrôle manuel de trop).
- Notebook, partie 3.

**Résultats (15/12)** — notebook, partie 3 (39 cellules au total, exécuté sans erreur) :

- `vision/synthetic.py` : faux défauts sur les 44 saines de validation, avec masques (rayure 1 pixel, tache
  colorée, déformation par copier-coller tourné) ; médianes 24, 75 et 176 pixels modifiés. `anomaly.py` : carte
  1 − SSIM, AUROC pixel, courbe du seuil. `train.py` : `evaluate_runs`, `choose_run`, `SELECTION_RULE`.
- **Écart au plan, accord de l'utilisateur** : la carte SSIM est piégée par le fond noir (pour A-SSIM, 100 % du
  « 1 % pire » sur le fond → AUROC 0,50). Choix étendu aux 8 combinaisons modèle × carte, sur la seule validation.

| Modèle | Carte | AUROC image | Rayure | Tache | Déformation | AUROC pixel |
|---|---|---|---|---|---|---|
| **A-SSIM** | **MSE** | **0,798** | 0,976 | 0,830 | 0,588 | 0,831 |
| A-MSE | MSE | 0,739 | 0,913 | 0,710 | 0,594 | 0,833 |
| A-MSE | SSIM | 0,716 | 0,858 | 0,788 | 0,502 | 0,857 |
| B-SSIM | MSE | 0,680 | 0,886 | 0,571 | 0,584 | 0,819 |
| B-MSE | MSE | 0,661 | 0,867 | 0,548 | 0,567 | 0,821 |
| B-SSIM | SSIM | 0,626 | 0,744 | 0,639 | 0,497 | 0,814 |
| B-MSE | SSIM | 0,566 | 0,663 | 0,545 | 0,489 | 0,842 |
| A-SSIM | SSIM | 0,503 | 0,500 | 0,510 | 0,500 | 0,814 |

- **VARIANTE RETENUE, FIGÉE AVANT LE TEST : A-SSIM (goulot large, entraîné en SSIM), noté avec la carte MSE,
  seuil 0,0210** (99e centile des 44 saines de validation). Écart avec la suivante : 0,059 (> 0,01). Enregistrée
  dans `model.CHOSEN = ("A", "ssim", "mse")`.
- **Surprise** : le goulot large (ratio 1,5) bat le goulot étroit partout. B reconstruit tout dans un flou qui
  donne une erreur forte même sur les saines ; A reconstruit bien les saines et ne recopie pas les petits défauts
  (rayures 0,976). Les déformations restent mal vues par tous (≤ 0,59).
- Au seuil : 37 faux défauts sur 132 détectés (31 rayures / 44, 4 taches, 2 déformations), 1 saine sur 44 en
  fausse alerte. Arbitrage : 5 % de fausses alertes → 44 % détectés ; 10 % → 52 % ; 20 % → 63 % ; 30 % → 79 %.
- Figures `b6_ae_faux_defauts.png`, `b6_ae_scores_validation.png`, `b6_ae_seuil_validation.png`.
- Pipeline DL : s'arrête désormais sur « pipeline de bout en bout réécrit (B6-10) ». Tests : 101 passed.

### Phase B6-9 — Heatmaps et évaluation sur le test (étape 4) — ✅ 15/12
- **Lecture unique du test** (115 images) pour les 4 variantes. La variante retenue en B6-8 reste la
  recommandation, quel que soit le classement sur le test (même règle qu'en B7-8).
- Métriques :
  - **AUROC image** et **AUROC pixel** (avec les masques), plus un intervalle de confiance par bootstrap ;
  - matrice de confusion au seuil ;
  - détection **par type de défaut** (`bent`, `color`, `flip`, `scratch`).
- Figures :
  - histogramme des scores des saines contre ceux des défauts, avec le seuil ;
  - heatmaps « original | reconstruction | heatmap | masque » sur de vrais défauts de chaque type ;
  - cas ratés.
- **Analyse critique** : ce qui marche, ce qui échoue, pourquoi (goulot, identité, `flip`, petites rayures en
  128 × 128), pistes (PatchCore / PaDiM, auto-encodeur débruiteur, 256 × 256).
- Notebook, partie 4.

**Résultats (15/12)** — notebook, partie 4 (52 cellules au total, exécuté sans erreur) ; test lu une fois, seuils
de validation, modèle retenu inchangé :

- `anomaly.py` : `bootstrap_auroc` (IC stratifié), `confusion` ; `train.py` : `evaluate_test`, `chosen_key`,
  `image_scores_for` ; `figures.py` : `heatmaps`, `confusion_figure`. Tableaux `reports/vision/evaluation/`.
- **Modèle retenu (A-SSIM, carte MSE) : AUROC image 0,300 (IC 90 % : 0,183 – 0,431), sous le hasard ; AUROC
  pixel 0,717.** Au seuil 0,0210 : 1 défaut détecté sur 93, 1 fausse alerte sur 22. Par défaut (contre les saines) :
  `bent` 0,34, `color` 0,43, `flip` 0,12, `scratch` 0,31. Les 8 combinaisons : 0,25 à 0,61. La meilleure au test,
  A-SSIM en carte SSIM (0,61, IC 0,52 – 0,70), avait un score entièrement pris par le fond en validation (0,50) ;
  elle n'a pas été retenue et sa cause n'a pas été analysée ; aucune combinaison n'est exploitable.
- **Diagnostic** : les défauts réels sont **mieux reconstruits** que les saines (0,29 contre les saines de
  validation) ; le modèle recopie ergot tordu, rayure et pièce retournée (piège de l'identité) ; seule la tache de
  couleur ressort sur la heatmap ; le score suit la luminosité de la pièce (défauts un peu plus sombres : 0,387
  contre 0,418) ; artefact de bord du modèle SSIM (78 % du « 1 % pire » sur la bordure : la perte SSIM ignorait les
  5 pixels du bord, erreur de conception), **secondaire** (sans le bord : 0,303).
- **Les faux défauts de validation ont trompé le choix** (validation 0,80, test 0,30) : trop contrastés.
- Analyse critique dans le notebook : chaîne reproductible et localisation partielle, détection inutilisable ;
  pistes : PatchCore / PaDiM, SSIM avec bords, score limité à la pièce, normalisation de luminosité, auto-encodeur
  débruiteur / MemAE, validation sur de vrais défauts réservés.
- Figures `b6_ae_confusion_test.png`, `b6_ae_scores_test.png`, `b6_ae_heatmaps_test.png`. Tests : 104 passed.


### Phase B6-10 — Industrialisation et livraison ✅ 15/12
- `scripts/run_vision_pipeline.py` rendu exécutable de bout en bout avec la variante retenue. Il doit être
  **idempotent** : relancé, il redonne le même score et remplace son run MLflow.
- Tests complétés ; synthèse `docs/b6_deep_learning/B6_AUTOENCODEUR.md` (summary commenté, métriques, analyse critique, écarts).
- README, journal, `CONTEXTE.md`, état des lieux ; push avec votre accord.
- Modèle retenu versionné avec DVC, tag `model-ae-v1` (Q23).

**Résultats (15/12)**
- Script réécrit : valeurs par défaut prises dans `model.CHOSEN`, contrôles des arguments (taille multiple de 8),
  étapes 0 à 6 (prérequis, données, entraînement, test, CSV, heatmaps, `run.json`), expérience MLflow
  `indusense-vision-pipeline`. Sorties dans `reports/vision/pipeline/metal_nut/ae-A-ssim-mse/`.
- **Relancé sur les vraies données : même md5 de poids que l'étude (`25c76d15…`)**, AUROC image 0,300, pixel 0,717,
  1 défaut détecté sur 93 ; meilleure époque 198, 521 s. Un seul run MLflow après deux lancements.
- **`model-ae-v1`** : `models/ae_v1/` (poids + fiche `card.json`, décision « NON utilisable ») versionné avec DVC,
  poussé dans la réserve locale ; section dans `docs/MODEL_VERSIONS.md`. Tag local `model-ae-v1`.
- Synthèse [docs/b6_deep_learning/B6_AUTOENCODEUR.md](B6_AUTOENCODEUR.md), README (section B6 partie 2), notebook 52 cellules OK.
- Tests : **105 passed** (dont pipeline de bout en bout idempotent sur de vraies images réduites).

## 5. Questions pour le formulaire

| # | Question | Recommandation |
|---|---|---|
| Q13 | Branche | **nouvelle branche `feature/b6-auto-encodeur`** créée depuis `feature/b6-vision-donnees` (une branche par consigne, comme jusqu'ici) ; sinon, continuer sur `feature/b6-vision-donnees` |
| Q14 | Installation de PyTorch | **torch 2.15.0 CPU** dans le groupe `dl` (127 Mo, seul téléchargement de la partie 2) ; pas de torchvision |
| Q15 | Variantes d'architecture | **deux goulots** : A « large » (ratio 1,5, celui du squelette) et B « étroit » (ratio 24), toujours 3 conv + 3 déconv ; option : un troisième goulot intermédiaire |
| Q16 | Pertes | **MSE et SSIM** (les deux demandées par la consigne), soit 4 entraînements ; SSIM codée dans le projet et vérifiée contre scikit-image |
| Q17 | Budget d'entraînement | **30 époques** (valeur de `config.EPOCHS`), lots de 32, Adam à 1e-3, meilleure époque gardée en validation ; à réduire si la durée mesurée en B6-7 dépasse ~10 min par entraînement |
| Q18 | Choix de la variante sans le test | **faux défauts sur les saines de validation** (rayures, taches, déformations) ; sinon, choisir le goulot étroit et MSE **par raisonnement**, sans comparaison ; à éviter : choisir sur le test |
| Q19 | Règle du seuil | **99e centile des scores des saines de validation** (déjà codé) ; autre choix : moyenne + 3 écarts-types ; dans tous les cas, courbe rappel / fausses alertes montrée |
| Q20 | Score par image | **moyenne du 1 % des pixels les plus mal reconstruits** (déjà codé : un petit défaut ne se perd pas) ; sinon erreur moyenne sur toute l'image |
| Q21 | Taille des images | **128 × 128**, comme en partie 1 ; option : un essai en 256 × 256 si une rayure ratée l'exige (4 fois plus long) |
| Q22 | Suivi | **MLflow local** (expérience `indusense-vision`, télémétrie coupée) et **CodeCarbon hors ligne**, comme en B7 |
| Q23 | Versionnement du modèle retenu | **DVC + tag `model-ae-v1`** comme `model-v1` / `model-v2` ; sinon, modèle seulement en local (régénérable par le script) |
| Q24 | Notebook | **`IA_B6_AutoEncodeur.ipynb`** (dans la logique des autres noms) ; ou `tp_deep_learning.ipynb` comme la consigne |
| Q25 | Comparaison avec PatchCore (« Pour aller plus loin ») | **non** : il faudrait télécharger un réseau pré-entraîné (règle « aucun modèle téléchargé ») ; mentionné dans l'analyse critique seulement |
| Q26 | Livrables écrits | notebook, synthèse `docs/b6_deep_learning/B6_AUTOENCODEUR.md` avec summary commenté et analyse critique, tests ; support pour l'oral en option |

## 5 bis. Décisions (formulaire rempli le 15/12/2026)

Toutes les propositions recommandées sont retenues ; aucun commentaire libre.

| # | Décision |
|---|---|
| Q13 | Nouvelle branche **`feature/b6-auto-encodeur`**, créée depuis `feature/b6-vision-donnees` |
| Q14 | **torch 2.15.0 CPU** dans le groupe `dl` (seul téléchargement de la partie 2) ; pas de torchvision ; verrou et sorties réseau vérifiés |
| Q15 | **Deux goulots** : A « large » (32, 64, 128 canaux ; ratio 1,5) et B « étroit » (32, 64, 8 ; ratio 24), toujours 3 conv + 3 déconv |
| Q16 | Pertes **MSE et SSIM** (4 entraînements) ; SSIM codée dans le projet, vérifiée contre scikit-image |
| Q17 | **200 époques** (révisé le 15/12 en B6-7 ; initialement 30), lots de 32, Adam à 1e-3, meilleure époque en validation gardée |
| Q18 | Choix de la variante sur des **faux défauts dessinés sur les saines de validation** ; variante écrite dans le plan avant la lecture du test. **Étendu le 15/12 (B6-8)** aux 8 combinaisons modèle × carte d'erreur (MSE, SSIM), la carte SSIM étant instable sur le fond noir |
| Q19 | Seuil : **99e centile** des scores des 44 saines de validation ; courbe défauts détectés / fausses alertes montrée |
| Q20 | Score par image : **moyenne du 1 % des pixels les plus mal reconstruits** |
| Q21 | Images en **128 × 128** |
| Q22 | **MLflow local** (expérience `indusense-vision`, télémétrie coupée) et **CodeCarbon hors ligne** |
| Q23 | Modèle retenu versionné par **DVC**, tag **`model-ae-v1`** |
| Q24 | Notebook **`IA_B6_AutoEncodeur.ipynb`** |
| Q25 | **Pas de PatchCore** (réseau pré-entraîné à télécharger) ; mentionné dans l'analyse critique |
| Q26 | Livrables : notebook exécuté, summary commenté, métriques, matrice de confusion, heatmaps, analyse critique (notebook et `docs/b6_deep_learning/B6_AUTOENCODEUR.md`), tests pytest, pipeline DL en une commande. **Pas** de support pour l'oral |

## 6. Ordre et durée indicative

B6-5 (30 min) → B6-6 (1 h) → B6-7 (1 h 30, entraînements compris) → B6-8 (1 h) → B6-9 (1 h 30) → B6-10 (1 h).

## 7. Règles maintenues

- Aucun secret dans le code ni la documentation ; images et modèles **jamais dans Git** (DVC pour les octets).
- Sorties réseau limitées à l'installation de torch, avec votre accord ; **aucun modèle pré-entraîné téléchargé** ;
  aucune sortie réseau cachée (vérifiée à l'import).
- Le test n'est utilisé pour **aucun choix** (architecture, perte, seuil) : il est lu une fois, en B6-9.
- Graine fixée partout ; pas de commit sur `main` ; push et PR avec votre accord.
