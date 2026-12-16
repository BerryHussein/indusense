# Formulaire — B6 (pour aller plus loin) : PatchCore contre l'auto-encodeur (`metal_nut`)

_Projet `indusense` — version du 16/12/2026. Plan : [PLAN_B6_PATCHCORE.md](PLAN_B6_PATCHCORE.md). Consigne :
`../b6_deep_learning_auto_encodeur.md`, section « Pour aller plus loin »._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf si la question indique
   « plusieurs choix ».
3. Compléter les `____` si besoin. La ligne **Commentaire** est libre.
4. Une fois le formulaire rempli, demander à Claude de « reporter les réponses du formulaire ». Elles seront recopiées
   dans `PLAN_B6_PATCHCORE.md` (section « Décisions ») avant de lancer la phase B6-11.

Repère : **(recommandé)** signale la proposition argumentée dans le plan. ⭐ = question prioritaire.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 16/12/2026 — réponses reportées dans `PLAN_B6_PATCHCORE.md` (section « Décisions ») le même jour

---

## A. Organisation et environnement

### B6-Q27 — Branche

- [x] **Nouvelle branche `feature/b6-patchcore`, créée depuis `feature/b6-auto-encodeur`** **(recommandé)**
  - Une branche par sujet, comme jusqu'ici : le formateur peut valider la partie 2 seule.
  - PatchCore réutilise le code, les données et les résultats de l'auto-encodeur.
- [ ] Continuer sur `feature/b6-auto-encodeur`
  - Une seule branche, mais la partie 2 déjà poussée et l'essai PatchCore se mélangent.

Commentaire : ____

### B6-Q28 — Téléchargements ⭐ prioritaire

La règle du projet est « aucun modèle pré-entraîné téléchargé ». PatchCore ne peut pas fonctionner sans. Rien ne
sera installé avant votre réponse, et la disponibilité de `torchvision` pour Python 3.15 sera vérifiée d'abord.

- [x] **Oui : `torchvision` (dans le groupe `dl`) et les poids d'un seul réseau, une fois** **(recommandé)**
  - Poids rangés dans `models/backbones/` et versionnés avec DVC ; ensuite tout tourne hors ligne.
  - Exception limitée à ces deux téléchargements, notée dans le plan et la fiche du modèle.
- [ ] Non : on s'arrête là, PatchCore reste une piste dans l'analyse critique

Commentaire : ____

### B6-Q29 — Implémentation ⭐ prioritaire

- [x] **Dans le projet : `vision/patchcore.py`, avec torchvision seul** **(recommandé)**
  - Environ 150 lignes lisibles : extraction des caractéristiques, coreset, plus proche voisin.
  - Réutilise les métriques, figures et le suivi MLflow de la partie 2 : la comparaison est directe.
  - Peu de dépendances nouvelles, donc peu de risque avec Python 3.15.
- [ ] Bibliothèque anomalib (citée par la consigne)
  - Implémentation de référence, mais nombreuses dépendances (Lightning…) dont la disponibilité pour Python 3.15
    n'est pas garantie, et métriques calculées à sa façon.

Commentaire : ____

## B. Méthode

### B6-Q30 — Réseau pré-entraîné

- [x] **WideResNet-50-2** **(recommandé)**
  - Réseau de l'article et d'anomalib ; environ 130 Mo de poids.
- [ ] ResNet-18
  - Environ 45 Mo, extraction plus rapide sur processeur ; un peu moins précis dans les comparaisons publiées.

Commentaire : ____

### B6-Q31 — Taille des images

- [x] **224 × 224, image entière** **(recommandé)**
  - Taille attendue par le réseau ; l'écrou reste entier et les masques restent alignés sans recadrage.
- [ ] 256 × 256 recadré au centre à 224 (réglage de l'article)
  - Coupe les bords de l'image : vérifier avant que l'écrou n'est jamais coupé.
- [ ] 128 × 128, comme l'auto-encodeur
  - Comparaison à résolution égale, mais carte de patchs plus grossière (16 × 16).

Commentaire : ____

### B6-Q32 — Images de la banque de mémoire

- [x] **Les 176 saines d'entraînement, sans augmentation** **(recommandé)**
  - Comme l'article ; les écrous sont déjà photographiés dans toutes les orientations.
  - Les 44 saines de validation restent hors de la banque : elles servent au seuil.
- [ ] Les 176 saines plus des copies tournées (augmentation de la partie 1)
  - Banque plus riche, mais plus grosse et plus lente ; s'écarte de l'article.

Commentaire : ____

### B6-Q33 — Part de la banque gardée (coreset)

- [x] **10 %** **(recommandé)**
  - Réglage intermédiaire de l'article ; banque d'environ 56 Mo.
- [ ] 1 % : plus rapide et plus petit, un peu moins précis selon l'article
- [ ] 25 % : réglage le plus précis de l'article, plus lent

Commentaire : ____

### B6-Q34 — Score d'une image

- [x] **Le pire patch (maximum de la carte d'anomalie)** **(recommandé)**
  - Simple à expliquer ; c'est le score d'anomalib.
- [ ] Le pire patch repondéré selon la densité de ses voisins (formule complète de l'article)
  - Un peu plus robuste, plus difficile à expliquer.

Commentaire : ____

### B6-Q35 — Seuil d'alerte

- [x] **Même règle que l'auto-encodeur : 99ᵉ centile des 44 saines de validation** **(recommandé)**
  - Les deux méthodes sont comparées à règle égale (au plus 1 fausse alerte sur 100 saines visée).
- [ ] Autre règle : ____

Commentaire : ____

## C. Évaluation et livraison

### B6-Q36 — Protocole sur le test ⭐ prioritaire

- [x] **Réglages de l'article figés avant le test, test lu une seule fois** **(recommandé)**
  - Aucun choix fait sur le test : le résultat reste honnête, comme en partie 2.
- [ ] En plus, une petite étude de sensibilité sur le test (réseau, part du coreset), étiquetée « non utilisable
      pour choisir »
  - Instructif, mais chaque lecture supplémentaire du test affaiblit sa valeur d'arbitre.

Commentaire : ____

### B6-Q37 — Versionnement

- [x] **DVC pour les poids du réseau et la banque de mémoire, tag `model-patchcore-v1`** **(recommandé)**
  - Refaire tout hors ligne, sans retélécharger ; fiche du modèle dans `docs/MODEL_VERSIONS.md`.
- [ ] Pas de DVC : la banque se régénère en quelques minutes, les poids se retéléchargent

Commentaire : ____

### B6-Q38 — Livrables (plusieurs choix)

- [x] **Notebook `IA_B6_PatchCore.ipynb` exécuté de bout en bout** **(recommandé)**
- [x] **Comparaison avec l'auto-encodeur** : tableau (AUROC, détections, coût) et heatmaps côte à côte
      **(recommandé)**
- [x] **Synthèse `docs/b6_deep_learning/B6_PATCHCORE.md` avec analyse critique** **(recommandé)**
- [x] **Tests pytest** (formes, coreset reproductible, score nul sur une image de la banque) **(recommandé)**
- [x] **Option `--method patchcore` du pipeline `scripts/run_vision_pipeline.py`** **(recommandé)**
- [ ] Support pour l'oral

Commentaire : ____

---

## Questions libres

- ____
