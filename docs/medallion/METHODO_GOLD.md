# Méthodologie — Gold (jeu de données parquet versionné avec DVC)

_Projet `indusense` — 07/12/2026 — branche `feature/gold`, version **gold-v1**._

Références : consigne de la formation (encodage, scaling, feature engineering, split, export parquet, versioning DVC),
document du formateur `../18_DVC_GOLD_PARQUET_VERSIONING_LOCAL.md`, plan [PLAN_GOLD.md](PLAN_GOLD.md), choix
[CHOIX_GOLD.md](CHOIX_GOLD.md), versions [GOLD_VERSIONS.md](GOLD_VERSIONS.md), dictionnaire
[DICTIONNAIRE_GOLD.md](DICTIONNAIRE_GOLD.md).

## 1. Objectif

Produire, à partir du Silver, un **jeu de données prêt pour l'apprentissage** qui réponde à la question du client :
**« cette machine va-t-elle subir un arrêt non planifié dans les 7 prochains jours ? »** — puis l'exporter en
parquet et le versionner avec DVC, de sorte qu'on puisse toujours dire *quelle version des données va avec quelle
version du code* et revenir à une version antérieure.

| Élément | Définition | Décision |
|---------|------------|----------|
| Ligne | une machine × un jour | G-Q1 |
| Instant de prédiction `t` | fin du jour : 00:00 UTC du lendemain | G-Q1 |
| Arrêt non planifié | dernier incident de la **même machine** au plus **24 h** avant une maintenance **réactive**, daté par l'incident | D5, G-Q2, G-Q3 |
| Label | 1 si au moins un arrêt dans `]t ; t + 7 jours]`, 0 sinon | G-Q1 |
| Label inconnu | horizon non entièrement observé → ligne gardée, label vide, motif — **jamais 0** | règle 2 |

## 2. Principes (règles du process)

1. **Aucune fuite temporelle** : une variable à `t` n'utilise que des données **strictement antérieures** à `t` —
   prouvé par recalcul (§ 6, phase 3).
2. **Aucun label inventé** : inconnu ≠ 0 ; toute ligne écartée a un motif.
3. **Tout réglage appris l'est sur le train** (encodage, mise à l'échelle) ; aucun rééquilibrage (SMOTE) dans le Gold.
4. **Silver et Bronze en lecture seule** ; aucune donnée personnelle dans le Gold.
5. **Le parquet n'entre jamais dans Git** : Git garde les pointeurs `.dvc`, DVC garde les octets.
6. **Chaque version** = `dvc add` → `dvc push` → commit → tag `gold-vN` → fiche de version.
7. **Aucune règle métier inventée** : chaque choix structurant a été soumis au client (formulaire
   [FORMULAIRE_SILVER.md](FORMULAIRE_SILVER.md), sections D et E).

## 3. Prérequis

- Docker Desktop démarré, base `tools-db-1` saine (`../tools` : `docker compose --env-file dock.env up -d db admin`).
- Silver chargé (`IA_Silver.ipynb`) — exécution utilisée par gold-v1 : `20261130_172540`.
- Dépendances : `uv sync` (pandas, scikit-learn, **pyarrow 26.0.1**, **dvc 3.67.1**, Python 3.15).
- DVC : `dvc init` fait ; réserve locale déclarée **par machine** :
  `uv run dvc remote add --local -d reserve_locale "<chemin absolu de ../dvc_gold_store>"`.

## 4. Déroulé — notebook `IA_Gold.ipynb` (parties 1 à 7)

Module unique `src/indusense/gold.py` ; chaque partie a sa fonction `run_*` qui produit un rapport daté dans
`artifacts/gold/<AAAA-MM-JJ>/`. Pour reconstruire tout le Gold : **Run All**, puis la phase 8 (§ 7).

