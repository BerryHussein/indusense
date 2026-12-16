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
| 13 | Réception | Questions au métier générées à partir des constats chiffrés + registre suivi `docs/medallion/QUESTIONS_METIER.md` | Ajouté | |
| 14 | Réception | Décision automatique GO / LOT À ÉTUDIER (volumes, colonnes, source inchangée, règles `error`) | Interprété | |
| 15 | Réception | Constats sur le Bronze (`'nan'`, hash NaN) consignés en questions, **sans corriger le Bronze** | Interprété | |
| 16 | Dictionnaire | Dictionnaire en YAML (`dictionary/silver.yaml`), appliqué par le code, doc Markdown générée | Ajouté | |
| 17 | Dictionnaire | Contraintes de valeurs non recopiées : relues dans les data contracts | Interprété | |
| 18 | Dictionnaire | Renommages : `machine_id` → `machine_code`, `timestamp` → `measured_at` | Guide | |
| 19 | Dictionnaire | `date` + `time` des incidents réunies en `occurred_at` (TIMESTAMP) | Interprété | |
| 20 | Dictionnaire | Colonnes opérateur renommées `operator_pseudo` / `badge_pseudo` | Interprété | |
| 21 | Dictionnaire | ~~Colonnes jamais alimentées non reprises~~ → **révisé 30/11 (C5)** : reprises, valeur `NULL` (choix 51) | Interprété | |
| 22 | Dictionnaire | Types : mesures `DOUBLE PRECISION`, durée `NUMERIC(5,2)`, sévérité `SMALLINT` | Technique | |
| 23 | Dictionnaire | Heures locales sans fuseau (`TIMESTAMP`) sauf maintenance (`TIMESTAMPTZ`, source en +00) | Interprété | |
| 24 | Dictionnaire | Colonnes communes : lien Bronze, lot, exécution Silver, drapeaux qualité, colonnes absentes | Interprété | |
| 25 | Dictionnaire | 12 contrôles de cohérence automatiques par table (48 au total) | Ajouté | |
| 26 | Dictionnaire | Clé `telemetry (machine_code, measured_at)` conservée mais marquée « à confirmer » (Q03) | Guide | |
| 27 | Gestes | 4 statuts exclusifs par ligne Bronze : retenue, copie, conflit, quarantaine | Guide | |
| 28 | Gestes | Conflit : tout le groupe (même clé, contenu différent) est écarté en attente de règle — **telemetry : règle Q03 reçue le 30/11** (choix 49) | Guide | |
| 29 | Gestes | Copie stricte : la 1re ligne source est gardée, les autres tracées | Interprété | |
| 30 | Gestes | Règles des contrats réévaluées sur les valeurs **typées** Silver | Interprété | |
| 31 | Gestes | `error` → quarantaine, `warning` → drapeau ; règles de table (`rowCount`, `maxNullRatio`) au rapport | Interprété | |
| 32 | Valeurs atypiques | Calculées par machine, sur les lignes retenues uniquement | Interprété | |
| 33 | Valeurs atypiques | 4 méthodes : saturation (≥ 10), MAD (\|z\| > 3,5), IQR (× 1,5), LOF (k = 20, > 1,5) | Guide | |
| 34 | Valeurs atypiques | LOF sur mesures mises à l'échelle médiane / IQR de la machine, lignes complètes seulement | Interprété | |
| 35 | Valeurs atypiques | Drapeaux seulement (`atypique_<méthode>:<colonne>`), aucune suppression | Guide | |
| 36 | Valeurs atypiques | Mise en regard avec les incidents des 24 h suivantes | Ajouté | |
| 37 | Manquants | Aucune imputation ; colonnes absentes listées dans `_missing` | Guide | |
| 38 | Chargement | `DROP` + `CREATE` à chaque exécution (rejouable), registres de la dernière exécution seulement | Technique | |
| 39 | Chargement | Clé primaire PostgreSQL sur chaque table Silver | Technique | |
| 40 | Sécurité | Pseudonymes exclus du `row_data` des registres | Ajouté | |
| 41 | Graphiques | Module séparé `visuals.py`, lecture seule des tables `silver.*` | Technique | |
| 42 | Graphiques | Machine et incident de focus **calculés** (le plus signalé), pas choisis à la main | Interprété | |
| 43 | Graphiques | Courbes journalières (médiane + min–max) sur l'année, zoom horaire 72 h avant / 36 h après | Interprété | |
| 44 | Graphiques | Boîtes par machine regroupées par modèle + ratio production / capacité | Guide | |
| 45 | Graphiques | MAD vs LOF : nuage des scores + combinaisons de méthodes par ligne | Guide | |
| 46 | Graphiques | Pearson **et** Spearman, avec le nombre de couples présents | Guide | |
| 47 | Graphiques | Avant / après : quantiles Bronze vs Silver + écarts dans les groupes en conflit | Guide | |
| 48 | Graphiques | Graphiques d'absences / complétude non refaits : ceux de la phase 1 | Technique | |
| 49 | Révision 30/11 | Q03 : règle `duplicate_rule: keep_first` dans le dictionnaire (telemetry) — 1re ligne source gardée, autres tracées dans `_copies` avec leur contenu | Interprété | |
| 50 | Révision 30/11 | Q07 : horodatages telemetry / incidents en UTC (`timezone: UTC`, `TIMESTAMPTZ`) | Guide | |
| 51 | Révision 30/11 | C5 : `is_active`, `created_at`, `updated_at` repris `NULL`, sans contrainte `NOT NULL` ; décrits dans le contrat `machine` 1.1.0 | Interprété | |
| 52 | Révision 30/11 | Q05 : règle « pièces ≤ capacité horaire » retirée du contrat `telemetry` 1.1.0 (cadence nominale) | Guide | |
| 53 | Révision 30/11 | G-Q3 : règle de contrat `equalsReference` (`warning`) — machine de la maintenance = machine de l'incident lié ; contrat `machine` 1.2.0 ; 24 maintenances signalées | Ajouté | |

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
  dans `docs/medallion/QUESTIONS_METIER.md` (statut, réponse, décision) mis à jour à la main.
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

