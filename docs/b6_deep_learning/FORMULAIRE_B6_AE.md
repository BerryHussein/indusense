# Formulaire — B6 (partie 2) : auto-encodeur et détection d'anomalies (`metal_nut`)

_Projet `indusense` — version du 15/12/2026. Plan : [PLAN_B6_AE.md](PLAN_B6_AE.md). Consigne :
`../b6_deep_learning_auto_encodeur.md`._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf si la question indique
   « plusieurs choix ».
3. Compléter les `____` si besoin. La ligne **Commentaire** est libre.
4. Une fois le formulaire rempli, demander à Claude de « reporter les réponses du formulaire ». Elles seront recopiées
   dans `PLAN_B6_AE.md` (section « Décisions ») avant de lancer la phase B6-5.

Repère : **(recommandé)** signale la proposition argumentée dans le plan. ⭐ = question prioritaire.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 15/12/2026 — réponses reportées dans `PLAN_B6_AE.md` (section « Décisions ») le même jour

---

## A. Organisation et environnement

### B6-Q13 — Branche

- [x] **Nouvelle branche `feature/b6-auto-encodeur`, créée depuis `feature/b6-vision-donnees`** **(recommandé)**
  - Une branche par consigne, comme jusqu'ici : le formateur peut valider la partie 1 seule.
  - La partie 2 repart des données et de l'augmentation déjà livrées.
- [ ] Continuer sur `feature/b6-vision-donnees`
  - Une seule branche pour tout B6, mais la partie 1 déjà poussée et le travail en cours se mélangent.

Commentaire : ____

### B6-Q14 — Installation de PyTorch ⭐ prioritaire

TensorFlow n'existe pas pour Python 3.15 : la partie 1 a décidé PyTorch (Q3). Ce téléchargement est la seule sortie
réseau de la partie 2.

- [x] **torch 2.15.0, version processeur (CPU), dans le groupe `dl`** **(recommandé)**
  - 127 Mo. Le poste n'a pas de GPU NVIDIA : une version GPU n'apporterait rien.
  - Pas de torchvision : rien n'en a besoin (le chargement des images est déjà fait).
  - Vérifications : aucune version existante modifiée dans le verrou, aucune sortie réseau cachée à l'import.
- [ ] Un environnement séparé en Python 3.14 avec TensorFlow / Keras (comme la consigne)
  - Respecte la consigne à la lettre, mais il faut alors maintenir deux environnements et dupliquer le code de la
    partie 1.

Commentaire : ____

---

## B. Le modèle

### B6-Q15 — Variantes d'architecture (le piège du goulot) ⭐ prioritaire

Toujours 3 convolutions de pas 2 + 3 déconvolutions, sortie sigmoïde, images 128 × 128 × 3 (49 152 valeurs).

| Variante | Canaux de l'encodeur | Goulot | Ratio de compression | Paramètres |
|---|---|---|---|---|
| A « large » (squelette actuel) | 32, 64, 128 | 32 768 valeurs | 1,5 | 186 371 |
| B « étroit » | 32, 64, 8 | 2 048 valeurs | 24 | 48 011 |

- [x] **Deux variantes : A et B** **(recommandé)**
  - A montre le piège de l'identité (le modèle peut recopier l'image, défauts compris) ; B le contourne.
  - La comparaison des deux illustre directement le point de réflexion de la consigne.
- [ ] Trois variantes : A, B et un goulot intermédiaire (32 canaux, ratio 6)
  - Montre l'évolution, mais 6 entraînements au lieu de 4 avec les deux pertes.
- [ ] Une seule variante (B), choisie par raisonnement
  - Plus rapide, mais on ne voit pas le piège en action.

Commentaire : ____

### B6-Q16 — Pertes

- [x] **MSE et SSIM, toutes deux testées** (soit 4 entraînements avec Q15) **(recommandé)**
  - La consigne demande MSE et propose d'essayer SSIM, plus sensible aux altérations de texture (rayures).
  - SSIM codée dans le projet (une vingtaine de lignes), **vérifiée contre `skimage.metrics`** : aucune nouvelle
    dépendance.
- [ ] MSE et SSIM, mais SSIM par la bibliothèque `pytorch-msssim` (une dépendance de plus)
- [ ] MSE seulement

Commentaire : ____

### B6-Q17 — Budget d'entraînement

- [x] **30 époques, lots de 32, Adam à 1e-3 ; on garde la meilleure époque en validation** **(recommandé)**
  - Valeurs déjà dans `config.py`. Augmentation à la volée : de nouvelles versions des 176 saines à chaque époque.
  - Si la durée mesurée dépasse environ 10 min par entraînement, le nombre d'époques est réduit et signalé.
- [ ] 50 époques (plus de chances de converger, environ 1,7 fois plus long)
- [ ] Arrêt anticipé (« early stopping ») : on s'arrête quand la validation ne s'améliore plus pendant ____ époques

