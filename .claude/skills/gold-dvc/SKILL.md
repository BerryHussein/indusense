---
name: gold-dvc
description: Génère la couche Gold d'un pipeline médaillon à partir du Silver (PostgreSQL) et la versionne avec DVC, de bout en bout : cadrage (pyarrow, dvc, atelier du document DVC du formateur, dvc init + réserve locale), réception du Silver, cible sans label inventé (maturité), feature engineering sans fuite temporelle (preuve par recalcul), manquants expliqués, split temporel avec purge, encodage / mise à l'échelle ajustés sur le train, export parquet (canonique + prêt pour le modèle) avec contrat, dvc add / push / tag et fiche de version, tests, documentation, journal et Git. Use when: gold, couche gold, gold dataset, parquet, dvc, versioning des données, feature engineering, split train test, médaillon étape 3.
---

# Gold + DVC (exercice InduSense)

Reproduit tout l'exercice Gold du projet `indusense` : à partir des tables `silver.*` (skill `ingestion-silver`),
de la consigne (encodage, scaling, feature engineering, split, parquet, DVC) et du document du formateur
`../18_DVC_GOLD_PARQUET_VERSIONING_LOCAL.md`, produire `data/gold/` versionné par DVC et toute sa documentation.

Question à laquelle le Gold répond : **« cette machine va-t-elle subir un arrêt non planifié dans les 7 jours ? »**

Références du projet (prioritaires sur ce skill) : `docs/medallion/METHODO_GOLD.md`, `docs/medallion/PLAN_GOLD.md`,
`docs/medallion/CHOIX_GOLD.md`, `docs/medallion/GOLD_VERSIONS.md`, module `src/indusense/gold.py`, notebook `IA_Gold.ipynb`.

## Règles absolues

1. **Aucune fuite temporelle** : une variable à `t` n'utilise que des données **strictement antérieures** à `t`.
   Le prouver (recalcul sur données tronquées, `leakage_check`) et le tester.
2. **Aucun label inventé** : horizon non observé → label vide + motif, jamais 0.
3. **Tout réglage appris l'est sur le train** (scaler, encodeur, imputation apprise) ; **jamais de SMOTE** dans le Gold.
4. Silver et Bronze en **lecture seule** ; **aucune donnée personnelle** dans le Gold.
5. **Le parquet n'entre jamais dans Git** (pas de `git add -f`, pas de `git add -A` tant que `data/` n'est pas suivi
   par DVC) ; Git garde les `.dvc`, DVC les octets.
6. **Aucune règle métier inventée** : cible, horizon, grain, lien incident ↔ maintenance → formulaire au client
   (`docs/medallion/FORMULAIRE_*.md`), réponses reportées dans les registres.
7. Pas de push Git, de push de tag ni de PR sans accord ; aucun secret dans la configuration DVC (`config.local`).
8. Chaque phase : une fonction `run_*`, un rapport daté `artifacts/gold/<date>/`, des contrôles OK / KO, une partie de
   notebook, des tests, une entrée de journal, un commit (avec accord).

## Phase 0 — Cadrage

