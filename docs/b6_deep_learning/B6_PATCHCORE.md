# B6 (pour aller plus loin) — PatchCore contre l'auto-encodeur : synthèse

Consigne : `b6_deep_learning_auto_encodeur.md`, section « Pour aller plus loin » (dossier du TP). Plan :
[PLAN_B6_PATCHCORE.md](PLAN_B6_PATCHCORE.md) ; choix : [FORMULAIRE_B6_PATCHCORE.md](FORMULAIRE_B6_PATCHCORE.md) ;
auto-encodeur : [B6_AUTOENCODEUR.md](B6_AUTOENCODEUR.md). Notebook : `IA_B6_PatchCore.ipynb` (parties 0 à 5).
Branche : `feature/b6-patchcore`. Modèle : `model-patchcore-v1` ([MODEL_VERSIONS.md](../MODEL_VERSIONS.md)).

## En bref

- L'auto-encodeur de la partie 2 échouait sur le test (**AUROC image 0,30**) : il recopiait aussi les défauts.
- La consigne propose de le confronter à **PatchCore**. Cette méthode ne reconstruit rien : elle compare chaque zone
  de l'image à une mémoire de zones saines, décrites par un réseau déjà entraîné sur ImageNet.
- Sur **le même test, lu une seule fois, avec la même règle de seuil**, PatchCore atteint une **AUROC image de
  0,998** et détecte **91 défauts sur 93** (l'auto-encodeur : 1 sur 93), pour 1 fausse alerte sur 22 dans les deux
  cas.
- Prix à payer : un **téléchargement** autorisé une fois (`torchvision` et 138 Mo de poids) et **195 Mo** à déployer,
  contre 0,75 Mo. En revanche, la construction est plus courte (3,6 min contre 9,6 min d'entraînement).
- **PatchCore est la méthode à retenir** ; l'auto-encodeur reste le baseline pédagogique du piège de l'identité.

## 1. Écart avec les règles du projet

| Règle | Fait | Raison |
|---|---|---|
| Aucun modèle pré-entraîné téléchargé | **Exception** : `torchvision` 0.29.2 et les poids WideResNet-50-2, une fois (B6-11) | PatchCore ne fonctionne pas sans réseau pré-entraîné ; accord explicite (Q28) |
| — | Poids vérifiés par leur SHA-256, versionnés avec DVC, chargés depuis le fichier local | tout refaire hors ligne, sans retélécharger |
| anomalib (cité par la consigne) | implémentation dans le projet, `vision/patchcore.py` (Q29) | dépendances d'anomalib incertaines sous Python 3.15 ; métriques identiques à l'AE |

Avant l'installation, l'existence d'une version de `torchvision` pour Python 3.15 sous Windows a été vérifiée sur
l'index PyPI : la roue `py3-none-win_amd64` de la 0.29.2 convient. Le verrou n'a gagné que ce paquet.

## 2. La méthode et ses réglages

Réglages de l'article (Roth et al., 2022), **figés avant toute lecture du test** (Q36) :

| Étape | Réglage |
|---|---|
| Réseau | WideResNet-50-2 (ImageNet), 68,9 millions de paramètres, **aucun entraîné** |
| Image | 224 × 224, image entière (Q31) |
| Caractéristiques | sorties de `layer2` (28 × 28, une case = 8 × 8 pixels) et `layer3` (agrandie à 28 × 28), voisinage 3 × 3 moyenné, réduites à 1 024 valeurs |
| Banque | 784 patchs × 176 saines d'entraînement = 137 984 patchs, sans augmentation (Q32) |
| Coreset | 10 % (Q33) : glouton « point le plus éloigné » → **13 798** patchs, 56,5 Mo |
| Score | distance de chaque patch à son plus proche voisin dans la banque ; carte agrandie, lissée (sigma 4) ; score de l'image = pire patch (Q34) |
| Seuil | 99e centile des 44 saines de validation (Q35), comme l'auto-encodeur : **1,712** |

Seules les couches intermédiaires servent : les basses décrivent des détails trop fins, `layer4` décrit des objets
ImageNet. La passe avant s'arrête donc après `layer3` ; `layer4` (42 millions de paramètres) n'est jamais calculée.

**Construction** : 29 s d'extraction, 187 s de coreset ; 1,8 Wh, 0,08 gCO₂eq. Reconstruite une seconde fois, la
banque est identique à l'octet (même md5).

## 3. Contrôle sur les faux défauts (pas un critère de choix)

Les faux défauts de B6-8 (rayure, tache, déformation sur les 44 saines de validation) servent ici de **contrôle de
bon fonctionnement**. Ils ont été dessinés à 128 px, comme en B6-8, puis agrandis à 224 px.

| | AUROC image | AUROC pixel |
|---|---|---|
| Tous | 0,994 | 0,988 |
| Rayure / tache / déformation | 1,00 / 1,00 / 0,98 | — |
| Auto-encodeur retenu (rappel B6-8) | 0,798 | 0,831 |

Le pire pixel de la carte tombe sur le faux défaut dans 72 % des cas. Ce contrôle ne prouve rien sur les vrais
défauts : il donnait 0,80 à l'auto-encodeur, qui n'a fait que 0,30 au test.

## 4. Test (lu une seule fois) et comparaison

| | Auto-encodeur `model-ae-v1` | PatchCore `model-patchcore-v1` |
|---|---|---|
| AUROC image | 0,300 (IC 90 % 0,18 – 0,43) | **0,998** (IC 90 % 0,994 – 1,00) |
| AUROC pixel | 0,717 | **0,990** |
| Défauts détectés au seuil | 1 / 93 | **91 / 93** |
| Fausses alertes au seuil | 1 / 22 | 1 / 22 |
| Matrice de confusion [[saines], [défauts]] | [[21, 1], [92, 1]] | [[21, 1], [2, 91]] |
| Paramètres appris | 186 371 | 0 (réseau figé) |
| Construction | 9,6 min, 0,21 gCO₂eq | 3,6 min, 0,08 gCO₂eq |
| Fichiers à déployer | 0,75 Mo | 195 Mo (réseau 138 + banque 57) |
| Téléchargement | aucun | `torchvision` + poids, une fois |

| Défaut | AUROC auto-encodeur | AUROC PatchCore | Détectés AE | Détectés PatchCore |
|---|---|---|---|---|
| `bent` (25) | 0,34 | 1,00 | 0 | 25 |
| `color` (22) | 0,43 | 0,996 | 1 | 21 |
| `flip` (23) | 0,12 | 1,00 | 0 | 23 |
| `scratch` (23) | 0,31 | 0,996 | 0 | 22 |

L'auto-encodeur est relu depuis `models/ae_v1` ; ses chiffres sont identiques à ceux de B6-9.

Figures (`reports/vision/figures/`) :
- `b6_pc_comparaison_heatmaps.png` : original | carte auto-encodeur | carte PatchCore | masque ;
- `b6_pc_scores_test.png` : scores du test par classe ;
- `b6_pc_confusion_test.png` : matrice de confusion ;
- `b6_pc_rates_test.png` : les 3 erreurs.

Tableaux : `reports/vision/evaluation/` (`patchcore_test_*.csv`, `comparaison_ae_patchcore.csv`,
`comparaison_par_type.csv`).

## 5. Analyse critique

**Ce qui marche.** PatchCore détecte tous les types de défauts, y compris ceux où l'auto-encodeur faisait pire que
le hasard (`flip` : 0,12 → 1,00). Ses cartes localisent l'ergot tordu, la tache et la rayure. Sur `flip`, il marque
toute la pièce, ce qui est juste : c'est la pièce entière qui est retournée.

**Pourquoi.** L'auto-encodeur devait apprendre seul, sur 176 images, ce qu'est un écrou normal, et a surtout appris
à recopier. PatchCore s'appuie sur un vocabulaire visuel (bords, textures, courbures) appris sur 1,2 million de
photos, et ne reconstruit rien : une zone qui ne ressemble à **aucune** zone saine est suspecte, même si un réseau
saurait la recopier. Pour `flip`, une hypothèse plausible, non vérifiée : la pièce retournée montre l'autre face de
l'écrou, dont la texture et les reflets diffèrent.

**Ce qui reste fragile.**
- Les 3 erreurs sont **au ras du seuil** : une petite tache sombre près du trou (1,68), une rayure diffuse (1,66),
  une saine (1,73), pour un seuil de 1,71. La marge est étroite pour les défauts les plus discrets.
- Le seuil repose sur 44 saines, et le taux de fausses alertes sur **22 saines** : 1 sur 22 (4,5 %) au lieu du
  1 % visé. Il faudrait des centaines de pièces saines pour mesurer ce taux avant un usage réel.
- Une seule catégorie (`metal_nut`, un objet) et un seul réglage : rien n'est démontré pour d'autres pièces ni pour
  les textures.
- Cette fois, les faux défauts de validation (0,994) et le test (0,998) concordent ; ils avaient trompé le choix de
  l'auto-encodeur. Ce contrôle reste insuffisant pour choisir une méthode.

**Ce que ça coûte.** Une dépendance à un réseau appris sur ImageNet (usage de recherche ; les données MVTec sont
aussi non commerciales), un téléchargement unique, et 195 Mo à déployer. Le calcul, lui, est plus court que pour
l'auto-encodeur, sans aucun réglage à chercher.

**Conclusion.** Pour `metal_nut`, PatchCore est la méthode à retenir. Avant tout usage réel : mesurer les fausses
alertes sur beaucoup plus de pièces saines et vérifier les défauts les plus discrets.

## 6. Reproduire

```bash
uv run dvc pull data/mvtec/metal_nut.dvc models/backbones.dvc models/patchcore_v1.dvc   # données, réseau, banque
uv run python scripts/run_vision_pipeline.py --method patchcore                       # ~6 min, même md5 de banque
```

Puis ouvrir `IA_B6_PatchCore.ipynb` et lancer **Run All**. Le notebook relit la banque dans
`models/vision/metal_nut/patchcore-wrn50-10pc/` (hors Git et hors DVC) ; si elle manque, il la reconstruit (environ
4 minutes). `REBUILD = True` force la reconstruction. Aucune étape ne fait de sortie réseau.
