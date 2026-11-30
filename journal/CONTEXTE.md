# Contexte du projet indusense

_Dernière mise à jour : 2026-11-27_

## Objectif

TP de formation IA : construire un pipeline de données sur les fichiers de `datas/` (incidents, télémétrie,
référentiel machines/maintenance).

1. **Identification** (20/11) : `IA_Ident_files.ipynb` génère une fiche d'identité Markdown par fichier
   dans `artifacts/ingestion/identities/<AAAA-MM-JJ>/<nom>_HHMMSS.md`.
2. **Data contracts** (26/11) : `contracts/*.yaml` définissent ce que chaque source doit contenir ;
   `IA_Contracts.ipynb` / `src/indusense/contracts.py` les contrôlent.
3. **Médaillon** (en cours) : PostgreSQL sous Docker, couches `bronze` ✅ → `silver` ✅ → `gold`.

## État actuel

- Identification : fonctionnelle (3 sources, 4 tables).
- Data contracts : 3 contrats, validateur, notebook, rapports `artifacts/contracts/`, tests. Résultat : aucun contrat
  non conforme, 3 warnings (badge partagé par 2 noms, doublons télémétrie, pièces > capacité horaire).
- Docker : PostgreSQL 15.1 + pgAdmin démarrés depuis `../tools`. Schémas `bronze`, `silver`, `gold` créés.
- **Bronze terminé** : `IA_Bronze.ipynb` + `src/indusense/bronze.py`, méthodologie `docs/METHODO_BRONZE.md`.
  Tables `bronze.releves_incidents` (1 245), `bronze.telemetry` (135 626), `bronze.machine` (15),
  `bronze.maintenance` (115), journal `bronze._ingestion_log`, rapport `artifacts/bronze/`.
- **Silver terminé** (27/11) : `IA_Silver.ipynb` (réception, dictionnaire, 6 gestes, graphiques), modules
  `reception.py`, `dictionary.py`, `silver.py`, `visuals.py`, dictionnaire `dictionary/silver.yaml`, méthodologie
  `docs/METHODO_SILVER.md`, choix `docs/CHOIX_SILVER.md` (48), questions `docs/QUESTIONS_METIER.md` (Q01–Q11).
  Tables `silver.telemetry` (134 280), `silver.releves_incidents` (1 245), `silver.machine` (15),
  `silver.maintenance` (115) + registres `silver._*` ; 1 346 doubles transmissions écartées (Q03, 1re ligne gardée),
  7 233 heures atypiques signalées.
- **30/11** : réponses du formateur (rôle client) au formulaire Silver reportées et appliquées : dictionnaire 1.1.0,
  contrats `machine` / `telemetry` 1.1.0 (règle de capacité retirée, Q05), horodatages en UTC (Q07), C5 colonnes
  reprises `NULL`. Silver régénéré (`20261130_160807`). Plan Gold : `docs/PLAN_GOLD.md` (cible = maintenances
  réactives, D5 ; 25 événements seulement).
- Tests : 27 OK (`uv run pytest`).
- Git : `feature/bronze` poussée ; `feature/silver` (créée depuis `feature/bronze`) commitée, non poussée.

## Règles et décisions en vigueur

- `datas/` n'est **pas versionné** (noms et badges opérateurs) ; aucun nom ni badge réel dans les fichiers versionnés. Les colonnes personnelles sont marquées `pii: true` dans les contrats et masquées dans les rapports.
- Fiches d'identité : voir skill `identification-fichiers-sources` (étapes 1 à 5, types IDENTITY, BOOLEAN, DATETIME,
  DATE, TIME, INTEGER, FLOAT, CATEGORY, TEXT, NO DATA ; ASCII déclaré UTF-8 ; même HHMMSS par exécution).
- Data contracts : Data Contract Specification 1.1.0 ; règles `error` (bloquant → rejet en Silver) / `warning`
  (tracé) ; bornes métier plausibles. Ne rien assouplir sans accord de l'utilisateur.
