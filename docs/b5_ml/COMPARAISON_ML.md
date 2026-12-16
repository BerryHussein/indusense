# Comparaison de trois modèles — prédiction des arrêts non planifiés

_Projet `indusense` — 09/12/2026. Plan : [PLAN_ML_COMPARAISON.md](PLAN_ML_COMPARAISON.md) ; décisions :
[FORMULAIRE_ML_COMPARAISON.md](FORMULAIRE_ML_COMPARAISON.md) ; notebook : `IA_ML_Comparaison.ipynb` ; code :
`src/indusense/ml_compare.py`. Références : [ALGORITHMES_ML.md](ALGORITHMES_ML.md),
[METRIQUES_ML.md](METRIQUES_ML.md)._

## En bref

| | Régression logistique (`model-v1`) | Gradient boosting | Forêt aléatoire |
|---|---|---|---|
| PR-AUC sur le test (hasard = 0,015) | **0,055** | 0,042 | 0,023 |
| Écart avec la logistique (IC 90 %) | — | −0,013 (−0,051 ; +0,030) : **non significatif** | −0,032 (−0,069 ; −0,005) : **significativement moins bon** |
| Fausses alertes par semaine (parc de 15 machines) | **6,7** | 66,8 | 103,4 |
| Temps d'entraînement / taille | 0,1 s / 27 Ko | 18,6 s / 454 Ko | 2,4 s / 1 069 Ko |
| Explication d'une alerte | coefficients signés | importance sans le sens de l'effet | importance sans le sens de l'effet |

**Recommandation : garder la régression logistique `model-v1`.** Elle est la meilleure sur toutes les métriques,
la moins chère, la seule dont les alertes sont exploitables, et la seule qu'on puisse expliquer à un technicien. Les
deux modèles à arbres sur-apprennent les 16 arrêts d'apprentissage.

---

## 1. La problématique

- **Question** : « cette machine va-t-elle subir un arrêt non planifié dans les 7 jours ? », posée chaque jour pour
  chacune des 15 machines.
- **Tâche** : classification binaire supervisée sur données tabulaires (`ALGORITHMES_ML.md`, repères).
- **Données** : Gold du projet, **gold-v1**. 5 040 lignes utilisables, 122 colonnes (mesures de capteurs sur 24 h,
  72 h et 7 jours, incidents, maintenances, qualité, calendrier, caractéristiques des machines). L'identité de la
  machine est retirée (décision M14 de B5).
- **Découpage temporel** fourni par le Gold, avec une purge de 7 jours entre les parties :

| Partie | Période | Lignes | Positifs | Arrêts |
|---|---|---|---|---|
| Train | 06/2025 → 12/2025 | 2 685 | 112 (4,2 %) | 16 |
| Validation | 12/2025 → 01/2026 | 765 | 21 (2,7 %) | 3 |
| Test | 02/2026 → 05/2026 | 1 590 | 24 (1,5 %) | 5 |

Les deux difficultés de ces données conditionnent toute la comparaison :

- **les pannes sont rares** : 24 arrêts au total ;
- **chaque arrêt rend positives 7 journées consécutives**, très semblables entre elles.

## 2. Le modèle de référence et ses limites

`model-v1` est une **régression logistique**. La consigne parle de « régression linéaire » : la logistique est le
modèle linéaire adapté à une classification (`ALGORITHMES_ML.md` § 1.2).

Ses réglages :

- préprocesseur du Gold : médiane, `RobustScaler`, one-hot du modèle et de la ligne, criticité ordinale ;
- `class_weight="balanced"` ;
- `C` = 0,001, choisi sur la validation ;
- seuil 0,5957, choisi au F2 sur la validation.

Le modèle est versionné avec DVC (`docs/MODEL_VERSIONS.md`).

Ses limites, en tant que modèle linéaire :

- un seul coefficient par variable : il ne capte **ni les effets de seuil** (risque qui ne monte qu'au-delà de 2
  incidents en 7 jours) **ni les interactions** (hausse de température **et** incident récent) ;
- il est gêné par les **variables très corrélées** : les fenêtres 24 h, 72 h et 7 j d'une même mesure ont des
  coefficients écrasés par la forte régularisation ;
