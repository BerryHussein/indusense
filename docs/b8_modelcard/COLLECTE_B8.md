# B8 — Fiche de collecte : les faits de la model card de `model-v2`

_Phase B8-0, 16/12/2026, branche `feature/b8-modelcard`. Plan : [PLAN_B8.md](PLAN_B8.md)._

Étape 1 de la consigne : « repartir du modèle validé ». Chaque fait ci-dessous a une **source versionnée**. En B8-1,
le module `modelcard.py` lira ces sources directement : aucun chiffre ne sera recopié à la main.

## 1. Contrôles faits avant la collecte

| Contrôle | Résultat |
|---|---|
| Template Hugging Face local | `huggingface_hub` 2.7.0, `jinja2` 3.1.6 ; `templates/modelcard_template.md` (6 870 octets, md5 `4310fd6f…`) |
| Génération **avec le réseau bloqué** | `ModelCard.from_template(..., template_path=<local>)` : OK, 0 `{{` restant, 36 champs « [More Information Needed] » à remplir ; métadonnées YAML relues par `ModelCard(texte).data` |
| Données et modèle présents | `dvc status` : `data/gold/gold.parquet` et `models/logreg_v2/` à jour ; md5 du Gold `d415e3c3…` = celui de `gold-v1` |
| `model-v2` relu | `joblib.load` + `evaluate.test_view` (le code de B7) : PR-AUC test **0,0724** (IC 90 % 0,033 – 0,137), ROC-AUC 0,803, 3 / 5 arrêts, 4,7 fausses alertes / semaine. Ce sont les chiffres du 09/12 et de B7, à l'identique ; aucune nouvelle décision n'est prise sur le test |

## 2. Faits par section du template

### Model Details

| Champ | Valeur | Source |
|---|---|---|
| Identifiant | `model-v2` (remplace `model-v1`) | `models/logreg_v2/card.json` (`version`, `replaces`) |
| Résumé / tâche | arrêt non planifié dans les 7 jours : une prédiction par machine et par jour, à t = 00:00 UTC du lendemain | `card.json` (`task`) |
| Type | régression logistique elastic net, classification binaire sur données tabulaires | `card.json` (`pipeline`) |
| Origine | produit le **09/12** par le TP d'optimisation (suite de B5) : Optuna, étude `o3-logistic`, essai 31 sur 200, commit `e92ec17` (code `baf7bda`) ; **confirmé en B7** le 14/12 | `MODEL_VERSIONS.md`, `git log model-v2`, `B7_SYNTHESE.md` |
| Auteur / contact | « équipe projet indusense (formation IA) » / issues GitHub du dépôt | B8-Q6 |
| Licence | `other` : données de formation, usage pédagogique, licence non précisée | B8-Q5 |
| Langue | non applicable (pas de texte en entrée) | — |
| Base / fine-tuning | aucun (modèle appris de zéro) | — |
| Dépôt | URL GitHub du dépôt (`git remote`). Elle contient le nom du compte : voir les écarts | `.git/config` |

### Uses (rédigés en B8-2)

| Champ | Matière | Source |
|---|---|---|
| Direct | liste quotidienne des machines à surveiller ; aide à la planification | `card.json` (`usage`), PLAN_B8 |
| Downstream | tableau de bord de GMAO ; référence pour gold-v2 | décision B8-Q2 |
| Out-of-Scope | aucune décision automatique ; ce n'est pas une probabilité de panne ; pas d'autre usine sans revalidation ; pas d'évaluation du personnel | `card.json` (`usage` : « score non calibré ») |

### Bias, Risks, and Limitations

Sources : `card.json` (`limits`), `MODEL_VERSIONS.md`, `B7_SYNTHESE.md`.

- 24 arrêts au total (16 / 3 / 5) : larges intervalles.
- Gain sur `model-v1` non significatif : +0,018 sur le test, IC 90 % (−0,004 ; +0,051).
- Le réglage retenu est un pic isolé de la recherche (écart-type entre plis 0,029).
- Les alertes reposent souvent sur des incidents déjà survenus (`incidents_7d` est au 2ᵉ rang SHAP).
- Les probabilités ne sont pas calibrées (poids des arrêts 1,835).
- 2 arrêts du test tronqués par la limite de maturité (1 et 2 jours observés) : ce sont les 2 arrêts manqués.
- 4,7 fausses alertes par semaine pour le parc ; précision de 7,8 % par ligne sur le test.
- `joblib` repose sur pickle : ne charger que des fichiers de confiance.

