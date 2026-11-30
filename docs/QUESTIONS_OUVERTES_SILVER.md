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
| E. Nouvelles questions (préparation du Gold) | Formateur (rôle client) | 0 (G-Q1 à G-Q3 décidées le 30/11) |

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

## E. Questions de préparation du Gold — décidées le 30/11

Réponses du client (formateur) dans [FORMULAIRE_SILVER.md](FORMULAIRE_SILVER.md), section E ; appliquées dans
[PLAN_GOLD.md](PLAN_GOLD.md) (G1 à G3).

| Id | Constat | Réponse | Effet sur le Gold |
|----|---------|---------|-------------------|
| G-Q1 | Seulement 25 maintenances réactives (90 proactives) pour 15 machines | Horizon **7 jours** ; **une prédiction par jour et par machine** ; **garder la cible** « maintenance réactive » (évaluation par arrêt) | 160 jours-machine positifs sur 3 810 mûrs (4,2 %) au lieu de ≈ 0,5 % |
| G-Q2 | Délai incident → maintenance réactive : 40 h à 103 jours (médiane 36 jours) | Instant de l'arrêt = **l'incident lié** (`occurred_at`) ; un délai de plusieurs semaines est **normal** | Le label se place sur l'incident, au plus près des mesures qui le précèdent |

### G-Q3 — décidée le 30/11 (constat : `artifacts/gold/2026-11-30/reception_165438.md`)

**Réponse du client** : l'arrêt est le **dernier incident de la même machine**, au plus **24 h** avant la maintenance
réactive ; `related_incident_id` n'est pas utilisé ; l'incohérence est **signalée dans le Silver** (contrat `machine`
1.2.0, règle `equalsReference`, `warning` : 24 maintenances). Effet (`artifacts/gold/2026-11-30/reception_172634.md`) : limite de maturité 29/05/2026,
5 325 jours-machine mûrs, 157 positifs (2,9 %), arrêts répartis sur toute la période. La mention « délai de
plusieurs semaines normal » de G-Q2 reposait sur le lien erroné : **sans objet** (délai réel 0,1 à 3,9 h).

Constat d'origine :

| Id | Constat | Question | Impact |
|----|---------|----------|--------|
| G-Q3 | Avec `related_incident_id`, **24 / 25** maintenances réactives sont sur une autre machine que l'incident lié ; délai croissant avec le n° de maintenance (2 → 103 j). Chaque maintenance réactive suit un incident de la **même machine** de 0,1 à 3,9 h | Quel lien dater l'arrêt : dernier incident de la même machine (recommandé), `related_incident_id`, ou la maintenance elle-même ? | Date des arrêts, maturité (17/02 ou 30/05/2026), split, réponse G-Q2 (le délai de 36 jours venait de ce lien) |

### Pour mémoire — maturité des labels avec le lien de la source (écarté par G-Q3)

- La maintenance est connue jusqu'au **30/05/2026** et le délai incident → maintenance réactive atteint **103 jours**.
- Le dernier incident suivi d'une maintenance réactive date du **17/02/2026** ; les 370 incidents postérieurs n'ont
  pas encore eu le temps d'être suivis d'une maintenance enregistrée : leur label est **inconnu**, pas « 0 ».
- Règle appliquée (règle 2 du plan Gold, « aucun label inventé ») : les jours de prédiction dont la fenêtre de 7 jours
  dépasse le **17/02/2026** sont exclus avec motif « label non mûr ».
- Conséquence sur le split : un découpage 70 / 15 / 15 de toute la période laisserait **0 arrêt dans le test**. Le
  split temporel se fera sur la période mûre, avec des bornes choisies pour avoir des arrêts dans chaque partie
  (ordre de grandeur : 15 / 5 / 5 arrêts).