- il dépend de l'**échelle** des variables et des valeurs atypiques, d'où la mise à l'échelle obligatoire.

## 3. Les deux modèles alternatifs

Tous deux viennent du rapport `ALGORITHMES_ML.md`. Ils traitent la même tâche avec les mêmes 122 colonnes, et ce
sont des **ensembles d'arbres**. Un arbre procède par questions successives (« incidents_7d > 2 ? »). Il capte donc
naturellement les seuils et les interactions, et il est insensible à l'échelle.

| | Forêt aléatoire (§ 1.8) | Gradient boosting (§ 1.9) |
|---|---|---|
| Principe | 500 arbres indépendants, chacun sur un échantillon tiré avec remise ; on fait la moyenne de leurs votes | des arbres courts ajoutés un à un, chacun corrige les erreurs des précédents |
| Limite du linéaire qu'il dépasse | non-linéarités, effets de seuil, interactions ; insensible à l'échelle, aux valeurs atypiques et aux variables corrélées | les mêmes, avec une correction progressive des erreurs ; souvent le plus performant sur données tabulaires |
| Atout attendu ici | robuste avec peu de positifs, peu de réglages | plus fin |
| Risque attendu ici | scores peu calibrés, modèle volumineux | sur-apprentissage avec 16 arrêts |
| Classe scikit-learn | `RandomForestClassifier` | `HistGradientBoostingClassifier` |

**Écartés** :

- les SVM à noyau : lents, peu interprétables ;
- les KNN : les distances perdent leur sens en 126 dimensions ;
- le perceptron multicouche : trop peu de données ;
- Naive Bayes : l'indépendance des variables est fausse ici.

## 4. Un protocole équitable

| Règle | Application |
|---|---|
| Mêmes données | gold-v1 (md5 `d415e3c3…`), mêmes 5 040 lignes, mêmes 122 colonnes |
| Même prétraitement | le même préprocesseur pour les trois modèles, donc 126 variables identiques en entrée. Pour un arbre, la mise à l'échelle ne change rien. |
| Même découpage | apprentissage sur le **train seul** pour les trois |
| Même déséquilibre | pondération des classes (`balanced` ou `balanced_subsample`) ; pas de SMOTE |
| Même protocole de réglage | hyperparamètres puis seuil F2 choisis **sur la validation**, par une règle **écrite avant** de voir les résultats |
| Test | lu **une seule fois** par modèle, modèles et seuils figés ; jamais utilisé pour régler |
| Référence | `model-v1` **rechargé** depuis DVC, pas réentraîné |
| Reproductibilité | graines fixées ; mêmes résultats à chaque exécution (contrôlé) |

**Biais à signaler** : le test avait déjà été lu pour `model-v1` (B5). Les choix des alternatives ont donc été
entièrement définis avant leur passage sur le test, et les grilles n'ont pas été modifiées après avoir vu la
validation.

## 5. Hyperparamètres et façon de les choisir

**Méthode** : recherche **systématique** sur une petite grille, la même méthode que pour `C` de la logistique.

- Chaque combinaison est ajustée sur le train et mesurée sur la validation.
- **Règle** : la PR-AUC de validation la plus haute ; à 0,001 près, la combinaison la plus simple.
- Les **valeurs par défaut** de scikit-learn sont évaluées en plus, pour mesurer l'apport du réglage.

| Modèle | Fixés (non réglés) | Grille | Retenu |
|---|---|---|---|
| Logistique | `class_weight="balanced"`, L2 | `C` ∈ {0,001 ; 0,01 ; 0,1 ; 1 ; 10} | `C` = 0,001 |
| Forêt (18 combinaisons) | 500 arbres, `balanced_subsample`, graine 0 | `max_depth` ∈ {4, 8, aucune} ; `min_samples_leaf` ∈ {5, 20, 50} ; `max_features` ∈ {`sqrt`, 0,3} | profondeur 4, feuilles ≥ 5, `sqrt` |
| Boosting (32 combinaisons) | `balanced`, graine 0, **`early_stopping=False`** | `learning_rate` ∈ {0,03 ; 0,1} ; `max_iter` ∈ {100, 300} ; `max_leaf_nodes` ∈ {7, 15} ; `min_samples_leaf` ∈ {20, 50} ; `l2_regularization` ∈ {0, 1} | 0,1 ; 300 ; 7 ; 50 ; 1 |

