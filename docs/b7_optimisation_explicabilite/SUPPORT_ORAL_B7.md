# B7 — Optimiser, mesurer, expliquer, industrialiser : support pour l'oral

_Projet `indusense`, 14/12/2026. Ce document est un **fil conducteur pour présenter** le module B7 : la procédure,
les choix et leurs raisons, et les questions probables. Les chiffres sont dans `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`, le détail dans
`docs/b7_optimisation_explicabilite/PLAN_B7.md` et le notebook `IA_B7_Optimisation_Explicabilite.ipynb`._

---

## 1. Le contexte en 30 secondes

- **La question** : cette machine va-t-elle subir un **arrêt non planifié dans les 7 jours** ?
- **Le point de départ** : `model-v2`, une logistique optimisée le 09/12 (0,135 en validation croisée, 0,105 en
  validation).
- **La consigne B7** : essayer un modèle plus puissant (XGBoost) avec Optuna, **mesurer ce que ça coûte** en CO₂,
  **expliquer** ce que les modèles ont appris (SHAP), et **industrialiser** le code (modules, scripts, tests).
- **La difficulté, toujours** : 24 arrêts (16 / 3 / 5). Tout score est bruité.

> **À dire** : « B7 pose une question simple : un modèle plus puissant vaut-il ce qu'il coûte, en performance, en
> carbone et en lisibilité ? Notre réponse est non, pas avec ces données, et on peut le démontrer. »

---

## 2. La procédure en 9 étapes

| # | Étape | Ce qu'on a fait | Pourquoi |
|---|---|---|---|
| B7-0 | Cadrage | xgboost, shap, codecarbon ; CodeCarbon **hors ligne**, vérifié réseau coupé | Aucune donnée ne sort de la machine |
| B7-1 | Baseline | XGBoost aux défauts, classes équilibrées ; tableau de référence **figé** | On ne juge une optimisation que contre un point de départ fixé avant |
| B7-2 | Optuna | 40 essais / 15 min, TPE graine 0, pruning tous les 25 arbres à partir du pli 2 | Budget borné, reproductible, essais perdants coupés tôt |
| B7-3 | Carbone | 3 stratégies (frugale, principale, lourde) mesurées, coût par point de PR-AUC | Rendre visible le coût marginal |
| B7-4 | SHAP | XGBoost (`TreeExplainer`) et `model-v2` (`LinearExplainer`) ; global, familles, local | Vérifier qu'il n'y a pas de fuite et que les alertes sont plausibles |
| B7-5 | Refactor | `src/indusense/maintenance/` par responsabilité ; non-régression 21 / 21 ; tests | Code testable, réutilisable, sans chemin en dur |
| B7-6 | Script ML | `scripts/run_maintenance_pipeline.py` : tout en une commande, idempotent | Rejouer le travail sans notebook (CI, formateur) |
| B7-7 | Script DL | `scripts/run_vision_pipeline.py` : squelette symétrique | Même démarche pour le DL, B6 n'étant pas fait |
| B7-8 | Synthèse | Tableau d'arbitrage, décision **puis** test lu une fois | Ne pas choisir sur le test |

---

## 3. Les choix et leurs raisons

### Choix 1 — Une baseline XGBoost, faute de « meilleur XGBoost de B5 »
La consigne part d'un XGBoost de B5 ; nous n'en avions pas. Baseline = XGBoost aux réglages par défaut, avec
`scale_pos_weight` calculé **dans chaque pli**, sur son seul entraînement. Elle apprend le train par cœur (1,00) :
c'est exactement ce qu'Optuna doit corriger.

### Choix 2 — Pruning par itérations, et jamais sur le seul pli 1
Un essai XGBoost se coupe pendant qu'il construit ses arbres : la PR-AUC du pli est relevée tous les 25 arbres,
et `MedianPruner` arrête un essai sous la médiane. Mais le pli 1 ne contient que 2 arrêts : on ne coupe qu'à partir
du pli 2 et après 50 arbres. Résultat : 14 essais sur 40 arrêtés, étude complète en 3,9 min.

### Choix 3 — À 0,002 près, le réglage le plus simple
Entre des essais quasi égaux, le bruit décide. On prend le plus petit modèle (arbres × feuilles). Règle fixée
avant de lancer.

### Choix 4 — Mesurer **toutes** les stratégies, pas seulement la nôtre
Frugale, principale, lourde : 0,026 / 0,087 / 0,299 gCO₂eq. La lourde gagne 0,007 en VC… et **perd** en
validation. Le coût par point passe de 6,6 à 69,2 mg.

### Choix 5 — SHAP sur les deux modèles, avec contrôle d'additivité
Base + somme des SHAP = score du modèle, à 1e-5 près : les explications sont exactes, pas approximatives. Comparer
arbres et linéaire montre deux lectures différentes du même problème (3 variables communes au top 10).

### Choix 6 — Une brique, une responsabilité ; les anciens modules gardés en réexport
`data`, `model`, `train`, `tune`, `carbon`, `explain`, `evaluate` ; puis une « phase » par exercice qui les
assemble. Les notebooks B5 et du 09/12 tournent sans modification. Preuve : empreinte de 21 fonctions avant /
après, identiques.

