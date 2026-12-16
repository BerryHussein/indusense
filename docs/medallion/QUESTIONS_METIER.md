# Registre des questions au métier

_Projet `indusense` — ouvert le 27/11/2026 (phase 1 Silver). Source des constats :
`artifacts/silver/2026-11-27/reception_164147.md` (régénérable avec `IA_Silver.ipynb`, partie 1)._

Ce que nous ne pouvons pas décider seuls. Une question sans réponse n'est **pas** remplacée par une supposition
silencieuse : le Silver applique la règle « Sans réponse » et la signale.
Mettre à jour **Statut** (ouverte / répondue / décidée), **Réponse** et **Décision** au fil des échanges.

> **30/11/2026** — réponses reçues pour Q02 à Q08, Q10 et Q11 : Formateur (rôle client), formulaire du 30/11/2026 (`docs/medallion/FORMULAIRE_SILVER.md`).

## Vue d'ensemble

| Id | Sujet | Interlocuteur | Statut |
|----|-------|---------------|--------|
| Q01 | Vides des sources stockés `'nan'` en Bronze | Formateur / équipe data | décidée |
| Q02 | Mesures de télémétrie absentes (≈ 0,7 % par mesure) | Maintenance / production | décidée |
| Q03 | 1 340 conflits `(machine_id, timestamp)` en télémétrie | Production / équipe capteurs | décidée |
| Q04 | Valeurs extrêmes répétées (limites physiques) | Équipe capteurs / maintenance | décidée |
| Q05 | Production horaire > capacité déclarée (27 %) | Méthodes / production | décidée |
| Q06 | Badge opérateur porté par plusieurs noms | RH / chef d'atelier | décidée |
| Q07 | Fuseau horaire des dates | Équipe SI | décidée |
| Q08 | Unités, agrégation et cadence de la télémétrie | Équipe capteurs | décidée |
| Q09 | Règle de `hash` du Bronze (NaN au lieu de null) | Formateur / équipe data | décidée |
| Q10 | Heures à production très faible (0 à 9 pièces) | Production | décidée |
| Q11 | Seuils de détection des valeurs atypiques | Formateur / maintenance | décidée |

## Détail

### Q01 — Vides des sources stockés `'nan'` en Bronze

- **Tables / colonnes** : `telemetry` (`temperature_c`, `pressure_bar`, `rotation_mean_rpm`), `machine`
  (`is_active`, `created_at`, `updated_at`), `maintenance` (`related_incident_id`, `created_at`, `updated_at`).
- **Constat** : 3 212 valeurs vides dans les sources sont stockées en Bronze sous le texte `'nan'` au lieu de `NULL`
  (effet de pandas 3 lors de l'ingestion) — écart avec `METHODO_BRONZE.md` (« vide → NULL »).
- **Question** : confirmer qu'un champ vide signifie « valeur non disponible » et non `0` ; corriger le Bronze ?
- **Sans réponse** : `'nan'` est lu comme une absence (`was_missing = true`), jamais comme `0`.
- **Réponse** : —
- **Décision** : 27/11 — **Bronze laissé en l'état** (choix de l'utilisateur). Le Silver lit `'nan'` comme une absence ; écart documenté.

### Q02 — Mesures de télémétrie absentes

- **Constat** : `temperature_c` 894 (0,66 %), `pressure_bar` 995 (0,73 %), `rotation_mean_rpm` 958 (0,71 %) ;
  2 828 lignes incomplètes, dont 19 avec deux mesures absentes. Absences diffuses sur toutes les machines et tous
  les mois (aucune machine ni période entièrement muette) — voir `figures_*/02_absences_machine_mois.png`.
- **Question** : cause (capteur muet, arrêt machine, perte réseau) ? Une durée de trou est-elle acceptable ?
- **Sans réponse** : pas d'imputation ; absence conservée et expliquée.
- **Réponse** (30/11, formateur) : causes = **capteur muet ou défaillant** et **machine à l'arrêt** ; laisser vide,
  aucune estimation en Silver.
- **Décision** : 30/11 — inchangé en Silver (aucune imputation, colonne `_missing`). Les trous seront traités dans le
  Gold, avec des réglages calculés sur le train uniquement (`docs/medallion/PLAN_GOLD.md`, phase 4).

### Q03 — Conflits `(machine_id, timestamp)` en télémétrie

- **Constat** : 2 686 lignes partagent la même clé (1 340 groupes : 1 334 paires, 6 triplets). **Aucune copie
  stricte** : tous les groupes ont un contenu différent, avec des écarts faibles (ex. `46.348` / `46.332` °C).
  Chaque machine a exactement 8 952 heures distinctes (aucune heure manquante) et 79 à 102 lignes en trop.
