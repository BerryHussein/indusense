# Formulaire — questions ouvertes Bronze

_Projet `indusense` — version du 30/11/2026. Contexte détaillé : [QUESTIONS_OUVERTES_BRONZE.md](QUESTIONS_OUVERTES_BRONZE.md),
[CHOIX_BRONZE.md](CHOIX_BRONZE.md). Formulaire Silver : [FORMULAIRE_SILVER.md](FORMULAIRE_SILVER.md)._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf mention « plusieurs choix ».
3. Compléter les `____` si besoin, et la ligne **Commentaire** librement.
4. Indiquer qui a répondu (`Répondu par`) : formateur, métier, toi…
5. Quand c'est rempli, demander à Claude de « reporter les réponses du formulaire » : elles seront recopiées dans les
   registres (Réponse, Décision, Statut) et les traitements concernés seront proposés.

Repères : **(actuel)** = ce qui est appliqué aujourd'hui ; **(recommandé)** = proposition argumentée dans les registres.

- Formulaire rempli par : ____
- Date : ____

---

## A. Choix à valider (formateur)

### A1 — Contenu de `<col>_type` (choix 5)

La colonne `<col>_type` décrit le type de la colonne précédente.

- [x] Type **de la colonne** (fiche d'identité), répété sur chaque ligne **(actuel)**
- [ ] Type **de chaque valeur**, déterminé valeur par valeur
- [ ] Autre : ____

Répondu par : Moi — Commentaire : ____

### A2 — Valeurs utilisées pour le `hash` (choix 13) ⭐ prioritaire

- [x] Valeurs **après** pseudonymisation **(actuel, recommandé** : un nom ne peut pas être retrouvé en testant les 15 noms connus**)**
- [ ] Valeurs **brutes**, avant pseudonymisation
- [ ] Les deux (deux colonnes d'empreinte)
- [ ] Autre : ____

Répondu par : Moi — Commentaire : ____

### A3 — Colonnes techniques `_source_file`, `_source_line`, `_batch_id`, `_ingested_at` (choix 15)

- [x] Acceptées dans chaque table Bronze **(actuel)**
- [ ] À retirer des tables (format strict de l'énoncé)
- [ ] À déplacer dans une table séparée, liée par le `hash`
- [ ] Autre : ____

Répondu par : Moi — Commentaire : ____

### A4 — « Une table par fichier » pour `machine.sql.txt` (choix 1)

- [x] Deux tables, `machine` et `maintenance` (une par table source) **(actuel)**
- [ ] Une seule table pour le fichier
- [ ] Autre : ____

Répondu par : Moi — Commentaire : ____

### A5 — Valeurs vides en Bronze (choix 3, lié à Q01)

Prévu : vide → `NULL`. Constaté : les vides sont stockés sous le texte `'nan'` (Bronze laissé en l'état le 27/11).

- [ ] `NULL` → corriger le Bronze et le recharger
- [ ] Chaîne vide `''`, strictement identique à la source → corriger le Bronze et le recharger
- [ ] Laisser `'nan'` (le Silver le lit comme une absence) **(actuel)**
- [ ] Autre : ____

Répondu par : Moi — Commentaire : ____

### A6 — Rechargement du Bronze (choix 17)

- [x] Rechargement complet à chaque exécution (`DROP` + `CREATE` + `COPY`) **(actuel)**
- [ ] Historisation : chaque lot est ajouté, les lots précédents sont conservés
- [ ] Autre : ____

Répondu par : Moi — Commentaire : ____

### A7 — Données à pseudonymiser (choix 8)

Plusieurs choix possibles.

- [x] `operator_name` et `operator_badge` uniquement **(actuel)**
- [ ] Aussi `shift` (équipe)
- [ ] Aussi l'heure exacte des incidents (garder seulement la date ou la tranche horaire)
- [ ] Aussi le commentaire libre `comment`
- [ ] Autre : ____

Répondu par : Moi — Commentaire : ____

---

## D. Tes décisions

### D1 — Relecture des choix Bronze (colonne Avis de `CHOIX_BRONZE.md`)

- [x] Je les remplis maintenant
- [ ] Après les réponses du formateur
- [ ] Pas nécessaire

### D2 — Bug de la fiche d'identité (`maintenance_at` max `04/12/2026` au lieu de `30/05/2026`)

- [ ] Corriger maintenant
- [x] Corriger plus tard
- [ ] Ne pas corriger

---

_Une fois rempli : « reporte les réponses du formulaire »._
