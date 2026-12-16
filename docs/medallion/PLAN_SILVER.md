# Plan d'action — Silver

_Projet `indusense` — 27/11/2026 — branche `feature/silver`_

Référence méthodologique : guide du formateur `../14_bronze_vers_silver_guide_stagiaires-didactique.md`
(exemple de stratégie, adapté ici aux données InduSense).

## Objectif

Répondre pour chaque ligne à la question : **« que pouvons-nous utiliser et avec quelles réserves ? »**,
en pouvant justifier chaque transformation.

- Rien n'est supprimé silencieusement : toute ligne non retenue a un **motif** dans un registre.
- Le Bronze n'est jamais modifié ; chaque ligne Silver garde son lien vers le Bronze (`hash`, `_source_line`, `_batch_id`).
- Une valeur atypique est **signalée**, jamais effacée sur un simple score statistique.
- Une absence expliquée vaut mieux qu'une valeur inventée : pas d'imputation par défaut.

Le rapport final doit répondre aux 5 questions du guide : *Qu'avons-nous reçu ? Qu'avons-nous compris ?
Qu'avons-nous changé ? Que faut-il demander au métier ? Peut-on repartir de la source ?*

## Phase 0 — Cadrage

- [x] Branche `feature/silver` (créée depuis `feature/bronze`)
- [x] Dépendances : `matplotlib` 3.11, `seaborn` 0.13, `scipy` 1.18, `scikit-learn` 1.9 (LOF) — testées sous Python 3.15
- [x] Organisation des fichiers, séparée du Bronze (+ `src/indusense/reception.py` pour la phase 1) :

| Rôle | Fichier |
|------|---------|
| Méthodologie | `docs/medallion/METHODO_SILVER.md` |
| Registre des choix (colonne « Avis ») | `docs/medallion/CHOIX_SILVER.md` |
| Module | `src/indusense/silver.py` |
| Notebook | `IA_Silver.ipynb` |
| Tests | `tests/test_silver.py` |
| Rapport + graphiques | `artifacts/silver/<AAAA-MM-JJ>/` |

## Phase 1 — Sortie du Bronze : « qu'avons-nous reçu ? »

Les 4 artefacts demandés par le guide avant de commencer :

- [x] **Manifeste de lot** : `batch_id`, fichiers, lignes attendues / reçues, colonnes, version et périmètre du `hash`
      (depuis `bronze._ingestion_log`)
- [x] **Portrait du Bronze** : manquants par colonne / machine / période (comptes **et** proportions), `hash` répétés
      (dans et entre lots), formats rencontrés (virgule / point, dates), identifiants inhabituels ;
      **indice de complétude par ligne** (absent de notre Bronze : calculé ici, sans modifier le Bronze)
- [x] **Registre des questions au métier** (`docs/medallion/QUESTIONS_METIER.md`, Q01 à Q09) : unités, cadence, fuseau horaire, signification des absences,
      3 avertissements des contrats (badge / plusieurs noms, doublons `telemetry`, production > capacité)
- [x] **Bilan de réception** : attendu vs reçu, fichiers / colonnes manquants ou inattendus, décision go / no-go

> **Résultat phase 1 (27/11)** : **GO SILVER AVEC RÉSERVES** — `IA_Silver.ipynb` (partie 1),
> rapport `artifacts/silver/2026-11-27/reception_164147.md`. Constats majeurs : vides stockés `'nan'` en Bronze,
> 1 340 conflits `telemetry` (aucune copie stricte), saturations de capteur probables, production > capacité
> uniforme (27 %), hash Bronze calculé avec `NaN`.

## Phase 2 — Dictionnaire Silver

- [x] Construit à partir des data contracts (`contracts/*.yaml`) : sens, type cible, unité (°C, bar, V, tr/min, pièces),
      textes d'absence, valeurs acceptables
- [x] Clé métier de chaque table (ex. `telemetry` : `(machine_id, timestamp)`)
- [x] Questions ouvertes datées ; aucune règle inconnue remplacée par une supposition silencieuse

