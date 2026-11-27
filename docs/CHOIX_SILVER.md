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
| 16 | Dictionnaire | Dictionnaire en YAML (`dictionary/silver.yaml`), appliqué par le code, doc Markdown générée | Ajouté | |
| 17 | Dictionnaire | Contraintes de valeurs non recopiées : relues dans les data contracts | Interprété | |
| 18 | Dictionnaire | Renommages : `machine_id` → `machine_code`, `timestamp` → `measured_at` | Guide | |
| 19 | Dictionnaire | `date` + `time` des incidents réunies en `occurred_at` (TIMESTAMP) | Interprété | |
| 20 | Dictionnaire | Colonnes opérateur renommées `operator_pseudo` / `badge_pseudo` | Interprété | |
| 21 | Dictionnaire | Colonnes jamais alimentées (`is_active`, `created_at`, `updated_at`) non reprises, avec motif | Interprété | |
| 22 | Dictionnaire | Types : mesures `DOUBLE PRECISION`, durée `NUMERIC(5,2)`, sévérité `SMALLINT` | Technique | |
| 23 | Dictionnaire | Heures locales sans fuseau (`TIMESTAMP`) sauf maintenance (`TIMESTAMPTZ`, source en +00) | Interprété | |
| 24 | Dictionnaire | Colonnes communes : lien Bronze, lot, exécution Silver, drapeaux qualité, colonnes absentes | Interprété | |
| 25 | Dictionnaire | 12 contrôles de cohérence automatiques par table (48 au total) | Ajouté | |
| 26 | Dictionnaire | Clé `telemetry (machine_code, measured_at)` conservée mais marquée « à confirmer » (Q03) | Guide | |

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

## 3. Dictionnaire Silver (phase 2)

Fichiers : `dictionary/silver.yaml` (source, version 1.0.0), `docs/DICTIONNAIRE_SILVER.md` (généré),
`src/indusense/dictionary.py`, `IA_Silver.ipynb` (phase 2), `tests/test_dictionary.py`.

### #16 — Un dictionnaire exécutable
- **Décision** : le dictionnaire est un fichier YAML versionné que la phase 3 appliquera (conversions, renommages) ;
  la documentation Markdown en est générée.
- **Justification** : le guide demande un « dictionnaire silver avec nom, type, unité, formule de conversion, version
  de la règle et colonne source ». Un dictionnaire que le code lit ne peut pas diverger de ce que fait le code.
- **Emplacement** : `dictionary/` et non `contracts/` (le validateur prendrait le fichier pour un contrat).

### #17 — Pas de recopie des contraintes
- **Décision** : obligatoire, motif, liste de valeurs, bornes, références restent dans `contracts/*.yaml` ;
  la documentation les relit.
- **Justification** : une seule source de vérité par règle (même raisonnement que le choix #4, pas de pandera).

### #18 — Renommages
- **Décision** : `machine_id` → `machine_code` (télémétrie, incidents) pour la jointure avec `machine` ;
  `timestamp` → `measured_at` (`timestamp` est un mot réservé SQL et ne dit pas de quel instant il s'agit).
- **Justification** : geste 2 du guide — « donner les mêmes repères à tout le monde », distinguer instant de mesure
  et instant d'ingestion.

### #19 — Instant de l'incident
- **Décision** : `date` + `time` → `occurred_at` (TIMESTAMP).
- **Justification** : un seul instant comparable à `measured_at` et `maintenance_at` ; les valeurs d'origine restent
  accessibles par le lien Bronze (`_bronze_hash`).

### #20 — Noms des colonnes pseudonymisées
- **Décision** : `operator_name` → `operator_pseudo`, `operator_badge` → `badge_pseudo` ; conversion `pseudonym`
  (recopie du pseudonyme Bronze), contrôle automatique que toute colonne `pii` du contrat reste pseudonymisée.
- **Justification** : le nom d'origine laisse croire à une valeur en clair.

### #21 — Colonnes non reprises
- **Décision** : `machine.is_active`, `created_at`, `updated_at` (et `maintenance.created_at`, `updated_at`) ne sont
  pas reprises en Silver ; motif écrit dans le dictionnaire.
- **Justification** : jamais alimentées par le script (défauts SQL non appliqués car le script n'est pas exécuté) :
  elles ne portent aucune information. Le contrôle « chaque colonne Bronze est reprise ou exclue avec motif » garantit
  qu'aucune colonne n'est oubliée.

### #22 — Types PostgreSQL
- **Décision** : mesures `DOUBLE PRECISION` (3 décimales, calculs statistiques), `duration_hours` `NUMERIC(5,2)`
  (comme la source), `severity` `SMALLINT`, codes `TEXT`, pseudonymes `CHAR(64)`.

### #23 — Fuseaux horaires
- **Décision** : `measured_at` et `occurred_at` en `TIMESTAMP` (heure locale, sans fuseau) ; `maintenance_at` en
  `TIMESTAMPTZ` (la source porte `+00`).
- **Justification** : ne pas déclarer UTC sans le savoir (guide, geste 2) → Q07.
- **Limite** : rapprochement maintenance / télémétrie possiblement décalé de 1 à 2 h tant que Q07 est ouverte.

### #24 — Colonnes communes
- **Décision** : `_bronze_hash`, `_source_line`, `_batch_id` (lien Bronze), `_silver_run_id`, `_quality_flags`
  (`TEXT[]`), `_missing` (`TEXT[]`, colonnes absentes à la source).
- **Justification** : le guide demande une référence à la ligne source et un indicateur `was_missing` ; un tableau
  évite une colonne `was_missing` par mesure.

### #25 — Contrôles de cohérence du dictionnaire
- **Décision** : 12 contrôles par table (colonnes reprises ou exclues, sources existantes dans le Bronze et le contrat,
  conversion connue, format des dates, type, nom réservé, clé, données personnelles, questions existantes).
- **Résultat du 27/11** : 48 / 48 OK.

### #26 — Clé de la télémétrie
- **Décision** : `(machine_code, measured_at)` déclarée, statut « à confirmer ».
- **Justification** : le guide demande de ne pas dédupliquer sans validation de la clé ; les 1 340 conflits seront
  mis en quarantaine en phase 3 tant que Q03 est ouverte.
