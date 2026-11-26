---
name: journal-de-bord
description: Tient un journal de bord versionné des actions faites avec Claude dans un projet (journal/AAAA-MM-JJ.md + journal/CONTEXTE.md) et reprend le contexte sur un autre compte. Use when: journal, historiser, garder une trace, reprendre le contexte, /journal.
---

# Journal de bord

Garder dans le projet lui-même une trace de tout ce qui est fait avec Claude, pour pouvoir
tout retrouver (et reprendre le travail) depuis n'importe quel compte ou licence.
Le journal est un dossier de fichiers Markdown versionné avec Git : il voyage avec le code.

## Emplacement

À la racine du projet, dossier `journal/` :

- `journal/AAAA-MM-JJ.md` : le journal du jour. Une entrée par action, **ajoutée en fin de fichier**.
  Ne jamais réécrire ni supprimer les entrées précédentes (sauf correction demandée par l'utilisateur).
- `journal/CONTEXTE.md` : l'état courant du projet, **réécrit** à chaque mise à jour.
  C'est le résumé à lire en premier pour reprendre le travail.

Si les fichiers du projet sont sur l'ordinateur de l'utilisateur (dossier connecté), écrire le journal
directement dans ce dossier, pas dans l'espace de travail de Claude.

## Quand écrire

- Automatiquement, à la fin de chaque tâche qui crée/modifie des fichiers, installe un outil,
  change une configuration ou fixe une règle ou une décision.
- Quand l'utilisateur dit « journal », « note ça », « historise », « /journal ».
- Pas pour une simple question sans suite, sauf si une décision en découle.
- Si le fichier du jour n'existe pas, le créer avec le titre `# Journal — AAAA-MM-JJ — <projet>`.

## Format d'une entrée

Heure = heure locale de l'utilisateur.

```markdown
## HH:MM — <titre court de l'action>

**Demande** : ce que l'utilisateur a demandé, en une ou deux phrases (avec ses règles exactes s'il en a donné).

**Actions** :
- ce qui a été fait, concrètement

**Fichiers** :
- `chemin/fichier` — créé | modifié | supprimé (+ en quoi)

**Décisions / règles** :
- choix retenus et pourquoi (y compris les choix par défaut faits par Claude)

**Commandes utiles** :
    commandes à retaper pour reproduire

**Reste à faire** :
- points ouverts
```

Omettre une rubrique vide plutôt que d'écrire « aucun ».

## Structure de CONTEXTE.md

```markdown
# Contexte du projet <nom>

_Dernière mise à jour : AAAA-MM-JJ HH:MM_

## Objectif
## État actuel
## Règles et décisions en vigueur
## Environnement (outils, versions, chemins)
## Problèmes rencontrés et solutions
## Prochaines étapes
## Index du journal
- [AAAA-MM-JJ](AAAA-MM-JJ.md) — résumé de la journée en une ligne
```

## Reprendre sur un autre compte

Quand l'utilisateur dit « reprends le contexte », « où en était-on », ou ouvre le projet sur un nouveau compte :

1. Lire `journal/CONTEXTE.md`, puis le ou les journaux les plus récents.
2. Résumer en quelques lignes : objectif, état actuel, règles en vigueur, prochaines étapes.
3. Demander par quoi l'utilisateur veut continuer.

## Règles

- Ne jamais écrire de secret (mot de passe, token, clé d'API) dans le journal.
- Écrire en français, de façon factuelle et concise.
- Après une mise à jour du journal, rappeler en une ligne de committer :
  `git add journal && git commit -m "journal: <résumé>"` puis Sync/push.
