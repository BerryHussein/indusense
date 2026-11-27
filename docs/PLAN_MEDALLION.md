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

## Étape 3 — Silver (nettoyé et typé)

> **Plan détaillé : [`PLAN_SILVER.md`](PLAN_SILVER.md)** (27/11, d'après le guide du formateur) — il remplace les
> points ci-dessous : `silver._rejects` devient `_quarantine` / `_copies` / `_conflicts` / `_anomalies`,
> les doublons ne sont plus supprimés mais tracés, et la détection des valeurs atypiques (MAD, IQR, LOF) et les
> graphiques sont ajoutés.

- [ ] Typage et contrôles **dérivés des data contracts** (`type`, `required`, `pattern`, `enum`, bornes,
      `references`, règles de qualité) : une ligne qui viole une règle `error` part dans `silver._rejects`
      avec le nom de la règle comme motif ; une règle `warning` est tracée dans le rapport sans rejet
- [ ] Typage : dates `JJ/MM/AAAA` → `date`, `JJ/MM/AAAA HH:MM` → `timestamp`,
      FLOAT → `numeric`, 0/1 → `boolean`, INTEGER → `integer`
- [ ] Nettoyage : `trim`, chaînes vides → `NULL`, harmonisation des libellés
- [ ] Dédoublonnage (ex. : `telemetry` contient des lignes en double pour un même `machine_id` + `timestamp`)
- [ ] Contrôles qualité :
  - clés primaires (`incident_id`, `machine_code`, `maintenance_id`, `(machine_id, timestamp)`)
  - clés étrangères : `incident.machine_id`, `telemetry.machine_id`, `maintenance.machine_code` → `machine.machine_code`
  - `maintenance.related_incident_id` → `incident.incident_id`
  - règles métier : sévérité dans une plage, valeurs de mesure plausibles, `pieces_produced` ≤ capacité horaire
- [ ] Lignes rejetées → `silver._rejects` (table source, ligne brute, motif)

## Étape 4 — Gold (métier)

Propositions d'indicateurs (à valider avec la formation) :

- [ ] `gold.incidents_par_machine_mois` : nombre d'incidents, sévérité moyenne, répartition par type
- [ ] `gold.telemetry_journaliere` : moyennes / min / max par machine et par jour, pièces produites
- [ ] `gold.taux_utilisation` : pièces produites vs `max_daily_capacity`
- [ ] `gold.maintenance_synthese` : durée cumulée, proactif vs réactif, temps moyen entre pannes (MTBF)
- [ ] (optionnel) modèle en étoile : `dim_machine`, `dim_date`, `fact_incident`, `fact_telemetry`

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
