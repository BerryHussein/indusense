# Optimisation des hyperparamètres — support pour l'oral

_Projet `indusense`, 09/12/2026. Ce document est un **fil conducteur pour présenter** l'exercice : la procédure, les
choix et leurs raisons, et les questions probables. Les chiffres et le détail sont dans la synthèse
`docs/b5_ml/OPTIMISATION_ML.md`, le plan `docs/b5_ml/PLAN_ML_OPTIMISATION.md` et le notebook `IA_ML_Optimisation.ipynb`._

---

## 1. Le contexte en 30 secondes

- **La question** : cette machine va-t-elle subir un **arrêt non planifié dans les 7 jours** ? On fait une
  prédiction par machine et par jour.
- **Le point de départ** : `model-v1`, une régression logistique. Son `C` avait été choisi **à la main sur la
  validation**, qui ne contient que **3 arrêts**.
- **La difficulté** : seulement **24 arrêts** au total (16 pour apprendre, 3 pour valider, 5 pour tester). Tout score
  est bruité.

> **À dire** : « Jusqu'ici, nos réglages reposaient sur 3 arrêts. L'objectif était de les choisir de façon
> méthodique, sur les 16 arrêts du train, sans jamais toucher au test. »

---

## 2. La procédure en 7 étapes

| # | Étape | Ce qu'on a fait | Pourquoi |
|---|---|---|---|
| O0 | Cadrage | Installé Optuna et MLflow, essai à blanc ; solveur `saga` avec `tol=1e-3` | `saga` est le seul solveur qui accepte le mélange L1 / L2, mais il prenait jusqu'à 28 s par ajustement. Avec `tol=1e-3`, 3,7 s pour le même score |
| O1 | Validation croisée | **3 plis temporels** sur le train, en fenêtre croissante, avec une purge de 7 jours | Ne jamais prédire le passé avec le futur ; la purge couvre l'horizon du label |
| O2 | Méthode et plages | Optuna ; plages de recherche ; grille de référence sur `C` | La grille sert de point de comparaison : Optuna fait-il mieux qu'une méthode simple ? |
| O3 | Optimisation | 200 essais (logistique), 60 avec pruning (boosting) | Budget adapté au coût d'un essai : environ 3 s contre 50 s |
| O4 | Analyse | Seuil et décision sur la validation, **puis** test ; importance ; surapprentissage | Choisir sur le test rendrait le score annoncé faussement optimiste |
| O5 | MLflow | Un run par essai, 4 modèles finaux, registre (`model-v1`, `model-v2`) | Tracer et comparer les essais (option de la consigne) |
| O6 | Livraison | Synthèse, README, `model-v2` versionné (DVC et tag) | Livrables demandés |

---

## 3. Les choix et leurs raisons

### Choix 1 — Optuna, plutôt que Grid Search ou Randomized Search

| | Grid Search | Randomized Search | **Optuna** |
|---|---|---|---|
| Principe | toutes les combinaisons d'une grille | N tirages au hasard | apprend des essais passés (TPE) |
| Limite ici | 6 hyperparamètres pour le boosting → des milliers d'essais à 50 s | gaspille des essais coûteux dans des zones déjà jugées mauvaises | dépendance en plus ; peut sur-optimiser un score bruité |

> **À dire** : « Optuna construit deux modèles de probabilité, l'un pour les bons réglages et l'autre pour les
> mauvais. Il propose le réglage où le rapport des deux est le plus favorable. Il arrête aussi en cours de route les
> essais qui s'annoncent mauvais : c'est le **pruning**. Concrètement, après 2 plis sur 3, si un essai est sous la
> médiane des essais précédents au même stade, on ne calcule pas le troisième pli. »

**Trois raisons propres à notre cas** :

1. **Des essais coûteux** (50 s pour le boosting) : le pruning en a arrêté **25 sur 60**, ce qui économise environ
   un tiers du temps de chacun.
2. **Des plages continues et conditionnelles** : `C` couvre 6 ordres de grandeur, et le poids des arrêts n'est tiré
   que si l'essai choisit un poids « libre ».
3. **La consigne demande les hyperparamètres influents** : Optuna les calcule directement (fANOVA).

### Choix 2 — Une validation croisée *temporelle*, sur le train seulement

- Un `KFold` mélangé serait une **fuite** :
  - le modèle apprendrait sur des journées **postérieures** à celles qu'il évalue ;
  - deux journées voisines, quasi identiques, se retrouveraient de part et d'autre de la frontière.
