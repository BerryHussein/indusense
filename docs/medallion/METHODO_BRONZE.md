# Méthodologie — Ingestion Bronze (PostgreSQL)

_Projet `indusense` — 26/11/2026_

## 1. Énoncé

> Concevoir le premier maillon du pipeline à partir de la première production : ingérer les données brutes dans le
> bronze dataset (PostgreSQL, une table par fichier). Le bronze dataset contient l'ensemble des colonnes à l'identique
> des données sources ; pour chaque colonne, une colonne en plus déterminant le type de la colonne qui précède ;
> une colonne `hash` qui définit précisément l'empreinte des colonnes sources de la ligne.
> Anonymiser les données de l'opérateur (sha256 + salt).

## 2. Principes

| Principe | Application |
|----------|-------------|
| **Bronze = brut** | Aucune correction, aucun filtrage, aucun dédoublonnage : toutes les lignes sources sont chargées, valeurs en `TEXT` telles que lues. Les corrections sont le rôle de Silver (piloté par les data contracts). |
| **Continuité avec la 1re production** | Les types viennent des **fiches d'identité** (`artifacts/ingestion/identities/`) produites par `IA_Ident_files.ipynb`. Pas de fiche → pas d'ingestion. |
| **Traçabilité** | Chaque ligne porte sa source, son numéro de ligne, son lot (`_batch_id`) et sa date d'ingestion ; chaque exécution est journalisée dans `bronze._ingestion_log` et dans un rapport Markdown. |
| **Respect des données personnelles** | Les données opérateur sont pseudonymisées **avant** d'entrer en base : aucune valeur en clair dans PostgreSQL. |
| **Rejouable** | Une exécution recrée les tables (`DROP` + `CREATE` + `COPY`) : relancer donne le même résultat (mêmes lignes, mêmes `hash`). |
| **Aucun secret dans le code** | Identifiants et sel lus dans l'environnement (`../tools/dock.env` ou `.env` local). |

## 3. Périmètre : sources → tables

| Source | Table(s) Bronze | Remarque |
|--------|-----------------|----------|
| `datas/releves_incidents.csv` | `bronze.releves_incidents` | contient les données opérateur |
| `datas/telemetry.csv` | `bronze.telemetry` | |
| `datas/machine.sql.txt` | `bronze.machine`, `bronze.maintenance` | le script contient 2 tables → une table Bronze par table source |

## 4. Structure d'une table Bronze

Pour une source de colonnes `c1, c2, …, cn` :

```
c1, c1_type, c2, c2_type, …, cn, cn_type, hash, _source_file, _source_line, _batch_id, _ingested_at
```

| Colonne | Type PG | Contenu |
|---------|---------|---------|
| `<col>` | `TEXT` | Valeur source à l'identique (vide / `NULL` SQL → `NULL`) ; pseudonymisée pour les colonnes opérateur |
| `<col>_type` | `TEXT` | Type de la colonne précédente, **issu de la fiche d'identité** : `IDENTITY`, `BOOLEAN`, `DATETIME`, `DATE`, `TIME`, `INTEGER`, `FLOAT`, `CATEGORY`, `TEXT`, `NO DATA` ; `SHA256` pour une colonne pseudonymisée |
| `hash` | `CHAR(64)` | Empreinte SHA-256 de la ligne (voir §6) |
| `_source_file` | `TEXT` | Chemin relatif du fichier source |
| `_source_line` | `INTEGER` | N° de ligne dans le CSV (en-tête = 1) ou n° d'enregistrement dans les `INSERT` SQL |
| `_batch_id` | `TEXT` | Identifiant de l'exécution (`AAAAMMJJ_HHMMSS`) |
| `_ingested_at` | `TIMESTAMPTZ` | Horodatage du chargement |

Les colonnes techniques sont préfixées par `_` pour ne jamais être confondues avec les colonnes sources.
Les colonnes SQL déclarées mais jamais alimentées (`is_active`, `created_at`, `updated_at`) sont conservées
(valeur `NULL`, type `NO DATA`) : le schéma source est reproduit à l'identique.

## 5. Anonymisation des données opérateur

- Colonnes concernées : `releves_incidents.operator_name` et `releves_incidents.operator_badge`
  (le badge identifie une personne au même titre que le nom). Les commentaires ont été vérifiés : aucun nom.
