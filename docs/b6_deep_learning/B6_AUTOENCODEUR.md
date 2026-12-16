# B6 (partie 2) — Auto-encodeur et détection d'anomalies : synthèse

Consigne : `b6_deep_learning_auto_encodeur.md` (dossier du TP). Plan : [PLAN_B6_AE.md](PLAN_B6_AE.md) ; choix :
[FORMULAIRE_B6_AE.md](FORMULAIRE_B6_AE.md) ; données (partie 1) : [B6_DONNEES.md](B6_DONNEES.md).
Notebook : `IA_B6_AutoEncodeur.ipynb` (parties 1 à 4). Branche : `feature/b6-auto-encodeur`. Modèle : `model-ae-v1`
([MODEL_VERSIONS.md](../MODEL_VERSIONS.md)).

## En bref

- Un auto-encodeur convolutif a été entraîné à reconstruire des écrous **sains** (MVTec AD `metal_nut`). L'erreur
  de reconstruction sert de score d'anomalie.
- 4 modèles (2 goulots × 2 pertes) ont été comparés **sans regarder le test**, sur des faux défauts dessinés sur la
  validation. Choix : goulot large, perte SSIM, score sur la carte MSE (AUROC de validation 0,80).
- **Sur le test, lu une seule fois, la détection échoue : AUROC image 0,30**, sous le hasard (1 défaut détecté
  sur 93). Les heatmaps localisent un peu (AUROC pixel 0,72), mais le modèle **recopie les défauts** : c'est le
  piège de l'identité annoncé par la consigne.
- La chaîne est complète et reproductible : `scripts/run_vision_pipeline.py` redonne le même modèle à l'octet près.

## 1. Écarts avec la consigne

| Consigne | Fait | Raison |
|---|---|---|
| Keras / TensorFlow | **PyTorch 2.15 (CPU)** | TensorFlow n'existe pas pour Python 3.15 (décisions B6-Q3, Q14) |
| `model.summary()` | `model.summary` du projet (même tableau) | PyTorch n'a pas d'équivalent intégré |
| notebook `tp_deep_learning.ipynb` | `IA_B6_AutoEncodeur.ipynb` | cohérence des noms (Q24) |
| 30 époques (formulaire) | **200 époques** | 30 époques = 180 pas : modèles non convergés (Q17 révisée après mesure) |

## 2. Le modèle et son `summary()` (livrable 2)

3 convolutions (noyau 3, pas 2, ReLU) puis 3 déconvolutions, sortie sigmoïde, images 128 × 128 × 3.

| Variante | Canaux de l'encodeur | Goulot | Ratio de compression | Paramètres |
|---|---|---|---|---|
| A « large » | 32, 64, 128 | 16 × 16 × 128 = 32 768 | **1,5** | 186 371 |
| B « étroit » | 32, 64, 8 | 16 × 16 × 8 = 2 048 | **24** | 48 011 |

- Presque tous les paramètres sont dans les deux couches qui touchent le goulot. Les deux modèles sont petits, ce
  qui est adapté à 176 images.
- La première convolution **agrandit** la représentation (49 152 → 131 072 valeurs).
- **Ratio 1,5 (A)** : le goulot garde les deux tiers de l'image, ce qui rend une quasi-copie possible. **Ratio 24
  (B)** : le modèle doit résumer. Chaque case du goulot décrit un carré de 8 × 8 pixels (192 valeurs) : A garde
  128 valeurs pour ce carré, B en garde 8.
- La perte **SSIM** est écrite dans le projet. Elle donne la même valeur que scikit-image (écart 3e-16).

## 3. Entraînement (étape 2)

Adam (1e-3), lots de 32, 200 époques, augmentation à la volée des saines d'entraînement, meilleure époque en
validation. Suivi MLflow (`indusense-vision`) et CodeCarbon (hors ligne).

| Modèle | MSE validation | SSIM validation | Durée | gCO₂eq |
|---|---|---|---|---|
| A-MSE | 0,00087 | 0,884 | 6,2 min | 0,137 |
| A-SSIM | **0,00071** | **0,934** | 9,6 min | 0,214 |
| B-MSE | 0,00148 | 0,816 | 5,1 min | 0,113 |
| B-SSIM | 0,00141 | 0,847 | 8,2 min | 0,182 |

Total : 29 min, 15,6 Wh, **0,65 gCO₂eq**. A reconstruit mieux et recopie des détails fins. Les modèles SSIM font
mieux même en MSE. Toutes les reconstructions sont floues : le grain du métal est perdu.

## 4. Score, seuil et choix sans le test (étape 3)

- **Score d'une image** : moyenne du 1 % des pixels les plus mal reconstruits. **Seuil** : 99e centile des 44
  saines de validation.
- **Choix** sur des faux défauts dessinés sur les saines de validation (rayure, tache, déformation). Règle écrite
  avant le calcul : meilleure AUROC image ; à moins de 0,01 d'écart, le modèle le moins coûteux.
- La carte SSIM s'est révélée piégée par le fond noir : pour A-SSIM, 100 % du « 1 % pire » tombait sur le fond.
  Avec l'accord de l'utilisateur, le choix a donc porté sur les **8 combinaisons** modèle × carte, toujours sur la
  seule validation.