### How to Get Started

`card.json` (`usage`) et `MODEL_VERSIONS.md` (« Retrouver cette version ») :

```python
import joblib, json
model = joblib.load("models/logreg_v2/model.joblib")
card = json.load(open("models/logreg_v2/card.json", encoding="utf-8"))
proba = model.predict_proba(X[card["input_columns"]])[:, 1]   # X : Gold canonique, lignes usable
alerte = proba >= card["decision_threshold"]                   # 0,1950
```

Retrouver la version : `git switch --detach model-v2`, puis `uv run dvc checkout`. Régénérer :
`uv run python scripts/run_maintenance_pipeline.py --model logreg`.

### Training Details

| Champ | Valeur | Source |
|---|---|---|
| Données | Gold `gold-v1` (md5 `d415e3c3…`, `data/gold/gold.parquet`, 3,1 Mo) ; 15 machines | `card.json` (`gold`), `data.split_summary` |
| Découpage temporel | train 09/06/2025 – 04/12/2025 (2 685 lignes, 112 positives, 16 arrêts) ; valid 11/12/2025 – 30/01/2026 (765, 21, 3) ; test 06/02/2026 – 22/05/2026 (1 590, 24, 5) ; purge de 7 jours entre les parties | `data.split_summary`, `docs/medallion/METHODO_GOLD.md` |
| Prétraitement | médiane puis `RobustScaler` ; one-hot sur le modèle et la ligne (pas sur la machine) ; criticité ordinale ; indicateurs inchangés. 122 colonnes en entrée, 126 après | `card.json` (`pipeline.preprocessing`, `features_after_preprocessing`) |
| Hyperparamètres | `C` = 0,01479 ; `l1_ratio` = 0,0100 ; solveur `saga` ; `class_weight` = {0 : 1, 1 : 1,835} ; `max_iter` 5 000 ; `tol` 1e-3 | `card.json` (`pipeline`) |
| Recherche | Optuna TPE (graine 0), 200 essais. Espace : `C` en échelle log sur [1e-5 ; 10], `l1_ratio` sur [0 ; 1], poids des arrêts `balanced` ou libre sur [1 ; 50]. Validation croisée temporelle à 3 plis (fenêtre croissante, purge de 7 jours). PR-AUC en VC : 0,1287 → **0,1351** | `card.json` (`optimization`) |
| Règle d'adoption | O8 : meilleur que `model-v1` en VC et en validation, décidé avant le test | `card.json` (`optimization.adoption_rule`) |
| Régime | float64, CPU ; aucun GPU | environnement |
| Durées | étude de 200 essais : 9 min 23 s le 09/12, **en parallèle** de l'étude du boosting ; validation croisée et entraînement final rejoués en B7 : 5,8 s + 3,7 s | `optuna.db` (hors Git, horodatages), `reports/maintenance/pipeline/logreg/run.json` |
| Taille | `models/logreg_v2/` : 35 236 octets (2 fichiers) | `models/logreg_v2.dvc` |

### Evaluation

| Champ | Valeur | Source |
|---|---|---|
| Données de test | 06/02/2026 – 22/05/2026, 1 590 lignes, 15 machines, **5 arrêts** ; lu une seule fois (09/12), relu à l'identique en B7 | `split_summary`, `MODEL_VERSIONS.md` |
| Métrique principale | PR-AUC (5 % de positifs : l'exactitude n'a pas de sens) ; IC 90 % par bootstrap par arrêt (1 000 tirages, graine 0) | `docs/b5_ml/METRIQUES_ML.md`, `evaluate.bootstrap_by_stop` |
| Seuil | **0,1950** : F2 maximal sur la validation (M7) ; en cas d'égalité, le seuil le plus haut ; fixé avant le test | `card.json` (`decision_threshold`, `threshold_rule`) |
| Résultats | voir le tableau ci-dessous | `card.json` (`metrics`), `reports/maintenance/test_b7.csv` |
| Comparaison | XGBoost baseline et optimisé écartés ; écarts au test non significatifs | `reports/maintenance/arbitrage_b7.csv`, `test_b7_apparie.csv` |
| Facteurs | par machine : 5 arrêts au test sur 15 machines, donc aucun résultat par machine n'est interprétable ; à écrire tel quel | `split_summary` |

