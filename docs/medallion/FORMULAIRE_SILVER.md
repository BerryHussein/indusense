# Formulaire — questions ouvertes Silver

_Projet `indusense` — version du 30/11/2026. Contexte détaillé : [QUESTIONS_OUVERTES_SILVER.md](QUESTIONS_OUVERTES_SILVER.md),
[QUESTIONS_METIER.md](QUESTIONS_METIER.md), [CHOIX_SILVER.md](CHOIX_SILVER.md). Formulaire Bronze :
[FORMULAIRE_BRONZE.md](FORMULAIRE_BRONZE.md)._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf mention « plusieurs choix ».
3. Compléter les `____` si besoin, et la ligne **Commentaire** librement.
4. Indiquer qui a répondu (`Répondu par`) : formateur, métier, toi…
5. Quand c'est rempli, demander à Claude de « reporter les réponses du formulaire » : elles seront recopiées dans les
   registres (Réponse, Décision, Statut) et les traitements concernés seront proposés.

Repères : **(actuel)** = ce qui est appliqué aujourd'hui ; **(recommandé)** = proposition argumentée dans les registres.

- Formulaire rempli par : Formateur (rôle client)
- Date : 30/11/2026 — réponses reportées dans `QUESTIONS_METIER.md` et `CHOIX_SILVER.md` le même jour

---

## B. Questions au métier

### Q03 — Conflits de télémétrie (1 340 groupes, 2 686 lignes) ⭐ prioritaire

Même machine, même heure, production identique, mesures qui diffèrent d'au plus 0,09 unité.

**Nature des lignes en double :**

- [x] Doubles transmissions d'un même relevé **(recommandé)**
- [ ] Sous-mesures de la même heure, à agréger
- [ ] Une seule ligne est correcte, l'autre est une erreur
- [ ] Ne sait pas

**Traitement à appliquer :**

- [x] Garder la 1re ligne de chaque groupe, tracer les autres comme copies
- [ ] Remplacer le groupe par la **moyenne** des mesures
- [ ] Remplacer le groupe par la **médiane** des mesures
- [ ] Laisser les groupes en attente dans `silver._conflicts` **(actuel)**
- [ ] Autre : ____

**La clé (machine, heure) est-elle la bonne granularité ?**  [x] Oui  [ ] Non → clé attendue : ____

Répondu par : Formateur (rôle client) — Commentaire : ____

### Q05 — Production horaire supérieure à la capacité (37 136 lignes, 27 %) ⭐ prioritaire

La capacité horaire correspond au ≈ 73ᵉ percentile de la production, sur les 15 machines.

**Que représente `max_hourly_capacity_pieces` ?**

