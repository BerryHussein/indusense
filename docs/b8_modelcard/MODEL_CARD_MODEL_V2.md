---
library_name: sklearn
license: other
license_name: donnees-de-formation
metrics:
- average_precision
- roc_auc
- recall
- precision
pipeline_tag: tabular-classification
tags:
- tabular-classification
- predictive-maintenance
- logistic-regression
- scikit-learn
model-index:
- name: indusense-model-v2
  results:
  - task:
      type: tabular-classification
      name: Arrêt non planifié à 7 jours
    dataset:
      name: indusense gold-v1
      type: indusense-gold
      split: test
    metrics:
    - type: average_precision
      value: 0.0724
      name: PR-AUC
    - type: roc_auc
      value: 0.8026
      name: ROC-AUC
    - type: recall
      value: 0.25
      name: Rappel (jours)
    - type: precision
      value: 0.0779
      name: Précision (jours)
  - task:
      type: tabular-classification
      name: Arrêt non planifié à 7 jours
    dataset:
      name: indusense gold-v1
      type: indusense-gold
      split: validation
    metrics:
    - type: average_precision
      value: 0.1052
      name: PR-AUC
    - type: roc_auc
      value: 0.5328
      name: ROC-AUC
    - type: recall
      value: 0.2381
      name: Rappel (jours)
    - type: precision
      value: 0.1389
      name: Précision (jours)
---

# Model Card for model-v2 — alerte d'arrêt non planifié à 7 jours (indusense)

<!-- Provide a quick summary of what the model is/does. -->

Régression logistique qui signale chaque jour, pour chaque machine du parc, un risque d'**arrêt non planifié dans les 7 jours**. C'est une aide à la planification de la maintenance : elle dit *quelles machines regarder*, pas *quand elles vont tomber en panne*.

