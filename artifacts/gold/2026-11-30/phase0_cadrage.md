# Gold — Phase 0 : cadrage

- ProcessDate: 30/11/2026
- Branche : `feature/gold` (créée depuis `feature/silver`, commit `b3104da`)
- Plan : `docs/PLAN_GOLD.md` — document du formateur : `../18_DVC_GOLD_PARQUET_VERSIONING_LOCAL.md`
- Status: **OK**

## 1. Outils installés

Commande : `uv add "pyarrow>=26.0.1,<27" "dvc>=3,<4"` (bornes du document 18).

| Outil | Version obtenue | Rôle |
|-------|-----------------|------|
| Python | 3.15.2 (Windows 11, AMD64) | Interpréteur du projet (`.python-version`) |
| pandas | 3.1.1 | DataFrame |
| pyarrow | 26.0.1 | Écriture / relecture du parquet |
| dvc | 3.67.1 (dvc_data 3.18.3, dvc_objects 5.3.1, scmrepo 3.6.2) | Versioning du parquet |

Vérifications :

| Contrôle | Résultat |
|----------|----------|
| `uv pip check` | OK — 140 paquets compatibles |
| Import `pandas`, `pyarrow`, `dvc` sous Python 3.15 | OK |
| `dvc version` | OK — plateforme Python 3.15.2 on Windows |
| Tests du projet (`uv run pytest`) | 29 OK |

Point de vigilance du document 18 (DVC ne cite pas encore Python 3.15) : **levé** par ces vérifications ; le plan de
secours (`uv tool install dvc --python 3.13`) n'a pas été nécessaire. Versions figées dans `uv.lock`.

## 2. Atelier DVC du document 18

Dossier séparé `../atelier_dvc_gold` (dépôt Git propre, environnement `.venv` propre), réserve `../dvc_gold_store`.
Aucune commande de l'atelier n'a été exécutée dans indusense. Commandes adaptées à Windows (Git Bash, `uv venv`,
`.venv/Scripts/…`, chemin de la réserve en format Windows).

| Étape | Résultat |
|-------|----------|
| `git init`, `.venv` (Python 3.15.2), `dvc init` | OK |
| `build_gold.py` → `data/gold/gold.parquet` v1 | 3 lignes, relecture OK |
| `dvc remote add --local -d reserve_locale`, `dvc add`, `dvc push`, commit, tag `gold-v1` | OK — `git status` vide |
| Ajout de `EX-004`, reconstruction, `dvc add`, `dvc push`, commit, tag `gold-v2` | 4 lignes |
| `git switch --detach gold-v1` + `dvc checkout` | **3** lignes |
| `git switch main` + `dvc checkout` | **4** lignes |
| Cache `.dvc/cache` supprimé, puis `dvc pull` (v1, puis v2) | 3 puis 4 lignes |

La réserve contient les deux contenus parquet (empreintes md5 `b5e9794e…` pour v1, `11ce0042…` pour v2).

**Constat** : après suppression du cache, `dvc pull` refuse d'écraser le parquet présent dans le dossier de travail
(« unsaved files ») — protection de DVC contre la perte d'une donnée non sauvegardée. Le test a donc simulé une perte
complète (cache **et** fichier supprimés) ; on n'utilise pas `--force` sans savoir ce qu'on écrase.

## 3. DVC dans indusense

| Élément | État |
|---------|------|
| `dvc init` | `.dvc/`, `.dvcignore` créés (à versionner) |
| Réserve | `reserve_locale` → `../dvc_gold_store` (par défaut), déclarée avec `--local` |
| `.dvc/config` | vide (versionné) |
| `.dvc/config.local` | chemin de la réserve — **ignoré par Git** (`.dvc/.gitignore`) |
| Fichier Gold suivi | aucun pour l'instant (phase 8) |

La réserve `../dvc_gold_store` contient aussi les deux petits fichiers de l'atelier : sans effet (stockage par
empreinte de contenu), mais ne pas la supprimer en nettoyant l'atelier.

## 4. Suite

Phase 1 — réception du Silver (exécution `20261130_160807`, dictionnaire 1.1.0).
