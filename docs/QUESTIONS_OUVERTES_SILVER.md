# Questions ouvertes — Silver

_Projet `indusense` — état au 30/11/2026 (branche `feature/silver`)._

Ce document **regroupe** les questions encore sans réponse sur la couche **Silver**. Le détail (constats chiffrés,
réponses, décisions) reste dans les registres d'origine : [QUESTIONS_METIER.md](QUESTIONS_METIER.md) et
[CHOIX_SILVER.md](CHOIX_SILVER.md). Questions Bronze : [QUESTIONS_OUVERTES_BRONZE.md](QUESTIONS_OUVERTES_BRONZE.md).

> **30/11/2026** — le formateur (rôle client) a rempli [FORMULAIRE_SILVER.md](FORMULAIRE_SILVER.md). Les réponses sont
> reportées dans les registres et appliquées (dictionnaire 1.1.0, contrats `machine` / `telemetry` 1.1.0, Silver
> régénéré : exécution `20261130_160807`).

## Synthèse

| Bloc | Pour qui | Ouvertes |
|------|----------|----------|
| B. Questions métier | Métier | 0 (1 complément facultatif) |
| C. Choix Silver à valider | Formateur | 0 |
| D. Décisions en attente de ta part | Toi | 3 |
| E. Nouvelles questions (préparation du Gold) | Formateur (rôle client) | 2 |

---

## B. Questions au métier — toutes décidées

| Id | Réponse du formateur | Effet |
|----|----------------------|-------|
| Q02 | Capteur muet ou machine à l'arrêt ; laisser vide | Inchangé ; trous traités dans le Gold |
| Q03 | Doubles transmissions ; garder la 1re ligne ; clé validée | **Appliqué** : 1 346 lignes dans `_copies`, 0 conflit |
| Q04 | Limites physiques réelles ; garder le drapeau | Drapeau lu « limite physique atteinte » |
| Q05 | Cadence nominale ; supprimer la règle | **Appliqué** : règle retirée du contrat `telemetry` |
| Q06 | Badge personnel ; plusieurs noms = erreur de saisie | Inchangé ; aucune donnée opérateur dans le Gold |
| Q07 | UTC | **Appliqué** : `TIMESTAMPTZ` UTC |
| Q08 | Unités confirmées ; moyenne horaire ; 1 mesure / h | **Appliqué** : dictionnaire confirmé |
| Q10 | Arrêts planifiés, changements de série, ralentissements ; état machine = maintenance | Une faible production n'est pas une panne |
| Q11 | Seuils standards, par machine | Inchangé |

Complément facultatif : **plages physiques réelles** par mesure (Q04), non fournies.

## C. Choix Silver — tous validés

C1 (règle Q03 désormais connue), C2, C3, C4, C6 validés ; **C5 révisé** : `is_active`, `created_at`, `updated_at`
repris avec la valeur `NULL` (choix 51 de `CHOIX_SILVER.md`).

---

## D. Décisions en attente de ta part

| # | Sujet | Situation |
|---|-------|-----------|
| D1 | Relire les choix Silver (colonne **Avis**) | Tu as choisi de les remplir maintenant : `CHOIX_SILVER.md` (52 choix, dont 4 nouveaux du 30/11) |
| D4 | Pull request de `feature/silver` vers `main` | Après validation du formateur |
| D5 | Étape Gold | Condition remplie (questions prioritaires répondues). Indicateurs retenus : incidents par machine et par mois, télémétrie journalière, taux d'utilisation, jeu de prédiction. **Cible : arrêts non planifiés = maintenances réactives uniquement** |

Décidé le 30/11 : D3 — sévérités laissées en `warning` (badge, doublons) ; la règle de capacité est retirée (Q05).

---

## E. Nouvelles questions — préparation du Gold

Constats faits en appliquant les réponses (Silver du 30/11) :

| Id | Constat | Question | Impact |
|----|---------|----------|--------|
| G-Q1 | Seulement **25 maintenances réactives** (90 proactives) pour 15 machines | Avec une prédiction par heure et un horizon de 24 h, ≈ 0,5 % de positifs et 3 ou 4 événements dans le test : faut-il un horizon plus long, une prédiction par jour, ou une cible élargie ? | Faisabilité du modèle |
| G-Q2 | Délai entre l'incident et la maintenance réactive liée : **40 h minimum, 36 jours en médiane, 103 jours au maximum** (UTC) | L'instant de l'arrêt non planifié est-il celui de l'**incident** (`occurred_at`) ou celui de la **maintenance** (`maintenance_at`) ? | Définition du label et de son instant |
