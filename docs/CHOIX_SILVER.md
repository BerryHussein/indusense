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
| 6 | Réception | Phase 1 en lecture seule : aucune écriture en base, uniquement rapport + graphiques | Guide | |
| 7 | Réception | Module séparé `reception.py` (phase 1) ; transformations à venir dans `silver.py` | Technique | |
| 8 | Réception | Absence = `NULL` **ou** texte d'absence (`''`, `'nan'`, `'NA'`, `'NULL'`…) | Interprété | |
| 9 | Réception | Indice de complétude calculé en phase 1 (absent de notre Bronze), colonnes `NO DATA` exclues | Interprété | |
| 10 | Réception | Clés métier lues dans les contrats (`primaryKey`, `unique`, `noDuplicates`), pas codées en dur | Ajouté | |
| 11 | Réception | Même clé + même `hash` = copie ; même clé + `hash` différent = conflit | Guide | |
| 12 | Réception | Saturation suspectée si un min / max est atteint ≥ 10 fois | Interprété | |
| 13 | Réception | Questions au métier générées à partir des constats chiffrés + registre suivi `docs/QUESTIONS_METIER.md` | Ajouté | |
| 14 | Réception | Décision automatique GO / LOT À ÉTUDIER (volumes, colonnes, source inchangée, règles `error`) | Interprété | |
| 15 | Réception | Constats sur le Bronze (`'nan'`, hash NaN) consignés en questions, **sans corriger le Bronze** | Interprété | |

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

## 2. Réception du Bronze (phase 1)

### #6 — Lecture seule
- **Décision** : la phase 1 lit le schéma `bronze` et produit un rapport (`artifacts/silver/<date>/reception_HHMMSS.md`)
  et des graphiques (`figures_HHMMSS/`) ; rien n'est écrit en base.
- **Justification** : le guide demande de « montrer le portrait du bronze avant toute conversion ».

### #7 — Module `reception.py`
- **Décision** : la réception a son propre module, distinct des transformations (`silver.py`, phases 2 à 5).
- **Justification** : deux questions différentes (« qu'avons-nous reçu ? » / « que pouvons-nous utiliser ? ») ;
  la réception doit pouvoir être relancée seule à chaque nouveau lot.

### #8 — Définition d'une absence
- **Décision** : `NULL` ou texte de `ABSENT_TEXTS` (`''`, `'nan'`, `'NaN'`, `'NULL'`, `'null'`, `'NA'`, `'N/A'`).
- **Justification** : constat — les vides des sources ont été stockés `'nan'` en Bronze (Q01). Le guide demande
  d'inscrire les textes qui signifient « absent ».
- **Alternative écartée** : ne compter que les `NULL` → 0 absence trouvée, conclusion fausse.

### #9 — Indice de complétude
- **Décision** : part des colonnes **alimentées** renseignées par ligne ; les colonnes `NO DATA` (déclarées dans le
  script SQL mais jamais alimentées : `is_active`, `created_at`, `updated_at`) sont exclues.
- **Justification** : le guide le place dans le Bronze ; le nôtre ne l'a pas, il est donc calculé sans modifier le Bronze.
  Inclure les colonnes `NO DATA` pénaliserait toutes les lignes sans rien apprendre.
- **Limite** : `maintenance.related_incident_id` vide est **normal** pour une maintenance proactive (règle `nullIf`
  du contrat) : les 90 lignes à 0,889 ne sont pas un défaut.

### #10 — Clés métier depuis les contrats
- **Décision** : `incident_id`, `machine_code`, `maintenance_id` (`primaryKey` / `unique`) et `(machine_id, timestamp)`
  (règle `noDuplicates`) sont lus dans `contracts/*.yaml`.
- **Justification** : une seule source de vérité ; changer une clé dans le contrat suffit.

### #11 — Copie vs conflit
- **Décision** : même clé et même `hash` → copie stricte ; même clé et `hash` différent → conflit. Rien n'est
  dédoublonné en phase 1.
- **Constat** : 1 340 groupes `telemetry`, **tous en conflit** (0 copie stricte) → Q03.

### #12 — Seuil de saturation
- **Décision** : une valeur minimale ou maximale atteinte au moins 10 fois (`PLATEAU_MIN_REPEAT`) est suspecte.
- **Justification** : une mesure continue (3 décimales) atteint rarement deux fois exactement la même valeur ;
  80,0 °C ×24 ou 1 900 tr/min ×93 évoquent une borne de capteur → Q04.
- **Limite** : seuil empirique, à valider.

### #13 — Registre des questions
- **Décision** : les questions sont construites par le code à partir des constats chiffrés (rapport), puis reprises
  dans `docs/QUESTIONS_METIER.md` (statut, réponse, décision) mis à jour à la main.
- **Justification** : le rapport est régénéré à chaque exécution ; le registre garde l'historique des réponses.

### #14 — Décision de réception
- **Décision** : `LOT À ÉTUDIER` si écart de volume, colonne attendue manquante, fichier source modifié depuis
  l'ingestion ou règle `error` en défaut ; sinon `GO SILVER AVEC RÉSERVES`.
- **Résultat du 27/11** : **GO SILVER AVEC RÉSERVES** (volumes et colonnes conformes, sources inchangées).

### #15 — Constats sur le Bronze sans correction
- **Décision** : les deux écarts trouvés dans le Bronze (`'nan'` au lieu de `NULL`, hash calculé avec `NaN`) sont
  consignés (Q01, Q09) mais le Bronze n'est pas corrigé.
- **Justification** : le Bronze est livré et poussé ; le corriger est une décision de l'utilisateur. Le Silver sait
  lire les deux formes.
