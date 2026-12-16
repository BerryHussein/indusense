# Choix de conception — Gold

_Projet `indusense` — registre du 07/12/2026 (version gold-v1). Méthodologie : [METHODO_GOLD.md](METHODO_GOLD.md)._

Statuts : **Consigne** (consigne de la formation), **Document 18** (document DVC du formateur), **Client** (décision
du client / formateur via les formulaires), **Interprété** (adaptation à nos données), **Technique** (implémentation).
Colonne **Avis** à remplir : ✅ d'accord, ❌ à changer, ❓ à discuter.

| # | Thème | Choix | Statut | Avis |
|---|-------|-------|--------|------|
| 1 | Outils | pyarrow 26.0.1 + dvc 3.67.1 dans le projet (`uv add`), Python 3.15 vérifié ; plan de secours 3.13 inutile | Document 18 | |
| 2 | Outils | Atelier du document 18 dans un dossier séparé `../atelier_dvc_gold` avant d'initialiser DVC dans le projet | Document 18 | |
| 3 | Outils | Réserve locale `../dvc_gold_store` déclarée avec `--local` (chemin hors Git) | Document 18 | |
| 4 | Cible | Arrêt non planifié = maintenance **réactive** (les proactives ne sont pas des positifs) | Client (D5) | |
| 5 | Cible | Horizon 7 jours ; une prédiction par jour et par machine ; `t` = 00:00 UTC du lendemain | Client (G-Q1) | |
| 6 | Cible | Arrêt daté par l'incident, pas par la maintenance | Client (G-Q2) | |
| 7 | Cible | Lien = dernier incident de la **même machine** ≤ 24 h avant la maintenance ; `related_incident_id` écarté | Client (G-Q3) | |
| 8 | Cible | Incohérence du lien signalée dans le Silver : règle de contrat `equalsReference` (`warning`), contrat `machine` 1.2.0 | Client (G-Q3) | |
| 9 | Cible | Label inconnu (NA + motif) si `t + 7 j` > limite de maturité (fin de la maintenance − 24 h) ; jamais 0 | Interprété | |
| 10 | Cible | Colonnes d'explication du label gardées pour l'évaluation par arrêt, **interdites comme variables** | Interprété | |
| 11 | Variables | Fenêtres 24 h / 72 h / 7 j se terminant à `t` ; données strictement antérieures à `t` | Consigne | |
| 12 | Variables | 5 statistiques par mesure et par fenêtre (moyenne, écart-type, min, max, pente) | Interprété | |
| 13 | Variables | Fenêtre incomplète → valeur vide (rien d'estimé en phase 3) | Interprété | |
| 14 | Variables | Drapeaux Silver réutilisés comme variables (heures atypiques, limite physique, manquantes) | Interprété | |
| 15 | Variables | Aucune donnée opérateur (pseudonymes) dans le Gold | Client (Q06) | |
| 16 | Variables | Preuve de non-fuite par recalcul sur données tronquées (3 dates) | Ajouté | |
| 17 | Variables | Dictionnaire Gold **généré depuis le code** (une source de vérité) | Technique | |
| 18 | Manquants | Moins de 8 jours observés → ligne non utilisable (pas d'imputation de début de série) | Interprété | |
| 19 | Manquants | « Jamais survenu » → borne basse + indicateur `never_*` (aucune statistique apprise) | Interprété | |
| 20 | Manquants | Pas de médiane / report de dernière valeur (0 autre manquant) ; imputation médiane du train en sécurité dans le pipeline | Interprété | |
| 21 | Split | Temporel, commun à toutes les machines, jamais aléatoire | Consigne | |
| 22 | Split | Borne autorisée seulement à plus de 7 jours de tout arrêt | Interprété | |
| 23 | Split | Au moins 3 arrêts par partie, puis parts les plus proches de 70 / 15 / 15 (obtenu 53 / 15 / 32) | Interprété | |
| 24 | Split | Purge de 7 jours (horizon) avant chaque borne | Consigne | |
| 25 | Prétraitement | Deux niveaux : canonique (brut + `split`) et prêt pour le modèle | Document 18 + Consigne | |
| 26 | Prétraitement | `RobustScaler` (médiane / IQR), cohérent avec le Silver | Interprété | |
| 27 | Prétraitement | One-hot machine / modèle / ligne (catégories du train) ; criticité ordinale (ordre métier) | Interprété | |
| 28 | Prétraitement | Ajustement sur le train seulement ; réglages exportés en JSON | Document 18 | |
| 29 | Prétraitement | Aucun rééquilibrage (SMOTE) dans le Gold | Document 18 | |
| 30 | Export | Parquet pyarrow, sans index, ordre stable, types explicites, relecture comparée | Document 18 | |
| 31 | Export | Contrat Gold dans `contracts/gold/` (hors du validateur des sources) | Technique | |
| 32 | Export | Écriture reproductible (même md5) | Ajouté | |
| 33 | DVC | Deux pointeurs : `gold.parquet.dvc` et `model.dvc` (dossier) | Technique | |
| 34 | DVC | Fiche de version générée depuis les fichiers (`version_card`), version la plus récente en tête | Ajouté | |
| 35 | DVC | Tag `gold-v1` sur le commit des pointeurs ; push de la branche et du tag avec accord | Document 18 | |
| 36 | Périmètre | Pas de copie en base (`gold.*` PostgreSQL) ni de tables d'indicateurs D5 dans gold-v1 | Interprété | |

## Détail des choix interprétés

### #9 — Maturité des labels
Un incident ne devient « arrêt » qu'avec la maintenance réactive qui le suit (≤ 24 h). Au-delà de la fin des
données de maintenance − 24 h, l'absence d'arrêt n'est pas observée : le label est **inconnu**. Le forcer à 0
fabriquerait de faux négatifs à la fin de la période (et dans le test).

### #13, #18 — Pas d'estimation en début de série
Les 7 premiers jours d'une machine n'ont pas de fenêtre de 7 jours ni de « 7 jours précédents ». Les estimer
introduirait une valeur inventée ; les exclure ne coûte aucun positif (aucun arrêt dans ces jours).

### #19 — Borne basse « jamais »
`days_since_reactive` est vide sur 41 % des lignes : la machine n'a pas encore eu de maintenance réactive. Ce n'est
pas une mesure perdue, c'est une information. La borne basse (jours depuis le début de l'observation) reste vraie et
l'indicateur `never_reactive` dit au modèle qu'elle est censurée.

### #22, #23 — Bornes du split
Les arrêts sont irréguliers (aucun du 14/01 au 11/04/2026). Un découpage 70 / 15 / 15 sur le calendrier donnait 0
arrêt en validation. La contrainte « 3 arrêts par partie » impose de finir le train début décembre, d'où 53 / 15 / 32.
Alternative possible : déplacer la borne valid / test jusqu'au 04/04/2026 (valid plus long, test plus court).

### #26 — `RobustScaler`
Les valeurs atypiques sont conservées (signalées en Silver) : une mise à l'échelle par moyenne / écart-type en
serait déformée. Les modèles à arbres n'ont pas besoin d'échelle : ils peuvent utiliser le niveau canonique.

### #36 — Périmètre de gold-v1
La consigne demande un jeu de données pour l'apprentissage, livré. Les indicateurs métier cochés en D5 (incidents par
machine et par mois, télémétrie journalière, taux d'utilisation) se dérivent du canonique ; à produire si le client
le souhaite (gold-v2 ou tables `gold.*`).
