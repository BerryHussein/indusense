# Formulaire — optimisation méthodique des hyperparamètres

_Projet `indusense` — version du 09/12/2026. Plan : [PLAN_ML_OPTIMISATION.md](PLAN_ML_OPTIMISATION.md). Travaux
précédents : [COMPARAISON_ML.md](COMPARAISON_ML.md), [FORMULAIRE_ML_COMPARAISON.md](FORMULAIRE_ML_COMPARAISON.md).
Référence des métriques : [METRIQUES_ML.md](METRIQUES_ML.md)._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf si la question indique
   « plusieurs choix ».
3. Compléter les `____` si besoin. La ligne **Commentaire** est libre.
4. Une fois le formulaire rempli, demander à Claude de « reporter les réponses du formulaire ». Elles seront recopiées
   dans `PLAN_ML_OPTIMISATION.md` (section « Décisions ») avant de lancer la phase O0.

Repère : **(recommandé)** signale la proposition argumentée dans le plan.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 09/12/2026 — réponses reportées dans `PLAN_ML_OPTIMISATION.md` (section « Décisions ») le même jour

---

## A. Méthode

### O1 — Méthode d'optimisation ⭐ prioritaire

La consigne impose d'en choisir une et de pouvoir la présenter à l'oral. Le tableau comparatif est dans le plan.

- [x] **Optuna** (TPE et élagage des essais) **(recommandé)**
  - Il apprend des essais passés.
  - Il gère des plages continues et conditionnelles.
  - Il arrête tôt les essais mauvais, ce qui compte avec un boosting à 20 s par entraînement.
  - Il fournit l'importance des hyperparamètres.
  - Il ajoute la dépendance `optuna`.
- [ ] **Randomized Search** (`RandomizedSearchCV`, scikit-learn)
  - Budget fixé d'avance, sans nouvelle dépendance.
  - Il ne tire pas parti des essais passés et n'élague pas.
- [ ] **Grid Search** (`GridSearchCV`, scikit-learn)
  - Exhaustif et simple à expliquer.
  - Son coût explose avec 6 hyperparamètres pour le boosting.

**Grille de référence** sur `C` pour la logistique, comparée à la méthode retenue :

- [x] Oui, une grille fine de 15 valeurs en log : cela montre si la méthode avancée apporte quelque chose
      **(recommandé)**
- [ ] Non

Commentaire : ____

### O2 — Modèles à optimiser ⭐ prioritaire

La consigne dit : « votre meilleur modèle (ou les deux modèles alternatifs) ».

- [x] **La logistique (`model-v1`, notre meilleur modèle) et le gradient boosting** (la seule alternative non
      départagée) **(recommandé)**
- [ ] La logistique seule : c'est le plus rapide, et c'est le minimum de la consigne.
- [ ] Les deux alternatives seules (forêt et boosting), sans la logistique.
- [ ] Les trois modèles. La forêt ajoute environ 1 h de calcul, pour un modèle significativement moins bon.

Commentaire : ____

---

## B. Validation croisée et métrique

### O3 — Découpage de la validation croisée (sur le train uniquement)

Les plis sont faits de blocs de dates, en fenêtre croissante : chaque pli s'entraîne sur le passé et s'évalue sur la
période suivante, avec une purge de 7 jours entre les deux. Un contrôle exige au moins 2 arrêts par pli d'évaluation.