- **Constat phase 3** : dans les 1 340 groupes, `pieces_produced` est **toujours identique** ; seules les
  4 mesures diffèrent légèrement (tension 1 312 groupes, température 1 303, pression 1 301, rotation 1 299).
- **Question** : relevés répétés du même instant (lequel est correct ?) ou sous-mesures à agréger (moyenne) ?
  La clé (machine, heure) est-elle la bonne granularité ?
- **Constat phase 4** : écart maximal dans un groupe 0,09 unité, médian 0,013 (< 0,04 écart-type de la mesure,
  100 % des groupes sous 0,1 écart-type) → très probablement des **doubles transmissions** d'un même relevé.
  **Proposition à valider** : garder une ligne par groupe (ou la moyenne), en traçant la règle.
- **Sans réponse** : groupes entiers placés dans `silver._conflicts` (pas de « dernière ligne » arbitraire) —
  appliqué le 27/11 : 2 686 lignes.
- **Réponse** (30/11, formateur) : ce sont des **doubles transmissions** d'un même relevé ; **garder la 1re ligne**
  de chaque groupe et tracer les autres comme copies ; la clé (machine, heure) est la bonne granularité.
- **Décision** : 27/11 — statu quo en attendant la réponse. **30/11 — appliquée** : règle `duplicate_rule: keep_first`
  du dictionnaire v1.1.0 (telemetry) ; la 1re ligne source de chaque groupe est retenue (+1 340 lignes), les
  1 346 autres sont tracées dans `silver._copies` (motif, colonnes qui diffèrent, contenu gardé et écarté) ;
  `silver._conflicts` est vide. Clé `(machine_code, measured_at)` validée.

### Q04 — Valeurs extrêmes répétées

- **Constat** : `temperature_c = 80` ×24 (7 machines), `voltage_mean_v = 242` ×12, `rotation_mean_rpm = 1100` ×27
  et `= 1900` ×93. Exemple MACH-01 le 16/06/2025 : montée progressive jusqu'à 80 °C, plateau de 3 h, puis un incident
  « surchauffe » déclaré — voir `figures_*/05_exemple_plafond.png`.
- **Constat phase 3** : une saturation basse de plus, `pressure_bar = 160` ×31 (masquée en phase 1 par une
  ligne en conflit à 159,982). 100 % des lignes saturées sont suivies d'un incident dans les 24 h.
- **Question** : limites de mesure du capteur (saturation) ? Quelle plage physique réelle ?
- **Sans réponse** : drapeau « valeur saturée » (la mesure réelle peut être au-delà) ; valeur conservée.
- **Réponse** (30/11, formateur) : ce sont les **limites physiques réelles** des machines (pas une saturation du
  capteur) ; garder le drapeau. Plages physiques non fournies.
- **Décision** : 30/11 — drapeau conservé (méthode `saturation` dans le code), lu désormais comme « **limite physique
  atteinte** » : la valeur mesurée est la vraie valeur, pas une borne de capteur.

### Q05 — Production horaire supérieure à la capacité déclarée

- **Constat** : 37 136 lignes (27,4 %) dépassent `max_hourly_capacity_pieces`, de façon **uniforme** sur les
  15 machines (26 à 28 %). La production suit pourtant la capacité de chaque machine (médiane = 0,91–0,92 × capacité)
  et monte jusqu'à 1,34 × capacité — voir `figures_*/04_production_vs_capacite.png`.
- **Constat phase 4** : le ratio production / capacité a la même distribution sur les 15 machines et son
  3ᵉ quartile vaut 1,0 : la capacité correspond au ≈ 73ᵉ percentile de la production horaire.
- **Question** : la capacité est-elle une cadence **nominale** plutôt qu'un maximum ? Est-elle à jour ?
- **Sans réponse** : drapeau seulement ; aucun rejet.
- **Réponse** (30/11, formateur) : la capacité horaire est une **cadence nominale** (la dépasser est normal) ;
  **supprimer la règle** du contrat.
- **Décision** : 30/11 — règle `pieces_produced <= machine.max_hourly_capacity_pieces` retirée de
  `contracts/telemetry.yaml` (v1.1.0) ; plus aucun drapeau `contrat:` de capacité. Le ratio production / cadence
  reste une variable utile pour le Gold (taux d'utilisation pouvant dépasser 100 %).

### Q06 — Badge opérateur porté par plusieurs noms

- **Constat** : 698 lignes d'incidents (56 %) ont un badge associé à plusieurs noms (comparaison faite sur les
  valeurs pseudonymisées).