- On utilise donc une **fenêtre croissante** : on apprend sur le passé et on évalue sur la période suivante.
- Une **purge de 7 jours** sépare les deux. Le label regarde 7 jours en avant : sans purge, la fin de l'entraînement
  « verrait » la période évaluée.
- Le **prétraitement est réajusté dans chaque pli** : les médianes et les échelles ne voient jamais la partie
  évaluée.

### Choix 3 — 3 plis, au lieu des 4 prévus

- **La règle** : une borne entre deux plis doit être à plus de 7 jours de tout arrêt. Ainsi, les 7 journées
  positives d'un arrêt restent toutes du même côté.
- **Le constat** : nos arrêts sont proches les uns des autres. **Seuls 3 intervalles** permettent une borne.
- **La décision** : appliquer le repli prévu par le plan (« sinon on réduit le nombre de plis »), plutôt que de couper
  un arrêt.
- **Le résultat** : 3 plis, qui évaluent **2, 7 et 3 arrêts**.

> **À dire** : « J'ai préféré 3 plis propres à 4 plis qui coupent un arrêt en deux. »

### Choix 4 — La PR-AUC comme métrique optimisée

- Seulement **1,5 à 4 % de journées positives**.
  - L'**accuracy** est trompeuse : « jamais d'alerte » donne déjà 96 à 98 %.
  - La **ROC-AUC** est trop optimiste quand les positifs sont rares.
- La **PR-AUC** mesure ce qui compte : parmi les alertes, combien sont justes, et combien d'arrêts sont captés.
- On la lit toujours **par rapport au plancher**, le taux de positifs, qui correspond au hasard.

### Choix 5 — Deux modèles optimisés

- **La logistique** : notre meilleur modèle.
- **Le gradient boosting** : la seule alternative non départagée lors de la comparaison.
- **La forêt** est écartée : elle était significativement moins bonne.

### Choix 6 — Des garde-fous contre le bruit (12 arrêts évalués)

1. **À 0,002 près du meilleur score**, on retient le réglage le plus simple.
2. **Le pruning n'intervient qu'après le pli 2**, jamais sur le pli 1 seul (2 arrêts, trop bruité), et pas pendant
   les 10 premiers essais, le temps d'avoir une médiane fiable.
3. **La validation**, jamais vue par la recherche, sert de **contrôle indépendant**.
4. **Une grille de référence** sur `C` sert de point de comparaison.

### Choix 7 — Une règle d'adoption fixée **avant** de lire le test

> Un modèle optimisé ne remplace `model-v1` que s'il fait mieux **en validation croisée ET sur la validation**. Le
> test ne fait que constater.

**L'exemple qui justifie la règle : le boosting.**

- Son score de test (**0,126**) semblait le meilleur.
- Mais il était **au niveau du hasard sur la validation**, et son intervalle de test va de 0,01 à 0,45.
- Choisir sur le test aurait retenu un modèle qui apprend par cœur.

### Choix 8 — `model-v2` = la logistique optimisée

- **Le réglage retenu** : `C` = 0,015, presque L2, poids des arrêts 1,8 au lieu d'environ 23.

| | `model-v1` | `model-v2` |
|---|---|---|
| Validation croisée | 0,129 | 0,135 |
| Validation | 0,095 | 0,105 |
| Test (plancher 0,015) | 0,055 | **0,072** |
| Arrêts annoncés sur le test | 3 / 5 | 3 / 5 |
| Fausses alertes par semaine (parc) | 6,7 | **4,7** |

- **Pourquoi l'adopter** :
  - la règle est remplie ;
  - le résultat va **dans le même sens sur trois lectures indépendantes** ;
  - il y a 30 % de fausses alertes en moins ;
  - le modèle n'est pas plus complexe (même famille, mêmes variables, même coût).
- **L'honnêteté** : l'écart **n'est pas significatif**. Le bootstrap apparié donne +0,018, avec un intervalle de
  −0,004 à +0,051 ; 93 % des tirages sont favorables à `model-v2`.

### Choix 9 — MLflow en local, avec deux précautions

- **La télémétrie de MLflow est coupée** : par défaut, il envoie des statistiques d'usage dès l'import.
- **Le format skops** des modèles n'accepte que les types déclarés. Nous n'avons autorisé que ceux de nos propres
  modèles.
- **Les versions de référence restent sous DVC**. MLflow sert au **suivi et à la comparaison**.

---

## 4. Ce que l'analyse a montré (les messages forts)

1. **Le choix fait à la main était bon.** La grille sur `C` seul retrouve **`C` = 0,001**, la valeur de `model-v1`. Le
   choix fait sur 3 arrêts est confirmé sur 16.