- [x] Une **cadence nominale** (dépasser est normal) **(probable d'après les données)**
- [ ] Un **maximum** physique (les dépassements sont des erreurs)
- [ ] Une valeur **obsolète**, à mettre à jour → nouvelles valeurs fournies : ____
- [ ] Ne sait pas

**Traitement des dépassements :**

- [ ] Drapeau seulement, ligne conservée **(actuel)**
- [x] Supprimer la règle du contrat (ce n'est pas une anomalie)
- [ ] Quarantaine des lignes au-delà de ____ × capacité
- [ ] Autre : ____

Répondu par : Formateur (rôle client) — Commentaire : ____

### Q07 — Fuseau horaire des dates ⭐ prioritaire

Télémétrie et incidents sans fuseau ; maintenance en `+00` (UTC).

- [ ] Heure de Paris (`Europe/Paris`), avec changement d'heure été / hiver
- [ ] Heure de Paris, **sans** changement d'heure
- [x] UTC, comme la maintenance
- [ ] Ne sait pas → garder l'heure locale naïve **(actuel)**
- [ ] Autre : ____

Répondu par : Formateur (rôle client) — Commentaire : ____

### Q11 — Seuils de détection des valeurs atypiques ⭐ prioritaire

Aujourd'hui : MAD 3,5 ; IQR 1,5 ; LOF 20 voisins / 1,5 ; saturation ≥ 10 → 7 260 heures signalées (5,5 %).

- [x] Garder les seuils standards **(actuel)**
- [ ] Plus stricts, moins de signalements (ex. MAD 5 ; IQR 3 ; LOF 2)
- [ ] Plus larges, plus de signalements (ex. MAD 3 ; IQR 1,5 ; LOF 1,3)
- [ ] Ajouter des bornes physiques par modèle de machine → fournies : ____
- [ ] Autre : ____

**Niveau de comparaison** :  [x] par machine **(actuel)**  [ ] par modèle  [ ] toutes machines ensemble

Répondu par : Formateur (rôle client) — Commentaire : Les machines sont utilisées différemment, donc, par machine

### Q02 — Mesures absentes (≈ 0,7 % par mesure)

**Cause principale** (plusieurs choix possibles) :

- [x] Capteur muet ou défaillant
- [x] Machine à l'arrêt
- [ ] Perte de transmission (réseau)
- [ ] Ne sait pas

**Traitement :**

- [x] Laisser vide, aucune estimation **(actuel, recommandé en Silver)**
- [ ] Reprendre la dernière valeur connue, sur au plus ____ h
- [ ] Interpoler entre les mesures voisines (usage rétrospectif uniquement)
- [ ] Médiane de la machine
- [ ] Autre : ____

Répondu par : Formateur (rôle client) — Commentaire : ____

### Q04 — Valeurs répétées (80 °C, 160 bar, 242 V, 1 100 et 1 900 tr/min)

- [ ] Limites de mesure du capteur (saturation) : la vraie valeur peut être au-delà
- [x] Limites physiques réelles de la machine
- [ ] Valeurs de remplacement en cas d'erreur
- [ ] Ne sait pas

Plages physiques réelles (si connues) : température ____ ; pression ____ ; tension ____ ; rotation ____

**Traitement :**  [x] Drapeau « saturation » **(actuel)**  [ ] Quarantaine  [ ] Autre : ____

Répondu par : Formateur (rôle client) — Commentaire : ____

### Q06 — Badge porté par plusieurs noms (698 incidents)

- [x] Badge **personnel** : l'association avec plusieurs noms est une erreur de saisie
- [ ] Badge **partagé** (équipe, poste)
- [ ] Badge **réattribué** dans le temps
- [ ] Ne sait pas

**Identifiant à retenir pour l'opérateur :**  [x] le nom  [x] le badge  [ ] aucun (pas d'analyse par opérateur) **(actuel)**

Répondu par : Formateur (rôle client) — Commentaire : Dans la production du silver, les données sont conservées mais déjà hachées, le gold n'utilise pas ces données

### Q08 — Unités, agrégation et cadence de la télémétrie

**Unités** (°C, bar, V, tr/min, pièces) :  [x] Confirmées  [ ] À corriger : ____

**Valeurs horaires :**

- [x] Moyenne sur l'heure
- [ ] Valeur instantanée en début d'heure
- [ ] Autre : ____

**Cadence :**  [x] une mesure par heure **(constaté)**  [ ] autre : ____

Répondu par : Formateur (rôle client) — Commentaire : ____

### Q10 — Heures à très faible production (1 407 heures de 0 à 9 pièces, dont 238 à 0)

Plusieurs choix possibles.

- [x] Arrêts planifiés (pauses, week-ends)
- [ ] Pannes
- [x] Changements de série / réglages
- [x] Ralentissements volontaires
- [ ] Ne sait pas

**Un état machine (marche / arrêt) existe-t-il ?**  [x] Oui → source : machine.sql (maintenance)  [ ] Non  [ ] Ne sait pas

Répondu par : Formateur (rôle client) — Commentaire : ____

---

## C. Choix à valider (formateur)

### C1 — Groupes en conflit (choix 28)

- [x] Écarter tout le groupe en attendant la règle métier **(actuel)**
- [ ] Garder une ligne par groupe dès maintenant
- [ ] Autre : ____

Commentaire : ____

### C2 — Sévérités des règles des contrats (choix 31)

- [x] `warning` → drapeau, `error` → quarantaine **(actuel)**
- [ ] Passer certains `warning` en `error` → lesquels : ____
- [ ] Autre : ____

Commentaire : ____

### C3 — Niveau de comparaison des valeurs atypiques (choix 32)

- [x] Par machine **(actuel)**
- [ ] Par modèle de machine
- [ ] Toutes machines ensemble
- [ ] Autre : ____

Commentaire : ____

### C4 — Traitement des valeurs atypiques (choix 35)

- [x] Drapeau seulement, ligne conservée **(actuel, recommandé** : 64 à 100 % sont suivies d'un incident**)**
- [ ] Quarantaine des lignes signalées par plusieurs méthodes
- [ ] Suppression
- [ ] Autre : ____

Commentaire : ____

### C5 — Colonnes jamais alimentées (`is_active`, `created_at`, `updated_at`) (choix 21)

- [ ] Non reprises en Silver, motif documenté **(actuel)**
- [x] Reprises avec la valeur `NULL`
- [ ] Reprises avec la valeur par défaut du script SQL (`TRUE`, `NOW()`)
- [ ] Autre : ____

Commentaire : C'est la règle on conserve et on normalise.... donc conservées, mais avec une valeur nulle (vérifier NULL AUTO en SQL)

### C6 — Rechargement du Silver (choix 38)

- [x] Rechargement complet, historique dans les rapports datés **(actuel)**
- [ ] Historisation en base (une version par exécution)
- [ ] Autre : ____

Commentaire : Si des choses doivent faire l'objet de modifications, alors, il faut repartir du Gold, pour jouer les transformations qui elles peuvent être ajustées mais il s'agit d'un autre jeu de données. Donc rechargement si aucune règle n'a changé sinon, règle numéro 2 à partir du Bronze

---

## D. Tes décisions

### D1 — Relecture des choix Silver (colonne Avis de `CHOIX_SILVER.md`)

- [x] Je les remplis maintenant
- [ ] Après les réponses du formateur
- [ ] Pas nécessaire

### D3 — Sévérités des avertissements des contrats (badge, doublons, capacité)

- [x] Laisser en `warning` **(actuel)**
- [ ] Ajuster selon les réponses à Q03, Q05, Q06
- [ ] Autre : ____

### D4 — Pull request `feature/silver` → `main`

- [ ] Ouvrir maintenant
- [x] Après validation du formateur
- [ ] Plus tard

### D5 — Étape Gold

**Quand ?**  [ ] Maintenant  [x] Après les réponses aux questions prioritaires  [ ] Plus tard

**Indicateurs souhaités** (plusieurs choix possibles) :

- [x] Incidents par machine et par mois (nombre, sévérité, types)
- [x] Télémétrie journalière par machine (moyenne, min, max, pièces produites)
- [x] Taux d'utilisation (production / capacité)
- [ ] Synthèse maintenance (durées, proactive / réactive, temps moyen entre pannes)
- [x] Jeu de données pour la prédiction de panne (fenêtres de mesures avant incident + label)
- [ ] Autre : On veut inférer les arrêts non planifiés, donc, seulement les maintenances réactives doivent être utilisées

---

## E. Nouvelles questions — préparation du Gold (ajoutées le 30/11)

Constats faits après application des réponses ci-dessus (Silver régénéré le 30/11). Détail :
[QUESTIONS_OUVERTES_SILVER.md](QUESTIONS_OUVERTES_SILVER.md) § E et [PLAN_GOLD.md](PLAN_GOLD.md).

- Formulaire E rempli par : Client (formateur)
- Date : 30/11/2026 — réponses reportées dans `PLAN_GOLD.md` et `QUESTIONS_OUVERTES_SILVER.md`

### G-Q1 — Peu d'arrêts non planifiés : 25 maintenances réactives seulement

25 maintenances réactives (et 90 proactives) pour 15 machines sur environ un an. Avec une prédiction par heure et un
horizon de 24 h : ≈ 0,5 % de lignes positives, et 3 ou 4 arrêts seulement dans la partie test.

**Horizon de prédiction** (« un arrêt non planifié dans les … ») :

- [ ] 24 h
- [ ] 48 h
- [x] 7 jours **(recommandé** : plus de positifs, délai d'action réaliste pour la maintenance**)**
- [ ] Autre : ____

**Fréquence des prédictions :**

- [ ] Une par heure et par machine (≈ 130 000 lignes)
- [x] Une par jour et par machine (≈ 5 600 lignes) **(recommandé** avec un horizon de plusieurs jours**)**
- [ ] Autre : ____

**Si le nombre d'arrêts reste trop faible :**

- [x] Garder la cible « maintenance réactive » et l'assumer (évaluation par arrêt, pas seulement par ligne) **(recommandé)**
- [ ] Élargir la cible aux incidents graves (sévérité ≥ ____)
- [ ] Élargir la cible à tous les incidents
- [ ] Autre : ____

Répondu par : Client (formateur) — non signé dans le formulaire, attribué comme G-Q2 — Commentaire : ____

### G-Q2 — Instant de l'arrêt non planifié

Entre un incident et la maintenance réactive qui lui est liée (`related_incident_id`), il s'écoule au moins 40 h,
**36 jours en médiane** et jusqu'à 103 jours (dates en UTC).

**Quel instant représente l'arrêt non planifié ?**

- [x] L'**incident** lié (`occurred_at`) : l'arrêt commence quand l'incident est déclaré **(recommandé** : plus proche des
      mesures qui le précèdent**)**
- [ ] La **maintenance** (`maintenance_at`) : l'arrêt a lieu au moment de l'intervention
- [ ] Les deux (deux cibles distinctes)
- [ ] Autre : ____

**Un délai de plusieurs semaines est-il normal** (attente de pièces, intervention planifiée après l'incident…) ?
[x] Oui  [ ] Non → erreur de date possible  [ ] Ne sait pas

Répondu par : CLient — Commentaire : ____

### G-Q3 — Lien incident ↔ maintenance réactive incohérent ⭐ bloquant (ajoutée le 30/11, phase 1 du Gold)

Constat de la réception du Silver (`artifacts/gold/2026-11-30/reception_165438.md`, § 4) :

- avec `related_incident_id` (lien de la source), **24 des 25** maintenances réactives sont sur **une autre machine**
  que l'incident lié, et le délai croît régulièrement avec le n° de maintenance (2 jours → 103 jours) ; les
  identifiants liés valent ≈ 0,7 × celui de l'incident plausible → lien probablement **décalé** à la génération ;
- chaque maintenance réactive suit un incident de **la même machine** de **0,1 à 3,9 h** (sévérité 3 à 5, surtout 4).

⚠️ Le délai « de plusieurs semaines » présenté pour G-Q2 venait de ce lien : la réponse G-Q2 est à confirmer.

| Lien | Arrêts | Limite de maturité | Jours-machine mûrs | Positifs | Mois sans arrêt connu |
|------|--------|--------------------|--------------------|----------|-----------------------|
| `related_incident_id` (source) | 25 | 17/02/2026 | 3 810 | 154 (4,0 %) | mars à juin 2026 |
| dernier incident de la même machine | 25 | 30/05/2026 | 5 340 | 159 (3,0 %) | juin 2026 |

**Quel lien utiliser pour dater l'arrêt non planifié ?**

- [x] Le **dernier incident de la même machine** avant la maintenance réactive **(recommandé** : même machine, délai de
      quelques heures, toute la période exploitable**)**
- [ ] `related_incident_id` tel quel (lien de la source, malgré les machines différentes)
- [ ] La **maintenance réactive** elle-même (`maintenance_at`, machine de la maintenance), sans passer par l'incident
- [ ] Autre : ____

**Délai maximal entre l'incident et la maintenance réactive** (pour lier un incident à une maintenance) :
[ ] 4 h  [x] 24 h  [ ] Autre : ____

**Faut-il signaler l'incohérence dans le Silver** (règle de contrat `warning` : machine de la maintenance = machine de
l'incident lié) ?  [x] Oui **(recommandé)**  [ ] Non

Répondu par : Client (formateur) — non signé dans le formulaire, attribué comme G-Q1 / G-Q2 — Commentaire : ____

---

_Une fois rempli : « reporte les réponses du formulaire »._
