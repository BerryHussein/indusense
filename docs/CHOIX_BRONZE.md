# Choix réalisés lors de la création du Bronze

_Projet `indusense` — 27/11/2026 — document d'analyse, à relire et valider_

Ce document liste **chaque choix** fait lors de l'implémentation de la couche Bronze (`IA_Bronze.ipynb`,
`src/indusense/bronze.py`), en distinguant ce qui était **imposé par l'énoncé** de ce qui a été **interprété ou
ajouté**. Pour chaque choix : la décision, les alternatives écartées, la justification, l'impact et l'endroit du code.

Colonne **Statut** : `Imposé` (énoncé) · `Interprété` (l'énoncé est ambigu, un sens a été choisi) ·
`Ajouté` (hors énoncé, bonne pratique) · `Technique` (détail d'implémentation).
La colonne **Avis** est laissée vide pour ton analyse (✅ d'accord / ❌ à changer / ❓ à discuter).

---

## Vue d'ensemble

| # | Thème | Choix | Statut | Avis |
|---|-------|-------|--------|------|
| 1 | Périmètre | Une table Bronze par **table source** (4 tables pour 3 fichiers) | Interprété | |
| 2 | Stockage | Toutes les colonnes sources en `TEXT`, valeurs telles que lues | Interprété | |
| 3 | Valeurs vides | Vide (CSV) et `NULL` (SQL) → `NULL` | Interprété | |
| 4 | Colonnes SQL non alimentées | Conservées (`NULL`, type `NO DATA`) | Interprété | |
| 5 | Colonne `<col>_type` | Type **de la colonne** (fiche d'identité), répété sur chaque ligne | Interprété | |
| 6 | Source des types | Dernière fiche d'identité, pas de ré-inférence | Interprété | |
| 7 | Nommage | Suffixe `_type`, placé juste après la colonne | Interprété | |
| 8 | Colonnes anonymisées | `operator_name` **et** `operator_badge` | Interprété | |
| 9 | Fonction d'anonymisation | `sha256(sel + valeur)`, hexadécimal, déterministe | Imposé / Interprété | |
| 10 | Sel | `ANONYMISATION_SALT` de `dock.env`, ≥ 16 caractères | Interprété | |
| 11 | Type d'une colonne anonymisée | `SHA256` au lieu du type d'origine | Interprété | |
| 12 | Contenu du `hash` | Colonnes sources uniquement (ni `_type`, ni colonnes techniques) | Interprété | |
| 13 | Moment du `hash` | **Après** anonymisation | Interprété | |
| 14 | Sérialisation du `hash` | JSON compact de la liste des valeurs | Technique | |
| 15 | Colonnes techniques | `_source_file`, `_source_line`, `_batch_id`, `_ingested_at` | Ajouté | |
| 16 | Journal d'ingestion | Table `bronze._ingestion_log` | Ajouté | |
| 17 | Rechargement | `DROP` + `CREATE` + `COPY` à chaque exécution (pas d'historique) | Interprété | |
| 18 | Doublons | Aucun dédoublonnage ; doublons exacts signalés en `WARN` | Interprété | |
| 19 | Contraintes | Aucune clé primaire / étrangère en Bronze | Interprété | |
| 20 | Lecture du SQL | Analyse des `INSERT` (sqlglot), le script n'est pas exécuté | Technique | |
| 21 | Chargement | `COPY FROM STDIN` en une transaction par table | Technique | |
| 22 | Contrôles | 6 contrôles post-chargement + rapport Markdown | Ajouté | |
| 23 | Secrets | Identifiants et sel lus dans `../tools/dock.env` | Ajouté | |
| 24 | Organisation du code | Logique dans un module, notebook séparé qui orchestre | Interprété | |

---

## 1. Périmètre et structure

### 1. Une table Bronze par table source — `Interprété`

- **Énoncé** : « une table par fichier ».
- **Choix** : `machine.sql.txt` contient deux tables (`machine`, `maintenance`) → deux tables Bronze.
  Résultat : `bronze.releves_incidents`, `bronze.telemetry`, `bronze.machine`, `bronze.maintenance`.
- **Alternatives écartées** :
  - une seule table `bronze.machine` mélangeant les deux structures (colonnes différentes, peu exploitable) ;
  - stocker le script SQL brut dans une table (texte non requêtable).
- **Justification** : un fichier SQL est un conteneur de tables ; la « table » est l'unité de donnée, comme un CSV.
- **Impact** : 4 tables au lieu de 3 ; `_source_file` vaut `datas/machine.sql.txt` pour les deux.
- **Code** : `bronze.read_sources()`.

### 2. Toutes les colonnes en `TEXT` — `Interprété`

- **Énoncé** : « l'ensemble des colonnes à l'identique des données sources ».
- **Choix** : chaque valeur est stockée **exactement comme écrite dans le fichier** (`"01/06/2025"`, `"46.348"`,
  `"1"`), dans une colonne `TEXT`. Aucune conversion de date, de nombre ou de booléen.
- **Alternatives écartées** : typer les colonnes en base (`DATE`, `NUMERIC`…) dès le Bronze.
- **Justification** : « à l'identique » + Bronze = brut ; une conversion peut échouer ou perdre de l'information
  (format `JJ/MM/AAAA`, zéros, décimales). Le typage est le rôle de Silver. Le type est quand même documenté par `<col>_type`.
- **Impact** : les requêtes sur le Bronze doivent caster (`to_date(date, 'DD/MM/YYYY')`).

### 3. Vide et `NULL` → `NULL` — `Interprété`

- **Choix** : un champ vide du CSV (`;;`) et un `NULL` du script SQL deviennent `NULL` en base.
- **Alternative écartée** : garder la chaîne vide `''` pour le CSV.
- **Justification** : un CSV ne sait pas distinguer « vide » et « absent » ; `NULL` est la représentation standard
  en base et simplifie Silver. Les espaces ne sont pas supprimés (pas de `trim`).
- **Impact** : `telemetry` contient 2 847 valeurs `NULL` (température, pression, rotation manquantes).
- **Point d'attention** : c'est la seule « transformation » de valeur hors anonymisation.

### 4. Colonnes SQL jamais alimentées conservées — `Interprété`

- **Choix** : `is_active`, `created_at`, `updated_at` (déclarées dans `CREATE TABLE` mais absentes des `INSERT`)
  sont créées en Bronze, à `NULL`, avec le type `NO DATA` (repris de la fiche d'identité).
- **Alternative écartée** : ne garder que les colonnes présentes dans les `INSERT`.
- **Justification** : « l'ensemble des colonnes » ; le schéma source est reproduit à l'identique.
- **Remarque** : en exécutant réellement le script, PostgreSQL aurait rempli ces colonnes avec leurs valeurs
  par défaut (`TRUE`, `NOW()`) — voir choix 20.

---

## 2. Colonne `<col>_type`

### 5. Type de la colonne, répété sur chaque ligne — `Interprété` ⚠️ choix principal à valider

- **Énoncé** : « pour chaque colonne, une colonne en plus déterminant le type de la colonne qui précède ».
- **Choix** : `<col>_type` contient le **type de la colonne** tel qu'inféré dans la fiche d'identité
  (`IDENTITY`, `BOOLEAN`, `DATETIME`, `DATE`, `TIME`, `INTEGER`, `FLOAT`, `CATEGORY`, `TEXT`, `NO DATA`).
  La valeur est identique sur toutes les lignes d'une même table.
- **Alternative écartée** : un type **par valeur** (ligne par ligne), ex. `NULL` quand la valeur manque, `INTEGER`
  pour `"4"`, `TEXT` pour une valeur mal formée.
  - Avantage : détecterait les valeurs non conformes ligne à ligne.
  - Inconvénients : certains types n'ont pas de sens pour une valeur isolée (`IDENTITY`, `CATEGORY` sont des notions
    de colonne ; `"1"` est-il `BOOLEAN` ou `INTEGER` ?) ; doublerait la logique d'inférence ; ce contrôle ligne à
    ligne est déjà fait par les data contracts.
- **Justification** : lecture littérale de « le type de la colonne » ; continuité avec la première production.
- **Impact** : la colonne est redondante (même valeur partout) mais rend chaque ligne auto-descriptive.
- **Code** : `bronze.build()`.

### 6. Types lus dans la dernière fiche d'identité — `Interprété`

- **Choix** : les types ne sont pas recalculés ; ils sont lus dans la fiche Markdown la plus récente de chaque source
  (`artifacts/ingestion/identities/<date>/<nom>_HHMMSS.md`). Sans fiche, ou si une colonne n'y figure pas,
  l'ingestion s'arrête en erreur.
- **Alternatives écartées** :
  - ré-inférer les types dans le notebook Bronze (duplication du code de `IA_Ident_files.ipynb`) ;
  - exécuter `IA_Ident_files.ipynb` depuis le Bronze (effets de bord : nouvelles fiches à chaque ingestion).
- **Justification** : l'énoncé demande de partir de « votre première production » ; la fiche devient un contrat
  entre les deux étapes.
- **Risques** :
  - si les données changent sans relancer l'identification, les types peuvent être faux
    (contrôle partiel : volumétrie fiche = lignes lues) ;
  - lecture d'un format Markdown : un changement de format de fiche casse la lecture.
- **Code** : `bronze.latest_identity()`, `bronze.read_identity()`.

### 7. Nommage `<col>_type`, juste après la colonne — `Interprété`

- **Choix** : `date, date_type, time, time_type, …` (« la colonne qui précède »).
- **Effet de bord** : les colonnes sources `type_surchauffe`… donnent `type_surchauffe_type` (lisible mais redondant).
- **Alternative** : préfixe (`type_date`) — écarté car il entrerait en collision avec les colonnes `type_*` existantes.

---

## 3. Anonymisation

### 8. `operator_name` **et** `operator_badge` — `Interprété`

- **Énoncé** : « anonymiser les données de l'opérateur ».
- **Choix** : les deux colonnes sont pseudonymisées.
- **Justification** : le badge (`OP1002`) identifie une personne aussi sûrement que son nom (donnée personnelle
  indirecte au sens du RGPD).
- **Vérifié** : la colonne `comment` (46 valeurs distinctes) ne contient aucun nom.
- **Non anonymisé** : `shift` (équipe) et `date`/`time` — ils pourraient, combinés, aider à ré-identifier un
  opérateur (qui travaille de nuit tel jour). Jugé acceptable pour un Bronze interne.

### 9. `sha256(sel + valeur)` — `Imposé` (sha256 + salt) / `Interprété` (forme exacte)

- **Choix** : `sha256((sel + valeur).encode("utf-8")).hexdigest()` → 64 caractères hexadécimaux ; le sel est
  placé **avant** la valeur ; `NULL` reste `NULL`.
- **Alternatives écartées** :
  - `HMAC-SHA256(sel, valeur)` : plus robuste cryptographiquement, mais l'énoncé demande « sha256 + salt » ;
  - un sel **différent par ligne** : rendrait les pseudonymes non comparables (on ne pourrait plus compter les
    incidents par opérateur).
- **Propriétés** : déterministe (un opérateur = toujours le même pseudonyme) ; non réversible sans le sel.
- **Nature juridique** : c'est une **pseudonymisation**, pas une anonymisation au sens strict du RGPD : avec le sel,
  on peut retrouver qui est qui en hachant la liste des opérateurs.
- **Code** : `bronze.pseudonymize()`, `bronze.anonymize()`.

### 10. Sel lu dans `dock.env` — `Interprété`

- **Choix** : le sel est `ANONYMISATION_SALT` du fichier `../tools/dock.env` (déjà prévu par la formation) ;
  il doit faire au moins 16 caractères, sinon l'ingestion s'arrête. Il n'est jamais affiché ni stocké en base.
- **Point d'attention** : `dock.env` se déclare « versionné » et indique que ce sel est une valeur de
  **développement**. En production, le sel doit venir d'un coffre de secrets.
- **Conséquence** : changer le sel change **tous** les pseudonymes et donc tous les `hash` de `releves_incidents`.

### 11. Type `SHA256` pour une colonne anonymisée — `Interprété`

- **Choix** : `operator_name_type = 'SHA256'` (au lieu de `CATEGORY` dans la fiche) ; `operator_badge_type = 'SHA256'`
  (au lieu de `IDENTITY`).
- **Alternative écartée** : garder le type d'origine.
- **Justification** : `<col>_type` décrit ce que contient **réellement** la colonne Bronze ; et cela signale
  explicitement qu'elle est pseudonymisée.

---

## 4. Empreinte `hash`

### 12. Colonnes sources uniquement — `Interprété`

- **Énoncé** : « l'empreinte des colonnes sources de la ligne ».
- **Choix** : le `hash` porte sur les colonnes sources, dans l'ordre du fichier. Les colonnes `_type` et techniques
  (`_batch_id`, `_ingested_at`…) en sont exclues.
- **Justification** : une même ligne source donne le même `hash` d'une ingestion à l'autre → détection des lignes
  nouvelles, modifiées ou en double entre deux livraisons.

### 13. Calculé **après** anonymisation — `Interprété` ⚠️ choix à valider

- **Choix** : les colonnes opérateur entrent dans le `hash` sous leur pseudonyme, pas en clair.
- **Alternative écartée** : `hash` sur les valeurs **brutes** (avant anonymisation).
- **Justification (risque de ré-identification)** : toutes les autres colonnes sont en clair dans la table et il n'y a
  que 15 noms d'opérateurs. Avec un `hash` sur le brut, il suffirait de recalculer le `hash` d'une ligne en essayant
  chacun des 15 noms pour retrouver le nom en clair : l'anonymisation serait contournée.
- **Ce qui est conservé** : l'empreinte reste exacte — si un nom change dans la source, son pseudonyme change,
  donc le `hash` aussi.
- **Contrepartie** : le `hash` dépend du sel (choix 10).

### 14. Sérialisation JSON — `Technique`

- **Choix** : `hash = sha256(json.dumps([v1, v2, …, vn], ensure_ascii=False, separators=(",", ":")))`.
- **Alternative écartée** : concaténer avec un séparateur (`v1;v2;…`).
- **Justification** :
  - pas d'ambiguïté : `["a;b", "c"]` et `["a", "b;c"]` donnent des `hash` différents (avec `;` ils seraient égaux) ;
  - `null` (valeur absente) et `""` sont distingués ;
  - accents encodés en UTF-8, ordre des colonnes = ordre du fichier.
- **Reproduction en SQL** : possible mais délicate (il faut reproduire exactement le JSON) ; le recalcul se fait en Python.
- **Code** : `bronze.row_hash()`.

---

## 5. Traçabilité et chargement

### 15. Colonnes techniques `_*` — `Ajouté`

| Colonne | Contenu | Pourquoi |
|---------|---------|----------|
| `_source_file` | `datas/telemetry.csv` | savoir d'où vient la ligne |
| `_source_line` | n° de ligne dans le CSV (en-tête = 1, 1re donnée = 2) ; n° d'enregistrement pour le SQL (1, 2…) | retrouver la ligne dans le fichier |
| `_batch_id` | `AAAAMMJJ_HHMMSS` (heure locale) | relier la ligne à une exécution et à son rapport |
| `_ingested_at` | horodatage UTC | date de chargement |

- **Justification** : pratique standard de la couche Bronze (lignage). Le préfixe `_` les distingue des colonnes
  sources ; elles ne font pas partie du `hash`.
- **Point d'attention** : l'énoncé ne les demande pas ; elles sont faciles à retirer si le formateur veut le format strict.

### 16. Journal `bronze._ingestion_log` — `Ajouté`

- **Contenu** : une ligne par table et par exécution : `batch_id`, table, fichier, **empreinte SHA-256 du fichier**,
  lignes lues / chargées, colonnes anonymisées, début / fin.
- **Justification** : savoir quand et à partir de quelle version exacte d'un fichier une table a été chargée.
  C'est la seule table qui garde un historique.

### 17. Rechargement complet à chaque exécution — `Interprété`

- **Choix** : `DROP TABLE` + `CREATE TABLE` + `COPY` : la table ne contient que la dernière ingestion.
- **Alternatives écartées** :
  - **append** (ajouter chaque lot) : garde l'historique, mais duplique tout à chaque exécution du notebook ;
  - **append incrémental** sur le `hash` (n'ajouter que les lignes nouvelles) : plus proche d'un vrai pipeline,
    plus complexe.
- **Justification** : fichiers livrés en entier (pas de livraisons incrémentales) ; exécution rejouable sans effet
  de bord ; l'historique minimal est dans `_ingestion_log`.
- **Évolution possible** : passer en append sur `hash` quand de nouvelles livraisons arriveront.

### 18. Aucun dédoublonnage — `Interprété`

- **Choix** : toutes les lignes sont chargées. Les doublons **exacts** (même `hash`) sont signalés en `WARN` mais conservés.
- **Constat** : 0 doublon exact. Les 1 346 « doublons » de télémétrie détectés par les contrats ont la même machine et
  la même heure mais des **mesures différentes** : ce sont des lignes distinctes pour le Bronze, à traiter en Silver.

### 19. Aucune contrainte en base — `Interprété`

- **Choix** : pas de clé primaire, de clé étrangère ni de `CHECK` sur les tables Bronze ; seules `hash`, `<col>_type`
  et les colonnes techniques sont `NOT NULL`.
- **Justification** : une contrainte ferait **échouer** le chargement d'une donnée brute non conforme (ex. doublon
  d'`incident_id`), alors que le Bronze doit tout accepter. Les contrôles sont faits après coup (choix 22) et par les data contracts.
- **Impact** : pas d'index ; acceptable pour 137 000 lignes.

### 20. Script SQL analysé, pas exécuté — `Technique`

- **Choix** : `machine.sql.txt` est lu avec sqlglot : les `CREATE TABLE` donnent les colonnes, les `INSERT` les valeurs,
  converties en texte (même fonction que pour les data contracts : `contracts.read_sql_tables`).
- **Alternative écartée** : exécuter le script dans un schéma de travail puis copier en Bronze.
- **Justification** : même traitement que les CSV (valeurs texte « telles qu'écrites ») ; pas d'exécution de SQL
  externe (sécurité) ; pas de transformation faite par PostgreSQL (valeurs par défaut, conversions).
- **Conséquences** : `'2025-06-15 10:00:00+00'` reste ce texte (pas converti en fuseau local) ; `2.24` reste `"2.24"` ;
  les valeurs par défaut (`NOW()`, `TRUE`) ne sont pas appliquées (choix 4).

### 21. `COPY FROM STDIN`, une transaction par table — `Technique`

- **Choix** : chargement en masse avec `COPY` (psycopg 3) ; `DROP` / `CREATE` / `COPY` / journal dans la même
  transaction.
- **Justification** : rapide (135 626 lignes en quelques secondes, ~8 s pour tout le notebook) ; en cas d'erreur sur
  une table, elle revient à son état précédent.
- **Limite** : les tables sont chargées l'une après l'autre ; une erreur sur la 3e laisse les 2 premières déjà
  rechargées (pas de transaction globale).

---

## 6. Contrôles, sécurité, organisation

### 22. Contrôles post-chargement et rapport — `Ajouté`

| Contrôle | Résultat attendu | Sévérité si échec |
|----------|------------------|-------------------|
| Volumétrie = fiche d'identité | même nombre de lignes | KO |
| Volumétrie = lignes lues | même nombre de lignes | KO |
| `hash` renseigné | 0 vide | KO |
| `hash` unique | 0 doublon exact | WARN (conservé) |
| Colonnes = source + `_type` + techniques | ordre exact | KO |
| Colonnes anonymisées = sha256 | regex `^[0-9a-f]{64}$` | KO |
| Aucune valeur opérateur en clair en base | 0 trouvée | KO |

Rapport : `artifacts/bronze/<AAAA-MM-JJ>/rapport_HHMMSS.md` (même structure en étapes que les fiches d'identité).

- **Non contrôlé en Bronze** : les règles métier (types, plages, références) → rôle des data contracts et de Silver.

### 23. Secrets hors du code — `Ajouté`

- **Choix** : identifiants PostgreSQL et sel lus dans `../tools/dock.env` (ou un `.env` local non versionné, prioritaire) ;
  le mot de passe est masqué dans l'URL affichée ; le sel n'est jamais affiché (seulement sa longueur).
- **Vérifié avant commit** : aucune valeur secrète dans le dépôt.

### 24. Module + notebook séparé — `Interprété`

- **Demande** : un notebook dédié au Bronze, séparé de celui de l'identification.
- **Choix** : `IA_Bronze.ipynb` (8 étapes, explications en Markdown) appelle les fonctions de
  `src/indusense/bronze.py`, testées par `tests/test_bronze.py`.
- **Différence avec la 1re production** : `IA_Ident_files.ipynb` contient toute sa logique dans le notebook ;
  ici, la logique est dans un module pour être testée et réutilisée (Silver).
- **Alternative écartée** : tout le code dans le notebook (plus lisible d'un bloc, mais non testable).

---

## Questions à poser au formateur

1. `<col>_type` : type de la **colonne** (choix actuel) ou type de **chaque valeur** ? (choix 5)
2. `hash` : sur les valeurs **pseudonymisées** (choix actuel) ou **brutes** ? (choix 13)
3. Les colonnes techniques `_*` sont-elles acceptées en plus du format demandé ? (choix 15)
4. « Une table par fichier » : deux tables pour `machine.sql.txt`, c'est bien attendu ? (choix 1)
5. Vide → `NULL` : acceptable, ou faut-il garder la chaîne vide pour être strictement « à l'identique » ? (choix 3)
6. Rechargement complet ou historisation des lots en Bronze ? (choix 17)
7. Faut-il anonymiser aussi `shift` ou d'autres quasi-identifiants ? (choix 8)