> **Résultat phase 2 (27/11)** : `dictionary/silver.yaml` v1.0.0 (41 colonnes, 4 tables, 5 colonnes exclues
> avec motif), documentation générée `docs/medallion/DICTIONNAIRE_SILVER.md`, 48 / 48 contrôles de cohérence OK.

## Phase 3 — Les 6 gestes, une preuve pour chacun

| # | Geste | Travail | Preuve |
|---|-------|---------|--------|
| 1 | **Convertir** | Typage selon le contrat (dates `DD/MM/YYYY`, décimales, 0/1 → booléen) ; un échec → valeur vide + texte d'origine + motif (jamais 0) ; lien vers le Bronze conservé | Conversions réussies / échouées par colonne et par lot, avec exemples |
| 2 | **Harmoniser** | Noms et codes cohérents (`machine_id` ↔ `machine_code`) ; instant de mesure ≠ instant d'ingestion | Dictionnaire Silver (colonne source → colonne Silver, formule, version) |
| 3 | **Copies / conflits** | Même `hash` → copie exacte écartée et tracée ; même clé + contenu différent → **conflit en quarantaine** (pas de « dernière ligne » arbitraire) | `silver._copies`, `silver._conflicts`, comptes par lot |
| 4 | **Qualifier** | Règles des contrats (`error` → quarantaine, `warning` → drapeau) ; détection des valeurs atypiques (ci-dessous) | `silver._anomalies` (ligne, règle / méthode, score, motif) |
| 5 | **Manquants** | Pas d'imputation par défaut ; indicateur `was_missing` ; absence expliquée | Registre d'imputation (vide sauf décision) |
| 6 | **Contrôler, publier** | Rapprochement Bronze → Silver **par lot et par statut** (retenue / copie / quarantaine / conflit), catégories mutuellement exclusives | Rapport qualité + bilan de rapprochement |

### Détection des valeurs atypiques (geste 4)

Ordre conseillé par le guide : règle métier → graphique → statistique. Comparaisons **par groupe comparable**
(par machine, puis par modèle de machine).

| Méthode | Principe | Usage |
|---------|----------|-------|
| Règles métier | Bornes physiques des contrats, `pieces_produced` ≤ capacité horaire | Erreur certaine ou drapeau |
| Médiane / MAD | Score robuste `0,6745 × (x − médiane) / MAD` | Écart à la médiane, peu sensible aux pics |
| Boîte à moustaches (IQR) | Hors de `[Q1 − 1,5 IQR ; Q3 + 1,5 IQR]` | Repérage visuel |
| Local Outlier Factor | Densité d'un point comparée à ses voisins sur plusieurs mesures (température, pression, tension, rotation, pièces) | Combinaisons rares |
| Contexte | Rapprochement avec incidents et maintenances | Un pic avant une panne peut être l'information utile |

Résultat : une **liste de candidats** (drapeaux + scores), jamais une suppression automatique.

> **Résultat phase 3 (27/11)** — statut **OK**, rapport `artifacts/silver/2026-11-27/silver_170332.md` :
> 132 940 lignes de télémétrie retenues, 2 686 en conflit (Q03), 0 copie, 0 quarantaine, 0 échec de conversion ;
> 7 260 lignes signalées comme atypiques (aucune supprimée), suivies d'un incident dans 64 à 100 % des cas
> (16,8 % en moyenne) ; tables `silver.*` et registres créés (la phase 5 est en grande partie réalisée).

## Phase 4 — Graphiques (`artifacts/silver/<date>/figures/`)

- [x] Manquants par colonne, machine et période ; distribution de l'indice de complétude (phase 1, figures 01 à 03)
- [x] Courbes température / pression / rotation par machine dans le temps, avec incidents et maintenances (09, 10)
- [x] Histogrammes et boîtes à moustaches par machine et par modèle (11, 12)
- [x] Valeurs atypiques : comparaison MAD / LOF (13)
- [x] Matrice de corrélation (Pearson et Spearman) avec nombre de couples présents (14)
- [x] Avant / après conversion et dédoublonnage (15, 16)

