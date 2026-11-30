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

- Formulaire rempli par : ____
- Date : ____

---

## B. Questions au métier

### Q03 — Conflits de télémétrie (1 340 groupes, 2 686 lignes) ⭐ prioritaire

Même machine, même heure, production identique, mesures qui diffèrent d'au plus 0,09 unité.

**Nature des lignes en double :**

- [ ] Doubles transmissions d'un même relevé **(recommandé)**
- [ ] Sous-mesures de la même heure, à agréger
- [ ] Une seule ligne est correcte, l'autre est une erreur
- [ ] Ne sait pas

**Traitement à appliquer :**

- [ ] Garder la 1re ligne de chaque groupe, tracer les autres comme copies
- [ ] Remplacer le groupe par la **moyenne** des mesures
- [ ] Remplacer le groupe par la **médiane** des mesures
- [ ] Laisser les groupes en attente dans `silver._conflicts` **(actuel)**
- [ ] Autre : ____

**La clé (machine, heure) est-elle la bonne granularité ?**  [ ] Oui  [ ] Non → clé attendue : ____

Répondu par : ____ — Commentaire : ____

### Q05 — Production horaire supérieure à la capacité (37 136 lignes, 27 %) ⭐ prioritaire

La capacité horaire correspond au ≈ 73ᵉ percentile de la production, sur les 15 machines.

**Que représente `max_hourly_capacity_pieces` ?**