> **Quand faire confiance / quand se méfier**
>
> - ✅ **Pour choisir quelles machines inspecter en priorité.** Sur la dernière période de test, le modèle a annoncé 3 des 5 pannes imprévues, environ 4 jours à l'avance (valeur médiane).
> - ⚠️ **Une alerte ne veut pas dire panne.** Environ 9 alertes sur 10 ne sont suivies d'aucune panne dans la semaine : compter près de 5 jours d'alerte « pour rien » par semaine sur tout le parc.
> - ⚠️ **Pas d'alerte ne veut pas dire pas de risque.** 2 pannes sur 5 n'ont pas été annoncées (elles tombaient juste après la fin des données : 1 et 2 jours d'observation seulement).
> - ⛔ **Jamais de décision automatique.** Ne pas arrêter une machine, commander une pièce ou juger une équipe sur la seule base de ce score : une personne de la maintenance décide.
> - ⚠️ **Se méfier davantage si quelque chose change** (machines, capteurs, organisation) : le modèle n'a vu que 15 machines d'un seul parc, du 09/06/2025 au 22/05/2026.

## Model Details

### Model Description

<!-- Provide a longer summary of what this model is. -->

`model-v2` répond à la tâche suivante : classification binaire : arrêt non planifié dans les 7 jours, une prédiction par machine et par jour (t = 00:00 UTC du lendemain). Il remplace `model-v1` (règle d'adoption : O8 : meilleur que model-v1 en validation croisée et sur la validation, décidé avant le test).

Il a été produit le 09/12/2026 par le TP d'optimisation des hyperparamètres (suite de B5) : Optuna, TPE (graine 0), 200 essais, essai 31 de l'étude `o3-logistic`. Le module B7 (14/12/2026) l'a ensuite confirmé comme modèle de référence, contre XGBoost, avec une mesure CodeCarbon et une explication SHAP.

- **Developed by:** équipe projet indusense (formation IA)
- **Funded by [optional]:** [More Information Needed]
- **Shared by [optional]:** équipe projet indusense (formation IA)
- **Model type:** classification binaire sur données tabulaires ; LogisticRegression elastic net (scikit-learn, solveur `saga`)
- **Language(s) (NLP):** non applicable (données tabulaires de capteurs et de maintenance)
- **License:** `other` : données de formation, usage pédagogique, licence non précisée
- **Finetuned from model [optional]:** aucun (modèle appris de zéro sur le Gold du projet)

### Model Sources [optional]

<!-- Provide the basic links for the model. -->

- **Repository:** dépôt Git du projet `indusense` : tag `model-v2` (commit `e92ec17`), code `baf7bda` ; octets du modèle dans DVC (`models/logreg_v2`, md5 `afdca506e25e85b7dc706d4e2a5d9f9b.dir`)
- **Paper [optional]:** [More Information Needed]
- **Demo [optional]:** [More Information Needed]

## Uses

<!-- Address questions around how the model is intended to be used, including the foreseeable users of the model and those affected by the model. -->

### Direct Use

<!-- This section is for the model use without fine-tuning or plugging into a larger ecosystem/app. -->

**Liste quotidienne des machines à surveiller.** Chaque nuit à 00:00 UTC, à partir des données jusqu'à la veille, le modèle donne un score par machine ; les machines au-dessus du seuil (0,1950) forment une liste d'inspections à prioriser.

- **Utilisateurs prévus** : responsable et techniciens de maintenance, pour **planifier** des contrôles (visite, mesure, graissage) ; ils restent seuls juges de l'action.
- **Entrées** : les colonnes `input_columns` du Gold canonique `gold-v1`, lignes `usable` uniquement (une ligne par machine et par jour).
- **Sortie** : un score entre 0 et 1, **non calibré**, et une alerte oui / non. Le score sert à **classer** les machines, pas à lire une probabilité de panne.

### Downstream Use [optional]

<!-- This section is for the model use when fine-tuned for a task, or when plugged into a larger ecosystem/app -->

- **Tableau de bord de maintenance (GMAO)** : afficher la liste du jour à côté de l'historique de la machine (incidents, dernières interventions), pour que la personne qui décide voie pourquoi elle est signalée.
- **Point de comparaison** : `model-v2` est la référence que tout futur modèle doit battre, avec le même découpage et les mêmes métriques. Piste retenue après l'analyse SHAP de B7 : un **gold-v2** avec des variables relatives à chaque machine (écart à sa propre normale) et à la saison.
- Toute intégration en aval garde les règles d'usage de cette fiche (seuil, contrôle humain, hors périmètre).

### Out-of-Scope Use

<!-- This section addresses misuse, malicious use, and uses that the model will not work well for. -->

- **Toute décision automatique** : arrêt ou redémarrage de machine, commande de pièces, report d'une maintenance planifiée, sans validation humaine.
- **Lire le score comme une probabilité de panne** : il n'est pas calibré (les arrêts pèsent 1,8 fois plus à l'apprentissage). « 0,40 » ne veut pas dire « 40 % de risque ».
- **Garantir l'absence de panne** : une machine sans alerte peut tomber en panne (2 pannes sur 5 manquées au test).
- **Évaluer des personnes** (opérateurs, équipes, prestataires) : le modèle ne mesure ni le travail ni la responsabilité de quiconque, et n'a pas été conçu pour cela.
- **Autres usines, autres machines, autre horizon** : le modèle ne connaît que 15 machines d'un seul parc et l'horizon de 7 jours ; il faut le réévaluer avant tout autre usage.
- **Données d'entrée d'une autre version du Gold** (gold-v2 ou suivant) : les colonnes et leur préparation doivent être exactement celles de `gold-v1`.
- **Sécurité des personnes** : ce n'est pas un dispositif de sécurité ; il ne remplace aucune alarme ni aucune consigne.

## Bias, Risks, and Limitations

<!-- This section is meant to convey both technical and sociotechnical limitations. -->

**Limites techniques**

- **Signal faible.** PR-AUC test 0,072 (IC 90 % 0,033 – 0,137) pour un hasard à 0,015 : le modèle classe nettement mieux que le hasard (× 4,8), mais reste loin d'un détecteur fiable (validation : 0,105).
- **Très peu de pannes pour apprendre et pour juger.** 24 arrêts au total (16 / 3 / 5 en entraînement / validation / test), sur 13 des 15 machines : tous les intervalles sont larges ; gain sur model-v1 non significatif (bootstrap apparié sur le test : +0,018, IC 90 % −0,004 ; +0,051), mais de même sens en validation croisée, en validation et sur le test.
- **Faux négatifs.** 2 pannes sur 5 manquées au test ; rappel 25 % des jours à risque. Les 2 pannes manquées tombaient juste après la fin des données (1 et 2 jours observés au lieu de 7) : le test ne dit donc pas si elles auraient été vues à temps.
- **Fausses alertes.** Précision 8 % : 4,7 jours d'alerte à tort par semaine pour le parc, regroupés en 2,8 épisodes : risque de **lassitude** (on finit par ignorer les alertes).
- **Score non calibré** : il classe, il ne mesure pas un risque.
- **Réglage fragile** : réglage retenu = pic isolé de la recherche (écart-type entre plis 0,029).

**Ce que le modèle regarde (SHAP, B7)**

- Impact **diffus** (les 5 premières variables font 19 %) : pas de variable unique à surveiller, mais pas non plus de signal fort.
- **Incidents déjà survenus** (10 % de l'impact) : une partie des alertes annonce une machine *déjà* en difficulté, que l'équipe connaît peut-être.
- **Qualité des données** (11 % de l'impact, heures de mesure atypiques) : un capteur en panne ou une donnée manquante peut déclencher ou masquer une alerte.

**Biais et risques socio-techniques**

- **Périmètre étroit** : un seul parc, 15 machines, du 09/06/2025 au 22/05/2026 (moins d'un an : une saison n'est vue qu'une fois). Toute dérive (nouvelles machines, capteurs remplacés, organisation de la maintenance modifiée) peut dégrader le modèle sans bruit.
- **Attention inégale entre machines** : la machine n'est pas une entrée, mais son modèle, sa ligne, son âge et sa capacité le sont (5 % de l'impact). Les familles de machines qui ont souvent eu des pannes dans le passé peuvent être plus signalées, et les autres moins surveillées.
- **Excès de confiance** : un score affiché peut sembler plus sûr qu'il ne l'est ; le risque principal est de **relâcher la maintenance préventive** des machines sans alerte.
- **Personnes** : aucune donnée personnelle en entrée ; le risque est un détournement du score pour juger des équipes (hors périmètre).
- **Fichier du modèle** : `joblib` repose sur pickle ; charger un fichier modifié peut exécuter du code.

### Recommendations

<!-- This section is meant to convey recommendations with respect to the bias, risk, and technical limitations. -->

- **Garder un humain dans la boucle** : chaque alerte est une *proposition d'inspection*, validée par la maintenance. Le plan de maintenance préventive reste en place pour **toutes** les machines.
- **Montrer le contexte avec le score** : derniers incidents, qualité des mesures, interventions récentes, pour repérer les alertes « déjà connues » ou dues à un capteur.
- **Suivre le modèle chaque mois** : pannes annoncées et manquées, fausses alertes par semaine. Réévaluer si les fausses alertes sortent nettement de la plage mesurée (4,3 à 4,7 jours par semaine pour le parc) ou si une panne observable plusieurs jours n'a pas été annoncée.
- **Réévaluer à chaque nouvelle version du Gold**, à chaque changement de parc ou de capteurs, et avant tout usage hors du parc d'origine.
- **Ne pas changer le seuil sur un coup d'œil** : le seuil se règle sur une période de validation, jamais sur les pannes qu'on vient de vivre.
- **Ne charger que le fichier versionné** (`git switch --detach model-v2` + `dvc checkout`, empreinte md5 vérifiée par DVC).
- **Améliorer les données avant le modèle** : plus d'historique de pannes, et le gold-v2 prévu (variables relatives à chaque machine et à la saison).

## How to Get Started with the Model

Use the code below to get started with the model.

```python
import json
import joblib          # pickle : ne charger que des fichiers de confiance
import pandas as pd

model = joblib.load("models/logreg_v2/model.joblib")
card = json.load(open("models/logreg_v2/card.json", encoding="utf-8"))

gold = pd.read_parquet("data/gold/gold.parquet")             # Gold canonique (gold-v1)
X = gold.loc[gold["usable"], card["input_columns"]]          # lignes utilisables seulement
score = model.predict_proba(X)[:, 1]                          # score non calibré
alerte = score >= card["decision_threshold"]                 # 0,1950
```

Retrouver exactement cette version :

```bash
git switch --detach model-v2
uv run dvc checkout            # ou : uv run dvc pull, si le cache est vide
```

Régénérer le modèle à l'identique (mêmes probabilités) : `uv run python scripts/run_maintenance_pipeline.py --model logreg`.

## Training Details

### Training Data

<!-- This should link to a Dataset Card, perhaps with a short stub of information on what the training data is all about as well as documentation related to data pre-processing or additional filtering. -->

Gold `gold-v1` du projet (`data/gold/gold.parquet`, md5 `d415e3c38428b7ccffa3806276a068a4`, versionné par DVC) : une ligne par machine et par jour, 15 machines, variables calculées sur les 24 h, 72 h et 7 jours précédents (télémétrie, production, incidents, qualité des données). Aucune donnée personnelle.

Découpage **temporel**, avec une purge de 7 jours entre les parties (pas de fuite du futur) :

| Partie | Période | Lignes | Lignes positives | Arrêts |
|---|---|---|---|---|
| entraînement | 09/06/2025 – 04/12/2025 | 2685 | 112 | 16 |
| validation | 11/12/2025 – 30/01/2026 | 765 | 21 | 3 |
| test | 06/02/2026 – 22/05/2026 | 1590 | 24 | 5 |

Le modèle est appris sur la partie entraînement seule (2685 lignes, 112 positives). Une ligne est positive si un arrêt non planifié survient dans les 7 jours.

### Training Procedure

<!-- This relates heavily to the Technical Specifications. Content here should link to that section when it is relevant to the training procedure. -->

#### Preprocessing [optional]

Appris sur l'entraînement seul (`gold.make_preprocessor(one_hot=MODEL_ONE_HOT)`) : médiane → RobustScaler, one-hot modèle / ligne, criticité ordinale, indicateurs inchangés. La machine elle-même n'est pas une entrée (pas de one-hot sur la machine), pour que le modèle ne retienne pas « quelle machine tombe en panne ».


#### Training Hyperparameters

- **Training regime:** float64 sur CPU. `C` = 0,01479 ; `l1_ratio` = 0,0100 ; solveur `saga` ; poids des classes {0 : 1,0 ; 1 : 1,835} ; `max_iter` = 5000 ; `tol` = 1e-03. Recherche : Optuna, TPE (graine 0), 200 essais ; espace : C log [1e-5 ; 10], l1_ratio [0 ; 1], poids balanced ou libre [1 ; 50] ; 3 plis temporels sur le train, fenêtre croissante, purge 7 j, aucun arrêt coupé ; critère : PR-AUC moyenne sur les plis (0,1287 avant, 0,1351 après). <!--fp32, fp16 mixed precision, bf16 mixed precision, bf16 non-mixed precision, fp16 non-mixed precision, fp8 mixed precision -->

#### Speeds, Sizes, Times [optional]

<!-- This section provides information about throughput, start/end time, checkpoint size if relevant, etc. -->

- Étude Optuna du 09/12 (200 essais) : 9 min 23 s, en parallèle d'une autre étude : o3-boosting (60 essais, 10:07 – 10:50).
- Validation croisée et entraînement final, rejoués en B7 : 9,9 s.
- Modèle : 35 236 octets (2 fichiers : `model.joblib`, `card.json`).
- Entrées : 122 colonnes du Gold, 126 après prétraitement.

## Evaluation

<!-- This section describes the evaluation protocols and provides the results. -->

### Testing Data, Factors & Metrics

#### Testing Data

<!-- This should link to a Dataset Card if possible. -->

Partie **test** du Gold `gold-v1` : du 06/02/2026 au 22/05/2026, 1590 lignes (machine × jour), 15 machines, 5 arrêts non planifiés (24 lignes positives). Période postérieure à l'entraînement et à la validation, séparée par une purge de 7 jours. **Lue une seule fois** le 09/12/2026, après le choix du modèle et du seuil ; relue à l'identique en B7 et en B8, sans aucun réglage.

#### Factors

<!-- These are the things the evaluation is disaggregating by, e.g., subpopulations or domains. -->

Les résultats sont détaillés **par arrêt** : c'est l'unité qui compte pour la maintenance (une panne annoncée ou non, et combien de jours avant).

| Machine | Arrêt le | Jours observés avant | Annoncé | Anticipation |
|---|---|---|---|---|
| MACH-04 | 2026-04-11 | 7 | oui | 1,0 j |
| MACH-05 | 2026-04-12 | 7 | oui | 6,0 j |
| MACH-09 | 2026-04-24 | 7 | oui | 4,4 j |
| MACH-07 | 2026-05-27 | 2 | non |  |
| MACH-12 | 2026-05-28 | 1 | non |  |

Pas de détail **par machine** ni **par famille de machines** : 5 arrêts au test sur 15 machines (au plus un par machine) ne permettent aucune conclusion à ce niveau. Les 2 arrêts non annoncés sont tronqués par la fin des données (moins de 7 jours observés).

#### Metrics

<!-- These are the evaluation metrics being used, ideally with a description of why. -->

- **PR-AUC** (métrique principale) : les arrêts sont rares (1,5 % des lignes au test) ; l'exactitude serait trompeuse (un modèle qui ne prévient jamais aurait 98,5 % d'exactitude). Le **plancher** est la PR-AUC du hasard.
- **Intervalle de confiance à 90 %** : bootstrap **par arrêt** (1 000 tirages, graine 0), car les jours qui précèdent un même arrêt ne sont pas indépendants.
- **Seuil de décision** : **0,1950**, règle : F2 maximal sur la validation (M7), à égalité le seuil le plus haut ; fixé avant de lire le test. **F2** privilégie le rappel : rater une panne coûte plus qu'une inspection inutile.
- **Lecture métier** au seuil : arrêts annoncés, anticipation (arrêt − première alerte), fausses alertes par semaine pour le parc (jours, et épisodes = jours consécutifs d'une même machine).
- **ROC-AUC** : donnée pour information ; peu informative quand les positifs sont rares.

### Results

| Mesure | Validation | Test |
|---|---|---|
| PR-AUC (IC 90 %) | 0,105 (0,050 – 0,176) | 0,072 (0,033 – 0,137) |
| Plancher (hasard) | 0,027 | 0,015 |
| ROC-AUC | 0,53 | 0,80 |
| Précision / rappel (jours) | 0,139 / 0,238 | 0,078 / 0,250 |
| F2 | 0,208 | 0,173 |
| Arrêts annoncés | 3 / 3 | 3 / 5 |
| Anticipation médiane | 1,5 j | 4,4 j |
| Fausses alertes / semaine (parc) | 4,3 jours, 2,2 épisodes | 4,7 jours, 2,8 épisodes |
| Période | 7,3 semaines, 15 machines | 15,1 semaines, 15 machines |

**Comparaison (B7 : même découpage, même règle de seuil)**

| Modèle | PR-AUC VC | PR-AUC validation | PR-AUC test (IC 90 %) | Arrêts annoncés (test) | Fausses alertes / semaine (test) | Décision B7 |
|---|---|---|---|---|---|---|
| logistique optimisée (model-v2) | 0,135 | 0,105 | 0,072 [0,033 ; 0,137] | 3 / 5 | 4,7 | recommandé |
| XGBoost baseline | 0,084 | 0,037 | 0,142 [0,009 ; 0,475] | 5 / 5 | 97,4 | écarté |
| XGBoost optimisé (B7-2) | 0,119 | 0,078 | 0,102 [0,017 ; 0,262] | 4 / 5 | 42,9 | écarté |

Écarts sur le test, bootstrap apparié par arrêt :

- XGBoost optimisé (B7-2) − logistique optimisée (model-v2) : +0,030 (IC 90 % −0,048 ; +0,151) : non départagés.
- XGBoost baseline − logistique optimisée (model-v2) : +0,070 (IC 90 % −0,070 ; +0,365) : non départagés.

#### Summary

`model-v2` classe les jours à risque 4,8 fois mieux que le hasard sur le test et annonce 3 arrêts sur 5, 4,4 jours avant (médiane), au prix de 4,7 jours de fausse alerte par semaine pour le parc. Il a été retenu parce qu'il est le meilleur en validation croisée **et** en validation (règle fixée avant le test) ; sur le test, aucun écart avec les autres modèles n'est significatif.

## Model Examination [optional]

<!-- Relevant interpretability work for the model goes here -->

**SHAP exact** (`LinearExplainer`, B7) sur la validation (765 lignes) : part de chaque variable dans les scores.

| Rang | Variable | Famille | Part de l'impact | Lecture |
|---|---|---|---|---|
| 1 | `rotation_mean_rpm_min_7d` | rotation | 5,5 % | valeur haute → ↑ risque |
| 2 | `incidents_7d` | incidents | 4,3 % | valeur haute → ↑ risque |
| 3 | `atypical_hours_24h` | qualité Silver | 3,4 % | valeur haute → ↑ risque |
| 4 | `pieces_produced_delta_24h_vs_prev7d` | production | 3,3 % | valeur haute → ↑ risque |
| 5 | `pressure_bar_min_7d` | pression | 3,0 % | valeur haute → ↓ risque |

Impact **diffus** : les 5 premières variables font 19 % de l'impact ; aucune fuite (aucune variable ne connaît l'avenir). Le modèle lit surtout des **contrastes récents** (24 h comparées aux 7 jours précédents). Décision tirée en B7 et **confirmée le 16/12/2026** : garder `model-v2` ; la piste d'amélioration est un gold-v2 avec des variables relatives à chaque machine et à la saison. Détail : `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md` (partie C).

## Environmental Impact

<!-- Total emissions (in grams of CO2eq) and additional considerations, such as electricity usage, go here. Edit the suggested text below accordingly -->

Carbon emissions can be estimated using the [Machine Learning Impact calculator](https://mlco2.github.io/impact#compute) presented in [Lacoste et al. (2019)](https://arxiv.org/abs/1910.09700).

- **Hardware Type:** AMD Ryzen 5 PRO 5650U with Radeon Graphics (12 threads), 23 Go de RAM, sans GPU
- **Hours used:** 0,16 h au total : étude Optuna du 09/12 (0,16 h) + validation croisée et entraînement final (9,9 s)
- **Cloud Provider:** aucun (poste local)
- **Compute Region:** France (intensité carbone 41,44 gCO₂eq/kWh, CodeCarbon hors ligne)
- **Carbon Emitted:** environ **0,19 gCO₂eq** au total, dont :
  - **mesuré** par CodeCarbon (B7) : validation croisée + entraînement final, 0,080 Wh, **0,0033 gCO₂eq** ;
  - **estimé** (non mesuré, CodeCarbon installé après) : étude Optuna du 09/12, 29 W (puissance moyenne mesurée en B7 sur ce poste) × 563 s = 4,6 Wh, soit **≈ 0,19 gCO₂eq**. Ordre de grandeur seulement : l'étude tournait en parallèle d'une autre (processeur partagé), et la puissance réelle n'a pas été relevée.

## Technical Specifications [optional]

### Model Architecture and Objective

Pipeline scikit-learn : prétraitement (voir *Preprocessing*) puis LogisticRegression elastic net (`l1_ratio` = 0,0100, donc presque une pénalité L2). Objectif : log-loss pondérée (les arrêts pèsent davantage). La décision se prend en comparant le score au seuil.

### Compute Infrastructure

poste local, sans cloud ni GPU

#### Hardware

Calcul : AMD Ryzen 5 PRO 5650U with Radeon Graphics (12 threads), 23 Go de RAM, aucun GPU. Utilisation : tout processeur suffit (modèle de 35 Ko).

#### Software

Python 3.15.2, scikit-learn 1.9.1, pandas 3.1.1 ; versions figées par `uv.lock`. Mesures : CodeCarbon 3.3.3 (hors ligne). Fiche : huggingface_hub 2.7.0 (template local). Système : Windows-11-10.0.26300-SP0.

## Citation [optional]

<!-- If there is a paper or blog post introducing the model, the APA and Bibtex information for that should go in this section. -->

**BibTeX:**

```bibtex
@misc{indusense_model_v2_2026,
  title  = {indusense model-v2 : alerte d'arrêt non planifié à 7 jours},
  author = {{Équipe projet indusense}},
  year   = {2026},
  note   = {Model card au format Hugging Face (Mitchell et al., 2019)}
}
```

**APA:**

Équipe projet indusense. (2026). *indusense model-v2 : alerte d'arrêt non planifié à 7 jours* [Model card]. Format : Mitchell, M. et al. (2019). Model Cards for Model Reporting. FAT* '19.

## Glossary [optional]

<!-- If relevant, include terms and calculations in this section that can help readers understand the model or model card. -->

- **Arrêt non planifié** : arrêt de machine hors maintenance prévue.
- **Alerte** : jour où le score d'une machine atteint le seuil.
- **Fausse alerte** : alerte non suivie d'un arrêt dans les 7 jours.
- **PR-AUC** : aire sous la courbe précision–rappel. Elle résume la qualité du classement des jours à risque ; le **plancher** est la valeur obtenue au hasard (part des lignes positives).
- **Seuil** : score à partir duquel on alerte ; choisi sur la validation (F2), jamais sur le test.
- **F2** : compromis précision–rappel où le rappel (ne pas rater d'arrêt) compte double.
- **Validation croisée temporelle** : réglage testé sur plusieurs périodes successives du passé.
- **Purge** : jours retirés entre deux parties pour qu'aucune information ne passe de l'une à l'autre.
- **SHAP** : méthode qui attribue à chaque variable sa part dans un score.

## More Information [optional]

- Registre des versions : `docs/MODEL_VERSIONS.md` (section MODEL-V2).
- Optimisation : `docs/b5_ml/OPTIMISATION_ML.md` ; décisions : `docs/b5_ml/PLAN_ML_OPTIMISATION.md` (la fiche `card.json` du modèle cite les anciens chemins `docs/…`, d'avant le rangement du 16/12/2026).
- Arbitrage, CO₂ et SHAP : `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`.
- Sources de chaque champ de cette fiche : `docs/b8_modelcard/COLLECTE_B8.md`.

## Model Card Authors [optional]

équipe projet indusense (formation IA)

## Model Card Contact

issues du dépôt GitHub du projet `indusense`