> **Résultat phase 4 (27/11)** : rapport `artifacts/silver/2026-11-27/graphiques_171145.md`. Les valeurs atypiques
> accompagnent les dérives qui précèdent les incidents ; Silver ≈ Bronze (quantiles à ±0,03) ; conflits = écarts
> infimes (doubles transmissions probables, Q03) ; capacité ≈ 73ᵉ percentile de la production (Q05).

## Phase 5 — Tables PostgreSQL (schéma `silver`)

| Table | Contenu |
|-------|---------|
| `telemetry`, `releves_incidents`, `machine`, `maintenance` | Données typées + lien Bronze + drapeaux qualité ✅ |
| `_quarantine` | Lignes non retenues (règle bloquante), avec motif ✅ |
| `_copies` | Copies exactes : ligne conservée ↔ lignes écartées ✅ |
| `_conflicts` | Même clé, contenu différent : en attente de décision ✅ |
| `_anomalies` | Valeurs signalées (règle / méthode, score, motif) ✅ |
| `_transformations` | Journal des transformations (règle, colonne, version, nb lignes) ✅ |
| `_run_log` | Exécutions (lot, version du contrat et du traitement, volumes) ✅ |
| `_conversion_failures` | Échecs de conversion (valeur d'origine, motif) ✅ — ajoutée |

> **Résultat phase 5** : tables et registres créés et alimentés en phase 3 (`silver_170332.md`) ; Q03 laissée en
> l'état (27/11) : les conflits restent dans `silver._conflicts`.

## Phase 6 — Documentation et sauvegarde

- [x] `docs/medallion/METHODO_SILVER.md` (réponses aux 5 questions), `docs/medallion/CHOIX_SILVER.md` (48 choix), rapports qualité
- [x] Tests `tests/test_reception.py`, `test_dictionary.py`, `test_silver.py`, `test_visuals.py` (27 au total avec Bronze)
- [x] Journal de bord + commit sur `feature/silver` (push avec accord)
- [x] Skill `ingestion-silver` (`.claude/skills/ingestion-silver/SKILL.md`)

## Révision du 30/11 — réponses du formateur (rôle client)

Formulaire [`FORMULAIRE_SILVER.md`](FORMULAIRE_SILVER.md), réponses reportées dans
[`QUESTIONS_METIER.md`](QUESTIONS_METIER.md) et [`CHOIX_SILVER.md`](CHOIX_SILVER.md) (choix 49 à 52).

- [x] Q03 : doubles transmissions → règle `duplicate_rule: keep_first` (dictionnaire 1.1.0) : 1re ligne gardée,
      1 346 lignes tracées dans `silver._copies`, `silver._conflicts` vide
- [x] Q05 : capacité = cadence nominale → règle retirée de `contracts/telemetry.yaml` (1.1.0)
- [x] Q07 : horodatages telemetry et incidents en UTC (`TIMESTAMPTZ`)
- [x] Q08 : unités et sens confirmés dans le dictionnaire
- [x] C5 : `is_active`, `created_at`, `updated_at` repris `NULL` (contrat `machine` 1.1.0)
- [x] Silver régénéré : exécution `20261130_160807`, statut **OK** — telemetry 134 280 retenues / 1 346 copies /
      0 conflit / 0 quarantaine ; 7 233 heures atypiques ; rapports `artifacts/silver/2026-11-30/`
- [x] Tests : 29 OK (2 nouveaux : règle Q03, UTC et booléen texte)

## Décisions — propositions par défaut (validées le 30/11)

| Sujet | Proposition par défaut |
|-------|------------------------|
| Les 3 avertissements des contrats | Drapeau, ligne conservée ; doublons `telemetry` de contenu différent → conflits — **30/11** : doublons = doubles transmissions (1re ligne gardée), règle de capacité retirée |
| Seuils valeurs atypiques | MAD > 3,5 ; IQR × 1,5 ; LOF `n_neighbors = 20` |
| Niveau de comparaison | Par machine (+ par modèle) |
| Manquants | Aucune imputation |
| Fuseau horaire | Heure locale sans fuseau ; question au métier — **30/11** : UTC |
| Moteur de transformation | Python (pandas) : outliers et graphiques y sont ; résultats chargés dans PostgreSQL |