- Bronze :
  - une table par table source ; colonnes sources à l'identique en `TEXT`, chacune suivie de `<col>_type`
    (type de la fiche d'identité, `SHA256` si pseudonymisée) ; puis `hash`, `_source_file`, `_source_line`,
    `_batch_id`, `_ingested_at` ;
  - `operator_name` et `operator_badge` pseudonymisés : `sha256(ANONYMISATION_SALT + valeur)` ;
  - `hash = sha256(json([valeurs sources après anonymisation]))` ;
  - Bronze = brut, aucun filtrage ; rechargement complet rejouable.
- Aucun secret dans le code, les notebooks ni le journal (identifiants et sel lus dans `../tools/dock.env`).
- Décision du 26/11 : **ne rien corriger pour l'instant** dans les contrats ni dans la fiche d'identité.
- Silver (27/11) : Bronze laissé en l'état malgré `'nan'` / hash NaN (Q01, Q09) ; conflits Q03 en statu quo
  (résolus le 30/11 : doubles transmissions, 1re ligne gardée) ;
  statuts exclusifs retenue / copie / conflit / quarantaine ; valeurs atypiques = drapeaux (saturation, MAD 3,5,
  IQR 1,5, LOF 20 / 1,5, par machine) ; aucune imputation ; règles dans `dictionary/silver.yaml` + contrats.
- Le guide du formateur pour le Silver est `../14_bronze_vers_silver_guide_stagiaires-didactique.md`.

## Environnement

- Windows, VS Code, projet uv, Python 3.15. Kernel : `.venv\Scripts\python.exe`.
- Dépendances : pandas, sqlglot, pyyaml, sqlalchemy, psycopg[binary], python-dotenv, matplotlib, seaborn, scipy,
  scikit-learn (+ ipykernel, pytest en dev).
- Docker Desktop ; infra de la formation dans `C:\hber\6 - Formation\IA\TP\tools` (`docker-compose.yml`, `dock.env`) :
  `docker compose --env-file dock.env up -d db admin`.
- PostgreSQL : `127.0.0.1:5434`, base `indusense_db`, utilisateur `indusense_user`.
  pgAdmin : http://localhost:8081 (hôte `db`, port 5432 pour enregistrer le serveur).
- Dépôt : https://github.com/BerryHussein/indusense (branche `main` + `feature/bronze`).

## Problèmes rencontrés et solutions

- Notebook pas à jour dans VS Code → `File: Revert File`.
- pandas introuvable → mauvais kernel / `.venv\.venv` imbriqué.
- « not a git repository » → `cd` dans le projet, `git init` ou `safe.directory`.
- Fichiers absents de Source Control → `Developer: Reload Window`, ouvrir le dossier `indusense`.
- Docker « cannot connect to the Docker API » → lancer Docker Desktop.
- Variables du compose non lues → le fichier s'appelle `dock.env` : `--env-file dock.env`.
- Port 5432 occupé par un PostgreSQL local → base exposée sur 5434.
- `datas/` disparu après un changement de branche (fichiers retirés de Git) → restaurer avec `git show <commit>:datas/…`
  puis rétablir les fins de ligne CRLF (comparer le SHA-256 avec `bronze._ingestion_log`).
- Heredoc Bash contenant des apostrophes qui échoue → écrire le script dans un fichier puis l'exécuter.

## Prochaines étapes

- Pousser `feature/silver` et ouvrir des Pull Requests vers `main` (avec accord).
- Relire `docs/CHOIX_BRONZE.md` et `docs/CHOIX_SILVER.md` (colonne Avis) ; valider avec le formateur.
- Obtenir les réponses aux questions ouvertes (Q02–Q08, Q10, Q11), notamment Q03 (conflits) et Q05 (capacité).
- Corriger le bug de la fiche d'identité (`maintenance_at` max) quand l'utilisateur le décidera.
- Étape Gold : indicateurs métier à définir (fenêtres de mesures avant incident, labels de panne).

## Index du journal

- [2026-11-20](2026-11-20.md) — création du notebook d'identification (CSV + SQL), README, Git, journal de bord, skill d'automatisation.
- [2026-11-26](2026-11-26.md) — plan médaillon, data contracts, Docker/PostgreSQL, ingestion Bronze (méthodologie, notebook, anonymisation, hash).
- [2026-11-27](2026-11-27.md) — choix Bronze, retrait des données personnelles, Silver complet (plan, réception, dictionnaire, 6 gestes, graphiques, méthodologie, skill ingestion-silver).
