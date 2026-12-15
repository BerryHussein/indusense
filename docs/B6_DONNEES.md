# B6 (partie 1) — Préparation des données images : synthèse

Consigne : `b6_deep_learning_donnees.md` (dossier du TP). Plan : [PLAN_B6.md](PLAN_B6.md) ; choix :
[FORMULAIRE_B6.md](FORMULAIRE_B6.md) ; fiche des données : [DONNEES_MVTEC.md](DONNEES_MVTEC.md).
Notebook : `IA_B6_Vision_Donnees.ipynb` (parties 1 et 2). Branche : `feature/b6-vision-donnees`.

## 1. Ce qui a été fait

| Étape | Résultat |
|---|---|
| Données | MVTec AD, catégorie `metal_nut`, miroir Hugging Face à **révision figée** ; 166 Mo ; manifeste md5 (428 fichiers) dans Git, octets suivis par **DVC** (tag `mvtec-metal-nut-v1`) |
| Inventaire | 220 saines d'entraînement, 22 saines de test, 93 défauts (`bent` 25, `color` 22, `flip` 23, `scratch` 23) et leurs 93 masques |
| Préparation | redimensionnement en **128 × 128** (interpolation « aire » ; plus proche voisin pour les masques), normalisation **[0, 1]** en float32, masques binaires {0, 1} ; 8 contrôles OK |
| Split | **176 train / 44 validation / 115 test** ; validation = 20 % des **saines** d'entraînement (graine 0), réservée au calibrage du seuil de la partie 2 |
| Géométrie mesurée | pièces centrées à ± 3,5 % près ; écrou presque symétrique au quart de tour ; **orientations uniformes** ; le défaut `flip` est l'image miroir de la pièce |
| Augmentation | Albumentations, **uniquement sur les saines d'entraînement** ; 6 contrôles OK ; reproductible (graine) |
| Tests | `tests/test_vision.py` : chargement, normalisation, masques, split, orientation, augmentation (86 tests du projet passent) |

Figures (`reports/vision/figures/`) :

- `b6_saines_defauts.png` — saines et un exemple par défaut, contour des masques (livrable 2) ;
- `b6_geometrie.png` — cadrage, surface et orientations des pièces ;
- `b6_augmentations.png` — une pièce originale et 8 versions augmentées (livrable 3) ;
- `b6_transformations_ecartees.png` — chaque transformation écartée à côté du défaut qu'elle imite.

## 2. Transformations retenues et écartées (livrable 4)

Pour `metal_nut`, l'auto-encodeur n'apprend que des pièces saines : tout ce qu'il apprend à reconstruire devient
« normal ». L'augmentation doit donc reproduire les variations **réellement présentes** dans les photos de pièces
saines, et ne jamais donner à une pièce saine l'aspect d'un défaut. Nous retenons une **rotation quelconque (0 à
360°)** : la mesure montre que les écrous sont photographiés dans toutes les orientations. Elle était d'abord limitée
à ± 10°, et la décision a été révisée après cette mesure. S'y ajoutent une **petite translation et une petite échelle
(± 5 %)**, car les pièces sont centrées à ± 3,5 % près et à distance constante, et une **variation légère de
luminosité et de contraste (± 10 %)**. Les coins découverts par la rotation sont remplis par la couleur mesurée du
fond. Nous écartons les **retournements** : les ergots de l'écrou ont un sens de rotation, et l'image miroir d'une
pièce saine est exactement le défaut `flip`. Nous écartons aussi la **teinte et la saturation**, qui imitent le défaut
`color`, le **flou et le bruit**, qui effacent la texture fine où se lisent les rayures (`scratch`), et la
**découpe**, qui imite un manque de matière. Remesurées, les images augmentées gardent des orientations uniformes ;
elles sont un peu plus décentrées que les vraies photos (± 6 à 8 % contre ± 3,5 %), sans ressembler à un défaut.

| Transformation | Décision | Raison |
|---|---|---|
| Rotation 0 à 360° | retenue | orientations uniformes dans les photos réelles |
| Translation ± 5 %, échelle ± 5 % | retenues | variations de cadrage réelles et faibles |
| Luminosité / contraste ± 10 % | retenues | petites variations d'éclairage |
| Retournements | écartés | fabriquent le défaut `flip` |
| Teinte / saturation | écartées | imitent le défaut `color` |
| Flou, bruit | écartés | masquent les rayures (`scratch`) |
| Découpe | écartée | imite un manque de matière (`bent`) |

## 3. Point de réflexion : objet centré contre texture

Sur un **objet orienté** comme `metal_nut`, la géométrie fait partie de la définition du normal. Chaque
transformation géométrique se juge donc une par une, en regardant ce que les photos contiennent déjà. Ici, toutes
les rotations existent, mais aucun miroir. Sur une **texture** (tapis, bois, grille), il n'y a ni haut ni bas, ni
endroit ni envers : retournements et rotations sont sans danger. Les défauts y sont locaux (trou, fil tiré, tache) ;
ce sont plutôt le flou, le bruit et la découpe qu'il faut alors éviter. L'augmentation dépend de la définition du
« normal » propre à chaque catégorie, et **cette définition se vérifie sur les données** : la rotation forte,
écartée par intuition, s'est révélée réaliste une fois mesurée.

## 4. Écarts et limites

- **Python 3.15 sous Windows** : albumentations **1.4.18** au lieu de la 2.x, et scikit-image 0.27.0rc1. Ce sont les
  seules versions installables sans compilateur. La 1.4.18 n'accepte pas de graine dans `Compose` : la
  reproductibilité passe par `random.seed` et `np.random.seed`.
- **TensorFlow est indisponible pour Python 3.15** : la partie 2 se fera en **PyTorch**.
- **Taille** : 166 Mo, et non ~90 Mo comme l'annonce la consigne.
- **Licence** : la page du miroir indique « MIT », mais les fichiers livrés sont sous **CC BY-NC-SA 4.0** (MVTec) ;
  usage pédagogique non commercial, citation Bergmann et al. (CVPR 2019).
- **Aucune sortie réseau cachée** : la vérification de version d'albumentations et la télémétrie Hugging Face sont
  coupées à l'import de `indusense.vision`. La seule sortie réseau est le téléchargement, fait avec accord.
- Le test n'a servi à aucun choix : il sert seulement à l'affichage de contrôle.

## 5. Suite (partie 2)

Auto-encodeur convolutif en PyTorch, entraîné sur les 176 saines augmentées. Le seuil sera calibré sur les 44 saines
de validation, puis l'évaluation faite sur les 115 images de test (AUROC image et pixel avec les masques).
`scripts/run_vision_pipeline.py` s'arrête aujourd'hui en listant ce qui manque : le framework et l'auto-encodeur.
