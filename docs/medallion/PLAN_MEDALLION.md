# Plan d'action — Datasets Bronze / Silver / Gold (PostgreSQL sous Docker)

_Projet `indusense` — rédigé le 26/11/2026_

## Objectif

Charger les données brutes de `datas/` dans une base **PostgreSQL** lancée sous **Docker**, puis les faire
progresser en trois couches (architecture « médaillon ») :

| Couche | Schéma | Rôle |
|--------|--------|------|
| Bronze | `bronze` | Données brutes, telles que reçues (tout en `TEXT`) + métadonnées d'ingestion |
| Silver | `silver` | Données nettoyées, typées, dédoublonnées, contrôlées (clés, règles métier) |
| Gold   | `gold`   | Données métier agrégées, prêtes pour l'analyse et les indicateurs |

## Sources

| Fichier | Format | Volume | Contenu |
|---------|--------|--------|---------|
| `datas/releves_incidents.csv` | CSV `;` | ~1 245 lignes | Incidents par machine (date, heure, sévérité, opérateur, types d'incident en 0/1) |
| `datas/telemetry.csv` | CSV `;` | ~135 600 lignes | Mesures horaires par machine (température, pression, tension, rotation, pièces) |
| `datas/machine.sql.txt` | Script SQL PostgreSQL | 2 tables | `machine` (référentiel) et `maintenance` (interventions) |

Les fiches d'identité générées par `IA_Ident_files.ipynb` (`artifacts/ingestion/identities/`) servent de
référence pour les volumes. Les **data contracts** (`contracts/*.yaml`, contrôlés par `src/indusense/contracts.py`)
sont la référence pour les types et les règles : ils pilotent le passage Bronze → Silver.

Anomalies déjà connues grâce aux contrats (rapports `artifacts/contracts/`) :

- `telemetry` : 1 346 doublons sur `(machine_id, timestamp)` ; environ 0,7 % de valeurs manquantes
  pour `temperature_c`, `pressure_bar` et `rotation_mean_rpm` ; 37 136 lignes dont `pieces_produced` dépasse
  `machine.max_hourly_capacity_pieces` (à clarifier : capacité horaire mal définie ou surproduction réelle ?)
- `releves_incidents` : un même badge opérateur est porté par deux noms (698 lignes concernées ; détail dans le rapport de contrat, données personnelles masquées)

---

## Étape 0 — Préparation

- [x] Vérifier que Docker Desktop tourne : `docker ps`
- [ ] Créer une branche Git : `git checkout -b feature/medallion`
- [x] Ajouter les dépendances : `uv add sqlalchemy "psycopg[binary]" python-dotenv`

## Étape 1 — PostgreSQL sous Docker

Infrastructure fournie par la formation dans `../tools` (`docker-compose.yml` + `dock.env`) :

| Service | Image | Accès |
|---------|-------|-------|
| `db` | `postgres:15.1` | `127.0.0.1:5434`, base `indusense_db`, utilisateur `indusense_user` |
| `admin` | `dpage/pgadmin4:6.15` | http://localhost:8081 (identifiants `GUI_*` de `dock.env`) |

Le compose contient aussi Prometheus / Alertmanager / Grafana (dossier `monitoring/` absent) : non démarrés pour l'instant.

- [x] Démarrage (depuis `../tools`) : `docker compose --env-file dock.env up -d db admin`
- [x] Connexion Python : `src/indusense/db.py` lit `../tools/dock.env` (surcharge possible par un `.env` local
      non versionné, voir `.env.example`) — aucun identifiant dans le code
- [x] Schémas `bronze`, `silver`, `gold` créés par `uv run python -m indusense.db` (rejouable, pas de script d'init
      Docker : le compose de la formation ne monte pas `docker-entrypoint-initdb.d`)
- [ ] Enregistrer le serveur dans pgAdmin (hôte `db`, port `5432` — réseau interne Docker)

## Étape 2 — Bronze (brut)

Méthodologie détaillée : [METHODO_BRONZE.md](METHODO_BRONZE.md) — notebook `IA_Bronze.ipynb`, module `src/indusense/bronze.py`.

- [x] Une table par table source : `bronze.releves_incidents`, `bronze.telemetry`, `bronze.machine`, `bronze.maintenance`
- [x] Colonnes sources à l'identique (`TEXT`), chacune suivie de `<col>_type` (type de la fiche d'identité)
- [x] Colonne `hash` = SHA-256 des colonnes sources de la ligne
- [x] Anonymisation `operator_name` / `operator_badge` : sha256 + sel (`ANONYMISATION_SALT`)
- [x] Colonnes techniques : `_source_file`, `_source_line`, `_batch_id`, `_ingested_at` ; journal `bronze._ingestion_log`
- [x] Contrôles : volumétrie = fiches d'identité, `hash` renseigné / unique, aucune valeur opérateur en clair
- [x] Rapport `artifacts/bronze/<AAAA-MM-JJ>/rapport_HHMMSS.md`

