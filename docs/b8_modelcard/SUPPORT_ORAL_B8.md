# B8 — Model card de `model-v2` : support pour l'oral

_Projet `indusense`, 16/12/2026. Ce document sert de **fil conducteur pour présenter** le module B8 : la procédure,
les choix et leurs raisons, et les questions probables._

Où trouver le reste :
- la fiche elle-même : [MODEL_CARD_MODEL_V2.md](MODEL_CARD_MODEL_V2.md) ;
- le détail des phases : [PLAN_B8.md](PLAN_B8.md) ;
- la source de chaque fait : [COLLECTE_B8.md](COLLECTE_B8.md) ;
- le notebook `IA_B8_ModelCard.ipynb`.

---

## 1. Le contexte en 30 secondes

- **Le besoin (PO)** : le modèle est validé, mais seul son auteur sait *à quoi il sert, ce qu'il vaut, ce qu'il ne
  faut pas lui faire faire*. Il faut une fiche lisible par le client **et** par un auditeur.
- **Le modèle** : `model-v2`, une régression logistique qui signale chaque jour les machines à risque d'**arrêt non
  planifié dans les 7 jours**. Il a été produit le 09/12 (optimisation Optuna, suite de B5) et confirmé en B7.
- **Le format** : le **template officiel Hugging Face**, que tout le monde reconnaît. On ne crée pas de format.

> **À dire** : « Une model card, c'est la notice du modèle. Elle dit sur une page ce qu'il fait, sur quelles
> données, avec quelle performance, dans quelles limites, et comment l'utiliser. La nôtre suit le standard
> Hugging Face, et elle est générée par le code à partir des sources : elle ne peut pas mentir sur les chiffres. »

---

## 2. La procédure en 5 phases

| # | Phase | Ce qu'on a fait | Pourquoi |
|---|---|---|---|
| B8-0 | Collecte (étape 1) | Une fiche qui donne, pour chaque champ, sa valeur **et sa source** ; `model-v2` relu à l'identique (PR-AUC test 0,0724) | Rien n'est écrit de mémoire |
| B8-1 | Template (étape 2) | `modelcard.py` lit les sources et remplit le template **local**, réseau coupé | Fiche régénérable, sans copier-coller |
| B8-2 | Usages et limites (étape 3) | 3 usages, 7 cas hors périmètre, limites techniques, SHAP et socio-techniques, 7 recommandations, **encadré de confiance** | Le cœur de la consigne |
| B8-3 | Évaluation et impact (étape 4) | Résultats par arrêt, seuil et sa règle, CO₂ **mesuré** et **estimé**, `model-index` | Chiffres de test + coût carbone |
| B8-4 | Livraison | Notebook, tests, liens dans le registre des modèles et le README | Retrouver et vérifier la fiche |

---

## 3. Les choix et leurs raisons

### Choix 1 — `model-v2` seul (B8-Q1)

C'est le modèle **validé**, recommandé par B7 pour la model card. Les exemples de la consigne s'appliquent à lui :
« signal faible, faux négatifs », « aucune décision automatique ». Les modèles de vision (B6) auraient pu avoir leur
fiche, mais ils ne sont pas « le modèle validé ».

### Choix 2 — La fiche dans `docs/`, pas à côté du modèle (B8-Q4)

Sur le Hub, la fiche est le `README.md` du dossier du modèle. Ici, ce dossier est versionné par **DVC**. Y ajouter un
fichier changerait son empreinte et casserait le tag `model-v2`. La fiche reste donc dans Git, et le modèle n'est pas
touché.

### Choix 3 — Générer la fiche par le code

Si un chiffre était recopié à la main, il pourrait diverger du modèle à la prochaine version. Ici, chaque chiffre est
**lu** dans une source versionnée. Des tests vérifient deux choses :
- les chiffres de la fiche sont égaux à ceux de la fiche technique ;
- l'exemple de code de la fiche redonne exactement les scores du modèle.

`build_model_card.py --check` dit si la fiche est à jour.

### Choix 4 — Titres en anglais, contenu en français (B8-Q7)

Les titres restent ceux du standard : un auditeur s'y retrouve. Le contenu est en français pour le client et
l'équipe de maintenance.

### Choix 5 — Un encadré « Quand faire confiance / quand se méfier » en tête (B8-Q9)

C'est la réponse au **point de réflexion** de la consigne. Les sections du template sont écrites pour un lecteur
technique. Un responsable de maintenance doit trouver la réponse **avant** toute métrique. L'encadré tient en 5
lignes :
- une règle d'usage en gras ;
- puis le chiffre qui la justifie, en mots courants.

### Choix 6 — Les facteurs par arrêt, pas par machine

