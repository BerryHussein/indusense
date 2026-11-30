# Gold — Phase 4 : combler les manquants

- ProcessBeginAt: 30/11/2026 17:54:33
- ProcessEndAt: 30/11/2026 17:54:37
- Status: **OK**

## 1. Principe

Le Silver ne comble rien (Q02 : capteur muet ou machine à l'arrêt). Dans le Gold, chaque valeur manquante est expliquée avant d'être traitée :

| Cas | Cause | Traitement | Appris des données ? |
|-----|-------|------------|----------------------|
| Mesure horaire absente | capteur muet, arrêt (Q02) | absorbée par les fenêtres (moyenne des heures présentes) ; comptée dans `missing_hours_*` | non |
| Fenêtre incomplète en début de série | moins de 8 jours observés | ligne **non utilisable**, avec motif (rien n'est estimé) | non |
| « Jours depuis le dernier … » vide | aucun événement depuis le début de l'observation | borne basse (jours depuis le début de l'observation) + indicateur `never_*` | non |
| Autre manquant | — | aucun constaté ; s'il en apparaît dans une version future : médiane **ajustée sur le train** + indicateur, en phase 6 | oui, train seulement |

Aucun remplissage n'utilise de statistique (moyenne, médiane) : le traitement est identique quel que soit le split, sans fuite possible.

## 2. Contrôles

| Check | Status | Detail |
| --- | --- | --- |
| Aucune valeur manquante parmi les variables des lignes utilisables | OK | 5220 lignes utilisables |
| Labels inchangés | OK | - |
| Aucune valeur observée modifiée (seules les cases vides sont comblées) | OK | - |
| Indicateur = 1 exactement là où la valeur était vide | OK | - |
| Chaque ligne non utilisable a un motif | OK | - |
| Aucun réglage appris des données (pas de médiane, pas de moyenne) | OK | remplissages déterministes ; une imputation apprise se ferait sur le train en phase 6 |

## 3. Lignes utilisables pour l'apprentissage

| Category | Rows | Label 1 | Label 0 |
| --- | --- | --- | --- |
| utilisable | 5220 | 157 | 5063 |
| label non mûr | 270 | 0 | 0 |
| historique < 8 jours | 105 | 0 | 105 |

## 4. Registre d'imputation

| Column | Method | Indicator | Learned From Data | Filled (all rows) | Filled (usable rows) |
| --- | --- | --- | --- | --- | --- |
| days_since_maintenance | borne basse : jours depuis le début de l'observation + indicateur | never_maintenance | non | 210 | 105 |
| days_since_proactive | borne basse : jours depuis le début de l'observation + indicateur | never_proactive | non | 210 | 105 |
| days_since_reactive | borne basse : jours depuis le début de l'observation + indicateur | never_reactive | non | 2284 | 2138 |
| days_since_incident | borne basse : jours depuis le début de l'observation + indicateur | never_incident | non | 162 | 86 |

## 5. Manquants avant / après (lignes utilisables)

Avant (après la règle d'historique) :

| Feature | Missing (usable rows) |
| --- | --- |
| days_since_maintenance | 105 |
| days_since_proactive | 105 |
| days_since_reactive | 2138 |
| days_since_incident | 86 |

Après :

**Aucune valeur manquante.**