- **Retenu : A-SSIM, carte MSE, seuil 0,0210** (validation 0,798 ; suivant 0,739).
- **Arbitrage** (validation) :

| Fausses alertes | Défauts détectés |
|---|---|
| 0 % | 28 % |
| 5 % | 44 % |
| 10 % | 52 % |
| 20 % | 63 % |
| 30 % | 79 % |

Si une pièce défectueuse livrée coûte plus cher qu'un contrôle manuel de trop, on baisse le seuil et le modèle sert
de **tri** avant un contrôle humain.

## 5. Évaluation sur le test (étape 4, livrables 3 et 4)

Test lu une fois : 22 saines, 93 défauts. Seuil de la validation. Le modèle retenu reste le choix de B6-8.

| Mesure | Modèle retenu |
|---|---|
| **AUROC image** | **0,300** (IC 90 % : 0,183 – 0,431) |
| AUROC pixel | 0,717 |
| `bent` / `color` / `flip` / `scratch` (AUROC contre les saines) | 0,34 / 0,43 / 0,12 / 0,31 |

Matrice de confusion au seuil :

| | décision : normale | décision : alerte |
|---|---|---|
| vérité : saine | 21 | 1 |
| vérité : défaut | 92 | 1 |

Les 8 combinaisons se situent entre 0,25 et 0,61, et aucune n'est exploitable. Figures (`reports/vision/figures/`) :
`b6_ae_heatmaps_test.png` (original | reconstruction | heatmap | masque, livrable 3), `b6_ae_scores_test.png`,
`b6_ae_confusion_test.png`. Tableaux : `reports/vision/evaluation/`.

## 6. Analyse critique (livrable 5)

**Ce qui marche.** La chaîne complète est reproductible :
- données versionnées ;
- entraînement identique à chaque relance ;
- suivi MLflow et CodeCarbon ;
- seuil réglé sans défaut ;
- test lu une fois ;
- pipeline en une commande.

Les pièces saines sont bien reconstruites. La heatmap localise la **tache de couleur**, et l'AUROC pixel atteint
0,72.

**Ce qui échoue.** La décision au niveau de l'image : AUROC 0,30. Au seuil, 1 défaut détecté sur 93. Le modèle est
**inutilisable** pour trier des pièces.

**Pourquoi** (diagnostic fait après la lecture du test, sans rien re-choisir) :

1. **Le modèle recopie les défauts.** L'ergot tordu, la zone rayée et la pièce retournée sont reconstruits tels
   quels : appris sur des écrous, il reconstruit tout ce qui ressemble à de l'écrou. `flip` est le pire (0,12) :
   même matière, même forme, en miroir. Le goulot étroit (ratio 24) ne protège pas mieux (0,25).
2. **Le score suit la luminosité de la pièce.** Les reflets du métal sont les zones les plus mal reconstruites. Les
   pièces défectueuses du test sont un peu plus sombres (0,387 contre 0,418), d'où des scores plus bas. Même
   comparés aux saines de validation, les défauts ont des scores plus bas (AUROC 0,29).
3. **Les faux défauts de validation n'étaient pas représentatifs.** Trop contrastés, ils ont fait choisir un modèle
   qui voit les traits nets (0,80 en validation) mais pas les vrais défauts (0,30).
4. **Erreur de conception (la mienne).** La perte SSIM, calculée comme dans scikit-image, ignore les 5 pixels du
   bord. Le modèle retenu n'a donc jamais appris le bord, qui occupe 78 % de son « 1 % pire ». L'impact est faible :
   sans le bord, l'AUROC passe de 0,300 à 0,303, et les modèles MSE, sans cet artefact, échouent autant.

**Ce qu'il faudrait faire :**
- **méthodes à caractéristiques pré-entraînées** (PatchCore, PaDiM : plus de 98 % d'AUROC image dans la littérature
  sur MVTec AD) ; elles demandent de télécharger un réseau pré-entraîné, ce qui a été exclu ici (Q25) ;
- pour l'auto-encodeur :
  - une perte SSIM avec bords par réflexion ;
  - un score limité à la pièce ;
  - une normalisation de la luminosité ;
  - un auto-encodeur débruiteur ou à mémoire (MemAE) contre la recopie ;
  - des images en 256 × 256 ;
- **choisir sur de vrais défauts** réservés hors du test, plutôt que sur des défauts dessinés.

**Leçon.** La validation était encourageante (0,80), le test l'a démentie (0,30). Lire le test une seule fois,
après un choix figé, a permis de l'établir honnêtement au lieu d'ajuster le modèle jusqu'à un bon chiffre.

## 7. Reproduire

```bash
uv run dvc pull data/mvtec/metal_nut.dvc models/ae_v1.dvc   # données et modèle depuis la réserve DVC locale
uv run python scripts/run_vision_pipeline.py                # réentraîne la combinaison retenue (~10 min, même md5)
```

Puis ouvrir `IA_B6_AutoEncodeur.ipynb` et lancer **Run All**. Le notebook relit les 4 modèles de l'étude dans
`models/vision/metal_nut/` (hors Git et hors DVC : seul le modèle retenu est versionné). S'ils sont absents, il
relance l'étude (environ 30 min). `RETRAIN = True` force cette relance.
