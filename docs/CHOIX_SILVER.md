# Choix de conception — Silver

_Projet `indusense` — registre ouvert le 27/11/2026, complété au fil des phases de [`PLAN_SILVER.md`](PLAN_SILVER.md)._

Statuts : **Guide** (repris du guide du formateur), **Interprété** (adaptation à nos données),
**Ajouté** (hors guide), **Technique** (implémentation).
Colonne **Avis** à remplir : ✅ d'accord, ❌ à changer, ❓ à discuter.

## Vue d'ensemble

| # | Thème | Choix | Statut | Avis |
|---|-------|-------|--------|------|
| 1 | Bibliothèques | matplotlib + seaborn pour les graphiques | Guide | |
| 2 | Bibliothèques | scipy (`median_abs_deviation`) pour le score médiane / MAD | Guide | |
| 3 | Bibliothèques | scikit-learn (`LocalOutlierFactor`) pour la détection multivariée | Guide | |
| 4 | Bibliothèques | Pas de pandera : les data contracts existants restent la seule source des règles | Interprété | |
| 5 | Bibliothèques | Pas de plotly : figures PNG versionnables, insérées dans le rapport | Technique | |

## 1. Bibliothèques (phase 0)

Base : l'aide-mémoire Python du guide du formateur, filtré selon le plan et l'existant du projet.

### Ajoutées

| Bibliothèque | Version | Usage dans le Silver | Justification |
|--------------|---------|----------------------|---------------|
| matplotlib | 3.11 | Base de tous les graphiques (courbes temporelles), export PNG dans `artifacts/silver/` | Référence en Python ; fichiers image versionnables et intégrables au rapport Markdown |
| seaborn | 0.13 | Boîtes à moustaches et histogrammes par machine / modèle, heatmap de corrélation | Graphiques statistiques groupés en une ligne, lit directement les DataFrames pandas |
| scipy | 1.18 | `median_abs_deviation` → score robuste `0,6745 × (x − médiane) / MAD` | Fonction citée par le guide, fiable ; inutile de la recoder |
| scikit-learn | 1.9 | `LocalOutlierFactor` (combinaisons de mesures rares par rapport aux voisins) | Outil cité par le guide ; standard ML Python, réutilisé en Gold (mise à l'échelle, découpage entraînement / test) |

Vérification : installation et essai (graphique, MAD, LOF détectant un point extrême) sous **Python 3.15**, version
très récente — c'était le principal risque.

### Déjà présentes et réutilisées

| Bibliothèque | Rôle |
|--------------|------|
| pandas | Lecture du Bronze, conversions (`to_numeric`, `to_datetime`), regroupements, doublons, quartiles (IQR), corrélations |
| sqlalchemy + psycopg | Lecture du Bronze, écriture du Silver dans PostgreSQL |
| pyyaml + `indusense.contracts` | Lecture des data contracts → règles du Silver |

### Écartées

| Option | Raison |
|--------|--------|
| pandera (validation, citée par le guide) | Doublon avec nos contrats (Data Contract Specification) et leur validateur : deux systèmes de règles finiraient par diverger |
| IsolationForest (cité par le guide) | Déjà disponible dans scikit-learn ; non retenu pour rester simple, ajout possible pour comparer avec le LOF |
| plotly (interactif) | Pratique en notebook, mais mal adapté à des images fixes dans un rapport versionné |
| Imputation (`KNNImputer`, `IterativeImputer`) | Le plan ne prévoit pas d'imputation ; disponibles dans scikit-learn si la décision change |