| Phase | Fonction | Rapport | Question |
|-------|----------|---------|----------|
| 0 — Cadrage | — | `phase0_cadrage.md` | outils et atelier DVC |
| 1 — Réception du Silver | `run` | `reception_*.md` | qu'avons-nous reçu ? |
| 2 — Cible | `run_target` | `cible_*.md` | que prédit-on, à quel instant ? |
| 3 — Variables | `run_features` | `variables_*.md` | que sait-on à `t` ? |
| 4 — Manquants | `run_missing` | `manquants_*.md` | que manque-t-il, pourquoi ? |
| 5 — Split | `run_split` | `split_*.md` | sur quoi apprendre, valider, tester ? |
| 6 — Encodage / échelle | `run_preprocessing` | `pretraitement_*.md` | quels réglages, appris où ? |
| 7 — Export parquet | `run_export` | `export_*.md` | le fichier est-il fidèle et reproductible ? |
| 8 — Versioning DVC | `version_card` + commandes | `dvc_versioning.md`, `GOLD_VERSIONS.md` | peut-on revenir à cette version ? |

## 5. Phases 1 et 2 — Réception et cible

**Réception (lecture seule)** : manifeste Silver → Gold, périmètre (seules les lignes **retenues** du Silver), 8
contrôles préalables (UTC, clé unique, machines connues, lien incident ↔ maintenance…).

**Constat majeur (G-Q3)** : le lien de la source `related_incident_id` est incohérent — 24 maintenances réactives sur
25 sont sur une **autre machine** que l'incident lié, avec un délai croissant (2 → 103 jours). Chaque maintenance
réactive suit en revanche un incident de la **même machine** de 0,1 à 3,9 h. Décision du client : lien « même machine
≤ 24 h » ; incohérence signalée dans le Silver (règle de contrat `equalsReference`, `warning`).

**Maturité des labels** : un incident ne devient « arrêt » qu'une fois la maintenance réactive enregistrée. Limite
de maturité = fin de la maintenance connue − 24 h = **29/05/2026 22:00**. Un jour `t` est mûr si `t + 7 j` ≤ limite.

**Table de cible** : une ligne par machine et par jour ; colonnes d'explication `next_stop_incident_id`,
`next_stop_at`, `hours_to_next_stop` (évaluation **par arrêt**) — elles regardent le futur et sont **interdites
comme variables**.

## 6. Phases 3 à 6 — Variables, manquants, split, prétraitement

**Variables (118 + 4)** : fenêtres glissantes **24 h, 72 h, 7 jours se terminant à `t`** (moyenne, écart-type, min,
max, pente des moindres carrés) sur les 5 mesures, variations (jour − 7 jours précédents), qualité Silver (heures
manquantes, atypiques, à une limite physique), production / cadence nominale, historique de maintenance et
d'incidents **avant `t`**, jour de la semaine (sin / cos), âge et catégories de la machine. Calcul par sommes
journalières puis fenêtres roulantes ; pente = `(nΣxy − ΣxΣy) / (nΣx² − (Σx)²)`, `x` en heures.

**Preuve de non-fuite** : pour 3 dates, toutes les variables sont recalculées avec les seules données antérieures à
`t` → **0 valeur différente** (15 machines × 114 variables). Un incident exactement à `t` n'est pas compté (testé).

**Manquants** (aucune statistique apprise) :