Le template demande de détailler les résultats par « facteur ». Avec 5 arrêts au test sur 15 machines, un résultat
par machine ne veut rien dire. On détaille donc **par arrêt** : annoncé ou non, combien de jours avant. On écrit
aussi pourquoi on ne va pas plus loin.

### Choix 7 — Le CO₂ mesuré **et** estimé, sans les mélanger

- **Mesuré** par CodeCarbon en B7 : 0,0033 g.
- **Estimé** pour l'étude Optuna du 09/12, qui n'avait pas été mesurée : environ 0,19 g (29 W mesurés sur ce poste
  × 563 s). C'est étiqueté « ordre de grandeur ».

Écrire « non mesuré » aurait été exact mais incomplet ; présenter l'estimation comme une mesure aurait été faux.

### Choix 8 — Aucune donnée personnelle

- Auteur : « équipe projet indusense ».
- Contact : les issues du dépôt GitHub, **sans URL**, car l'adresse contient le nom du compte.
- Un test interdit toute adresse e-mail dans la fiche.

---

## 4. Les messages forts

1. **La fiche dit d'abord quand se méfier** :
   - environ 9 alertes sur 10 ne sont suivies d'aucune panne ;
   - 2 pannes sur 5 n'ont pas été annoncées ;
   - jamais de décision automatique.
2. **Le modèle est utile, mais modeste** : 4,8 fois mieux que le hasard. Il annonce 3 pannes sur 5, environ 4 jours
   avant, au prix de près de 5 jours de fausse alerte par semaine pour le parc.
3. **Les limites viennent des données** : 24 arrêts en tout, un seul parc, moins d'un an d'historique. La suite
   logique est d'avoir plus d'historique et un gold-v2, pas un modèle plus gros.
4. **La fiche est vérifiable** : chaque chiffre a une source, et le code la régénère à l'identique.

---

## 5. Questions probables et réponses

**« Pourquoi ne pas publier la fiche sur Hugging Face ? »**
Ce n'était pas demandé, et le projet interdit toute sortie réseau non autorisée. Les données sont celles d'une
formation, sans licence connue. La fiche est **compatible** avec le Hub : les métadonnées YAML et le `model-index`
sont relus par `huggingface_hub`.

**« La PR-AUC de 0,072 est très basse : le modèle sert-il à quelque chose ? »**
Le hasard donne 0,015 : le modèle est donc environ 5 fois meilleur. En pratique, il annonce 3 pannes sur 5, environ
4 jours avant. C'est une aide pour prioriser les inspections, pas un détecteur fiable, et la fiche le dit en tête.

**« Les 2 pannes manquées ne montrent-elles pas que le modèle rate les pannes ? »**
Elles tombent juste après la fin des données : on n'avait que 1 et 2 jours d'observation au lieu de 7. Le test ne
permet pas de savoir si elles auraient été annoncées. On le dit, sans en tirer de conclusion dans un sens ou dans
l'autre.

**« Pourquoi la ROC-AUC est-elle de 0,53 en validation et de 0,80 au test ? »**
Avec 3 arrêts en validation et 5 au test, ces mesures varient beaucoup. C'est pour cela que la fiche donne la PR-AUC
avec un intervalle de confiance calculé par arrêt, et qu'aucune décision n'a été prise sur le test.

**« Le modèle peut-il discriminer certaines machines ? »**
La machine n'est pas une entrée. Mais son modèle, sa ligne, son âge et sa capacité en sont (5 % de l'impact selon
SHAP). Les familles de machines qui ont souvent eu des pannes peuvent donc être plus signalées. La fiche le note, et
recommande de garder la maintenance préventive pour **toutes** les machines.

**« D'où vient l'estimation du CO₂ ? »**
De la puissance moyenne que CodeCarbon a mesurée sur ce poste en B7, multipliée par la durée de l'étude, lue dans la
base Optuna. C'est un ordre de grandeur, étiqueté comme tel, à côté de la mesure réelle.

**« Que se passe-t-il à la prochaine version du modèle ? »**
On met à jour les sources : le nouveau modèle et sa fiche technique, versionnés par DVC. On relance
`scripts/build_model_card.py`. Les tests signalent tout chiffre incohérent.

---

## 6. Démonstration possible (2 minutes)

```bash
uv run python scripts/build_model_card.py --check     # « fiche à jour »
uv run python scripts/build_model_card.py             # régénère la fiche ; champs vides : Funded by, Paper, Demo
uv run pytest tests/test_modelcard.py -q              # chiffres = sources, aucun e-mail, réseau coupé
```

Ouvrir ensuite [MODEL_CARD_MODEL_V2.md](MODEL_CARD_MODEL_V2.md) :
1. l'encadré de confiance ;
2. *Out-of-Scope Use* ;
3. le tableau par arrêt ;
4. *Environmental Impact*.