- **Question** : un badge est-il personnel ou partagé (badge d'équipe, réattribution) ? Lequel identifie l'opérateur ?
- **Sans réponse** : drapeau ; pas d'analyse « par opérateur ».
- **Réponse** (30/11, formateur) : badge **personnel** ; plusieurs noms pour un badge = **erreur de saisie**.
  Commentaire : « dans la production du silver, les données sont conservées mais déjà hachées, le gold n'utilise pas
  ces données » (identifiants cochés : nom et badge).
- **Décision** : 30/11 — inchangé : pseudonymes conservés en Silver, drapeau maintenu (warning) ; **aucune donnée
  opérateur dans le Gold**.

### Q07 — Fuseau horaire des dates

- **Constat** : `telemetry.timestamp` et `releves_incidents.date` + `time` sont en heure locale sans fuseau ;
  `maintenance.maintenance_at` porte un fuseau (`+00`).
- **Question** : dans quel fuseau sont saisies la télémétrie et les incidents ? Heure d'été / d'hiver gérée ?
- **Sans réponse** : heure locale naïve conservée ; rapprochement avec la maintenance à ± 1–2 h près.
- **Réponse** (30/11, formateur) : **UTC**, comme la maintenance.
- **Décision** : 30/11 — `telemetry.measured_at` et `releves_incidents.occurred_at` typées `TIMESTAMPTZ` en UTC
  (dictionnaire v1.1.0, `timezone: UTC`) ; les trois tables sont comparables directement, sans tolérance.

### Q08 — Unités, agrégation et cadence de la télémétrie

- **Constat** : unités déduites des noms de colonnes (°C, bar, V, tr/min, pièces) ; une ligne par machine et par heure.
- **Question** : confirmer les unités, le mode d'agrégation (moyenne horaire ?) et la cadence.
- **Sans réponse** : dictionnaire Silver marqué « à confirmer ».
- **Réponse** (30/11, formateur) : unités **confirmées** ; valeurs = **moyenne sur l'heure** ; **une mesure par heure**.
- **Décision** : 30/11 — dictionnaire v1.1.0 : unités et sens confirmés.

### Q09 — Règle de `hash` du Bronze

- **Constat** : pour les lignes incomplètes, le `hash` a été calculé avec `NaN` au lieu de `null`
  (200 / 200 lignes vérifiées) : écart avec la règle documentée (`METHODO_BRONZE.md` §6).
  Le hash reste déterministe et unique : aucun impact sur la détection des copies.
- **Question** : corriger le Bronze (vide → `NULL`, hash avec `null`) et recharger, ou documenter la règle réelle ?
- **Sans réponse** : hash utilisé tel quel ; écart documenté.
- **Réponse** : —
- **Décision** : 27/11 — **Bronze laissé en l'état** (choix de l'utilisateur). Hash utilisé tel quel ; la règle réelle (NaN pour une absence) est documentée.

### Q10 — Heures à production très faible

- **Constat** (phase 3) : 1 407 heures signalées par la méthode MAD sur `pieces_produced` sont des valeurs très basses
  (0 à 9 pièces, dont 238 à 0) au regard de la médiane de la machine.
- **Question** : s'agit-il d'arrêts (planifiés, pannes, changements de série) ? Existe-t-il un état machine
  (marche / arrêt) à joindre ?
- **Sans réponse** : drapeau `atypique_mad:pieces_produced`, ligne conservée.
- **Réponse** (30/11, formateur) : **arrêts planifiés**, **changements de série / réglages**, **ralentissements
  volontaires** (pas des pannes). État machine : source = `machine.sql` (maintenance).
- **Décision** : 30/11 — drapeau conservé, mais une faible production **n'est pas une panne**. Pour le Gold : les
  périodes de maintenance servent d'état machine (variable « en maintenance / temps depuis la maintenance »).

### Q11 — Seuils de détection des valeurs atypiques

- **Constat** (phase 3) : seuils standards (MAD 3,5 ; IQR 1,5 ; LOF 20 voisins / 1,5 ; saturation ≥ 10) → 7 260 lignes
  signalées (5,5 % des lignes retenues). Les lignes signalées sont suivies d'un incident dans 64 à 100 % des cas
  (16,8 % en moyenne).
- **Question** : ces seuils conviennent-ils ? Faut-il des bornes physiques par modèle de machine ?
- **Sans réponse** : seuils standards, enregistrés dans `silver._run_log.parameters`.
- **Réponse** (30/11, formateur) : **garder les seuils standards**, comparaison **par machine** (« les machines sont
  utilisées différemment »).
- **Décision** : 30/11 — inchangé (MAD 3,5 ; IQR 1,5 ; LOF 20 / 1,5 ; saturation ≥ 10 ; par machine).