## Étape 3 — Silver (nettoyé et typé) — ✅ réalisée le 27/11

Plan détaillé : [`PLAN_SILVER.md`](PLAN_SILVER.md) (d'après le guide du formateur) ; méthodologie :
[`METHODO_SILVER.md`](METHODO_SILVER.md) ; skill `ingestion-silver`.

- [x] Réception du Bronze : manifeste, portrait, questions au métier, bilan (`reception.py`)
- [x] Dictionnaire Silver `dictionary/silver.yaml` (typage, renommages, clés), contrôlé contre Bronze et contrats
- [x] Les 6 gestes : conversion, harmonisation, copies / conflits, qualification (contrats + valeurs atypiques
      saturation / MAD / IQR / LOF), manquants sans imputation, rapprochement (`silver.py`)
- [x] Tables `silver.*` + registres `_conflicts`, `_copies`, `_quarantine`, `_anomalies`, `_conversion_failures`,
      `_transformations`, `_run_log` (remplacent l'ancien `silver._rejects` : rien n'est supprimé sans motif)
- [x] Graphiques (`visuals.py`) ; notebook `IA_Silver.ipynb` ; questions ouvertes `QUESTIONS_METIER.md`

## Étape 4 — Gold — ✅ réalisée le 07/12 (gold-v1)

Consigne de la formation : jeu de données Gold (encodage, scaling, feature engineering, split) exporté en **parquet**
et versionné avec **DVC** (document du formateur `../18_DVC_GOLD_PARQUET_VERSIONING_LOCAL.md`). Plan :
[`PLAN_GOLD.md`](PLAN_GOLD.md) ; méthodologie : [`METHODO_GOLD.md`](METHODO_GOLD.md) ; skill `gold-dvc`.

- [x] Cible décidée avec le client : arrêt non planifié (maintenance réactive) dans les 7 jours, une ligne par machine
      et par jour (D5, G-Q1–G-Q3)
- [x] 122 variables sans fuite temporelle (preuve par recalcul), manquants expliqués, split temporel avec purge
- [x] Encodage / mise à l'échelle ajustés sur le train ; parquet canonique + prêt pour le modèle ; contrat Gold
- [x] DVC : `data/gold/*.dvc`, réserve `../dvc_gold_store`, tag `gold-v1`, fiche [`GOLD_VERSIONS.md`](GOLD_VERSIONS.md)
- [ ] (si souhaité) indicateurs métier D5 : incidents par machine et par mois, télémétrie journalière, taux
      d'utilisation — dérivables du canonique ; tables `gold.*` PostgreSQL non créées (hors périmètre de gold-v1)

## Étape 5 — Orchestration

- [ ] Un notebook par couche (`02_bronze.ipynb`, `03_silver.ipynb`, `04_gold.ipynb`) ou des modules dans `src/indusense/`
- [ ] Traitements **rejouables** (pas de doublons en relançant) : `TRUNCATE` + rechargement
- [ ] Rapport de chargement par exécution : lignes lues / chargées / rejetées par table
      → `artifacts/medallion/<AAAA-MM-JJ>/rapport_HHMMSS.md`

## Étape 6 — Documentation et sauvegarde

- [ ] README : lancement de Docker, ordre d'exécution des couches
- [ ] Journal de bord (skill `journal-de-bord`) + commit
- [ ] Skill `medallion-postgres` pour automatiser la chaîne

---

## Décisions à prendre

| Question | Options | Recommandation |
|----------|---------|----------------|
| Outil de chargement | pandas `to_sql` / SQL `COPY` | `COPY` pour Bronze (rapide sur 135 k lignes), SQL pour Silver/Gold |
| Format du code | Notebooks / modules Python | Notebooks (cohérent avec l'exercice précédent) |
| Indicateurs Gold | Imposés par la formation / proposés | À confirmer |