Commentaire : ____

> **Révisé le 15/12 (B6-7)** : à 30 époques (180 pas d'apprentissage), les modèles n'avaient pas convergé (perte de
> validation 3 fois plus haute qu'à 200). Décision de l'utilisateur après mesure : **200 époques** (6,4 min par
> entraînement, sous le budget de 10 min).

### B6-Q21 — Taille des images

- [x] **128 × 128, comme en partie 1** **(recommandé)**
  - Le plus petit défaut garde 71 pixels à cette taille ; entraînement raisonnable sur processeur.
- [ ] 128 × 128, plus un essai en 256 × 256 sur la variante retenue si des rayures sont ratées (environ 4 fois plus
      long)
- [ ] 256 × 256 pour tout

Commentaire : ____

---

## C. Score, seuil et choix

### B6-Q18 — Choisir la variante sans regarder le test ⭐ prioritaire

La validation ne contient que des saines : on ne peut pas y calculer d'AUROC. La règle des TP précédents est de lire
le test une seule fois, à la fin.

- [x] **Faux défauts dessinés sur les saines de validation** **(recommandé)**
  - Rayures fines, taches de couleur, petites zones déformées, ajoutées aux 44 saines de validation.
  - On calcule une AUROC de validation par variante. La variante retenue est écrite dans le plan **avant** la
    lecture du test.
  - Limite : ces faux défauts ne ressemblent pas exactement aux vrais (en particulier, `flip` n'est pas imitable).
- [ ] Choisir par raisonnement (goulot étroit et MSE), sans comparaison chiffrée
- [ ] Choisir sur le test (déconseillé : le résultat devient optimiste)

Commentaire : ____

### B6-Q19 — Règle du seuil

Dans tous les cas, la courbe « défauts détectés / fausses alertes » selon le seuil est montrée.

- [x] **99e centile des scores des 44 saines de validation** (déjà codé dans `anomaly.py`) **(recommandé)**
  - Environ 1 % de fausses alertes attendues sur les saines.
- [ ] Moyenne + 3 écarts-types des scores des saines de validation
- [ ] Autre : ____

Commentaire : ____

### B6-Q20 — Score par image

- [x] **Moyenne du 1 % des pixels les plus mal reconstruits** (déjà codé) **(recommandé)**
  - Un petit défaut localisé (rayure) ne se perd pas dans la moyenne de toute l'image.
- [ ] Erreur moyenne sur toute l'image (plus simple, mais dilue les petits défauts)
- [ ] Les deux, comparés sur les faux défauts de validation

Commentaire : ____

---

## D. Suivi, versionnement et livrables

### B6-Q22 — Suivi des entraînements

- [x] **MLflow local (expérience `indusense-vision`, télémétrie coupée) et CodeCarbon hors ligne**, comme en B7
      **(recommandé)**
- [ ] MLflow seulement
- [ ] Ni l'un ni l'autre (la consigne demande MLflow)

Commentaire : ____

### B6-Q23 — Versionnement du modèle retenu

- [x] **DVC + tag `model-ae-v1`**, comme `model-v1` et `model-v2` **(recommandé)**
  - Le modèle (`model.pt` + `card.json`) va dans la réserve DVC locale, jamais dans Git.
- [ ] Modèle seulement en local (`models/vision/`, hors Git), régénérable par le script

Commentaire : ____

### B6-Q24 — Nom du notebook

- [x] **`IA_B6_AutoEncodeur.ipynb`** (dans la logique des autres noms) **(recommandé)**
- [ ] `tp_deep_learning.ipynb`, comme la consigne

Commentaire : ____

### B6-Q25 — Comparaison avec PatchCore (« Pour aller plus loin »)

- [x] **Non, mentionné dans l'analyse critique seulement** **(recommandé)**
  - PatchCore repose sur un réseau pré-entraîné à télécharger : contraire à la règle « aucun modèle téléchargé ».
- [ ] Oui, avec la bibliothèque anomalib (téléchargement d'un réseau pré-entraîné à autoriser explicitement)

Commentaire : ____

### B6-Q26 — Livrables écrits (plusieurs choix)

- [x] **Notebook exécuté de bout en bout** (obligatoire)
- [x] **`summary()` commenté, métriques, matrice de confusion, heatmaps, analyse critique** (obligatoire), dans le
      notebook et dans la synthèse `docs/b6_deep_learning/B6_AUTOENCODEUR.md`
- [x] **Tests pytest** sur le modèle, la perte SSIM, l'entraînement et le score **(recommandé)**
- [x] **Pipeline DL exécutable en une commande** (`scripts/run_vision_pipeline.py`) **(recommandé)**
- [ ] Support pour l'oral, comme pour B7

Commentaire : ____

---

## Questions libres

- ____
