# Formulaire — B7 : optimisation, éco-conception, explicabilité et industrialisation

_Projet `indusense` — version du 14/12/2026. Plan : [PLAN_B7.md](PLAN_B7.md). Consigne :
`../b7_optimisation_explicabilite.md`. Travaux précédents : [OPTIMISATION_ML.md](../b5_ml/OPTIMISATION_ML.md),
[COMPARAISON_ML.md](../b5_ml/COMPARAISON_ML.md)._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf si la question indique
   « plusieurs choix ».
3. Compléter les `____` si besoin. La ligne **Commentaire** est libre.
4. Une fois le formulaire rempli, demander à Claude de « reporter les réponses du formulaire ». Elles seront recopiées
   dans `PLAN_B7.md` (section « Décisions ») avant de lancer la phase B7-0.

Repère : **(recommandé)** signale la proposition argumentée dans le plan. ⭐ = question prioritaire.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 14/12/2026 — réponses reportées dans `PLAN_B7.md` (section « Décisions ») le même jour

---

## A. Cadre et modèle de départ

### B7-Q1 — Horizon de prédiction ⭐ prioritaire

La consigne suppose un Gold horaire avec plusieurs labels (6 h, 24 h, 48 h). Notre Gold gold-v1 est **journalier**,
avec un seul label : arrêt non planifié **dans les 7 jours**.

- [x] **Garder 7 jours (gold-v1)**. L'option `--horizon` du script n'accepte que 7 et le dit clairement
      **(recommandé)**
  - Aucune nouvelle donnée, comparaison directe avec `model-v1` et `model-v2`.
  - Le changement d'horizon reste une piste de la décision SHAP (étape 9).
- [ ] Créer d'autres horizons (ex. 3 et 14 jours) dans un nouveau Gold (gold-v2)
  - Reprise du Gold (labels, maturité, split, DVC) : plusieurs heures, hors du périmètre B7.

Commentaire : ____

### B7-Q2 — Modèle de départ (baseline) ⭐ prioritaire

La consigne part du « meilleur XGBoost de B5 ». Nous n'avons pas de XGBoost : nos modèles sont la logistique
(`model-v1`, `model-v2`), la forêt et `HistGradientBoosting`.

- [x] **Construire une baseline XGBoost** (réglages par défaut, `scale_pos_weight`, même prétraitement, mêmes plis),
      et la comparer à `model-v1`, `model-v2` et `HistGradientBoosting` dans un tableau figé **(recommandé)**
  - Suit la consigne (XGBoost, `TreeExplainer`), tout en gardant nos références.
  - Ajoute la dépendance `xgboost` (3.4.1, disponible pour Python 3.15).
- [ ] Remplacer XGBoost par `HistGradientBoosting` (déjà en place, aucune dépendance)
  - Moins de travail, mais s'écarte de la consigne (paramètres `scale_pos_weight`, `reg_alpha`… absents).
- [ ] Travailler uniquement sur la logistique (`model-v2`)
  - Notre meilleur modèle, mais `TreeExplainer` et le pruning par itérations ne s'appliquent pas.

Commentaire : ____

---

## B. Optimisation avec Optuna (partie A)

### B7-Q3 — Pruning ⭐ prioritaire

La consigne demande d'« activer le pruning via les itérations XGBoost ». Le 09/12, nous avions fait un pruning par
pli (après le pli 2 sur 3).

- [x] **Par itérations XGBoost** : dans chaque pli, la PR-AUC du pli est rapportée tous les 25 arbres ; un essai
      sous la médiane au même stade est arrêté **(recommandé)**
  - Conforme à la consigne ; économise plus de calcul.
  - Le pli d'évaluation sert à juger pendant l'entraînement (jamais la validation ni le test).
- [ ] Par pli, comme le 09/12 (code déjà écrit)
  - Plus simple, mais peu d'économie avec seulement 3 plis.

Pruner :

- [x] **`MedianPruner`** (déjà utilisé, facile à expliquer) **(recommandé)**
- [ ] `HyperbandPruner` (plus agressif, plus difficile à expliquer)