**L'arrêt anticipé du boosting est désactivé.** scikit-learn le calcule sur une validation interne tirée **au
hasard** dans le train, ce qui mélangerait passé et avenir (fuite temporelle). Le nombre d'arbres est donc réglé par
la grille.

**Apport du réglage** (PR-AUC de validation) :

| Modèle | Valeurs par défaut | Réglé |
|---|---|---|
| Forêt | 0,071 | 0,079 |
| Boosting | 0,023 | 0,034 |

Le réglage aide un peu, sans changer le classement. Dans les deux cas, la combinaison retenue est **la plus
contrainte** (arbres courts, feuilles larges, régularisation), comme `C` = 0,001 pour la logistique. Sur ces données,
moins le modèle mémorise, mieux il généralise.

## 6. Les métriques et pourquoi (`METRIQUES_ML.md` § 7)

| Métrique | Rôle | Pourquoi |
|---|---|---|
| **PR-AUC** et son plancher | principale, qualité du classement | positifs rares (§ 2.10) ; lue rapportée au taux de positifs |
| Intervalle bootstrap **par arrêt** | incertitude | 5 arrêts dans le test (§ 5.3) ; tirage par blocs : un bloc par arrêt, un par machine et par semaine |
| **Différence de PR-AUC, bootstrap apparié** | significativité | mêmes tirages pour les trois modèles ; un intervalle qui contient 0 signifie un écart non démontré |
| ROC-AUC | complément | indépendante de la prévalence (§ 2.9) |
| Précision, rappel, F2, MCC, matrice de confusion | la décision au seuil | § 2.3 à 2.7, § 2.13 |
| Part des négatifs en alerte, référence « toujours alerter » | juger le seuil | un seuil qui met tout en alerte « annonce » toutes les pannes sans rien apprendre |
| Arrêts annoncés, anticipation, fausses alertes par semaine | ce que voit l'exploitation | § 4.5 |
| Temps, taille, nombre de réglages, type d'explication | le prix | demandé par la consigne |

**Écartées** :

- l'accuracy : le piège démontré en B5, 98,5 % sans aucune panne détectée ;
- la log loss et le score de Brier : les scores pondérés ne sont pas des probabilités.

## 7. Résultats

### 7.1 Validation : réglages et seuils (3 arrêts, plancher 0,028)

| Modèle | PR-AUC (IC 90 %) | PR-AUC train | ROC-AUC | Négatifs en alerte | Fausses alertes / semaine |
|---|---|---|---|---|---|
| **Logistique** | **0,095** (0,038 – 0,166) | 0,23 | 0,52 | **5 %** | **5,1** |
| Forêt | 0,079 (0,016 – 0,183) | 0,92 | 0,38 | 99 % | 101,3 |
| Boosting | 0,034 (0,026 – 0,071) | 1,00 | 0,55 | 58 % | 59,4 |

- **Sur-apprentissage** des arbres : ils reconnaissent presque parfaitement les arrêts du train (PR-AUC de 0,92 et
  1,00), puis tombent près du hasard en validation.
- **Seuils dégénérés** : faute d'une séparation suffisante, le F2 maximal est atteint en alertant presque tout le
  temps. Le F2 de la forêt (0,125) est celui de « toujours alerter » (0,124).

### 7.2 Test : la comparaison (5 arrêts, plancher 0,015, lu une seule fois)

