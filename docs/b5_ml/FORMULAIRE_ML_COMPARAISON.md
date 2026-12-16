# Formulaire — comparaison de deux modèles alternatifs

_Projet `indusense` — version du 09/12/2026. Plan : [PLAN_ML_COMPARAISON.md](PLAN_ML_COMPARAISON.md). Références :
[ALGORITHMES_ML.md](ALGORITHMES_ML.md), [METRIQUES_ML.md](METRIQUES_ML.md). Formulaire précédent (B5) :
[FORMULAIRE_ML.md](FORMULAIRE_ML.md)._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf mention « plusieurs choix ».
3. Compléter les `____` si besoin, et la ligne **Commentaire** librement.
4. Quand c'est rempli, demander à Claude de « reporter les réponses du formulaire » : elles seront recopiées dans
   `PLAN_ML_COMPARAISON.md` (section « Décisions ») avant de lancer la phase C0.

Repère : **(recommandé)** = proposition argumentée dans le plan.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 09/12/2026 — réponses reportées dans `PLAN_ML_COMPARAISON.md` (section « Décisions ») le même jour

---

## A. Les modèles

### C1 — Les deux modèles alternatifs ⭐ prioritaire

Les deux doivent traiter la même tâche (classification binaire) avec les mêmes 122 colonnes que `model-v1`, et
dépasser une limite du modèle linéaire : frontière linéaire, pas d'interactions, sensibilité aux variables corrélées
et à l'échelle.

- [x] **Forêt aléatoire** (`RandomForestClassifier`) + **gradient boosting** (`HistGradientBoostingClassifier`),
      tous deux dans scikit-learn, sans nouvelle dépendance **(recommandé)**
- [ ] Forêt aléatoire + **XGBoost** (`scale_pos_weight`, cité par la consigne B5 ; ajoute la dépendance `xgboost`)
- [ ] Gradient boosting scikit-learn + XGBoost (deux variantes du boosting, pas de forêt)
- [ ] Autre couple : ____ + ____

Commentaire : ____

### C2 — Méthode de choix des hyperparamètres

Avec 3 arrêts en validation, tout choix sur la validation est fragile.

- [x] **Petite grille sur la validation**, chaque combinaison ajustée sur le train ; règle fixée d'avance (PR-AUC
      maximale, à égalité la plus simple) ; valeurs par défaut évaluées en plus. Même protocole que `model-v1`
      **(recommandé)**
- [ ] Validation croisée temporelle (`TimeSeriesSplit`) sur train + valid : plus robuste, mais protocole différent de
      `model-v1`, qu'il faudrait alors régler de la même façon
- [ ] Valeurs par défaut seulement, sans réglage
- [ ] Essais manuels guidés (quelques valeurs choisies à la main, justifiées)

**Taille des grilles** (si grille) :

- [x] Forêt 18 combinaisons, boosting 32 combinaisons (voir le plan) **(recommandé)**
- [ ] Plus réduites (environ 6 chacune)
- [ ] Plus larges : ____

Commentaire : ____

### C3 — Entrées des modèles à arbres

- [x] **Même préprocesseur que `model-v1`** (médiane, `RobustScaler`, one-hot, criticité) : entrées strictement
      identiques ; la mise à l'échelle ne change rien pour un arbre **(recommandé)**
- [ ] Entrées « natives » pour les arbres (colonnes brutes, catégories en ordinal, sans mise à l'échelle)

Commentaire : ____

## B. L'évaluation

### C4 — Démontrer qu'un écart est significatif

- [x] **Bootstrap apparié par arrêt** sur le test : mêmes tirages pour les 3 modèles, intervalle à 90 % de la
      différence de PR-AUC par rapport à `model-v1` ; + comparaison arrêt par arrêt **(recommandé)**
- [ ] Intervalles de chaque modèle seulement (on regarde s'ils se chevauchent ; moins précis)
- [ ] Pas de test de significativité (valeurs ponctuelles)

**Niveau de l'intervalle :**

- [x] 90 % (comme B5) **(recommandé)**
- [ ] 95 %

Commentaire : ____

### C7 — Critères de la recommandation finale (plusieurs choix)

La consigne demande de peser performance, interprétabilité et besoins réels.

- [x] Performance de classement (PR-AUC) et significativité de l'écart **(recommandé)**
- [x] Résultat métier : arrêts annoncés, anticipation, fausses alertes par semaine **(recommandé)**
- [x] Interprétabilité : pouvoir expliquer une alerte à un technicien **(recommandé)**
- [x] Coût : temps d'entraînement et de prédiction, taille du modèle, complexité de mise en œuvre **(recommandé)**
- [ ] Autre : ____

**Règle de départage si l'écart n'est pas significatif :**

- [x] Garder le modèle le plus simple et le plus interprétable (la logistique, sauf gain métier net)
      **(recommandé)**
- [ ] Garder le meilleur résultat métier (arrêts annoncés / fausses alertes), même plus complexe
- [ ] Autre : ____

Commentaire : ____

## C. Livraison

### C5 — Livrables (plusieurs choix)

- [x] Rapport `docs/b5_ml/COMPARAISON_ML.md` : justification des modèles, hyperparamètres, tableau comparatif, analyse,
      recommandation **(recommandé)**
- [x] Nouveau notebook `IA_ML_Comparaison.ipynb` **(recommandé)**
- [ ] Parties 8 et suivantes de `IA_ML.ipynb` (au lieu d'un nouveau notebook)
- [ ] Tests `tests/test_ml.py` (même données, même split, test lu une fois, reproductibilité)
- [ ] Autre : ____

**Sauvegarde des modèles :**

- [x] Seulement le modèle recommandé, s'il change (`model-v2`, DVC) ; sinon `model-v1` reste la référence
      **(recommandé)**
- [ ] Les deux alternatives versionnées par DVC (`forest-v1`, `boosting-v1`), quel que soit le choix
- [ ] Aucune sauvegarde (notebook et rapport seulement)

Commentaire : ____

### C6 — Branche Git

- [ ] Continuer sur **`feature/machine-learning`** (suite directe de B5) **(recommandé)**
- [x] Nouvelle branche `feature/ml-comparaison`, créée depuis `feature/machine-learning`

Commentaire : ____