| Mesure | Validation | Test |
|---|---|---|
| PR-AUC (IC 90 %) | 0,105 (0,050 – 0,176) | 0,072 (0,033 – 0,137) |
| Plancher (hasard) | 0,027 | 0,015 |
| ROC-AUC | 0,53 | 0,80 |
| Précision / rappel (lignes) | 0,139 / 0,238 | 0,078 / 0,250 |
| Arrêts annoncés | 3 / 3 | 3 / 5 |
| Anticipation médiane | 1,5 j | 4,4 j |
| Fausses alertes / semaine (parc) | 4,3 | 4,7 |

### Model Examination (optionnel)

Sources : `reports/maintenance/pipeline/logreg/shap_importance.csv`, `B7_SYNTHESE.md` (partie C).

- SHAP exact (`LinearExplainer`) sur la validation : impact **diffus**, les 5 premières variables font 19 % ; aucune
  fuite.
- Les 5 premières : `rotation_mean_rpm_min_7d`, `incidents_7d`, `atypical_hours_24h`,
  `pieces_produced_delta_24h_vs_prev7d`, `pressure_bar_min_7d`.
- Le modèle lit des contrastes récents (24 h contre 7 jours).
- **Décision SHAP confirmée le 16/12** (B8-Q2) : `model-v2` reste la référence ; gold-v2 (variables relatives à
  chaque machine et à la saison) est une piste.

### Environmental Impact

| Champ | Valeur | Source |
|---|---|---|
| Matériel | portable, AMD Ryzen 5 PRO 5650U (12 threads), 23 Go de RAM, aucun GPU | `reports/maintenance/pipeline/logreg/emissions.csv` (`cpu_model`, `ram_total_size`) |
| Cloud | aucun (poste local) ; région de calcul : France | `emissions.csv` (`country_iso_code` FRA) |
| Intensité carbone | 41,44 gCO₂eq/kWh (France, CodeCarbon hors ligne) | `carbon_b7.csv` |
| Mesuré (B7) | VC + modèle final : 9,9 s, 0,080 Wh, **0,0033 gCO₂eq** | `reports/maintenance/carbon_b7.csv`, ligne `logistic` |
| Non mesuré | l'étude Optuna de 200 essais du 09/12 (CodeCarbon a été installé en B7) | — |

**Point à trancher en B8-3** : donner pour l'étude du 09/12 une estimation au format de la calculatrice ML CO2
Impact (durée × puissance mesurée sur ce poste), clairement étiquetée « estimation ». Proposition : oui, avec sa
méthode de calcul ; sinon, écrire seulement « non mesuré ».

### Technical Specifications / Software (optionnel)

- Python 3.15.2, scikit-learn 1.9.1, pandas 3.1.1 (`card.json`, `environment`).
- Windows 11, CodeCarbon 3.3.3 (`emissions.csv`).
- Verrou `uv.lock`.

## 3. Écarts relevés

- **`card.json` pointe vers les anciens chemins** : `decisions` vaut `docs/FORMULAIRE_ML_OPTIMISATION.md`, alors
  que le fichier est maintenant `docs/b5_ml/…`, depuis le rangement du 16/12. Le fichier est sous DVC et fait partie
  du tag `model-v2` : **on ne le modifie pas**. La model card donnera les chemins actuels.
- **Commit du code et commit du tag** : `code_commit` = `baf7bda` (le code qui a produit le modèle) ; le tag
  `model-v2` est sur `e92ec17` (le commit qui versionne le modèle). La fiche cite les deux.
- **Contact « issues GitHub » et nom du compte** : l'URL du dépôt contient le nom du compte GitHub. B8-Q6 a écarté
  les noms dans la fiche. Il faut donc choisir en B8-1 :
  - écrire l'URL complète, publique et utile au lecteur, mais qui porte le nom du compte ;
  - ou écrire seulement « issues du dépôt GitHub du projet », sans URL.
