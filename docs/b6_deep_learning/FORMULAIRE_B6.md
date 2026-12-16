# Formulaire — B6 (partie 1) : préparation des données images (MVTec AD, `metal_nut`)

_Projet `indusense` — version du 15/12/2026. Plan : [PLAN_B6.md](PLAN_B6.md). Consigne :
`../b6_deep_learning_donnees.md`._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf si la question indique
   « plusieurs choix ».
3. Compléter les `____` si besoin. La ligne **Commentaire** est libre.
4. Une fois le formulaire rempli, demander à Claude de « reporter les réponses du formulaire ». Elles seront recopiées
   dans `PLAN_B6.md` (section « Décisions ») avant de lancer la phase B6-0.

Repère : **(recommandé)** signale la proposition argumentée dans le plan. ⭐ = question prioritaire.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 15/12/2026 — réponses reportées dans `PLAN_B6.md` (section « Décisions ») le même jour

---

## A. Séparation du travail

### B6-Q1 — Point de départ de la nouvelle branche ⭐ prioritaire

La branche s'appellera `feature/b6-vision-donnees`.

- [x] **Depuis `feature/b7-optimisation-explicabilite`** **(recommandé)**
  - On garde `config.py` (chemins sans rien en dur), le squelette `vision/` de B7-7 (inventaire, split, score
    d'anomalie, déjà testés) et l'environnement uv.
  - Le code de maintenance (ML) est présent mais **n'est pas touché**.
- [ ] Depuis `main`
  - Séparation totale, mais `main` ne contient que le commit initial : il faudrait recréer l'environnement,
    `config.py` et le squelette `vision/`.
- [ ] Branche orpheline (historique vide)
  - Même inconvénient, et la PR vers les autres branches devient impossible.

Commentaire : ____

### B6-Q2 — Niveau de séparation ⭐ prioritaire

- [x] **Même dépôt et même projet uv, mais tout le DL à part** **(recommandé)** : code dans `src/indusense/vision/`,
      groupe de dépendances `dl`, notebook dédié, dossiers `data/mvtec/`, `reports/vision/`, `models/vision/`.
  - Un seul environnement ; les conventions (config, tests, journal) restent communes.
- [ ] Un **sous-projet** séparé dans le dépôt (`vision/` avec son propre `pyproject.toml` et son environnement)
  - Séparation maximale, utile si la partie 2 utilise TensorFlow en Python 3.14 (voir Q3) ; deux environnements à
    maintenir.
- [ ] Un **dépôt Git** séparé
  - Indépendant du projet indusense ; le formateur aurait deux liens à suivre.

Commentaire : ____

### B6-Q3 — Framework Deep Learning de la partie 2 ⭐ prioritaire

La partie 1 n'en a pas besoin, mais le choix conditionne l'environnement. **TensorFlow n'existe pas pour
Python 3.15** (roues jusqu'à 3.14) ; PyTorch 2.15 s'installe.

- [x] **PyTorch**, dans le projet actuel (Python 3.15) **(recommandé)**
  - Un seul environnement ; installé seulement en partie 2.
- [ ] TensorFlow / Keras, dans un **environnement séparé en Python 3.14** (va avec Q2, option « sous-projet »)
  - Conforme à la lettre de la consigne ; deux environnements.
- [ ] Décider en partie 2
  - Possible, mais Q2 devra peut-être être revue.

Commentaire : ____

---

## B. Données

### B6-Q4 — Taille des images ⭐ prioritaire

- [x] **128 × 128** **(recommandé)**
  - Entraînement de l'auto-encodeur rapide sur processeur (pas de GPU sur le poste).
  - Les petits défauts (`scratch`) deviennent moins visibles.
- [ ] 256 × 256
  - Plus de détails, environ 4 fois plus de calcul et de mémoire.
- [ ] Les deux (paramètre, 128 par défaut)

Commentaire : ____

### B6-Q5 — Téléchargement des images ⭐ prioritaire

Source indiquée par la consigne : miroir Hugging Face `MSherbinii/mvtec-ad-metal-nut` (~90 Mo). Licence
MVTec AD : CC BY-NC-SA 4.0 (non commercial, citation obligatoire). C'est la **seule sortie réseau** du TP.

- [x] **D'accord : télécharger `metal_nut` avec `scripts/download_data.py --mvtec`, révision figée, manifeste md5**
      **(recommandé)**
- [ ] Je fournis les images moi-même (chemin : ____)
- [ ] Pas d'accord pour l'instant

Commentaire : ____

### B6-Q6 — Versionnement des images

- [x] **DVC avec la réserve locale, comme le Gold** **(recommandé)**
  - `data/mvtec/metal_nut.dvc` dans Git, les octets dans `../dvc_gold_store` ; tag `mvtec-metal-nut-v1`.
- [ ] Manifeste md5 seulement (le script de téléchargement suffit à reproduire)
- [ ] Rien

Commentaire : ____

### B6-Q7 — Part des saines réservée à la validation

Les 220 saines de `train/good` sont la seule source d'apprentissage. La validation servira à calibrer le seuil
d'anomalie en partie 2.

- [x] **20 % (44 images), tirage à graine fixe** **(recommandé)**
- [ ] 10 % (22 images)
- [ ] 30 % (66 images)
- [ ] Autre : ____

Commentaire : ____

---

## C. Augmentation

### B6-Q8 — Transformations (plusieurs choix)

Proposition du plan, à confirmer ou modifier. Cocher les transformations **retenues**.

- [x] **Rotation légère (± 10°)** **(recommandé)**
  - **Révisé le 15/12 après la mesure des orientations (B6-2) : rotation de 0 à 360°** (décision de l'utilisateur).
- [x] **Petite translation / échelle (± 5 %)** **(recommandé)**
- [x] **Luminosité / contraste légers (± 10 %)** **(recommandé)**
- [ ] Rotation forte (90°, 180°, 270°) — **à décider après la mesure des orientations en B6-2**
- [ ] Retournement horizontal / vertical — déconseillé : ressemble au défaut `flip`
- [ ] Teinte / saturation — déconseillé : brouille le défaut `color`
- [ ] Flou, bruit, découpe (« cutout ») — déconseillé : imitent `scratch` ou un manque de matière

Commentaire : ____

### B6-Q9 — Comparaison objet / texture (point de réflexion)

- [x] **Paragraphe argumenté, sans télécharger de texture** **(recommandé)**
- [ ] Télécharger aussi une texture (`carpet`, plusieurs centaines de Mo) et montrer la même augmentation sur les deux
- [ ] Ne pas traiter

Commentaire : ____

---

## D. Livraison

### B6-Q10 — Nom du notebook

- [x] **`IA_B6_Vision_Donnees.ipynb`** (cohérent avec les autres notebooks du projet) **(recommandé)**
- [ ] `tp_deep_learning.ipynb` (nom de la consigne), dont les parties 1 et 2 seraient les sections du TP

Commentaire : ____

### B6-Q11 — Mise en cache des images prétraitées

- [x] **Non** : les images sont rechargées et redimensionnées à chaque exécution (quelques secondes)
      **(recommandé)**
- [ ] Oui : un fichier `.npz` par taille dans `data/mvtec/cache/` (hors Git)

Commentaire : ____

### B6-Q12 — Livrables écrits (plusieurs choix)

- [x] **Notebook avec les figures demandées** (obligatoire)
- [x] **Paragraphe de justification des transformations** (obligatoire), dans `docs/b6_deep_learning/B6_DONNEES.md`
- [x] **Fiche des données `docs/b6_deep_learning/DONNEES_MVTEC.md`** (source, licence, révision, effectifs) **(recommandé)**
- [x] **Tests pytest** sur le chargement, les masques, le split et l'augmentation **(recommandé)**
- [ ] Support pour l'oral, comme pour l'optimisation et B7

Commentaire : ____

---

## Questions libres

- ____