2. **Le gain vient d'une zone que la grille ne pouvait pas explorer** : un `C` plus grand **combiné** à un poids des
   arrêts faible.
3. **Les hyperparamètres qui comptent** :
   - pour la logistique, `l1_ratio` (58 %) et `C` (39 %). **L2 vaut mieux que L1** : avec des variables très
     corrélées, L1 en garde une au hasard dans chaque groupe et perd l'information partagée ;
   - **le poids des arrêts compte peu** (2,5 %), car la PR-AUC mesure un classement et le poids change surtout
     l'échelle des scores ;
   - pour le boosting, `max_leaf_nodes`, `max_features` et `learning_rate` se partagent l'influence, et `max_iter` est
     sans effet.
4. **Le surapprentissage** :
   - **logistique : non.** Elle s'ajuste un peu plus au train (0,23 → 0,34), mais le gain se retrouve hors du train ;
   - **boosting : oui.** Il atteint 1,00 sur le train dans tous les cas. Aucun réglage ne l'empêche d'apprendre par
     cœur avec 16 arrêts.
5. **La limite de fond** : l'optimisation ne remplace pas les données. Le vrai levier reste **plus d'arrêts** et de
   meilleures variables.

---

## 5. Questions probables et réponses

**« Pourquoi ne pas avoir utilisé le test pour choisir ? »**
Le test doit rester une mesure honnête de la performance future. Le boosting le montre : 0,126 sur le test, mais au
niveau du hasard sur la validation.

**« Pourquoi seulement 3 plis ? »**
Une borne doit être à plus de 7 jours de tout arrêt pour ne pas en couper un. Avec nos dates d'arrêts, seuls 3
intervalles le permettent.

**« Votre gain n'est pas significatif : pourquoi adopter `model-v2` ? »**
La règle fixée avant le test est remplie, la direction est la même sur trois lectures indépendantes, et le modèle
n'est pas plus complexe. Avec 5 arrêts dans le test, aucun écart raisonnable ne pourrait être significatif.

**« Optuna n'a-t-il pas sur-optimisé le bruit ? »**
C'est le risque principal. L'essai retenu est même un pic isolé : son écart-type entre plis est de 0,029. Mais
l'écart entre validation croisée et validation reste le même qu'avant (0,030 contre 0,034), et la validation, jamais
vue par la recherche, progresse aussi.

**« Pourquoi le seuil passe-t-il de 0,60 à 0,19 ? »**
Avec un poids des arrêts de 1,8 au lieu d'environ 23, les scores ne sont plus gonflés par la pondération. Le seuil
F2, choisi sur la validation, se place donc plus bas. Ce n'est pas un défaut.

**« Pourquoi la ROC-AUC est-elle proche de 0,5 en validation croisée, alors que la PR-AUC vaut 3 fois le hasard ? »**
Pour chaque arrêt, une ou deux journées sont classées tout en haut : celles qui suivent un incident récent. Les
autres sont classées au milieu. La PR-AUC récompense ces premières places ; la ROC-AUC fait la moyenne sur toutes les
journées positives. Le modèle prévient surtout **juste avant** l'arrêt.

**« À quoi sert MLflow si on a déjà Optuna et DVC ? »**
Optuna cherche. DVC versionne les modèles de référence. MLflow **trace et compare** : chaque essai et chaque modèle
avec ses paramètres et ses mesures, consultables dans une interface.

---

## 6. Démonstration possible (2 minutes)

1. Ouvrir `IA_ML_Optimisation.ipynb` :
   - partie 1 : la frise des plis ;
   - partie 3 : l'historique des essais ;
   - partie 4 : le tableau avant / après et les graphiques « slice ».
2. Lancer MLflow dans PowerShell, **depuis la racine du projet** : sinon `uv` ne trouve pas l'environnement du
   projet (« program not found ») et `sqlite:///mlflow.db` pointe vers une base vide.

   ```
   Set-Location 'C:\hber\6 - Formation\IA\TP\indusense'
   $env:MLFLOW_DISABLE_TELEMETRY='true'; $env:DO_NOT_TRACK='true'; uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5000
   ```

3. Dans http://127.0.0.1:5000, montrer trois choses :
   - l'expérience `indusense-optimisation`, puis l'étude de la logistique et ses 200 essais ;
   - quelques essais sélectionnés, puis **Compare**, puis **Parallel Coordinates** : les meilleurs essais se
     regroupent à `l1_ratio` ≈ 0 et `C` entre 1e-3 et 2e-2 ;
   - l'onglet **Models**, puis `indusense-arret-7j` : version 1 (`model-v1`) et version 2 (`model-v2`).