| Modèle | PR-AUC (IC 90 %) | × plancher | ROC-AUC | Précision | Rappel | F2 | MCC | VP / FP / FN | Négatifs en alerte | Arrêts annoncés | Fausses alertes / semaine |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **Logistique** | **0,055** (0,025 – 0,113) | **3,6** | **0,79** | **0,064** | 0,29 | **0,171** | **0,109** | 7 / 102 / 17 | **6,5 %** | 3 / 5 | **6,7** |
| Boosting | 0,042 (0,011 – 0,124) | 2,8 | 0,73 | 0,020 | 0,88 | 0,093 | 0,059 | 21 / 1 011 / 3 | 65 % | 4 / 5* | 66,8 |
| Forêt | 0,023 (0,008 – 0,068) | 1,5 | 0,51 | 0,015 | 1,00 | 0,071 | 0,000 | 24 / 1 566 / 0 | 100 % | 5 / 5* | 103,4 |
| *Toujours alerter* | — | — | — | 0,015 | 1,00 | 0,071 | — | 24 / 1 566 / 0 | 100 % | 5 / 5 | 103,4 |

\* « Annoncés » parce que le modèle alerte presque tous les jours. La forêt est **identique** à « toujours alerter ».

**Arrêt par arrêt** : la logistique annonce les 3 arrêts observés en entier, 1,0, 6,0 et 5,4 jours avant. Les 2
arrêts de fin mai n'ont que 2 et 1 journées observées (limite de maturité des labels), et aucun modèle ne les annonce
sans alerter en permanence.

### 7.3 L'écart est-il significatif ? (bootstrap apparié, 1 000 tirages)

| Comparaison | Écart de PR-AUC | IC 90 % | L'alternative fait mieux dans… | Conclusion |
|---|---|---|---|---|
| Forêt − logistique | −0,032 | (−0,069 ; −0,005) | 3 % des tirages | **la logistique est significativement meilleure** |
| Boosting − logistique | −0,013 | (−0,051 ; +0,030) | 24 % des tirages | **non départagés** |

### 7.4 Le prix

| Critère | Logistique | Forêt | Boosting |
|---|---|---|---|
| Entraînement (médiane de 3) | **0,1 s** | 2,4 s | 18,6 s |
| Prédiction de 1 000 lignes | **28 ms** | 237 ms | 46 ms |
| Taille du modèle | **27 Ko** | 1 069 Ko | 454 Ko |
| Hyperparamètres réglés | **1** | 3 | 5 |
| Mise à l'échelle nécessaire | oui | non | non |
| Explication | **coefficients signés** : sens et force de chaque variable | importance seulement, 500 arbres | importance seulement, 300 arbres en chaîne |

Le boosting est lent ici à cause de la **pondération des classes** : environ 17 à 20 s par entraînement, contre
environ 1,5 s sans pondération.

### 7.5 Sur quoi chaque modèle s'appuie (importance par permutation sur la validation)

| Rang | Logistique | Forêt | Boosting |
|---|---|---|---|
| 1 | baisse de production sur 24 h | **âge de la machine** | jours depuis la dernière maintenance réactive |
| 2 | heures atypiques sur 24 h | jours depuis le dernier incident | incidents sur 7 jours |
| 3 | pression minimale sur 7 jours | incidents sur 7 jours | jours depuis le dernier incident |
| 4 | incidents sur 7 jours | heures de maintenance sur 30 jours | température maximale sur 7 jours |
| 5 | rotation minimale sur 7 jours | température maximale sur 72 h | heures atypiques sur 24 h |

**La forêt s'appuie d'abord sur l'âge et la capacité horaire de la machine.** La capacité prend 15 valeurs pour 15
machines : elle suffit à reconnaître chaque machine. La forêt **reconstitue l'identité de la machine** que nous avions
retirée en B5 (M14), parce qu'elle faisait sur-apprendre le modèle, et elle retombe dans le même travers. La
logistique, elle, s'appuie sur des **signaux d'exploitation récents**, cohérents avec le métier.

## 8. Analyse

**Quel modèle est le plus performant ?** La **régression logistique**, sur toutes les métriques :

- la meilleure PR-AUC (3,6 fois le hasard) et la meilleure ROC-AUC ;
- le seul seuil qui sépare réellement : 6,5 % des journées en alerte ;
- le meilleur F2 et le meilleur MCC.

Le boosting arrive second. La forêt ne fait pas mieux qu'une alerte permanente.

**L'écart est-il significatif ?**

