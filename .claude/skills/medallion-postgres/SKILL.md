---
name: medallion-postgres
description: Construit une architecture médaillon Bronze / Silver / Gold dans PostgreSQL sous Docker à partir des fichiers de datas/ (CSV, script SQL) : docker-compose, schémas, chargement brut, nettoyage/typage, agrégats métier, rapport, README, journal et Git. Use when: bronze, silver, gold, médaillon, medallion, postgres docker, datasets.
---

# Architecture médaillon Bronze / Silver / Gold (exercice InduSense)

À partir des données brutes de `datas/`, monter une base **PostgreSQL sous Docker** et produire trois couches :
`bronze` (brut), `silver` (nettoyé, typé, contrôlé), `gold` (agrégats métier).
Le plan de référence est `docs/PLAN_MEDALLION.md` : le lire en premier et cocher les cases au fil de l'eau.

Suivre les étapes dans l'ordre. Tenir une liste de tâches. Si le skill `journal-de-bord` est disponible,
l'utiliser pour journaliser chaque étape terminée.

## Avant de commencer

1. Lire `docs/PLAN_MEDALLION.md`, `journal/CONTEXTE.md`, les dernières fiches d'identité
   (`artifacts/ingestion/identities/`, volumes attendus) et surtout les **data contracts** `contracts/*.yaml`
   (types, formats de date, clés, règles) : ce sont eux qui définissent la couche Silver.
   Lancer `uv run python -m indusense.contracts` pour connaître les anomalies actuelles.
2. Si les « Décisions à prendre » du plan ne sont pas tranchées, poser les questions à l'utilisateur
   (outil de chargement, notebooks ou modules, indicateurs Gold). À défaut, appliquer les recommandations du plan.
3. Vérifier l'environnement : `docker ps` (Docker Desktop lancé), `docker compose version`, `uv --version`.
4. Travailler sur une branche `feature/medallion` (ne pas committer sur `main` sans accord).

## Étape 1 — PostgreSQL sous Docker

L'infrastructure est fournie par la formation dans `../tools` (ne pas créer de compose dans le projet) :
`docker-compose.yml` + `dock.env` (nom non standard : toujours passer `--env-file dock.env`).