- [ ] Une **cadence nominale** (dépasser est normal) **(probable d'après les données)**
- [ ] Un **maximum** physique (les dépassements sont des erreurs)
- [ ] Une valeur **obsolète**, à mettre à jour → nouvelles valeurs fournies : ____
- [ ] Ne sait pas

**Traitement des dépassements :**

- [ ] Drapeau seulement, ligne conservée **(actuel)**
- [ ] Supprimer la règle du contrat (ce n'est pas une anomalie)
- [ ] Quarantaine des lignes au-delà de ____ × capacité
- [ ] Autre : ____

Répondu par : ____ — Commentaire : ____

### Q07 — Fuseau horaire des dates ⭐ prioritaire

Télémétrie et incidents sans fuseau ; maintenance en `+00` (UTC).

- [ ] Heure de Paris (`Europe/Paris`), avec changement d'heure été / hiver
- [ ] Heure de Paris, **sans** changement d'heure
- [ ] UTC, comme la maintenance
- [ ] Ne sait pas → garder l'heure locale naïve **(actuel)**
- [ ] Autre : ____

Répondu par : ____ — Commentaire : ____

### Q11 — Seuils de détection des valeurs atypiques ⭐ prioritaire

Aujourd'hui : MAD 3,5 ; IQR 1,5 ; LOF 20 voisins / 1,5 ; saturation ≥ 10 → 7 260 heures signalées (5,5 %).

- [ ] Garder les seuils standards **(actuel)**
- [ ] Plus stricts, moins de signalements (ex. MAD 5 ; IQR 3 ; LOF 2)
- [ ] Plus larges, plus de signalements (ex. MAD 3 ; IQR 1,5 ; LOF 1,3)
- [ ] Ajouter des bornes physiques par modèle de machine → fournies : ____
- [ ] Autre : ____

**Niveau de comparaison** :  [ ] par machine **(actuel)**  [ ] par modèle  [ ] toutes machines ensemble

Répondu par : ____ — Commentaire : ____

### Q02 — Mesures absentes (≈ 0,7 % par mesure)

**Cause principale** (plusieurs choix possibles) :

- [ ] Capteur muet ou défaillant
- [ ] Machine à l'arrêt
- [ ] Perte de transmission (réseau)
- [ ] Ne sait pas

**Traitement :**

- [ ] Laisser vide, aucune estimation **(actuel, recommandé en Silver)**
- [ ] Reprendre la dernière valeur connue, sur au plus ____ h
- [ ] Interpoler entre les mesures voisines (usage rétrospectif uniquement)
- [ ] Médiane de la machine
- [ ] Autre : ____

Répondu par : ____ — Commentaire : ____

### Q04 — Valeurs répétées (80 °C, 160 bar, 242 V, 1 100 et 1 900 tr/min)

- [ ] Limites de mesure du capteur (saturation) : la vraie valeur peut être au-delà
- [ ] Limites physiques réelles de la machine
- [ ] Valeurs de remplacement en cas d'erreur
- [ ] Ne sait pas

Plages physiques réelles (si connues) : température ____ ; pression ____ ; tension ____ ; rotation ____

**Traitement :**  [ ] Drapeau « saturation » **(actuel)**  [ ] Quarantaine  [ ] Autre : ____

Répondu par : ____ — Commentaire : ____

### Q06 — Badge porté par plusieurs noms (698 incidents)

- [ ] Badge **personnel** : l'association avec plusieurs noms est une erreur de saisie
- [ ] Badge **partagé** (équipe, poste)
- [ ] Badge **réattribué** dans le temps
- [ ] Ne sait pas

**Identifiant à retenir pour l'opérateur :**  [ ] le nom  [ ] le badge  [ ] aucun (pas d'analyse par opérateur) **(actuel)**

Répondu par : ____ — Commentaire : ____

### Q08 — Unités, agrégation et cadence de la télémétrie

**Unités** (°C, bar, V, tr/min, pièces) :  [ ] Confirmées  [ ] À corriger : ____

**Valeurs horaires :**

- [ ] Moyenne sur l'heure
- [ ] Valeur instantanée en début d'heure
- [ ] Autre : ____

**Cadence :**  [ ] une mesure par heure **(constaté)**  [ ] autre : ____

Répondu par : ____ — Commentaire : ____

### Q10 — Heures à très faible production (1 407 heures de 0 à 9 pièces, dont 238 à 0)

Plusieurs choix possibles.

- [ ] Arrêts planifiés (pauses, week-ends)
- [ ] Pannes
- [ ] Changements de série / réglages
- [ ] Ralentissements volontaires
- [ ] Ne sait pas

**Un état machine (marche / arrêt) existe-t-il ?**  [ ] Oui → source : ____  [ ] Non  [ ] Ne sait pas

Répondu par : ____ — Commentaire : ____

---

## C. Choix à valider (formateur)

### C1 — Groupes en conflit (choix 28)

- [ ] Écarter tout le groupe en attendant la règle métier **(actuel)**
- [ ] Garder une ligne par groupe dès maintenant
- [ ] Autre : ____

Commentaire : ____

### C2 — Sévérités des règles des contrats (choix 31)

- [ ] `warning` → drapeau, `error` → quarantaine **(actuel)**
- [ ] Passer certains `warning` en `error` → lesquels : ____
- [ ] Autre : ____

Commentaire : ____

### C3 — Niveau de comparaison des valeurs atypiques (choix 32)

- [ ] Par machine **(actuel)**
- [ ] Par modèle de machine
- [ ] Toutes machines ensemble
- [ ] Autre : ____

Commentaire : ____

### C4 — Traitement des valeurs atypiques (choix 35)

- [ ] Drapeau seulement, ligne conservée **(actuel, recommandé** : 64 à 100 % sont suivies d'un incident**)**
- [ ] Quarantaine des lignes signalées par plusieurs méthodes
- [ ] Suppression
- [ ] Autre : ____

Commentaire : ____

### C5 — Colonnes jamais alimentées (`is_active`, `created_at`, `updated_at`) (choix 21)

- [ ] Non reprises en Silver, motif documenté **(actuel)**
- [ ] Reprises avec la valeur `NULL`
- [ ] Reprises avec la valeur par défaut du script SQL (`TRUE`, `NOW()`)
- [ ] Autre : ____

Commentaire : ____

### C6 — Rechargement du Silver (choix 38)

- [ ] Rechargement complet, historique dans les rapports datés **(actuel)**
- [ ] Historisation en base (une version par exécution)
- [ ] Autre : ____

Commentaire : ____

---

## D. Tes décisions

### D1 — Relecture des choix Silver (colonne Avis de `CHOIX_SILVER.md`)

- [ ] Je les remplis maintenant
- [ ] Après les réponses du formateur
- [ ] Pas nécessaire

### D3 — Sévérités des avertissements des contrats (badge, doublons, capacité)

- [ ] Laisser en `warning` **(actuel)**
- [ ] Ajuster selon les réponses à Q03, Q05, Q06
- [ ] Autre : ____

### D4 — Pull request `feature/silver` → `main`

- [ ] Ouvrir maintenant
- [ ] Après validation du formateur
- [ ] Plus tard

### D5 — Étape Gold

**Quand ?**  [ ] Maintenant  [ ] Après les réponses aux questions prioritaires  [ ] Plus tard

**Indicateurs souhaités** (plusieurs choix possibles) :

- [ ] Incidents par machine et par mois (nombre, sévérité, types)
- [ ] Télémétrie journalière par machine (moyenne, min, max, pièces produites)
- [ ] Taux d'utilisation (production / capacité)
- [ ] Synthèse maintenance (durées, proactive / réactive, temps moyen entre pannes)
- [ ] Jeu de données pour la prédiction de panne (fenêtres de mesures avant incident + label)
- [ ] Autre : ____

---

_Une fois rempli : « reporte les réponses du formulaire »._