### Choix 7 — Un script sans logique, idempotent
Le script ne fait qu'appeler les briques. Relancé deux fois : mêmes scores, **même modèle à l'octet**, un seul run
MLflow (nom déterministe, l'ancien est remplacé). `--model logreg` régénère `model-v2` **à l'identique**.

### Choix 8 — Le DL en squelette, honnêtement
B6 n'est pas fait, TensorFlow n'existe pas pour Python 3.15. Plutôt qu'un faux auto-encodeur : la structure, les
parties indépendantes du framework codées et testées (score d'anomalie, seuil, AUROC, inventaire MVTec), et un
script qui dit clairement ce qui manque.

### Choix 9 — Décider, **puis** lire le test
Recommandation fixée sur VC + validation. Le test, lu une fois, ne sert qu'à confirmer ou nuancer.

---

## 4. Les messages forts

1. **Plus puissant n'est pas meilleur ici** : XGBoost optimisé 0,119 / 0,078 contre 0,135 / 0,105 pour la
   logistique. Le plafond vient des **données** (24 arrêts), pas de l'algorithme.
2. **Chercher plus coûte beaucoup plus pour rien** : ×3,4 de CO₂ entre principale et lourde, sans gain en
   validation. La parcimonie est un résultat, pas une paresse.
3. **Pas de fuite, pas de variable miracle** : impact diffus, identité de la machine ≈ 5 %.
4. **Le test ne départage rien** : XGBoost devant en PR-AUC, mais écart non significatif (IC de l'écart
   [−0,048 ; +0,151]) et 43 fausses alertes par semaine contre 4,7.
5. **Tout est rejouable** : une commande, mêmes chiffres, 75 tests.

> **À dire** : « Nous recommandons `model-v2`. Pas parce que XGBoost est mauvais, mais parce que rien ne prouve
> qu'il fasse mieux, qu'il coûte 26 fois plus de CO₂ à obtenir et qu'il est moins lisible. »

---

## 5. Questions probables et réponses

**« Le test montre XGBoost meilleur. Pourquoi ne pas le prendre ? »**
Parce que la règle était fixée avant, et que l'écart n'est pas significatif : 5 arrêts, intervalle de l'écart de
−0,048 à +0,151. Choisir sur le test, c'est en faire un jeu de validation et annoncer un score faussement optimiste.
Le signal est noté comme piste pour gold-v2.

**« La baseline annonce 5 arrêts sur 5 ! »**
Son seuil F2 choisi sur la validation vaut presque 0 : elle alerte presque tout le temps (97 fausses alertes par
semaine pour 15 machines). Un rappel de 100 % sans précision n'a pas de valeur métier.

**« Pourquoi le XGBoost optimisé est-il moins bon en validation qu'en validation croisée ? »**
Le réglage retenu est un pic sur le pli 2 (0,047 / 0,251 / 0,057). Avec 3 arrêts en validation, un pic se
retrouve mal ailleurs. C'est la limite de toute optimisation sur si peu d'événements.

**« CodeCarbon : ces grammes sont-ils significatifs ? »**
En absolu, non (le mix français est très bas carbone). Ce qui compte, c'est le **rapport** entre stratégies et le
coût par point gagné, qui serait le même sur un mix plus carboné ou une recherche plus longue.

**« Comment garantissez-vous que le refactor n'a rien cassé ? »**
Empreinte (hachage des résultats, durées exclues) des 21 fonctions de phase avant et après : 21 / 21 identiques.
Les tests ont d'ailleurs attrapé un import perdu pendant la fusion.

**« Que fait le script s'il est relancé ? »**
Il écrase les mêmes fichiers, recrée l'étude Optuna du même nom, remplace le run MLflow du même nom, et redonne les
mêmes scores (graine et threads fixés). Seules les durées et les émissions changent.

**« Et le DL ? »**
Structure prête et testée là où c'est possible ; le script vérifie ses prérequis et s'arrête proprement. La
pipeline sera complète avec B6, en PyTorch.

---

## 6. Démonstration possible (2 minutes)

1. Depuis la racine du projet, dans PowerShell :

   ```
   Set-Location 'C:\hber\6 - Formation\IA\TP\indusense'
   uv run python scripts/run_maintenance_pipeline.py --model logreg --no-mlflow
   ```

   Montrer l'avancement en 8 étapes, puis le tableau final : « reproduit la référence (mêmes probabilités) ».
2. Ouvrir `reports/maintenance/pipeline/xgboost/figures/shap_summary.png` (summary plot) et
   `reports/maintenance/arbitrage_b7.csv`.
3. `uv run python scripts/run_vision_pipeline.py --category bottle` : les prérequis manquants, arrêt propre.
4. (Option) MLflow, expérience `indusense-pipeline` :

   ```
   $env:MLFLOW_DISABLE_TELEMETRY='true'; $env:DO_NOT_TRACK='true'; uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000
   ```