Fichiers : `dictionary/silver.yaml` (source, version 1.0.0), `docs/medallion/DICTIONNAIRE_SILVER.md` (généré),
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
- **Révision 30/11 (C5, formateur)** : « on conserve et on normalise » → les 3 colonnes sont reprises avec la valeur `NULL` (choix 51). Le script source les déclare `NOT NULL DEFAULT TRUE / NOW()` : le défaut n'a jamais été appliqué au fichier, la table Silver n'impose donc pas `NOT NULL`.

### #22 — Types PostgreSQL
- **Décision** : mesures `DOUBLE PRECISION` (3 décimales, calculs statistiques), `duration_hours` `NUMERIC(5,2)`
  (comme la source), `severity` `SMALLINT`, codes `TEXT`, pseudonymes `CHAR(64)`.

### #23 — Fuseaux horaires
- **Décision** : `measured_at` et `occurred_at` en `TIMESTAMP` (heure locale, sans fuseau) ; `maintenance_at` en
  `TIMESTAMPTZ` (la source porte `+00`).
- **Justification** : ne pas déclarer UTC sans le savoir (guide, geste 2) → Q07.
- **Limite** : rapprochement maintenance / télémétrie possiblement décalé de 1 à 2 h tant que Q07 est ouverte.
- **Révision 30/11 (Q07, formateur)** : telemetry et incidents sont en **UTC** → `TIMESTAMPTZ` (choix 50) ; les trois tables se comparent sans tolérance.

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
- **Révision 30/11 (Q03, formateur)** : clé `(machine_code, measured_at)` **validée** ; les doublons sont des doubles transmissions (choix 49).

## 4. Les 6 gestes (phase 3)

Fichiers : `src/indusense/silver.py`, `IA_Silver.ipynb` (phase 3), `tests/test_silver.py`,
rapport `artifacts/silver/2026-11-27/silver_170332.md`.

### #27 — Statuts exclusifs
- **Décision** : chaque ligne Bronze reçoit **un seul** statut. Ordre de priorité : conflit > quarantaine > copie >
  retenue. Une ligne retenue peut porter des drapeaux sans changer de statut.
- **Justification** : le guide demande un rapprochement « par lot et par statut, selon des catégories mutuellement
  exclusives » ; la somme des statuts = lignes Bronze (contrôle `Check`).

### #28 — Conflits
- **Décision** : quand une même clé a des contenus différents, **toutes** les lignes du groupe vont dans
  `silver._conflicts` (avec les colonnes qui diffèrent et la ligne complète en JSON), décision « en attente (Q03) ».
- **Justification** : guide — « ne pas conserver arbitrairement la dernière ligne ».
- **Résultat** : 2 686 lignes (1 340 groupes, 2,0 % de la télémétrie) ; `pieces_produced` ne diffère **jamais**,
  les 4 mesures diffèrent légèrement → piste « relevés répétés » ou « sous-mesures » (Q03).