| Cas | Traitement |
|-----|------------|
| Mesure horaire absente (Q02) | absorbée par les fenêtres ; comptée dans `missing_hours_*` |
| Moins de 8 jours observés | ligne non utilisable, motif |
| « Jours depuis le dernier … » vide (jamais survenu) | borne basse (jours depuis le début de l'observation) + indicateur `never_*` |

**Split temporel** : une borne n'est autorisée que si **aucun arrêt n'est à moins de 7 jours** (les jours positifs
d'un arrêt restent dans une seule partie) ; parmi elles, au moins 3 arrêts par partie puis parts de lignes les plus
proches de 70 / 15 / 15 ; **purge** des 7 jours avant chaque borne (négatifs par construction).

**Prétraitement (niveau « prêt pour le modèle »)** : `ColumnTransformer` **ajusté sur le train** — imputation médiane
de sécurité + `RobustScaler` (médiane / IQR) sur 112 variables numériques, one-hot `machine_code` / `model` /
`production_line`, `criticality` ordinale (LOW < MEDIUM < HIGH), indicateurs et calendrier inchangés.

## 7. Phases 7 et 8 — Parquet et DVC

| Fichier | Contenu | Suivi |
|---------|---------|-------|
| `data/gold/gold.parquet` | **canonique** : toutes les lignes, variables brutes, label, `split`, `usable`, motif | DVC |
| `data/gold/model/{train,valid,test}.parquet` | **prêt pour le modèle** (encodé, mis à l'échelle) | DVC |
| `data/gold/model/preprocessing.json` | réglages appris sur le train | DVC |
| `data/gold/*.dvc`, `data/gold/.gitignore` | pointeurs (md5) | Git |
| `contracts/gold/gold.yaml` | contrat Gold (33 règles contrôlées à l'export) | Git |

Écriture `to_parquet(engine="pyarrow", index=False)`, ordre stable, types explicites, relecture comparée ; deux
écritures donnent le même md5 (une version DVC ne change que si le contenu change).

Publier une version :

```bash
uv run dvc add data/gold/gold.parquet data/gold/model
uv run dvc push
git add data/gold/gold.parquet.dvc data/gold/model.dvc data/gold/.gitignore docs/medallion/GOLD_VERSIONS.md
git commit -m "Gold vN — <raison>"
git tag gold-vN            # push de la branche et du tag avec accord
```

Revenir à une version : `git switch --detach gold-vN` puis `uv run dvc checkout` (ou `uv run dvc pull` si le cache
est vide) ; revenir au présent : `git switch feature/gold` + `uv run dvc checkout`.

## 8. Résultats — gold-v1 (07/12/2026)

| Partie | Période (t) | Lignes | Positifs | Arrêts |
|--------|-------------|--------|----------|--------|
| train | 09/06/2025 → 04/12/2025 | 2 685 | 112 (4,2 %) | 16 |
| valid | 11/12/2025 → 30/01/2026 | 765 | 21 (2,7 %) | 3 |
| test | 06/02/2026 → 22/05/2026 | 1 590 | 24 (1,5 %) | 5 |

5 595 lignes au total ; 555 non utilisables avec motif (270 label non mûr, 180 purge, 105 historique < 8 jours) ;
122 variables (canonique), 141 après encodage ; md5 DVC `gold.parquet` `d415e3c3…`, `model/` `f0361b0e….dir`.

## 9. Vérifier

```python
import pandas as pd
g = pd.read_parquet("data/gold/gold.parquet")
g[g["usable"]].groupby("split")["label"].agg(["size", "sum"])      # 2685/112, 765/21, 1590/24
```

```bash
uv run dvc status        # données = cache
uv run dvc status -c     # cache = réserve
uv run pytest            # 42 tests (dont non-fuite, maturité, split, ajustement sur le train, export)
```

## 10. Limites

- **Peu d'arrêts** (24 exploitables ; 3 en valid, 5 en test) : métriques à lire **par arrêt**, avec leur incertitude.
- **Décalage saisonnier** : la température médiane baisse de 0,5 IQR en valid et 0,9 IQR en test (train = été-automne).
- Données synthétiques : le lien `related_incident_id` a été jugé erroné et contourné (G-Q3) ; plages physiques
  réelles non fournies (Q04).
- La réserve DVC est sur le même disque : démonstration, pas sauvegarde.
- Indicateurs métier demandés en D5 (incidents par mois, télémétrie journalière, taux d'utilisation) : **hors
  périmètre de gold-v1** (le jeu de prédiction est livré) ; la plupart se dérivent du canonique.

## 11. Fichiers

| Rôle | Fichier |
|------|---------|
| Module | `src/indusense/gold.py` |
| Notebook | `IA_Gold.ipynb` |
| Tests | `tests/test_gold.py` |
| Dictionnaire (généré) | `dictionary/gold.yaml`, `docs/medallion/DICTIONNAIRE_GOLD.md` |
| Contrat | `contracts/gold/gold.yaml` |
| Rapports | `artifacts/gold/2026-11-30/`, `artifacts/gold/2026-12-07/` |
| Versions | `docs/medallion/GOLD_VERSIONS.md` |
| Plan, choix | `docs/medallion/PLAN_GOLD.md`, `docs/medallion/CHOIX_GOLD.md` |
| Skill | `.claude/skills/gold-dvc/SKILL.md` |