Commentaire : ____

### B7-Q4 — Budget de l'étude

La consigne demande un budget **borné** : nombre d'essais **et** durée maximale.

Étude principale :

- [x] **40 essais et 15 minutes maximum**, le premier atteint arrête l'étude **(recommandé)**
- [ ] 100 essais et 30 minutes
- [ ] Autre : ____ essais, ____ minutes

Comparaison lourde / frugale (étape 6) :

- [x] **Lourde** : espace large, 40 essais, sans pruning ; **frugale** : espace resserré, pruning agressif,
      15 essais (valeurs de la consigne) **(recommandé)**
- [ ] Autre : ____

Commentaire : ____

### B7-Q5 — Règle d'adoption du XGBoost optimisé

Décidée avant de lancer l'étude, comme la règle O8 du 09/12.

- [x] **Adopté s'il bat la baseline XGBoost en validation croisée ET sur la validation** ; à quasi-égalité
      (0,002), le réglage le plus simple **(recommandé)**
- [ ] Adopté s'il bat la baseline en validation croisée seulement
- [ ] Autre : ____

Commentaire : ____

---

## C. Éco-conception avec CodeCarbon (partie B)

### B7-Q6 — Mode de mesure ⭐ prioritaire

CodeCarbon peut localiser la machine par son adresse IP (appel internet) ou fonctionner hors ligne avec un pays
indiqué.

- [x] **Hors ligne, pays `FRA`** (`OfflineEmissionsTracker`) : rien n'est envoyé sur internet, mix électrique
      français **(recommandé)**
- [ ] En ligne (localisation automatique)
  - Envoie une requête à un service externe ; pas d'intérêt ici.

Commentaire : ____

### B7-Q7 — Ce qu'on mesure (plusieurs choix)

- [x] **Entraînement de la logistique** (repère : quasi gratuit) **(recommandé)**
- [x] **Baseline XGBoost** **(recommandé)**
- [x] **Étude lourde et étude frugale** (étape 6, obligatoire)
- [x] **Calcul des valeurs SHAP** **(recommandé)**
- [x] La pipeline complète de bout en bout (dans le script, B7-6) **(recommandé)**

Commentaire : ____

---

## D. Explicabilité avec SHAP (partie C)

### B7-Q8 — Modèles expliqués ⭐ prioritaire

- [x] **Le XGBoost retenu (`TreeExplainer`) et `model-v2` (`LinearExplainer`)** : on compare ce qu'ont appris les
      arbres et le linéaire **(recommandé)**
  - Le 09/12, la forêt reconstituait l'identité de la machine (âge, capacité) : SHAP permettra de vérifier si
    XGBoost fait de même.
- [ ] Le XGBoost seul (minimum de la consigne)

Commentaire : ____

### B7-Q9 — Données expliquées

- [x] **La validation (765 lignes)** : le test reste intouché jusqu'à la synthèse **(recommandé)**
- [ ] Le train
- [ ] Un échantillon du test

Explication locale (waterfall), plusieurs choix :

- [x] **Une journée-machine alertée qui précède vraiment un arrêt (vrai positif)** **(recommandé)**
- [x] **Une fausse alerte**, pour comprendre ce qui trompe le modèle **(recommandé)**
- [ ] Un arrêt manqué (faux négatif)

Commentaire : ____

---

## E. Industrialisation (partie D)

### B7-Q10 — Stratégie de refactor ⭐ prioritaire

Nos notebooks importent déjà `src/indusense/` (`ml.py`, `ml_compare.py`, `ml_optimize.py`, environ 2 700 lignes).
Le refactor consiste à **réorganiser par responsabilité** dans `src/indusense/maintenance/`.

- [x] **Déplacer la logique dans `maintenance/{data,model,train,tune,carbon,explain,evaluate}.py`, et garder
      `ml.py`, `ml_compare.py`, `ml_optimize.py` comme simples réexports** : les notebooks existants tournent sans
      modification **(recommandé)**