- [x] **4 plis** (environ 3 à 4 arrêts par pli d'évaluation) **(recommandé)**
- [ ] 3 plis : plus d'arrêts par pli, mais moins de plis pour faire la moyenne.
- [ ] 5 plis : plus de plis, mais certains risquent de n'avoir que 2 arrêts.

**Purge entre la partie entraînement et la partie évaluation** :

- [x] **7 jours**, la règle du Gold : le label regarde 7 jours en avant **(recommandé)**
- [ ] Autre : ____ jours

Commentaire : ____

### O4 — Métrique optimisée

- [x] **PR-AUC moyenne sur les plis.** C'est la métrique principale du projet et le choix standard. On suit aussi
      l'écart-type entre plis et la ROC-AUC **(recommandé)**
- [ ] PR-AUC calculée une seule fois sur les prédictions hors pli regroupées : plus stable avec peu d'arrêts, mais
      elle mélange des plis aux taux de positifs différents.
- [ ] ROC-AUC moyenne : plus stable, mais trop optimiste quand les positifs sont rares.
- [ ] Autre : ____

Commentaire : ____

---

## C. Espace de recherche et budget

### O5 — Nombre d'essais

- [x] **200 essais pour la logistique** (environ 2 min) **et 60 essais avec élagage pour le boosting** (environ
      1 h au plus, lancé en arrière-plan) **(recommandé)**
- [ ] Plus court : 100 et 30 essais.
- [ ] Plus long : 300 et 100 essais (le boosting prendrait 2 à 3 h).
- [ ] Autre : ____ / ____

Commentaire : ____

### O6 — Poids des arrêts dans l'espace de recherche

`model-v1` utilise `class_weight="balanced"`, soit un poids d'environ 23 pour un arrêt.

- [x] **Le poids est à chercher.** L'espace inclut `balanced` ou un poids libre entre 1 et 50, en log. Le poids
      déplace le compromis entre précision et rappel **(recommandé)**
- [ ] `balanced` est fixé, comme dans `model-v1` et en C2.

**Espace de la logistique**, `C` (1e-5 à 10, en log) et `l1_ratio` (de 0 = L2 à 1 = L1, solveur `saga`) :

- [x] **Les deux** (`l1_ratio` permet la sélection de variables parmi 112 variables corrélées) **(recommandé)**
- [ ] `C` seul, avec la pénalité L2 fixée comme dans `model-v1`.

**Espace du boosting** (si optimisé) : `learning_rate`, `max_iter`, `max_leaf_nodes`, `min_samples_leaf`,
`l2_regularization`, `max_features`. Les plages sont dans le plan.

- [x] **Les plages du plan** **(recommandé)**
- [ ] À modifier : ____

Commentaire : ____

---

## D. Modèle final et décision

### O7 — Modèle final et seuil

- [x] **Réentraîné sur tout le train** avec les meilleurs hyperparamètres, puis seuil F2 choisi sur la validation.
      C'est le même protocole que `model-v1` : la comparaison avant / après est équitable **(recommandé)**
- [ ] Réentraîné sur train et validation, avec un seuil choisi sur les prédictions hors pli. On utilise plus de
      données, mais la comparaison avec `model-v1` n'est plus à protocole égal.

Commentaire : ____

### O8 — Adoption d'un `model-v2`

La règle est fixée **avant** de lire le test.

- [x] **Adoption seulement si le modèle optimisé bat `model-v1` en validation croisée et sur la validation.** Le
      test ne fait que constater. Si l'écart n'est pas significatif, on garde le plus simple (règle C7).
      Si le modèle est adopté : sauvegarde DVC et tag `model-v2`, avec accord **(recommandé)**
- [ ] Adoption s'il est meilleur en validation croisée seulement.
- [ ] Pas de `model-v2` dans tous les cas : l'exercice reste une analyse.

Commentaire : ____

---

## E. Outils et livrables

### O9 — MLflow (optionnel dans la consigne)

- [x] **Oui, en suivi local**, si l'installation fonctionne sous Python 3.15 **(recommandé)**
  - Un run par essai : hyperparamètres et métriques ; le modèle final est enregistré.
  - Les données restent dans `mlflow.db` et `mlruns/`, ignorés par Git.
  - L'interface s'ouvre avec `mlflow ui`.
  - Si l'installation échoue, on le signale et on continue sans MLflow.
- [ ] Non : Optuna et ses graphiques suffisent.

Commentaire : ____

### O10 — Livrables

La consigne demande le notebook complété et une synthèse d'une page.

- [x] **Un nouveau notebook `IA_ML_Optimisation.ipynb`, un module `src/indusense/ml_optimize.py` et une synthèse
      `docs/b5_ml/OPTIMISATION_ML.md`** d'une page, prête pour l'oral **(recommandé)**
- [ ] Compléter `IA_ML_Comparaison.ipynb` avec une partie 5, plus la synthèse.
- [ ] Compléter `IA_ML.ipynb` avec une partie 8, plus la synthèse.

**Tests automatiques** (`tests/test_ml_optimize.py`, pour le découpage temporel et l'absence de fuite) :

- [ ] Oui, quelques tests sur les plis (aucun recouvrement, purge, arrêts par pli)
- [x] **Non, les contrôles OK / KO du notebook suffisent**, comme en C5 **(recommandé)**

Commentaire : ____

### O11 — Branche Git

- [x] **Nouvelle branche `feature/ml-optimisation`**, créée depuis `feature/ml-comparaison` **(recommandé)**
- [ ] Continuer sur `feature/ml-comparaison`.
- [ ] Autre : ____

Commentaire : ____

---

## F. Remarques libres

____