- **Alternative écartée** : moyenne des lignes du groupe — c'est une règle métier, pas à inventer.
- **Révision 30/11 (Q03, C1)** : le principe reste (sans règle, tout le groupe attend) ; pour la télémétrie, la règle est connue : 1re ligne gardée (choix 49). Résultat : `silver._conflicts` vide, 1 346 lignes dans `silver._copies` (motif « double transmission »), 134 280 lignes retenues.

### #29 — Copies strictes
- **Décision** : même clé et même hash → la ligne de plus petit `_source_line` est gardée, les autres tracées
  dans `silver._copies`. **Résultat** : 0 copie.

### #30 — Règles des contrats sur les valeurs typées
- **Décision** : les règles (obligatoire, motif, liste, bornes, références, dépendances) sont évaluées sur les
  colonnes Silver converties, via la correspondance source → Silver du dictionnaire.
- **Justification** : une valeur non convertible devient `NULL` et fait échouer la règle `required` : la conversion
  et la qualification se complètent sans double logique.
- **Limite** : les contraintes de format source (ex. motif du badge) ne s'appliquent pas aux pseudonymes.

### #31 — Sévérités
- **Décision** : `error` → `silver._quarantine` (règle, colonne, motif, ligne en JSON) ; `warning` → drapeau
  `contrat:<règle>`. `noDuplicates` est traité au geste 3 ; `rowCount` et `maxNullRatio` portent sur la table entière
  (rapport), pas sur une ligne.
- **Résultat** : 0 quarantaine ; drapeaux : 698 incidents (badge / plusieurs noms), 37 136 heures de télémétrie
  (production > capacité).
- **Révision 30/11 (C2, D3)** : sévérités validées ; la règle de capacité est retirée du contrat (Q05, choix 52) ; badge / plusieurs noms et doublons restent en `warning`.

### #32 — Périmètre des valeurs atypiques
- **Décision** : télémétrie, lignes retenues uniquement (les conflits sont exclus), par machine.
- **Justification** : une machine est le groupe comparable le plus fin ; le guide prévient qu'un mélange de machines
  peut rendre « anormale » une mesure normale. La comparaison par modèle est prévue en phase 4 (graphiques).
- **Révision 30/11 (C3, Q11)** : comparaison par machine validée (« les machines sont utilisées différemment »).