- Fonction : `sha256(sel + valeur)` en hexadécimal (64 caractères), encodage UTF-8.
- Sel : variable `ANONYMISATION_SALT` (jamais écrite dans le code, jamais affichée, jamais stockée en base).
  Sans sel, l'ingestion s'arrête.
- Propriétés : **déterministe** (un même opérateur a toujours le même pseudonyme → les analyses par opérateur restent
  possibles), **non réversible** sans le sel (on ne peut pas retrouver le nom en testant une liste de noms).
- Il s'agit d'une **pseudonymisation** au sens du RGPD : le sel doit être protégé comme un secret.

## 6. Empreinte de ligne (`hash`)

- `hash = sha256(json([c1, c2, …, cn]))` : valeurs des **colonnes sources** dans l'ordre du fichier, sérialisées en
  JSON compact (`null` pour une valeur absente, UTF-8, sans échappement des accents). Le JSON évite toute ambiguïté
  de séparateur (`"a;b", "c"` ≠ `"a", "b;c"`) et distingue valeur vide et absente.
- Calculée **après** anonymisation : les colonnes opérateur entrent dans l'empreinte sous leur pseudonyme.
  L'empreinte reste exacte (un changement de nom change le pseudonyme, donc le `hash`) sans qu'elle puisse servir
  à retrouver un nom en clair (sinon, avec les autres colonnes en clair, il suffirait de tester les 15 noms connus).
- Les colonnes `_type` et techniques n'entrent pas dans l'empreinte : deux chargements d'une même ligne
  donnent le même `hash`.
- Usages : détection des doublons exacts, détection des lignes modifiées entre deux livraisons, clé de jointure
  Bronze → Silver.

## 7. Déroulé (notebook `IA_Bronze.ipynb`)

| Étape | Action | Contrôle |
|-------|--------|----------|
| 1 | Configuration : sources, connexion, sel, `batch_id` | connexion OK, sel présent |
| 2 | Lecture des types dans les dernières fiches d'identité | une fiche par source, toutes les colonnes typées |
| 3 | Lecture des sources en texte brut | nb lignes = `Rows Number` de la fiche |
| 4 | Anonymisation des colonnes opérateur | plus aucune valeur en clair |
| 5 | Construction des tables (colonnes + `_type` + `hash` + techniques) | ordre des colonnes, `hash` non vide |
| 6 | Chargement PostgreSQL (`DROP` / `CREATE` / `COPY`) + `bronze._ingestion_log` | nb lignes en base = nb lignes lues |
| 7 | Contrôles post-chargement | volumétrie, unicité des `hash` (doublons signalés, pas supprimés), absence de noms en clair |
| 8 | Rapport `artifacts/bronze/<AAAA-MM-JJ>/rapport_HHMMSS.md` | — |

## 8. Prérequis et environnement

1. Docker Desktop lancé, puis dans `../tools` : `docker compose --env-file dock.env up -d db admin`
   (ne jamais utiliser *Images → Run* dans Docker Desktop : le conteneur démarre sans les variables du compose).
2. Schémas créés : `uv run python -m indusense.db`.
3. Fiches d'identité à jour : exécuter `IA_Ident_files.ipynb`.

| Service | Depuis le PC (Python, notebook) | Depuis pgAdmin (réseau Docker) |
|---------|---------------------------------|--------------------------------|
| PostgreSQL 15.1 | `127.0.0.1:5434` | hôte `db`, port `5432` |
| pgAdmin 6.15 | http://localhost:8081 (`GUI_EMAIL` / `GUI_PASSWORD`) | — |

Enregistrement du serveur dans pgAdmin (une seule fois) : **Servers → Register → Server…** ; Name `indusense` ;
Connection : Host `db`, Port `5432`, Maintenance database `indusense_db`, Username `indusense_user`,
Password = `DB_PASSWORD` de `dock.env`. Tables : `indusense_db → Schemas → bronze → Tables`.

## 9. Vérifier le résultat

```sql
SELECT batch_id, table_name, rows_read, rows_loaded FROM bronze._ingestion_log ORDER BY started_at DESC;
SELECT incident_id, incident_id_type, operator_name, operator_name_type, hash FROM bronze.releves_incidents LIMIT 5;
SELECT count(*), count(DISTINCT hash) FROM bronze.telemetry;
```
