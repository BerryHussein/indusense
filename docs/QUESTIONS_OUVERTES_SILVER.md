# Questions ouvertes — Silver

_Projet `indusense` — état au 30/11/2026 (branche `feature/silver`)._

Ce document **regroupe** les questions encore sans réponse sur la couche **Silver**. Le détail (constats chiffrés,
graphiques) reste dans les registres d'origine : [QUESTIONS_METIER.md](QUESTIONS_METIER.md) et
[CHOIX_SILVER.md](CHOIX_SILVER.md). Questions Bronze : [QUESTIONS_OUVERTES_BRONZE.md](QUESTIONS_OUVERTES_BRONZE.md).

Formulaire à remplir : [FORMULAIRE_SILVER.md](FORMULAIRE_SILVER.md).

Quand une réponse arrive, la reporter dans le registre d'origine (Réponse, Décision, Statut), puis mettre ce document
à jour.

## Synthèse

| Bloc | Pour qui | Nombre |
|------|----------|--------|
| B. Questions métier | Métier (production, maintenance, capteurs, SI, RH) | 9 |
| C. Choix Silver à valider | Formateur | 6 |
| D. Décisions en attente de ta part | Toi | 4 |
| **Total** | | **19** |

Prioritaires (elles changent le contenu du Silver ou conditionnent le Gold) : **Q03**, **Q05**, **Q07**, **Q11**.

---

## B. Questions au métier

| Id | Question | Interlocuteur | Appliqué sans réponse | Impact d'une réponse |
|----|----------|---------------|-----------------------|----------------------|
| **Q03** | Les 1 340 groupes `(machine, heure)` en conflit sont-ils des doubles transmissions ? Garder une ligne, faire la moyenne, ou autre ? | Production / équipe capteurs | Groupes entiers dans `silver._conflicts` (statu quo décidé le 27/11) | +2 686 lignes en Silver (2 % de la télémétrie) |
| **Q05** | La capacité horaire est-elle une cadence nominale plutôt qu'un maximum ? Est-elle à jour ? | Méthodes / production | Drapeau sur 37 136 lignes (27 %), aucun rejet | Sens des indicateurs de taux d'utilisation en Gold |
| **Q07** | Dans quel fuseau sont saisies la télémétrie et les incidents (la maintenance est en `+00`) ? Heure d'été gérée ? | Équipe SI | Heure locale naïve, rapprochement à ± 1–2 h | Fenêtres « avant incident » et liens maintenance en Gold |
| **Q11** | Les seuils de détection (MAD 3,5 ; IQR 1,5 ; LOF 20 voisins / 1,5 ; saturation ≥ 10) conviennent-ils ? Bornes physiques par modèle ? | Formateur / maintenance | Seuils standards (7 260 heures signalées, 5,5 %) | Nombre de lignes signalées |
| Q02 | Cause des mesures absentes (≈ 0,7 % par mesure) : capteur muet, arrêt, réseau ? Durée de trou acceptable ? | Maintenance / production | Pas d'imputation, `_missing` | Choix d'imputation éventuelle en Gold |
| Q04 | Les valeurs répétées (80 °C, 160 bar, 242 V, 1 100 et 1 900 tr/min) sont-elles des limites de capteur ? Plage réelle ? | Équipe capteurs / maintenance | Drapeau `atypique_saturation` | Interprétation des pics (vraie valeur au-delà) |
| Q06 | Un badge est-il personnel ou partagé (698 incidents avec un badge porté par plusieurs noms) ? | RH / chef d'atelier | Drapeau ; pas d'analyse par opérateur | Analyses par opérateur possibles ou non |
| Q08 | Unités, mode d'agrégation (moyenne horaire ?) et cadence de la télémétrie ? | Équipe capteurs | Unités déduites des noms de colonnes | Dictionnaire Silver « à confirmer » |
| Q10 | Les heures à 0–9 pièces (1 407, dont 238 à 0) sont-elles des arrêts ? Existe-t-il un état marche / arrêt ? | Production | Drapeau `atypique_mad:pieces_produced` | Distinguer arrêt et anomalie |

---

## C. Choix à valider avec le formateur

| # | Question | Choix appliqué aujourd'hui | Réf. |
|---|----------|----------------------------|------|
| C1 | Écarter **tout le groupe** en conflit plutôt que d'en garder une ligne, est-ce la bonne lecture du guide ? | Groupe entier en attente de règle | choix 28 |
| C2 | Les avertissements des contrats (`warning`) en simple drapeau, les erreurs (`error`) en quarantaine : sévérités correctes ? | `warning` → drapeau, `error` → quarantaine | choix 31 |
| C3 | Comparer les valeurs **par machine** (et non par modèle ou sur l'ensemble) ? | Par machine ; modèles comparés dans les graphiques | choix 32, 44 |
| C4 | Garder les valeurs atypiques (simple drapeau) malgré leur nombre ? | Drapeau, aucune suppression (64 à 100 % sont suivies d'un incident) | choix 35, 36 |
| C5 | Ne pas reprendre en Silver les colonnes jamais alimentées (`is_active`, `created_at`, `updated_at`) ? | Non reprises, motif dans le dictionnaire | choix 21 |
| C6 | Rechargement complet du Silver à chaque exécution, sans historique en base ? | `DROP` + `CREATE`, historique dans les rapports datés | choix 38 |

---

## D. Décisions en attente de ta part

| # | Sujet | Situation |
|---|-------|-----------|
| D1 | Relire les choix Silver (colonne **Avis** : ✅ / ❌ / ❓) | `CHOIX_SILVER.md` (48 choix) : non rempli |
| D3 | Sévérités des avertissements des contrats (badge, doublons, capacité) | Laissées en `warning` ; dépend des réponses Q03, Q05, Q06 |
| D4 | Pull request de `feature/silver` vers `main` | Reportée le 27/11 (« pas pour le moment ») |
| D5 | Étape Gold : indicateurs, fenêtres de mesures avant incident, labels de panne | À définir |

_D2 (bug de la fiche d'identité) est dans [QUESTIONS_OUVERTES_BRONZE.md](QUESTIONS_OUVERTES_BRONZE.md)._