### #33 — Méthodes et seuils
| Méthode | Paramètre | Raison |
|---------|-----------|--------|
| Saturation | min / max du fichier atteint ≥ 10 fois | borne de capteur probable (choix #12) |
| MAD | \|0,6745 × (x − médiane) / MAD\| > 3,5 | seuil usuel d'Iglewicz et Hoaglin, robuste aux pics |
| IQR | hors `[Q1 − 1,5 IQR ; Q3 + 1,5 IQR]` | moustaches de Tukey (boîte à moustaches) |
| LOF | 20 voisins, facteur > 1,5 | valeurs par défaut de scikit-learn ; combinaisons rares |

- **Limite** : seuils standards, non calibrés sur le métier ; ils sont enregistrés dans `silver._run_log.parameters`.
- **Révision 30/11 (Q11, Q04)** : seuils standards validés ; la « saturation » est lue comme **limite physique atteinte** (valeur réelle), pas comme une borne de capteur.

### #34 — Préparation du LOF
- **Décision** : par machine, chaque mesure est centrée sur sa médiane et divisée par son IQR ; seules les lignes
  sans mesure absente sont évaluées (2,1 % des lignes non évaluées par le LOF).
- **Justification** : sans mise à l'échelle, la rotation (≈ 1 600) écraserait la température (≈ 48) dans les
  distances ; le LOF ne sait pas traiter une valeur absente, et l'imputation est exclue (#37).

### #35 — Drapeaux, pas de suppression
- **Décision** : `_quality_flags` (`TEXT[]`) reçoit `atypique_<méthode>:<colonne>` ; le détail (valeur, score, seuil,
  médiane ou bornes de la machine) est dans `silver._anomalies`.
- **Résultat** : 11 978 signalements sur 7 260 lignes distinctes ; 42 728 lignes retenues portent au moins un drapeau
  (contrat ou atypique).
- **Révision 30/11 (C4)** : validé. Après Q03 : 7 233 lignes signalées sur 134 280 retenues (5,4 %).

### #36 — Contexte incidents
- **Décision** : pour chaque méthode, part des lignes signalées suivies d'un incident sur la même machine dans les 24 h,
  comparée à l'ensemble des lignes.
- **Résultat** : 63,8 % (MAD) à 100 % (saturation) contre 16,8 % pour toutes les lignes : les valeurs atypiques sont
  surtout des **précurseurs d'incidents**, ce qui confirme qu'il ne faut pas les supprimer (guide : « un événement rare
  peut être précisément celui que le projet cherche à détecter »).
- **Limite** : corrélation, pas causalité ; fuseau des incidents non confirmé (Q07).

### #37 — Aucune imputation
- **Décision** : absence conservée (`NULL`), colonnes listées dans `_missing` ; registre d'imputation vide.
- **Résultat** : 2 828 lignes de télémétrie avec au moins une mesure absente ; 90 maintenances sans incident lié
  (normal : maintenances proactives).

### #38 — Rechargement complet
- **Décision** : chaque exécution supprime et recrée les tables et registres `silver.*`.
- **Limite** : pas d'historique des exécutions précédentes en base (les rapports Markdown datés le conservent).
- **Révision 30/11 (C6, formateur)** : validé. Commentaire : si une règle change, on repart du Bronze et le résultat est un autre jeu de données (nouvelle version du dictionnaire / des contrats, nouveau rapport daté).

### #39 — Clés primaires
- **Décision** : `PRIMARY KEY` sur la clé métier de chaque table Silver : PostgreSQL refuse tout doublon résiduel.

### #40 — Pseudonymes hors des registres
- **Décision** : les colonnes `pii` ne sont pas copiées dans le `row_data` JSON de la quarantaine ; le lien
  `bronze_hash` suffit pour retrouver la ligne.

## 5. Graphiques (phase 4)

Fichiers : `src/indusense/visuals.py`, `IA_Silver.ipynb` (phase 4), `tests/test_visuals.py`,
rapport `artifacts/silver/2026-11-27/graphiques_171145.md` (figures 09 à 16).

### #41 — Lecture seule
- **Décision** : les graphiques lisent uniquement les tables `silver.*` (et `bronze.telemetry` pour l'avant / après) ;
  ils ne recalculent aucune décision du Silver.

### #42 — Focus calculé
- **Décision** : machine = la plus signalée (MACH-03, 857 heures atypiques) ; incident = l'incident de sévérité ≥ 4 de
  cette machine précédé du plus de lignes atypiques dans les 24 h (INC-000949, 12/03/2026, 22 heures atypiques).
- **Justification** : éviter de choisir l'exemple qui « arrange » ; relancer avec d'autres données choisit un autre focus.

### #43 — Courbes
- **Décision** : vue annuelle en agrégats journaliers (médiane + bande min–max), incidents graves et maintenances
  superposés, nombre d'heures atypiques par jour ; zoom horaire avec un marqueur par méthode.
- **Lecture** : les creux de pression et les chutes de rotation coïncident avec des incidents graves ; dans le zoom,
  pression et rotation dérivent pendant plusieurs heures avant l'incident et sont signalées tout au long de la dérive.

### #44 — Groupes comparables
- **Décision** : boîtes par machine, ordonnées et colorées par modèle ; histogrammes par modèle (densités normalisées).
- **Lecture** : la tension et la température diffèrent nettement selon le modèle (InduPress-X1 plus haut) → comparer
  par machine (choix #32) était nécessaire. Le ratio production / capacité a la **même** distribution sur les
  15 machines, son 3ᵉ quartile est à 1,0 : la capacité ressemble à un percentile de la production (≈ 73ᵉ), pas à un
  maximum (Q05).

### #45 — MAD vs LOF
- **Lecture** : les méthodes se recouvrent peu (`iqr + mad` 23 %, `lof` seul 22 %, `iqr` seul 22 %, `mad` seul 16 %) ;
  sur MACH-03, 133 lignes sont repérées par le LOF seul : combinaisons de mesures individuellement normales.
  Le MAD et le LOF sont complémentaires.

### #46 — Corrélations
- **Décision** : Pearson (linéaire) et Spearman (monotone) sur les lignes retenues ; couples présents 131 031 à 132 940.
- **Lecture** : rotation / production 0,61 (Spearman 0,65), température / rotation 0,65 (0,69) ; pression / température
  0,45 en Pearson mais 0,64 en Spearman : relation monotone non linéaire, déformée par les chutes de pression.

### #47 — Avant / après
- **Lecture** : quantiles Bronze et Silver identiques à ±0,03 près pour toutes les mesures : le Silver ne change pas
  l'histoire racontée par les données. Dans les groupes en conflit, l'écart maximal est de 0,09 unité (< 0,04
  écart-type) et la production est identique → les conflits sont très probablement des **doubles transmissions**
  d'un même relevé (Q03).
- **Révision 30/11** : la figure 16 porte désormais sur les doubles transmissions tracées dans `silver._copies` (mêmes écarts : 0,09 unité au plus, 100 % des groupes sous 0,1 écart-type).