- Branche `feature/gold` depuis `feature/silver`.
- `uv add "pyarrow>=26.0.1,<27" "dvc>=3,<4"` ; vérifier `uv pip check`, les imports et `uv run dvc version` sous
  Python 3.15 (secours si échec : `uv tool install dvc --python 3.13`, sans contourner l'incompatibilité).
- Atelier du document 18 **dans un dossier séparé** `../atelier_dvc_gold` (v1 3 lignes, v2 4 lignes, `git switch
  --detach` + `dvc checkout`, `dvc pull`).
- `uv run dvc init` ; `uv run dvc remote add --local -d reserve_locale "<chemin absolu ../dvc_gold_store>"`.

## Phase 1 — Réception du Silver (`gold.run`)

Manifeste (`silver._run_log`), périmètre (lignes retenues seulement), contrôles (UTC, clé unique, machines connues,
**lien incident ↔ maintenance sur la même machine**), arrêts, maturité, couverture, décision GO / EN ATTENTE / NO-GO.
Piège connu : `related_incident_id` incohérent dans ces données (24 / 25 sur une autre machine) → G-Q3.

## Phase 2 — Cible (`target_table`, `run_target`)

Une ligne par machine et par jour, `t` = 00:00 UTC du lendemain ; label = arrêt dans `]t ; t + 7 j]` ; limite de
maturité = fin de la maintenance − délai maximal du lien (24 h) ; colonnes d'explication `next_stop_*`,
`hours_to_next_stop` (interdites comme variables, `LEAKAGE_COLUMNS`).

## Phase 3 — Variables (`build_features`, `run_features`)

Sommes journalières puis fenêtres roulantes 24 h / 72 h / 7 j (moyenne, écart-type, min, max, pente), variations,
qualité Silver, production / cadence, maintenance et incidents **avant `t`** (`searchsorted` sur `[t − w ; t[`),
calendrier, machine. Dictionnaire généré : `write_feature_dictionary` → `dictionary/gold.yaml`,
`docs/medallion/DICTIONNAIRE_GOLD.md`. Preuve de non-fuite : `leakage_check` sur 3 dates → 0 différence.

## Phase 4 — Manquants (`history_rule`, `fill_structural`, `run_missing`)

Expliquer chaque manquant avant de le traiter ; début de série < 8 jours → non utilisable ; « jamais survenu » →
borne basse + indicateur `never_*` ; aucune statistique apprise (sinon : médiane du train, en phase 6).

## Phase 5 — Split (`choose_split`, `assign_split`, `run_split`)

Temporel ; borne autorisée seulement à plus d'un horizon de tout arrêt ; au moins 3 arrêts par partie, puis parts les
plus proches de 70 / 15 / 15 ; purge d'un horizon avant chaque borne. Contrôles : ordre, pas de débordement, chaque
arrêt dans une seule partie, aucun positif purgé.

## Phase 6 — Encodage / échelle (`model_ready`, `run_preprocessing`)

`ColumnTransformer` : imputation médiane + `RobustScaler` (numériques), one-hot (catégories), ordinal (ordre métier),
passthrough (indicateurs, sin / cos) ; `fit` sur le train, `transform` des trois parties ; `preprocessing_params`
en clair ; surveiller le décalage dans le temps (`drift_table`).

## Phase 7 — Export (`run_export`)

`data/gold/gold.parquet` (canonique, toutes les lignes) + `data/gold/model/{train,valid,test}.parquet` +
`preprocessing.json` ; pyarrow, `index=False`, ordre stable, relecture comparée ; contrat `contracts/gold/gold.yaml`
(`check_gold_contract`) ; `determinism_check` (même md5 sur deux écritures).

## Phase 8 — DVC

```bash
uv run dvc add data/gold/gold.parquet data/gold/model
uv run dvc push
# fiche : gold.version_card("GOLD-VN", "<raison>", run=…) puis gold.write_versions_doc(card)
git add data/gold/*.dvc data/gold/.gitignore docs/medallion/GOLD_VERSIONS.md …
git commit -m "Gold vN — <raison>" && git tag gold-vN
```

Vérifier `dvc status`, `dvc status -c`, restauration (`dvc checkout` après suppression des fichiers ; `dvc pull`
après suppression du cache), `git check-ignore` sur les parquets.

## Phase 9 — Documentation

`docs/medallion/METHODO_GOLD.md`, `docs/medallion/CHOIX_GOLD.md` (colonne Avis), README, `docs/medallion/PLAN_MEDALLION.md` (étape 4), journal
(skill `journal-de-bord`), `journal/CONTEXTE.md`.

## Pièges connus

- Heredoc Bash avec apostrophes → écrire le code dans un fichier puis l'ajouter / l'exécuter.
- Comparer des dates avec et sans fuseau → tout en UTC (`pd.to_datetime(..., utc=True)`).
- `merge_asof` exige des clés de même type (tables vides : typer explicitement `str` / `datetime64[us, UTC]`).
- `dvc pull` refuse d'écraser un fichier absent du cache (« unsaved files ») : protection, ne pas forcer à l'aveugle.
- Docker Desktop arrêté → le démarrer avant toute lecture du Silver.
- Pandas : `DataFrame` fragmenté après beaucoup d'ajouts de colonnes → `.copy()`.