- Lancer Docker Desktop si `docker info` échoue, puis depuis `../tools` :
  `docker compose --env-file dock.env up -d db admin` (ne pas démarrer prometheus / alertmanager / grafana :
  leur dossier `monitoring/` n'existe pas).
- PostgreSQL 15.1 sur `127.0.0.1:5434` (5432 est pris par un PostgreSQL local), base `indusense_db` ;
  pgAdmin sur http://localhost:8081 (dans pgAdmin, le serveur s'enregistre avec l'hôte `db`, port 5432).
- Connexion Python : `indusense.db.get_engine()` (lit `.env` du projet puis `../tools/dock.env`).
- Schémas : `uv run python -m indusense.db` (test de connexion + `CREATE SCHEMA IF NOT EXISTS bronze|silver|gold`).

Ne jamais écrire le mot de passe en dur dans le code ou les notebooks, ni l'afficher dans le terminal.

## Étape 2 — Bronze

**Déjà réalisé** — pour le refaire de bout en bout, utiliser le skill `ingestion-bronze`. Suivre `docs/METHODO_BRONZE.md` (référence, prioritaire sur les consignes ci-dessous),
notebook `IA_Bronze.ipynb`, module `src/indusense/bronze.py`, tests `tests/test_bronze.py`.
Format imposé par l'énoncé : colonnes sources à l'identique, chacune suivie de `<col>_type` (type de la fiche
d'identité, `SHA256` si pseudonymisée), une colonne `hash` (sha256 du JSON des valeurs sources après anonymisation),
données opérateur pseudonymisées `sha256(ANONYMISATION_SALT + valeur)`.

Consignes générales d'origine :

- CSV (séparateur `;`, encodage selon la fiche d'identité) → `bronze.<nom_fichier>`, **toutes colonnes en `TEXT`**,
  aucune transformation. Chargement via `COPY ... FROM STDIN` (psycopg `cursor.copy`) de préférence.
- Script SQL (`machine.sql.txt`) → exécuté avec `SET search_path TO bronze;` pour créer `bronze.machine`
  et `bronze.maintenance` (il contient déjà `BEGIN/COMMIT`).
- Colonnes techniques sur les tables issues des CSV : `_source_file TEXT`, `_ingested_at TIMESTAMPTZ`, `_batch_id TEXT`.
- Rejouable : `DROP TABLE IF EXISTS` ou `TRUNCATE` avant chargement.
- Contrôle : `COUNT(*)` = `Rows Number` de la fiche d'identité ; signaler tout écart.

## Étape 3 — Silver

Écrire les transformations en SQL (`CREATE TABLE silver.x AS SELECT ...` ou `INSERT ... SELECT`) dans
`sql/silver/*.sql`, exécutées depuis le notebook / module.

- Les règles viennent des contrats : `type` + `config.inputFormat` → cast SQL, `required` → `NOT NULL`,
  `primaryKey`/`unique` → contrainte, `enum`/`minimum`/`maximum`/`pattern` → `CHECK` ou filtre de rejet,
  `references` → clé étrangère. Règle `error` en défaut → ligne dans `silver._rejects` (motif = règle) ;
  règle `warning` → ligne conservée, anomalie comptée dans le rapport. Ne pas dupliquer les règles à la main
  si on peut les lire depuis le YAML (`indusense.contracts.load_contracts`).
- Typage (formats Python → PostgreSQL) : `to_date(col,'DD/MM/YYYY')`, `to_timestamp(col,'DD/MM/YYYY HH24:MI')`,
  `numeric`, `integer`, `0/1 → boolean`.
- Nettoyage : `trim`, `NULLIF(col,'')`, harmonisation des libellés.
- Dédoublonnage (`DISTINCT ON` / `ROW_NUMBER()`), notamment `telemetry` sur `(machine_id, timestamp)`.
- Clés primaires et étrangères vers `silver.machine(machine_code)` ; `maintenance.related_incident_id` → `incident_id`.
- Règles métier (plages de sévérité, mesures plausibles, `pieces_produced` ≤ `max_hourly_capacity_pieces`).
- Toute ligne non conforme va dans `silver._rejects(source_table, raw_row JSONB, reason TEXT, batch_id, rejected_at)`
  au lieu d'être silencieusement supprimée.

## Étape 4 — Gold

Valider la liste avec l'utilisateur avant d'écrire. Propositions par défaut (`sql/gold/*.sql`) :

- `gold.incidents_par_machine_mois` (nombre, sévérité moyenne, répartition par type)
- `gold.telemetry_journaliere` (moy/min/max par machine et jour, pièces produites)
- `gold.taux_utilisation` (pièces produites / `max_daily_capacity`)
- `gold.maintenance_synthese` (durée cumulée, proactif vs réactif, MTBF)

Joindre systématiquement le référentiel `silver.machine` (ligne, atelier, criticité).

## Étape 5 — Orchestration et rapport

- Par défaut : notebooks `02_bronze.ipynb`, `03_silver.ipynb`, `04_gold.ipynb` (même style que `IA_Ident_files.ipynb`) ;
  la logique réutilisable va dans `src/indusense/db.py` (connexion via `.env`).
- Chaque exécution produit `artifacts/medallion/<AAAA-MM-JJ>/rapport_HHMMSS.md` :
  par table, lignes lues / chargées / rejetées, durée, `batch_id`.
- Tester : relancer toute la chaîne deux fois → mêmes volumes (idempotence), zéro erreur.

## Étape 6 — Documentation et sauvegarde

- README : prérequis (Docker Desktop), `cp .env.example .env`, `docker compose up -d`, ordre d'exécution, schéma des couches.
- Mettre à jour `docs/PLAN_MEDALLION.md` (cases cochées, décisions prises).
- Journal de bord (skill `journal-de-bord`).
- Commit sur `feature/medallion` ; ne pousser / fusionner qu'avec l'accord de l'utilisateur.
  Vérifier que `.env` n'est **pas** dans le commit.

## Problèmes fréquents

- `docker: cannot connect to the Docker daemon` → lancer Docker Desktop.
- Port 5432 déjà utilisé (PostgreSQL local) → changer `POSTGRES_PORT` dans `.env` (ex. 5433).
- Scripts de `docker/init` non exécutés → le volume existait déjà : `docker compose down -v` puis `up -d`.
- Accents illisibles → vérifier le charset de la fiche d'identité et le passer à `COPY ... (ENCODING '...')`.
- Dates mal interprétées → toujours utiliser un format explicite (`DD/MM/YYYY`), jamais le cast implicite.
