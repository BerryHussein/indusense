# Gold — Phase 8 : versionner avec DVC

- ProcessDate: 07/12/2026
- Version : **gold-v1** — fiche complète : `docs/GOLD_VERSIONS.md`
- Status: **OK**

## 1. Qui garde quoi (document du formateur, § 1)

| Élément | Rôle | Suivi par |
|---------|------|-----------|
| `data/gold/gold.parquet` | Gold canonique (5 595 × 133) | **DVC** (cache + réserve `../dvc_gold_store`) |
| `data/gold/model/` | train / valid / test prêts pour le modèle + `preprocessing.json` (4 fichiers) | **DVC** (un seul pointeur pour le dossier) |
| `data/gold/gold.parquet.dvc`, `data/gold/model.dvc` | Pointeurs : empreinte md5 du contenu | **Git** |
| `data/gold/.gitignore` | Exclut les octets de Git (créé par `dvc add`) | **Git** |
| `.dvc/config.local` | Chemin de la réserve, propre à cette machine | ni Git ni DVC (ignoré) |
| Code, contrat, dictionnaire, rapports | La recette | **Git** |

## 2. Commandes exécutées (Windows, uv)

```bash
uv run dvc add data/gold/gold.parquet data/gold/model   # empreintes, cache, .dvc, .gitignore
uv run dvc push                                         # 6 fichiers copiés dans ../dvc_gold_store
git add data/gold/gold.parquet.dvc data/gold/model.dvc data/gold/.gitignore docs/GOLD_VERSIONS.md …
git commit -m "Gold v1"
git tag gold-v1
```

Jamais `git add -f` sur un parquet (contrôlé : `git check-ignore` → `data/gold/.gitignore`).

## 3. Empreintes

| Pointeur | md5 DVC | Taille |
|----------|---------|--------|
| `gold.parquet.dvc` | `d415e3c38428b7ccffa3806276a068a4` | 3 096 389 octets |
| `model.dvc` | `f0361b0e737bef81f5f43c7f46cb14ee.dir` | 3 410 198 octets, 4 fichiers |

L'empreinte du canonique est celle mesurée à l'export (phase 7) et lors de deux écritures successives : une nouvelle
version DVC n'apparaîtra que si le contenu change.

## 4. Contrôles

| Contrôle | Résultat |
|----------|----------|
| `dvc status` (dossier de travail = cache) | « Data and pipelines are up to date » |
| `dvc status -c` (cache = réserve) | « Cache and remote 'reserve_locale' are in sync » |
| Fichiers de travail supprimés → `dvc checkout` | 5 fichiers restaurés, md5 identiques |
| Cache **et** fichiers supprimés → `dvc pull` | 5 fichiers restaurés depuis la réserve, md5 identiques |
| Parquets ignorés par Git | `data/gold/.gitignore` : `/gold.parquet`, `/model` |

Le retour à une **autre** version (`git switch --detach gold-v1` + `dvc checkout`) a été démontré dans l'atelier
(phase 0, v1 ↔ v2) ; il sera rejoué sur ce projet à la première `gold-v2`.

## 5. Limites

- La réserve est sur le **même disque** : démonstration locale, pas une sauvegarde (document du formateur, § 7).
- Le tag `gold-v1` est local tant qu'il n'est pas poussé (`git push origin gold-v1`, avec accord).
- Une empreinte DVC prouve l'identité du contenu, pas sa justesse : la justesse est portée par les contrôles des
  phases 1 à 7 et la fiche de version.
