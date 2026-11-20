# InduSense — Identification des fichiers sources

Projet de TP (formation IA). Un notebook Python lit les données brutes de `datas/`
(fichiers CSV et script SQL) et produit, pour chaque fichier, une **fiche d'identité Markdown** :
source, taille, encodage, volumétrie, colonnes avec type inféré et statistiques.

## Structure du projet

```
indusense/
├── datas/                         # données d'origine
│   ├── releves_incidents.csv
│   ├── telemetry.csv
│   └── machine.sql.txt            # script PostgreSQL (tables machine et maintenance)
├── artifacts/
│   └── ingestion/identities/
│       └── <AAAA-MM-JJ>/          # fiches générées, une série par exécution
│           ├── releves_incidents_HHMMSS.md
│           ├── telemetry_HHMMSS.md
│           └── machine_HHMMSS.md
├── src/indusense/                 # package Python du projet
├── IA_Ident_files.ipynb           # notebook principal
├── pyproject.toml / uv.lock       # dépendances (gérées avec uv)
└── README.md
```

## Étape 1 — Prérequis

- [uv](https://docs.astral.sh/uv/) (gestion de Python et des dépendances)
- [Git](https://git-scm.com/download/win)
- VS Code avec les extensions **Python** et **Jupyter**

## Étape 2 — Installer l'environnement

Depuis la racine du projet (le dossier `indusense`, pas `.venv`) :

```
uv sync
```

Cela crée `.venv/` avec Python 3.15 et les dépendances : `pandas`, `sqlglot` et `ipykernel`.

## Étape 3 — Choisir le kernel dans VS Code

1. Ouvrir le dossier `indusense` avec **File → Open Folder…**
2. Ouvrir `IA_Ident_files.ipynb`
3. En haut à droite, **Select Kernel → Python Environments → `.venv`**
   (chemin : `.venv\Scripts\python.exe`)

## Étape 4 — Exécuter le notebook

Cliquer sur **Run All**. Le notebook enchaîne 7 étapes :

1. Configuration : imports, chemins, fichiers sources
2. Fonctions utilitaires : taille, encodage, séparateur
3. Inférence des types de colonnes
4. Statistiques par colonne
5. Lecture des fichiers SQL avec sqlglot
6. Construction des fiches d'identité
7. Exécution : écriture des fichiers dans `artifacts/ingestion/identities/<date du jour>/`

Pour ajouter un fichier à traiter, il suffit de l'ajouter au dictionnaire `SOURCES` de l'étape 1.

## Étape 5 — Lire les fiches générées

Chaque fiche suit le même plan :

| Section | Contenu |
| --- | --- |
| Étape 1 — Fichier source | Source, Filesize, Charset |
| Étape 2 — Traitement | ProcessBeginAt, ProcessEndAt |
| Étape 3 — Volumétrie | Rows Number, Cols Number (par table pour le SQL) |
| Étape 4 — Colonnes et types inférés | Colname, Infered Type (+ Declared Type pour le SQL) |
| Étape 5 — Statistiques | Min, Max, Mean et Median pour les colonnes numériques et dates |

Types inférés possibles : `IDENTITY`, `BOOLEAN`, `DATETIME`, `DATE`, `TIME`, `INTEGER`, `FLOAT`,
`CATEGORY`, `TEXT`, ainsi que `NO DATA` pour une colonne SQL déclarée mais jamais alimentée.

## Étape 6 — Versionner avec Git

Configuration locale (ce dépôt uniquement) :

```
git config user.name "Hussein BERRY"
git config user.email "berryhussein@hotmail.fr"
```

Puis dans VS Code, panneau **Source Control** (`Ctrl+Shift+G`) :
**Commit**, puis **Publish Branch** la première fois, puis **Sync Changes** les fois suivantes.

## Dépannage

| Problème | Solution |
| --- | --- |
| `No module named 'pandas'` | Mauvais kernel : sélectionner `.venv` (étape 3). Vérifier qu'il n'existe pas de dossier `.venv\.venv` imbriqué. |
| `not a git repository` | Le terminal n'est pas dans le projet : `cd "C:\hber\6 - Formation\IA\TP\indusense"` |
| Notebook vide ou pas à jour dans VS Code | `Ctrl+Shift+P` → **File: Revert File** |
