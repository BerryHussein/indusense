---
name: ingestion-bronze
description: Génère la couche Bronze d'un pipeline médaillon dans PostgreSQL sous Docker, de bout en bout : environnement Docker (PostgreSQL + pgAdmin), connexion Python, schémas, méthodologie documentée, module et notebook d'ingestion (colonnes sources à l'identique + <col>_type + hash SHA-256 + anonymisation sha256+sel des données personnelles), chargement, contrôles, rapport, tests, journal et Git. Use when: bronze, ingestion bronze, couche bronze, ingérer les données brutes, médaillon étape 1.
---

# Ingestion Bronze (exercice InduSense)

Reproduit tout l'exercice Bronze du projet `indusense` : à partir des fichiers bruts de `datas/` et des
**fiches d'identité** produites par `IA_Ident_files.ipynb`, charger une table Bronze par table source dans PostgreSQL.

Énoncé à respecter :
> Ingérer les données brutes dans le bronze dataset (PostgreSQL, une table par fichier). Le bronze dataset contient
> l'ensemble des colonnes à l'identique des données sources ; pour chaque colonne, une colonne en plus déterminant
> le type de la colonne qui précède ; une colonne `hash` qui définit précisément l'empreinte des colonnes sources
> de la ligne. Anonymiser les données de l'opérateur (sha256 + salt).

Suivre les phases dans l'ordre, avec une liste de tâches. Si une phase est déjà faite (fichier présent, test OK),
la vérifier puis passer à la suivante. Si le skill `journal-de-bord` est disponible, journaliser à la fin.
Référence complète du projet existant : `docs/medallion/METHODO_BRONZE.md`, `src/indusense/bronze.py`, `IA_Bronze.ipynb`.

## Règles absolues

- **Aucun secret** (mot de passe, sel) écrit dans le code, les notebooks, la documentation, le journal ou le terminal.
  Les lire dans l'environnement ; afficher seulement « présent » ou une longueur ; masquer les mots de passe
  (`sed -E 's/(PASSWORD[A-Z_]*=).+/\1****/'`) si un fichier d'environnement doit être affiché.
- **Bronze = brut** : ni correction, ni filtrage, ni dédoublonnage. Les anomalies sont signalées, pas supprimées.
- Aucune donnée personnelle en clair en base.
- Ne pas committer sur `main` : créer une branche. Ne pas pousser sans accord.

---

## Phase 1 — Environnement Docker (PostgreSQL + pgAdmin)

Infrastructure fournie par la formation dans `../tools` (`C:\hber\6 - Formation\IA\TP\tools`) :
`docker-compose.yml` (services `db`, `admin`, + prometheus/alertmanager/grafana) et `dock.env`.

1. `docker info` ; en cas d'échec, lancer Docker Desktop
   (`Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"`) et attendre en arrière-plan
   (`until docker info >/dev/null 2>&1; do sleep 2; done`).
2. Lire `docker-compose.yml` et `dock.env` (mots de passe masqués). Points connus :
   - le fichier s'appelle `dock.env` → **toujours** `--env-file dock.env` ;
   - ports : PostgreSQL `127.0.0.1:${DB_PORT}` (5434 ; 5432 est pris par un PostgreSQL local),
     pgAdmin `127.0.0.1:${GUI_PORT}` (8081) ;
   - ne démarrer que `db` et `admin` (le dossier `monitoring/` des autres services n'existe pas) ;
   - pas de script d'init monté : les schémas sont créés par Python (phase 2).
3. Vérifier puis démarrer :
   ```
   cd ../tools
   docker compose --env-file dock.env config db admin   # (sortie masquée)
   docker compose --env-file dock.env up -d db admin
   docker compose --env-file dock.env ps                # db = healthy
   docker compose --env-file dock.env exec -T db psql -U <DB_USER> -d <DB_NAME> -c "select version();"
   ```
   Si `dock.env` est absent : demander à l'utilisateur ; à défaut, créer dans le projet un `docker-compose.yml`
   (postgres + pgadmin, ports liés à `127.0.0.1` uniquement, healthcheck `pg_isready`) et un `.env` non versionné.
4. pgAdmin : expliquer à l'utilisateur l'enregistrement du serveur (il n'y en a aucun au départ) :
   **Servers → Register → Server…** ; Host **`db`**, Port **`5432`** (réseau interne Docker, pas `localhost:5434`),
   base `indusense_db`, utilisateur `indusense_user`, mot de passe = `DB_PASSWORD` de `dock.env`.

Pannes connues :
| Symptôme | Cause / solution |
| --- | --- |
| `failed to connect to the docker API` | Docker Desktop arrêté → le lancer |
| Variables vides / valeurs par défaut | `--env-file dock.env` oublié |
| pgAdmin : `You need to define PGADMIN_DEFAULT_EMAIL…` | conteneur lancé par *Images → Run* (nom aléatoire) → `docker rm <nom>`, passer par le compose |
| `port is already allocated` | changer `DB_PORT` / `GUI_PORT` dans `dock.env` |
| pgAdmin ne voit pas la base | hôte `db` port `5432`, pas `localhost` |

## Phase 2 — Connexion Python et schémas

1. Dépendances : `uv add sqlalchemy "psycopg[binary]" python-dotenv` (+ `uv add --dev pytest`).
2. `src/indusense/db.py` :
   - `load_settings()` : `load_dotenv(.env du projet)` puis `load_dotenv(../tools/dock.env)` (chemin surchargeable
     par `INDUSENSE_TOOLS_ENV`), sans écraser l'environnement existant ;
   - `database_url()` : `DATABASE_URL` sinon `URL.create("postgresql+psycopg", DB_USER, DB_PASSWORD, DB_HOST=127.0.0.1, DB_PORT, DB_NAME)` ;
   - `get_engine()`, `create_schemas()` (`CREATE SCHEMA IF NOT EXISTS bronze|silver|gold`) ;
   - `main()` : affiche l'URL avec `render_as_string(hide_password=True)`, la version, les schémas.
3. `.env.example` (versionné, sans valeur secrète) ; `.env` et `.pytest_cache/` dans `.gitignore`.
4. Test : `uv run python -m indusense.db` → `Connexion OK`, schémas `bronze, gold, silver`.

## Phase 3 — Méthodologie (documentation du process)

Écrire **avant le code** `docs/medallion/METHODO_BRONZE.md` (le faire valider si l'utilisateur est disponible) avec :

1. Énoncé (citation).
2. Principes : Bronze = brut ; continuité avec les fiches d'identité ; traçabilité ; pseudonymisation avant
   chargement ; rejouable ; aucun secret dans le code.
3. Périmètre : tableau source → table(s) Bronze (un script SQL à plusieurs tables → une table Bronze par table).
4. Structure d'une table : `c1, c1_type, …, cn, cn_type, hash, _source_file, _source_line, _batch_id, _ingested_at`
   avec le tableau des colonnes et leur type PostgreSQL.
5. Anonymisation : colonnes concernées et pourquoi (nom **et** badge), fonction, sel, propriétés
   (déterministe, non réversible sans sel = pseudonymisation RGPD).
6. Empreinte `hash` : formule, sérialisation JSON, calcul après anonymisation et pourquoi, colonnes exclues, usages.
7. Déroulé du notebook : tableau étape / action / contrôle.
8. Prérequis et environnement (commandes Docker, ports PC vs pgAdmin, enregistrement du serveur).
9. Requêtes SQL de vérification.

Mettre à jour `README.md` (section Bronze : prérequis, Run All, résultat) et `docs/medallion/PLAN_MEDALLION.md` (cases cochées).

## Phase 4 — Module `src/indusense/bronze.py`

Logique dans le module, le notebook ne fait qu'enchaîner et afficher. Spécification (cf. fichier existant) :

| Élément | Règle |
| --- | --- |
| `SOURCES` | `{nom de fiche: chemin relatif}` : `releves_incidents`, `telemetry` (CSV `;` UTF-8), `machine` (`machine.sql.txt`) |
| `PERSONAL_COLUMNS` | `{"releves_incidents": ["operator_name", "operator_badge"]}` — vérifier aussi les champs libres (`comment`) |
| Types | `latest_identity()` = fiche la plus récente (`artifacts/ingestion/identities/*/<nom>_*.md`) ; `read_identity()` lit `Rows Number` (ou le tableau de volumétrie SQL) et le tableau `Colname … Infered Type` (dernière cellule), par `### Table:` pour le SQL. Pas de fiche ou colonne non typée → **erreur** |
| Lecture | CSV : `pd.read_csv(sep=";", dtype=str, keep_default_na=False)` ; SQL : `indusense.contracts.read_sql_tables` (sqlglot) ; vide / `NULL` → `None` ; `_source_line` = n° de ligne CSV (en-tête = 1) ou n° d'enregistrement SQL |
| Anonymisation | `sha256((sel + valeur).encode("utf-8")).hexdigest()` ; `None` reste `None` ; type → `SHA256` ; sel = `ANONYMISATION_SALT` (≥ 16 caractères sinon erreur) |
| `hash` | `sha256(json.dumps([valeurs sources], ensure_ascii=False, separators=(",", ":")))`, **après** anonymisation, sans les colonnes `_type` ni techniques |
| Table PG | `<col> TEXT`, `<col>_type TEXT NOT NULL`, `hash CHAR(64) NOT NULL`, `_source_file TEXT`, `_source_line INTEGER`, `_batch_id TEXT` (`AAAAMMJJ_HHMMSS`), `_ingested_at TIMESTAMPTZ` ; identifiants entre guillemets (`date`, `time`, `timestamp`, `comment`) |
| Chargement | une transaction par table : `DROP TABLE IF EXISTS` → `CREATE TABLE` → `COPY … FROM STDIN` (`cursor.copy` + `write_row`) → ligne dans `bronze._ingestion_log(batch_id, table_name, source_file, source_file_sha256, rows_read, rows_loaded, anonymized_columns, started_at, ended_at)` |
| Contrôles | volumétrie = fiche = lignes lues ; `hash` non nul ; doublons exacts de `hash` = `WARN` (conservés) ; colonnes = source + `_type` + techniques dans l'ordre ; colonnes anonymisées `~ '^[0-9a-f]{64}$'` ; aucune valeur en clair (liste gardée en mémoire avant anonymisation) |
| Rapport | `artifacts/bronze/<AAAA-MM-JJ>/rapport_HHMMSS.md` : Étape 1 Exécution (BatchId, Schema, ProcessBeginAt/EndAt, Status), Étape 2 Tables chargées, Étape 3 Colonnes et types (par table), Étape 4 Contrôles |

## Phase 5 — Notebook `IA_Bronze.ipynb`

Séparé du notebook d'identification, même style (cellule Markdown de titre + liste des étapes, puis une cellule
Markdown explicative et une cellule de code par étape), kernel `.venv` :

1. Configuration : `get_engine()`, `get_salt()`, `BATCH_ID`, version du serveur (sel : « présent », jamais la valeur)
2. Types depuis les fiches d'identité (tableau fiche / table / lignes / colonnes / répartition des types)
3. Lecture des sources en texte brut (+ mémorisation des valeurs personnelles en clair pour le contrôle 7)
4. Anonymisation (afficher seulement un début de pseudonyme)
5. Construction des tables Bronze (`head(3)`)
6. Chargement PostgreSQL (journal)
7. Contrôles post-chargement (tableau OK / WARN / KO)
8. Rapport d'ingestion

Générer le `.ipynb` par un script Python placé dans le scratchpad (pas de heredoc contenant le JSON), en reprenant
les `metadata` de `IA_Ident_files.ipynb` ; puis exécuter les cellules de code pour vérifier (dernière expression
évaluée via `ast`).

## Phase 6 — Tests et vérification

- `tests/test_bronze.py` (sans base) : sources lues et typées (volumes = fiches, `NO DATA` présent) ;
  pseudonymisation (valeur attendue, dépend du sel, `None` conservé) ; `hash` sans ambiguïté
  (`["a;b","c"] ≠ ["a","b;c"]`, `""` ≠ `None`) ; construction (ordre des colonnes, `SHA256`, aucune valeur en clair,
  `hash` unique et identique entre deux constructions).
- `uv run pytest` → tout vert.
- Exécution complète du notebook → statut OK ; vérifier en base :
  `\dt bronze.*` et `SELECT … FROM bronze._ingestion_log`.

## Phase 7 — Journal et Git

1. Skill `journal-de-bord` : entrée du jour (demande, actions, fichiers, décisions — notamment les choix
   d'interprétation de l'énoncé —, commandes) et `journal/CONTEXTE.md`.
2. Branche dédiée (ex. `feature/bronze`), `git add -A`, puis **recherche de secrets** avant commit :
   `git grep --cached -n -I -E "<début du sel>|PASSWORD=.+" -- . ':!uv.lock'` → doit être vide.
3. Commit avec un message détaillé ; proposer `git push -u origin <branche>` + Pull Request sans le faire d'office.

## Choix d'interprétation à signaler à l'utilisateur

À la fin, rappeler les choix faits (à valider avec le formateur) :
- `<col>_type` = type **de la colonne** (fiche d'identité), répété sur chaque ligne ; `SHA256` si pseudonymisée ;
- `hash` calculé après anonymisation (sinon ré-identification possible en testant les noms connus) ;
- une table Bronze par table source ; colonnes techniques `_*` en plus de l'énoncé ; rechargement complet.
