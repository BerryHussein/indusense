# Documentation du projet indusense

Un dossier par TP. Chaque TP suit la même méthode : un **plan d'action** (`PLAN_*`), un **formulaire** de questions
(`FORMULAIRE_*`, réponses reportées dans le plan), puis les documents produits (synthèses, méthodologies, choix).

| Dossier | TP | Branches |
|---|---|---|
| [medallion/](medallion/) | Pipeline médaillon Bronze → Silver → Gold (PostgreSQL, DVC) | `feature/bronze`, `feature/silver`, `feature/gold` |
| [b5_ml/](b5_ml/) | B5 — machine learning : modèle, comparaison, optimisation des hyperparamètres | `feature/machine-learning`, `feature/ml-comparaison`, `feature/ml-optimisation` |
| [b7_optimisation_explicabilite/](b7_optimisation_explicabilite/) | B7 — XGBoost, Optuna, CodeCarbon, SHAP, refactor | `feature/b7-optimisation-explicabilite` |
| [b6_deep_learning/](b6_deep_learning/) | B6 — images MVTec AD : données, auto-encodeur, PatchCore | `feature/b6-vision-donnees`, `feature/b6-auto-encodeur`, `feature/b6-patchcore` |
| [b8_modelcard/](b8_modelcard/) | B8 — model card de `model-v2` (template Hugging Face) | `feature/b8-modelcard` |
| [etats_des_lieux/](etats_des_lieux/) | Points d'étape datés (09/12, 14/12, 15/12, 16/12) | — |

**À la racine** : [MODEL_VERSIONS.md](MODEL_VERSIONS.md), le registre commun des modèles versionnés (`model-v1`,
`model-v2`, `model-ae-v1`, `model-patchcore-v1`). Il reste ici parce que le code y écrit les fiches. La model card
de `model-v2` est dans [b8_modelcard/](b8_modelcard/).

## medallion/

| Document | Contenu |
|---|---|
| [PLAN_MEDALLION.md](medallion/PLAN_MEDALLION.md) | plan d'ensemble Bronze / Silver / Gold |
| [METHODO_BRONZE.md](medallion/METHODO_BRONZE.md), [CHOIX_BRONZE.md](medallion/CHOIX_BRONZE.md), [FORMULAIRE_BRONZE.md](medallion/FORMULAIRE_BRONZE.md), [QUESTIONS_OUVERTES_BRONZE.md](medallion/QUESTIONS_OUVERTES_BRONZE.md) | Bronze : méthode d'ingestion, choix, questions |
| [PLAN_SILVER.md](medallion/PLAN_SILVER.md), [METHODO_SILVER.md](medallion/METHODO_SILVER.md), [CHOIX_SILVER.md](medallion/CHOIX_SILVER.md), [FORMULAIRE_SILVER.md](medallion/FORMULAIRE_SILVER.md), [QUESTIONS_OUVERTES_SILVER.md](medallion/QUESTIONS_OUVERTES_SILVER.md) | Silver : plan, méthode, choix, questions |
| [DICTIONNAIRE_SILVER.md](medallion/DICTIONNAIRE_SILVER.md), [QUESTIONS_METIER.md](medallion/QUESTIONS_METIER.md) | dictionnaire Silver et registre des questions au métier (générés par `indusense.dictionary`) |
| [PLAN_GOLD.md](medallion/PLAN_GOLD.md), [METHODO_GOLD.md](medallion/METHODO_GOLD.md), [CHOIX_GOLD.md](medallion/CHOIX_GOLD.md) | Gold : plan, méthode, choix |
| [DICTIONNAIRE_GOLD.md](medallion/DICTIONNAIRE_GOLD.md), [GOLD_VERSIONS.md](medallion/GOLD_VERSIONS.md) | dictionnaire des variables et versions du Gold (générés par `indusense.gold`) |

## b5_ml/

