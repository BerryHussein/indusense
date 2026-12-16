# Méthodologie — Silver (PostgreSQL)

_Projet `indusense` — 27/11/2026 — branche `feature/silver`_

Référence : guide du formateur `../14_bronze_vers_silver_guide_stagiaires-didactique.md` (« Du bronze au silver :
recevoir, comprendre, préparer »). Plan : [PLAN_SILVER.md](PLAN_SILVER.md). Choix détaillés :
[CHOIX_SILVER.md](CHOIX_SILVER.md). Questions au métier : [QUESTIONS_METIER.md](QUESTIONS_METIER.md).
Dictionnaire : [DICTIONNAIRE_SILVER.md](DICTIONNAIRE_SILVER.md).

## 1. Objectif

Passer de « **qu'avons-nous reçu ?** » (Bronze) à « **que pouvons-nous utiliser, et avec quelles réserves ?** »
(Silver), en pouvant justifier chaque transformation et dire où est passée chaque ligne non retenue.

Le Silver doit permettre de répondre aux 5 questions du guide :

| Question | Où trouver la réponse |
|----------|-----------------------|
| Qu'avons-nous reçu ? | Rapport de réception (`reception_*.md`) : manifeste, portrait, bilan |
| Qu'avons-nous compris ? | Dictionnaire Silver, portrait du Bronze, graphiques (`graphiques_*.md`) |
| Qu'avons-nous changé ? | `silver._transformations`, rapport `silver_*.md` |
| Que faut-il demander au métier ? | `docs/medallion/QUESTIONS_METIER.md` (Q01 à Q11) |
| Peut-on repartir de la source ? | Manifeste (empreinte des fichiers), lien `_bronze_hash` sur chaque ligne et registre |

## 2. Principes

| Principe | Application |
|----------|-------------|
| **Le Bronze n'est jamais modifié** | Le Silver lit `bronze.*` et écrit uniquement dans `silver.*`. Écarts constatés dans le Bronze (`'nan'`, hash) consignés (Q01, Q09) et laissés en l'état sur décision. |
| **Rien n'est supprimé sans motif** | Chaque ligne Bronze reçoit **un** statut : `retenue`, `copie`, `conflit`, `quarantaine`. Les trois derniers sont dans un registre avec le motif. |
| **Signaler, pas effacer** | Une valeur atypique reçoit un drapeau (`_quality_flags`) et une ligne dans `silver._anomalies` ; la ligne reste retenue. |
| **Absence expliquée plutôt que valeur inventée** | Aucune imputation ; une absence reste `NULL` et la colonne est listée dans `_missing`. Un échec de conversion donne `NULL` + valeur d'origine + motif, jamais `0`. |
| **Une seule source de vérité par règle** | Contraintes de valeurs : data contracts (`contracts/*.yaml`). Transformations : dictionnaire (`dictionary/silver.yaml`). Le code lit les deux. |
| **Comparer des choses comparables** | Détection des valeurs atypiques **par machine** ; graphiques par modèle. |
| **Aucune décision silencieuse** | Une question sans réponse est inscrite au registre et appliquée avec une règle par défaut visible (« Sans réponse »). |
| **Données personnelles** | Les colonnes opérateur restent des pseudonymes (contrôle automatique) ; elles ne sont jamais copiées dans les registres JSON. |
| **Rejouable** | Chaque exécution recrée `silver.*` ; les rapports datés gardent l'historique. |

## 3. Prérequis

1. Docker : dans `../tools`, `docker compose --env-file dock.env up -d db admin`.
2. Bronze chargé : `IA_Bronze.ipynb` (schéma `bronze`, table `bronze._ingestion_log`).
3. Fichiers sources présents dans `datas/` (non versionnés, données personnelles).
4. Dépendances : `uv sync` (matplotlib, seaborn, scipy, scikit-learn en plus du Bronze).

## 4. Déroulé — notebook `IA_Silver.ipynb` (Run All ≈ 2 min)

