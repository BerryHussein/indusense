# Questions ouvertes — Bronze

_Projet `indusense` — état au 30/11/2026 (branche `feature/silver`)._

Ce document **regroupe** les questions encore sans réponse sur la couche **Bronze** (et l'identification des
fichiers qui la précède). Le détail reste dans le registre d'origine : [CHOIX_BRONZE.md](CHOIX_BRONZE.md)
(§ « Questions à poser au formateur »). Questions Silver : [QUESTIONS_OUVERTES_SILVER.md](QUESTIONS_OUVERTES_SILVER.md).

Formulaire à remplir : [FORMULAIRE_BRONZE.md](FORMULAIRE_BRONZE.md).

Quand une réponse arrive, la reporter dans le registre d'origine (Réponse, Décision, Statut), puis mettre ce document
à jour.

## Synthèse

| Bloc | Pour qui | Nombre |
|------|----------|--------|
| A. Choix Bronze à valider | Formateur | 7 |
| D. Décisions en attente de ta part | Toi | 2 |
| **Total** | | **9** |

Prioritaire : **A2** (périmètre du `hash`).

---

## A. Choix à valider avec le formateur

| # | Question | Choix appliqué aujourd'hui | Réf. |
|---|----------|----------------------------|------|
| A1 | `<col>_type` : type de la **colonne** ou type de **chaque valeur** ? | Type de la colonne (fiche d'identité), répété sur chaque ligne | choix 5 ⚠️ |
| A2 | `hash` : calculé sur les valeurs **pseudonymisées** ou **brutes** ? | Pseudonymisées (sinon un nom est retrouvable en testant les 15 noms connus) | choix 13 ⚠️ |
| A3 | Les colonnes techniques `_source_file`, `_source_line`, `_batch_id`, `_ingested_at` sont-elles acceptées en plus du format demandé ? | Ajoutées (traçabilité) | choix 15 |
| A4 | « Une table par fichier » : deux tables pour `machine.sql.txt` (`machine` + `maintenance`), est-ce attendu ? | Une table Bronze par table source | choix 1 |
| A5 | Vide → `NULL`, ou garder la chaîne vide pour être strictement « à l'identique » ? | Prévu : `NULL`. **Réel : texte `'nan'`** (Q01, Bronze laissé en l'état) | choix 3 |
| A6 | Rechargement complet ou historisation des lots en Bronze ? | Rechargement complet (`DROP` + `CREATE` + `COPY`) | choix 17 |
| A7 | Faut-il aussi anonymiser `shift` ou d'autres quasi-identifiants (date + heure + équipe) ? | Seuls `operator_name` et `operator_badge` sont pseudonymisés | choix 8 |

---

## D. Décisions en attente de ta part

| # | Sujet | Situation |
|---|-------|-----------|
| D1 | Relire les choix Bronze (colonne **Avis** : ✅ / ❌ / ❓) | `CHOIX_BRONZE.md` (24 choix) : non rempli |
| D2 | Corriger le bug de la fiche d'identité (`maintenance_at` max affiché `04/12/2026` au lieu de `30/05/2026`) | Reporté le 26/11 (« ne rien corriger pour le moment ») |

---

## Pour mémoire — questions closes

Ces deux défauts du Bronze ont été découverts pendant la réception Silver ; ils sont tracés dans
[QUESTIONS_METIER.md](QUESTIONS_METIER.md).

| Id | Sujet | Décision |
|----|-------|----------|
| Q01 | Vides des sources stockés `'nan'` en Bronze | 27/11 — Bronze laissé en l'état ; le Silver lit `'nan'` comme une absence |
| Q09 | `hash` Bronze calculé avec `NaN` au lieu de `null` | 27/11 — Bronze laissé en l'état ; règle réelle documentée |