| Document | Contenu |
|---|---|
| [ALGORITHMES_ML.md](b5_ml/ALGORITHMES_ML.md), [METRIQUES_ML.md](b5_ml/METRIQUES_ML.md) | rapports de référence : algorithmes et métriques |
| [PLAN_ML.md](b5_ml/PLAN_ML.md), [FORMULAIRE_ML.md](b5_ml/FORMULAIRE_ML.md) | modèle `model-v1` (régression logistique) |
| [PLAN_ML_COMPARAISON.md](b5_ml/PLAN_ML_COMPARAISON.md), [FORMULAIRE_ML_COMPARAISON.md](b5_ml/FORMULAIRE_ML_COMPARAISON.md), [COMPARAISON_ML.md](b5_ml/COMPARAISON_ML.md) | comparaison de modèles |
| [PLAN_ML_OPTIMISATION.md](b5_ml/PLAN_ML_OPTIMISATION.md), [FORMULAIRE_ML_OPTIMISATION.md](b5_ml/FORMULAIRE_ML_OPTIMISATION.md), [OPTIMISATION_ML.md](b5_ml/OPTIMISATION_ML.md), [PROCEDURE_OPTIMISATION.md](b5_ml/PROCEDURE_OPTIMISATION.md) | optimisation des hyperparamètres (`model-v2`) et support pour l'oral |

## b7_optimisation_explicabilite/

| Document | Contenu |
|---|---|
| [PLAN_B7.md](b7_optimisation_explicabilite/PLAN_B7.md), [FORMULAIRE_B7.md](b7_optimisation_explicabilite/FORMULAIRE_B7.md) | plan et choix |
| [B7_SYNTHESE.md](b7_optimisation_explicabilite/B7_SYNTHESE.md) | synthèse (XGBoost, Optuna, CodeCarbon, SHAP) |
| [CARTOGRAPHIE_B7.md](b7_optimisation_explicabilite/CARTOGRAPHIE_B7.md) | cartographie du code des notebooks |
| [SUPPORT_ORAL_B7.md](b7_optimisation_explicabilite/SUPPORT_ORAL_B7.md) | support pour l'oral |

## b6_deep_learning/

| Document | Contenu |
|---|---|
| [PLAN_B6.md](b6_deep_learning/PLAN_B6.md), [FORMULAIRE_B6.md](b6_deep_learning/FORMULAIRE_B6.md), [B6_DONNEES.md](b6_deep_learning/B6_DONNEES.md), [DONNEES_MVTEC.md](b6_deep_learning/DONNEES_MVTEC.md) | partie 1 : données images (MVTec AD `metal_nut`) |
| [PLAN_B6_AE.md](b6_deep_learning/PLAN_B6_AE.md), [FORMULAIRE_B6_AE.md](b6_deep_learning/FORMULAIRE_B6_AE.md), [B6_AUTOENCODEUR.md](b6_deep_learning/B6_AUTOENCODEUR.md) | partie 2 : auto-encodeur (`model-ae-v1`) |
| [PLAN_B6_PATCHCORE.md](b6_deep_learning/PLAN_B6_PATCHCORE.md), [FORMULAIRE_B6_PATCHCORE.md](b6_deep_learning/FORMULAIRE_B6_PATCHCORE.md), [B6_PATCHCORE.md](b6_deep_learning/B6_PATCHCORE.md) | pour aller plus loin : PatchCore (`model-patchcore-v1`) |

## b8_modelcard/

| Document | Contenu |
|---|---|
| [PLAN_B8.md](b8_modelcard/PLAN_B8.md), [FORMULAIRE_B8.md](b8_modelcard/FORMULAIRE_B8.md) | plan et choix |
| [COLLECTE_B8.md](b8_modelcard/COLLECTE_B8.md) | fiche de collecte : chaque fait de la model card et sa source |
| [MODEL_CARD_MODEL_V2.md](b8_modelcard/MODEL_CARD_MODEL_V2.md) | la model card (générée par `scripts/build_model_card.py`, ne pas modifier à la main) |
| [SUPPORT_ORAL_B8.md](b8_modelcard/SUPPORT_ORAL_B8.md) | support pour l'oral |