- [ ] Déplacer et **supprimer** les anciens modules, puis mettre à jour tous les notebooks
  - Plus propre, mais les notebooks B5 et du 09/12 doivent tous être modifiés et réexécutés.
- [ ] Ne créer que les nouveaux modules B7 (`tune`, `carbon`, `explain`) et laisser l'existant en place
  - Moins de travail, mais ne répond pas à l'étape 11.

`config.py` (chemins, graine, pays, horizon) :

- [x] **Oui, `src/indusense/config.py`, utilisé par tout le code ML** (les modules Bronze / Silver / Gold restent
      tels quels) **(recommandé)**
- [ ] Oui, et l'étendre aussi aux modules Bronze / Silver / Gold

Commentaire : ____

### B7-Q11 — Tests

Jusqu'ici, pas de tests pour le ML (décision M13).

- [x] **Oui, pytest sur `maintenance/`** : plis sans fuite, split, métriques, absence de chemin absolu,
      non-régression des modèles `model-v1` / `model-v2` **(recommandé)**
- [ ] Non, non-régression vérifiée dans le notebook seulement

Commentaire : ____

### B7-Q12 — Options du script ML

`scripts/run_maintenance_pipeline.py`, plusieurs choix :

- [x] **Celles de la consigne** : `--horizon`, `--tune`, `--n-trials`, `--no-mlflow` (obligatoire)
- [x] **`--model {logreg,xgboost}`** **(recommandé)**
- [x] **`--timeout`, `--seed`** **(recommandé)**
- [x] **`--no-carbon`, `--no-shap`** (relance rapide) **(recommandé)**
- [ ] Une commande courte dans `pyproject.toml` (`[project.scripts]`, ex. `uv run indusense-maintenance`)

Commentaire : ____

### B7-Q13 — Pipeline Deep Learning ⭐ prioritaire

Deux obstacles : **B6 n'est pas fait** (pas d'auto-encodeur, pas de données MVTec AD), et **TensorFlow ne
s'installe pas sous Python 3.15** (PyTorch 2.15 s'installe).

- [x] **(a) Reporter après B6** : préparer seulement le squelette `vision/` et `scripts/run_vision_pipeline.py`
      (mêmes conventions : `config.py`, argparse, MLflow, CodeCarbon), sans modèle entraîné **(recommandé)**
- [ ] (b) Faire maintenant l'auto-encodeur **avec PyTorch** et la pipeline DL complète
  - Demande les données MVTec AD (catégorie : ____) et le contenu de la consigne B6.
- [ ] (c) Environnement séparé en **Python 3.12** pour TensorFlow
  - Deux environnements à maintenir.

Commentaire : ____

---

## F. Livraison (partie E)

### B7-Q14 — Lecture du test

- [x] **Une seule fois, à la synthèse (B7-8)**, pour les modèles candidats figés (`model-v2`, XGBoost baseline,
      XGBoost optimisé s'il est adopté) **(recommandé)**
- [ ] Pas de lecture du test : arbitrage sur la validation seulement

Commentaire : ____

### B7-Q15 — Livrables écrits (plusieurs choix)

- [x] **Notebook `IA_B7_Optimisation_Explicabilite.ipynb`** (obligatoire)
- [x] **Synthèse `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`** avec le tableau d'arbitrage (obligatoire)
- [x] **Cartographie `docs/b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md`** (cellule → responsabilité → module) **(recommandé)**
- [x] **Support pour l'oral**, comme `PROCEDURE_OPTIMISATION.md` **(recommandé)**
- [ ] Si un modèle est adopté : `model-v3` versionné par DVC, tag et registre MLflow

Commentaire : ____

### B7-Q16 — Branche

- [x] **Nouvelle branche `feature/b7-optimisation-explicabilite`, créée depuis `feature/ml-optimisation`**
      **(recommandé)**
- [ ] Continuer sur `feature/ml-optimisation`

Commentaire : ____

---

## Questions libres

- ____
