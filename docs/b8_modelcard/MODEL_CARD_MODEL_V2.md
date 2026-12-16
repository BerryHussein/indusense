---
library_name: sklearn
license: other
license_name: donnees-de-formation
metrics:
- average_precision
- roc_auc
- recall
- precision
model_name: indusense-model-v2
pipeline_tag: tabular-classification
tags:
- tabular-classification
- predictive-maintenance
- logistic-regression
- scikit-learn
---

# Model Card for model-v2 — alerte d'arrêt non planifié à 7 jours (indusense)

<!-- Provide a quick summary of what the model is/does. -->

Régression logistique qui signale chaque jour, pour chaque machine du parc, un risque d'**arrêt non planifié dans les 7 jours**. C'est une aide à la planification de la maintenance : elle dit *quelles machines regarder*, pas *quand elles vont tomber en panne*.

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

[More Information Needed]

### Downstream Use [optional]

<!-- This section is for the model use when fine-tuned for a task, or when plugged into a larger ecosystem/app -->

[More Information Needed]

### Out-of-Scope Use

<!-- This section addresses misuse, malicious use, and uses that the model will not work well for. -->

[More Information Needed]

## Bias, Risks, and Limitations

<!-- This section is meant to convey both technical and sociotechnical limitations. -->

[More Information Needed]

### Recommendations

<!-- This section is meant to convey recommendations with respect to the bias, risk, and technical limitations. -->

Users (both direct and downstream) should be made aware of the risks, biases and limitations of the model. More information needed for further recommendations.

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

[More Information Needed]

#### Factors

<!-- These are the things the evaluation is disaggregating by, e.g., subpopulations or domains. -->

[More Information Needed]

#### Metrics

<!-- These are the evaluation metrics being used, ideally with a description of why. -->

[More Information Needed]

### Results

[More Information Needed]

#### Summary



## Model Examination [optional]

<!-- Relevant interpretability work for the model goes here -->

[More Information Needed]

## Environmental Impact

<!-- Total emissions (in grams of CO2eq) and additional considerations, such as electricity usage, go here. Edit the suggested text below accordingly -->

Carbon emissions can be estimated using the [Machine Learning Impact calculator](https://mlco2.github.io/impact#compute) presented in [Lacoste et al. (2019)](https://arxiv.org/abs/1910.09700).

- **Hardware Type:** [More Information Needed]
- **Hours used:** [More Information Needed]
- **Cloud Provider:** [More Information Needed]
- **Compute Region:** [More Information Needed]
- **Carbon Emitted:** [More Information Needed]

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