- Contre la forêt, **oui** : l'intervalle de la différence est entièrement négatif.
- Contre le boosting, **non** en PR-AUC : l'intervalle contient 0, avec seulement 5 arrêts dans le test. En revanche,
  l'écart **au seuil** est massif et sans ambiguïté : 66,8 fausses alertes par semaine contre 6,7, soit environ 10
  fois plus d'interventions inutiles. Ce prix paie un seul arrêt annoncé en plus : celui de MACH-12, qui n'a qu'une
  journée observée et n'est « annoncé » que parce que 65 % des journées sont en alerte.

**Pourquoi les arbres échouent ici**, alors qu'ils dominent souvent sur données tabulaires :

1. **Trop peu d'événements** : 16 arrêts, soit 112 journées positives très semblables par paquets de 7. Un arbre les
   isole facilement, d'où une PR-AUC de train de 0,92 à 1,00.
2. **Identité des machines retrouvée** : des variables propres à chaque machine (capacité, âge) permettent de
   reconnaître « les machines qui tombaient en panne dans le train ».
3. **Décalage dans le temps** : la saison change entre le train (été et automne) et le test (hiver et printemps). Un
   arbre n'extrapole pas hors des valeurs vues, alors que la logistique fortement régularisée reste stable.

Leur atout, capter seuils et interactions, ne peut pas s'exprimer avec si peu d'exemples.

**À quel prix ?** Les alternatives coûtent plus sur tous les plans, sans rien apporter :

- **temps** : 18 à 140 fois plus long à entraîner ;
- **taille** : 17 à 40 fois plus volumineux ;
- **interprétabilité** : on perd le sens des effets ;
- **complexité** : 3 à 5 hyperparamètres au lieu d'un, risque de sur-apprentissage, arrêt anticipé inutilisable.

## 9. Recommandation

**Retenir la régression logistique `model-v1`** comme modèle de prédiction des arrêts non planifiés. Elle reste le
modèle de référence ; aucun `model-v2` n'est produit (décisions C5 et C7).

| Critère (C7) | Verdict |
|---|---|
| Performance et significativité | logistique meilleure partout ; significativement meilleure que la forêt ; non départagée du boosting en PR-AUC |
| Résultat métier | logistique : 3 arrêts annoncés sur les 3 observés en entier, environ 1 fausse alerte par jour pour le parc ; les alternatives n'annoncent les arrêts qu'en alertant presque en permanence, ce que l'exploitation ne peut pas absorber |
| Interprétabilité | logistique : chaque alerte s'explique (« incidents récents, baisse de production, pression basse »), avec le sens de l'effet ; c'est indispensable pour qu'un technicien fasse confiance à l'alerte et sache quoi inspecter |
| Coût | logistique : 0,1 s d'entraînement, 27 Ko, un seul réglage ; réentraînement trivial quand les données évoluent |
| Règle de départage (C7) | écart non significatif avec le boosting, donc **le modèle le plus simple** ; aucun gain métier qui justifierait l'exception |

**Ce que la conclusion ne dit pas** : elle ne dit pas que les arbres sont mauvais en général. Ils sont inadaptés à
**ces** données, avec seulement 24 arrêts au total. Le choix serait à revoir :

- avec **beaucoup plus d'arrêts** (plusieurs années de données, un parc plus grand) ;
- avec des variables qui ne trahissent pas l'identité de la machine (capacité et âge en valeurs relatives ou par
  famille de machines) ;
- avec une validation plus solide que 3 arrêts : validation croisée temporelle sur plusieurs découpages.

Ce sont les pistes de B7 (optimisation), avec la calibration des probabilités.

## 10. Limites

- 24 arrêts au total : intervalles larges, et le boosting ne peut pas être départagé en PR-AUC.
- La validation (3 arrêts) est fragile pour régler des modèles aux nombreux hyperparamètres.
- Le test avait été lu pour `model-v1` avant cette comparaison. Les alternatives ont été réglées sans lui, avec des
  règles écrites d'avance.
- Les grilles sont volontairement petites (C2) : un réglage plus poussé des arbres reste possible en B7, mais il ne
  corrigerait ni le manque d'arrêts ni l'identification des machines.