| Phase | Module | Ce qui est fait | Sortie |
|-------|--------|-----------------|--------|
| 1. Réception | `reception.py` | Lecture seule du Bronze : manifeste de lot, portrait (absences, complétude, formats, copies / conflits, couverture horaire, saturations, production vs capacité), questions au métier, bilan → décision | `reception_HHMMSS.md` + figures 01–05 |
| 2. Dictionnaire | `dictionary.py` | Chargement de `dictionary/silver.yaml`, 12 contrôles de cohérence par table, documentation générée | `docs/medallion/DICTIONNAIRE_SILVER.md` |
| 3. Les 6 gestes | `silver.py` | Conversion, harmonisation, copies / conflits, qualification (contrats + valeurs atypiques), manquants, rapprochement, chargement | tables `silver.*`, `silver_HHMMSS.md` + figures 06–08 |
| 4. Graphiques | `visuals.py` | Courbes, boîtes, MAD vs LOF, corrélations, avant / après (lecture seule) | `graphiques_HHMMSS.md` + figures 09–16 |

Rapports : `artifacts/silver/<AAAA-MM-JJ>/`, figures dans `figures_HHMMSS/`.

## 5. Phase 1 — Réception du Bronze

Les 4 artefacts du guide :

1. **Manifeste de lot** — par lot et par table : volumes attendus (fiche d'identité), lus, chargés, en base ; colonnes ;
   empreinte SHA-256 du fichier source à l'ingestion comparée au fichier actuel ; règle de hash.
2. **Portrait du Bronze** — absences (`NULL` **ou** texte d'absence : `''`, `'nan'`, `'NA'`…) par colonne, machine et mois ;
   indice de complétude par ligne (colonnes `NO DATA` exclues) ; types inférés vs contrat ; `hash` répétés ;
   clés métier répétées (copie si même hash, conflit sinon) ; valeurs extrêmes répétées (saturation) ; production vs capacité.
3. **Registre des questions au métier** — généré à partir des constats chiffrés, suivi dans `docs/medallion/QUESTIONS_METIER.md`.
4. **Bilan de réception** — `LOT À ÉTUDIER` si écart de volume, colonne manquante, source modifiée ou règle `error` en
   défaut ; sinon `GO SILVER AVEC RÉSERVES`.

## 6. Phase 2 — Dictionnaire Silver

`dictionary/silver.yaml` (versionné) donne pour chaque colonne Silver : source(s), conversion, format, type
PostgreSQL, unité, sens, questions ouvertes ; pour chaque table : grain, clé métier, colonnes non reprises avec motif ;
les colonnes communes et les textes d'absence.

| Conversion | Règle |
|------------|-------|
| `text`, `code` | texte nettoyé (espaces retirés) |
| `integer` | entier, refus des décimales non nulles |
| `decimal` | nombre, séparateur `.` |
| `boolean_01` | `1` → vrai, `0` → faux |
| `date`, `timestamp` | format explicite (`%d/%m/%Y`, `%d/%m/%Y %H:%M`, `%Y-%m-%d`) |
| `timestamptz` | ISO 8601 avec fuseau, conservé en UTC |
| `datetime_concat` | date + heure de deux colonnes (`occurred_at`) |
| `pseudonym` | pseudonyme Bronze recopié, contrôlé (64 hexadécimaux) |

Modifier une règle : éditer le YAML, incrémenter `version`, ajouter une ligne au `changelog`, relancer le notebook.
Les contrôles de cohérence refusent une colonne Bronze oubliée, une source inconnue, une conversion inconnue, une
date sans format, une donnée personnelle non pseudonymisée ou une question absente du registre.

## 7. Phase 3 — Les 6 gestes

### Statuts (mutuellement exclusifs)

| Statut | Où | Règle |
|--------|----|-------|
| `retenue` | `silver.<table>` | toutes les autres lignes (avec drapeaux éventuels) |
| `copie` | `silver._copies` | même clé + même hash : la 1re ligne source est gardée ; **ou** même clé + contenu différent quand le dictionnaire fixe une règle (`duplicate_rule`, telemetry : double transmission Q03 → 1re ligne gardée) |
| `conflit` | `silver._conflicts` | même clé + contenu différent **sans règle** : tout le groupe, en attente de décision |
| `quarantaine` | `silver._quarantine` | règle de contrat de sévérité `error` en défaut |

Priorité : conflit > quarantaine > copie > retenue. Contrôle : retenue + copie + conflit + quarantaine = lignes Bronze,
par lot.

### Gestes 1 et 2 — Convertir, harmoniser

Application du dictionnaire. Renommages : `machine_id` → `machine_code`, `timestamp` → `measured_at`,
`date` + `time` → `occurred_at`, `operator_name` → `operator_pseudo`, `operator_badge` → `badge_pseudo`.
Horodatages en **UTC** (`TIMESTAMPTZ`) pour les trois tables datées (Q07). Colonnes non fournies par la source
(`is_active`, `created_at`, `updated_at`) reprises `NULL` (C5).
Échecs : `silver._conversion_failures` (valeur d'origine, motif).

### Geste 3 — Copies et conflits

Clé métier lue dans le dictionnaire (et les contrats). Sans règle, un conflit garde les colonnes qui diffèrent et la
ligne complète (JSON) pour la décision métier ; aucune ligne n'est choisie arbitrairement. Avec une règle métier
(`duplicate_rule` du dictionnaire, décidée par le client), la règle est appliquée et tracée : pour la télémétrie
(Q03, 30/11), la 1re ligne source est gardée et chaque ligne écartée est inscrite dans `silver._copies` avec le motif,
les colonnes qui diffèrent et le contenu des deux lignes.

### Geste 4 — Qualifier

**Règles des data contracts**, évaluées sur les valeurs typées : `required`, `pattern`, `enum`, `maxLength`, bornes,
`references`, `atLeastOneTrue`, `functionalDependency`, `lessOrEqualReference`, `equalsReference` (ajoutée le 30/11, G-Q3), `lessOrEqualColumn`, `requiredIf`,
`nullIf`. Sévérité `error` → quarantaine ; `warning` → drapeau `contrat:<règle>`.

**Valeurs atypiques** (télémétrie, lignes retenues, **par machine**) :

| Méthode | Formule / critère | Seuil | Drapeau |
|---------|-------------------|-------|---------|
| Saturation | min ou max du fichier atteint de nombreuses fois | ≥ 10 occurrences | `atypique_saturation:<col>` |
| Médiane / MAD | z = 0,6745 × (x − médiane) / MAD, MAD = médiane(\|x − médiane\|) | \|z\| > 3,5 | `atypique_mad:<col>` |
| Boîte à moustaches (IQR) | x < Q1 − 1,5 × IQR ou x > Q3 + 1,5 × IQR | 1,5 | `atypique_iqr:<col>` |
| Local Outlier Factor | densité locale d'un point comparée à celle de ses 20 voisins, sur les 5 mesures mises à l'échelle (x − médiane) / IQR de la machine | facteur > 1,5 | `atypique_lof:*` |

Le détail (valeur, score, seuil, médiane ou bornes de la machine) est dans `silver._anomalies`. Paramètres
enregistrés dans `silver._run_log.parameters`. Les lignes avec une mesure absente ne sont pas évaluées par le LOF.

**Contexte** : part des lignes suivies d'un incident sur la même machine dans les 24 h, par méthode, comparée à
l'ensemble des lignes.

### Geste 5 — Manquants

Aucune imputation. `_missing` (`TEXT[]`) liste les colonnes absentes à la source. Registre d'imputation vide.

### Geste 6 — Contrôler et publier

Rapprochement par lot et par statut ; clés uniques ; pseudonymes conformes ; nombre de lignes retenues avec drapeau
(comptées une fois) ; chargement `DROP` + `CREATE` + `COPY` ; clé primaire PostgreSQL sur chaque table.

## 8. Structure du schéma `silver`

| Table | Contenu |
|-------|---------|
| `telemetry`, `releves_incidents`, `machine`, `maintenance` | Lignes retenues, typées, + `_bronze_hash`, `_source_line`, `_batch_id`, `_silver_run_id`, `_quality_flags`, `_missing` |
| `_quarantine` | Règle `error` en défaut : colonne, règle, motif, ligne (JSON sans pseudonymes) |
| `_copies` | Ligne gardée ↔ ligne écartée (hash, n° de ligne), règle appliquée, colonnes qui diffèrent, contenu gardé / écarté (JSON) |
| `_conflicts` | Groupe, clé, colonnes qui diffèrent, ligne (JSON), décision |
| `_anomalies` | Ligne, colonne, méthode, valeur, score, seuil, détail |
| `_conversion_failures` | Valeur d'origine et motif de chaque échec de conversion |
| `_transformations` | Une ligne par règle appliquée : étape, table, colonne, règle, version, lignes traitées / concernées |
| `_run_log` | Exécution : dates, version du dictionnaire et des contrats, lots Bronze, paramètres, statut |

## 9. Résultats

### 30/11/2026 — après les réponses du formateur (exécution `20261130_160807`)

Dictionnaire **1.1.0**, contrats `machine` 1.1.0, `releves_incidents` 1.0.0, `telemetry` 1.1.0 ; rapport
`artifacts/silver/2026-11-30/silver_160807.md`, graphiques `graphiques_160836.md`.

| Table | Bronze | Retenues | Copies | Conflits | Quarantaine |
|-------|--------|----------|--------|----------|-------------|
| telemetry | 135 626 | 134 280 | 1 346 | 0 | 0 |
| releves_incidents | 1 245 | 1 245 | 0 | 0 | 0 |
| maintenance | 115 | 115 | 0 | 0 | 0 |
| machine | 15 | 15 | 0 | 0 | 0 |

- Dictionnaire : 48 / 48 contrôles OK ; 0 échec de conversion.
- Q03 : 1 340 groupes de doubles transmissions → 1re ligne gardée, 1 346 lignes écartées et tracées (`silver._copies`).
- Q05 : plus de drapeau de capacité (règle retirée du contrat). Drapeaux : 698 incidents (badge / plusieurs noms),
  7 233 heures atypiques (5,4 % des lignes retenues).
- Q07 : horodatages en UTC ; délai incident → maintenance réactive liée : 40 h au minimum, 36 jours en médiane.
- Les heures atypiques restent suivies d'un incident dans 64 à 100 % des cas contre 16,8 % en moyenne.

### 27/11/2026 — première exécution (questions ouvertes)

| Table | Bronze | Retenues | Copies | Conflits | Quarantaine |
|-------|--------|----------|--------|----------|-------------|
| telemetry | 135 626 | 132 940 | 0 | 2 686 | 0 |

- Réception : **GO SILVER AVEC RÉSERVES**. Conflits Q03 en statu quo (groupes entiers écartés) ; 37 136 drapeaux
  « production > capacité » ; 7 260 heures atypiques.

## 10. Vérifier le résultat

```sql
-- Exécution et paramètres
SELECT run_id, dictionary_version, bronze_batches, parameters, status FROM silver._run_log;
-- Où est passée une ligne Bronze ? (remplacer le hash)
SELECT 'retenue' AS statut FROM silver.telemetry WHERE _bronze_hash = :h
UNION ALL SELECT 'conflit' FROM silver._conflicts WHERE bronze_hash = :h
UNION ALL SELECT 'copie' FROM silver._copies WHERE discarded_hash = :h
UNION ALL SELECT 'quarantaine' FROM silver._quarantine WHERE bronze_hash = :h;
-- Pourquoi une ligne est-elle signalée ?
SELECT column_name, method, value, score, threshold, detail FROM silver._anomalies WHERE bronze_hash = :h;
-- Transformations appliquées
SELECT step, table_name, column_name, rule, rows_affected, detail FROM silver._transformations ORDER BY step;
-- Lignes retenues sans aucun drapeau
SELECT count(*) FROM silver.telemetry WHERE cardinality(_quality_flags) = 0;
```

## 11. Limites et questions ouvertes

- Réponses du formateur (rôle client) du 30/11 appliquées : Q03, Q05, Q07, Q08, C5 ; Q02, Q04, Q06, Q10, Q11 et
  C1–C4, C6 confirment les choix existants (`docs/medallion/QUESTIONS_METIER.md`).
- Plages physiques réelles des mesures non fournies (Q04) : la « saturation » est lue comme limite physique atteinte.
- Une faible production n'est pas une panne (Q10) : à ne pas utiliser comme label dans le Gold.
- Pas d'historique des exécutions en base (rechargement complet) ; les rapports datés le conservent.
- Lien statistique « atypique → incident » : corrélation, pas causalité.

## 12. Fichiers

| Fichier | Rôle |
|---------|------|
| `IA_Silver.ipynb` | Notebook (phases 1 à 4) |
| `src/indusense/reception.py`, `dictionary.py`, `silver.py`, `visuals.py` | Modules |
| `dictionary/silver.yaml` | Dictionnaire (règles de transformation) |
| `tests/test_reception.py`, `test_dictionary.py`, `test_silver.py`, `test_visuals.py` | Tests (pytest) |
| `docs/medallion/PLAN_SILVER.md`, `CHOIX_SILVER.md`, `QUESTIONS_METIER.md`, `DICTIONNAIRE_SILVER.md` | Documentation |
| `artifacts/silver/<date>/` | Rapports et figures |
| `.claude/skills/ingestion-silver/SKILL.md` | Skill pour refaire le Silver de bout en bout |
