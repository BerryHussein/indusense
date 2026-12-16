# Rapport de référence — Principales métriques d'évaluation en machine learning

_Projet `indusense` — 08/12/2026 — document de formation. Rapport associé : [ALGORITHMES_ML.md](ALGORITHMES_ML.md).
La section 7 relie chaque métrique à son usage sur notre jeu de données (gold-v1, modèle `model-v1`)._

## Objet

Ce rapport recense les principales métriques d'évaluation des modèles de machine learning. Il répond, pour chacune,
à trois questions :

1. **Comment se calcule-t-elle, et que mesure-t-elle concrètement ?** — la formule, puis sa traduction en langage
   courant.
2. **À quel type de problème s'applique-t-elle ?** — régression, classification, clustering ou autre (détection
   d'anomalies, classement / recommandation, prévision de séries temporelles, réduction de dimension).
3. **Quand la privilégier, quand s'en méfier ?** — les situations où elle éclaire la décision, et celles où elle
   trompe.

Chaque fiche donne aussi la fonction scikit-learn correspondante, pour passer de la théorie à la pratique.

## Repères

### Une métrique répond à une question métier

Aucune métrique n'est « la meilleure » dans l'absolu. Une métrique résume des milliers de prédictions en un nombre :
elle **choisit** ce qui compte (grosses erreurs, erreurs rares, classe minoritaire, ordre des scores…) et **ignore**
le reste. La bonne démarche :

1. écrire la question métier (« combien de pannes annoncées à l'avance, pour combien de fausses alertes ? ») ;
2. choisir **une métrique principale** qui la traduit, pour comparer les modèles et régler les hyperparamètres ;
3. ajouter des **métriques complémentaires** qui couvrent ses angles morts ;
4. comparer à une **référence naïve** (toujours la classe majoritaire, la moyenne, la valeur de la veille) : une
   métrique n'a de sens que relativement.

### La matrice de confusion (classification binaire)

La plupart des métriques de classification se calculent à partir de ces quatre cases. La classe « positive » est la
classe d'intérêt (souvent la plus rare : panne, fraude, maladie).

|  | Prédit positif | Prédit négatif |
|---|---|---|
| **Réellement positif** | **VP** — vrai positif (panne annoncée) | **FN** — faux négatif (panne manquée) |
| **Réellement négatif** | **FP** — faux positif (fausse alerte) | **VN** — vrai négatif (calme confirmé) |

`N = VP + FN + FP + VN` ; `P = VP + FN` (positifs réels) ; taux de positifs (prévalence) `= P / N`.

### Métriques à seuil et métriques de score

Un classifieur donne en général un **score** (une probabilité), puis un **seuil** le transforme en décision.

| Famille | Exemples | Ce qu'elle évalue |
|---|---|---|
| Métriques **à seuil** | accuracy, précision, rappel, F1, MCC | une décision précise (un seuil choisi) |
| Métriques **de classement** (tous les seuils) | ROC-AUC, PR-AUC | la capacité à classer les positifs avant les négatifs |
| Métriques **de probabilité** | log loss, score de Brier, calibration | la justesse des probabilités elles-mêmes |

Un bon modèle se choisit souvent avec une métrique de classement, puis son seuil se règle avec une métrique à seuil
qui reflète les coûts métier.

### Les types de problèmes

| Type | Le modèle produit… | Familles de métriques |
|---|---|---|
| **Régression** | un nombre | erreurs moyennes (MAE, RMSE), part de variance expliquée (R²), erreurs relatives (MAPE) |
| **Classification** | une classe et / ou une probabilité | matrice de confusion, précision / rappel, AUC, log loss |
| **Clustering** | des groupes | internes (silhouette, Davies-Bouldin) ou externes, si une vérité existe (ARI, NMI) |
| Autres | un score d'anomalie, un classement, une prévision, une projection | précision@k, NDCG, MASE, variance expliquée… |

## Tableau de synthèse

| # | Métrique | Problème | Mesure en une phrase | À privilégier | À s'en méfier |
|---|---|---|---|---|---|
| 1 | MAE | Régression | Erreur moyenne en valeur absolue, dans l'unité de la cible | Erreurs à interpréter simplement ; valeurs atypiques | Grosses erreurs à pénaliser fortement |
| 2 | MSE / RMSE | Régression | Erreur quadratique moyenne (RMSE : dans l'unité de la cible) | Grosses erreurs coûteuses ; fonction de perte standard | Valeurs atypiques dans la cible |
| 3 | R² | Régression | Part de la variance expliquée par rapport à la moyenne | Comparer des modèles sur les mêmes données | Comparer des jeux différents ; séries à tendance |
| 4 | MAPE / sMAPE | Régression | Erreur relative moyenne, en % | Communication métier, cibles toujours loin de 0 | Cibles proches de 0 ; asymétrie |
| 5 | RMSLE | Régression | Erreur sur le logarithme : erreur relative, sous-estimation pénalisée | Cibles positives sur plusieurs ordres de grandeur | Cibles négatives ; erreurs absolues qui comptent |
| 6 | Perte quantile (pinball) | Régression | Erreur d'une prédiction de quantile | Intervalles de prévision, coûts asymétriques | Usage comme métrique unique de précision |
| 7 | Accuracy | Classification | Part de prédictions correctes | Classes équilibrées, erreurs de même coût | **Classes déséquilibrées** |
| 8 | Balanced accuracy | Classification | Moyenne des rappels de chaque classe | Déséquilibre, lecture simple | Coûts d'erreur très différents |
| 9 | Précision | Classification | Part des alertes qui sont justes | Fausses alertes coûteuses | Utilisée seule (ignore les manqués) |
| 10 | Rappel (sensibilité) | Classification | Part des positifs détectés | Manquer un positif coûte cher | Utilisé seul (ignore les fausses alertes) |
| 11 | Spécificité | Classification | Part des négatifs reconnus | Dépistage, faux positifs à maîtriser | Classe négative écrasante (toujours haute) |
| 12 | F1 / Fβ | Classification | Moyenne harmonique de la précision et du rappel (β : poids du rappel) | Déséquilibre, compromis précision-rappel | Vrais négatifs ignorés ; coûts réels inconnus de β |
| 13 | MCC | Classification | Corrélation entre prédit et réel, sur les 4 cases | Déséquilibre, un seul nombre fiable | Lecture moins intuitive |
| 14 | Kappa de Cohen | Classification | Accord au-delà du hasard | Comparer à des annotateurs humains | Sensible à la prévalence |
| 15 | ROC-AUC | Classification | Probabilité qu'un positif soit mieux classé qu'un négatif | Classes assez équilibrées, comparer des classements | **Positifs très rares** (trop optimiste) |
| 16 | PR-AUC (average precision) | Classification | Précision moyenne sur tous les niveaux de rappel | **Positifs rares** | Comparer des jeux de prévalences différentes |
| 17 | Log loss | Classification | Pénalité des probabilités, très forte quand on se trompe avec assurance | Les probabilités servent à décider | Valeurs atypiques de probabilité ; lecture abstraite |
| 18 | Score de Brier / calibration | Classification | Écart entre probabilité prédite et fréquence observée | Probabilités utilisées comme risques | Positifs rares (Brier dominé par les négatifs) |
| 19 | Moyennes macro / micro / pondérée | Classification multiclasse | Façon d'agréger une métrique par classe | Macro : toutes les classes comptent autant | Micro : dominée par les grandes classes |
| 20 | Inertie (méthode du coude) | Clustering | Dispersion des points autour de leur centre | Choisir k pour k-means | Diminue toujours avec k ; groupes non sphériques |
| 21 | Silhouette | Clustering | Proximité à son groupe comparée au groupe voisin | Choisir k, comparer des partitions | Groupes non convexes, densités variables |
| 22 | Davies-Bouldin | Clustering | Ressemblance moyenne entre chaque groupe et son plus proche voisin (plus bas = mieux) | Comparaison rapide de partitions | Groupes non convexes |
| 23 | Calinski-Harabasz | Clustering | Rapport entre la dispersion entre groupes et dans les groupes | Choisir k, groupes compacts | Favorise les groupes sphériques |
| 24 | ARI / NMI / V-measure | Clustering (vérité connue) | Accord entre la partition trouvée et une partition de référence | Valider sur un jeu étiqueté | Sans vérité : inutilisables |
| 25 | Précision@k / rappel@k | Anomalies, classement | Justesse des k premiers résultats | Budget d'inspection limité | Choix de k arbitraire |
| 26 | NDCG / MAP | Classement, recommandation | Qualité de l'ordre, en favorisant le haut de liste | Moteurs de recherche, recommandation | Pertinences graduées à définir |
| 27 | MASE | Prévision de séries | Erreur comparée à une prévision naïve | Comparer des séries d'échelles différentes | Série naïve parfaite (division par ~0) |
| 28 | Variance expliquée / confiance | Réduction de dimension | Information conservée par la projection | Choisir le nombre d'axes (ACP) | t-SNE / UMAP : distances non conservées |
| 29 | Métriques par événement et métier | Tous | Coût, délai d'anticipation, alertes par semaine | Décision finale, communication | Hors d'un cadre défini à l'avance |

---

## 1. Régression

Notations : `y` valeur réelle, `ŷ` valeur prédite, `n` nombre d'exemples, `ȳ` moyenne des `y`.

### 1.1 MAE — erreur absolue moyenne

- **Calcul** : `MAE = (1/n) · Σ |y − ŷ|`.
- **Ce qu'elle mesure** : l'écart moyen entre prédiction et réalité, **dans l'unité de la cible**. « En moyenne, on
  se trompe de 1,8 °C. » Chaque erreur compte proportionnellement à sa taille.
- **Problème** : régression.
- **À privilégier** :
  - pour une lecture directe par le métier ;
  - quand la cible contient des valeurs atypiques qu'on ne veut pas laisser dominer ;
  - quand une erreur de 10 coûte vraiment deux fois une erreur de 5.
- **À s'en méfier** :
  - quand les grosses erreurs sont particulièrement graves : la MAE ne les distingue pas assez ;
  - pour comparer des cibles d'échelles différentes, car elle n'est pas normalisée.
- **Note** : le modèle qui minimise la MAE prédit la **médiane** ; celui qui minimise la MSE, la **moyenne**.
- **scikit-learn** : `mean_absolute_error`, `median_absolute_error` (version encore plus robuste).

### 1.2 MSE et RMSE — erreur quadratique (moyenne, et sa racine)

- **Calcul** : `MSE = (1/n) · Σ (y − ŷ)²` ; `RMSE = √MSE`.
- **Ce qu'elle mesure** : l'erreur moyenne, en **pénalisant fortement les grosses erreurs**. Une erreur de 10 pèse
  100 fois une erreur de 1. La RMSE revient à l'unité de la cible. On a toujours `RMSE ≥ MAE` ; un grand écart entre
  les deux signale quelques grosses erreurs.
- **Problème** : régression.
- **À privilégier** :
  - quand une grosse erreur est disproportionnellement coûteuse ;
  - comme fonction de perte standard (dérivable, liée à la loi normale).
- **À s'en méfier** :
  - avec des valeurs atypiques dans la cible : quelques points dominent le score ;
  - la MSE s'exprime en unité au carré, illisible pour le métier.
- **scikit-learn** : `mean_squared_error`, `root_mean_squared_error`.

### 1.3 R² — coefficient de détermination

- **Calcul** : `R² = 1 − Σ (y − ŷ)² / Σ (y − ȳ)²`.
- **Ce qu'elle mesure** : la part de la variabilité de la cible expliquée par le modèle, **par rapport à un modèle
  qui prédit toujours la moyenne**.
  - `R² = 1` : prédictions parfaites ;
  - `R² = 0` : pas mieux que la moyenne ;
  - `R² < 0` : pire que la moyenne (possible sur un jeu de test).
- **Problème** : régression.
- **À privilégier** : pour comparer plusieurs modèles **sur les mêmes données** ; il donne une idée sans unité de la
  qualité.
- **À s'en méfier** :
  - Pour comparer des jeux de données différents : le R² dépend de la variance de la cible, et une cible très
    variable donne facilement un R² élevé.
  - Pour les séries temporelles à tendance : un R² élevé peut simplement venir de la tendance, sans pouvoir
    prédictif.
  - En entraînement, le R² augmente toujours quand on ajoute des variables, d'où le **R² ajusté**, qui pénalise le
    nombre de variables.
  - Un bon R² ne dit rien de la taille de l'erreur : il faut toujours y associer MAE ou RMSE.
- **scikit-learn** : `r2_score`, `explained_variance_score` (proche, ignore le biais moyen).

### 1.4 MAPE et sMAPE — erreur relative (en pourcentage)

- **Calcul** : `MAPE = (100/n) · Σ |y − ŷ| / |y|` ; la sMAPE symétrique divise par `(|y| + |ŷ|) / 2`.
- **Ce qu'elle mesure** : l'erreur **relative** moyenne. « On se trompe de 4 % en moyenne. » Elle ne dépend pas de
  l'unité.
- **Problème** : régression, prévision.
- **À privilégier** :
  - pour communiquer avec le métier ;
  - pour comparer des séries d'ordres de grandeur différents, si la cible reste loin de 0.
- **À s'en méfier** :
  - **Cible proche de 0** : division par presque 0, la MAPE explose ou devient infinie (par exemple une production
    nulle un jour d'arrêt).
  - Elle est **asymétrique** : une sur-prédiction peut coûter jusqu'à l'infini, une sous-prédiction au plus 100 %.
    Elle pousse donc à sous-prédire.
- **scikit-learn** : `mean_absolute_percentage_error` (renvoie une fraction, pas un pourcentage).

### 1.5 RMSLE / MSLE — erreur logarithmique

- **Calcul** : `RMSLE = √[(1/n) · Σ (log(1 + ŷ) − log(1 + y))²]`.
- **Ce qu'elle mesure** : une erreur **relative**. Prédire 110 pour 100 coûte autant que 1 100 pour 1 000. Elle
  pénalise davantage la **sous-estimation** que la surestimation.
- **Problème** : régression avec cible positive.
- **À privilégier** : pour une cible qui s'étale sur plusieurs ordres de grandeur (ventes, durées, comptages), quand
  l'erreur relative compte plus que l'erreur absolue.
- **À s'en méfier** :
  - inutilisable avec des cibles négatives ;
  - peu lisible ;
  - à éviter quand les grosses valeurs absolues comptent (une grosse erreur sur un grand nombre est « écrasée »).
- **scikit-learn** : `mean_squared_log_error`, `root_mean_squared_log_error`.

### 1.6 Perte quantile (pinball loss)

- **Calcul** : pour le quantile `q`, une erreur vaut `q · (y − ŷ)` si on sous-estime, `(1 − q) · (ŷ − y)` si on
  surestime.
- **Ce qu'elle mesure** : la qualité d'une prévision de **quantile**, par exemple le niveau que la cible ne dépassera
  qu'une fois sur dix (`q = 0,9`). Elle permet de juger un **intervalle de prévision**, et pas seulement une valeur
  centrale.
- **Problème** : régression, prévision probabiliste.
- **À privilégier** :
  - quand l'incertitude compte (stock de sécurité, capacité) ;
  - quand les coûts sont asymétriques : manquer de pièces coûte plus que d'en avoir trop.
- **À s'en méfier** : ce n'est pas une métrique de précision générale. Il faut l'utiliser avec la **couverture**,
  c'est-à-dire la part des valeurs réelles réellement sous le quantile prédit.
- **scikit-learn** : `mean_pinball_loss`, `d2_pinball_score`.

---

## 2. Classification

### 2.1 Accuracy (exactitude, taux de bonnes réponses)

- **Calcul** : `accuracy = (VP + VN) / N`.
- **Ce qu'elle mesure** : la part de prédictions correctes, toutes classes confondues.
- **Problème** : classification (binaire, multiclasse).
- **À privilégier** : classes à peu près équilibrées et erreurs de coût comparable (reconnaissance de chiffres
  manuscrits, par exemple).
- **À s'en méfier** : **dès que les classes sont déséquilibrées**. Avec 2 % de pannes, un modèle qui répond toujours
  « pas de panne » obtient 98 % d'accuracy et ne détecte rien. C'est le **piège de l'accuracy**, démontré sur
  InduSense en phase 2 du ML : 95,8 % à 98,5 % pour 0 panne détectée.
- **scikit-learn** : `accuracy_score`.

### 2.2 Balanced accuracy (exactitude équilibrée)

- **Calcul** : moyenne des rappels de chaque classe ; en binaire, `(rappel + spécificité) / 2`.
- **Ce qu'elle mesure** : l'accuracy qu'on obtiendrait si toutes les classes avaient la même taille. Le modèle
  « toujours la majorité » obtient 0,5 en binaire.
- **Problème** : classification déséquilibrée.
- **À privilégier** : pour remplacer l'accuracy en gardant une lecture simple, avec un déséquilibre modéré.
- **À s'en méfier** :
  - Elle donne le même poids aux deux types d'erreur, ce qui est rarement le cas en métier.
  - Avec des positifs très rares, elle peut rester correcte alors que la plupart des alertes sont fausses : la
    précision n'apparaît pas.
- **scikit-learn** : `balanced_accuracy_score`.

### 2.3 Précision (valeur prédictive positive)

- **Calcul** : `précision = VP / (VP + FP)`.
- **Ce qu'elle mesure** : **quand le modèle donne l'alerte, à quelle fréquence a-t-il raison ?** Une précision de 0,25
  signifie qu'une alerte sur quatre correspond à une vraie panne.
- **Problème** : classification.
- **À privilégier** :
  - quand une **fausse alerte coûte cher** : arrêt de production pour rien, filtre anti-spam qui supprime un vrai
    courrier ;
  - quand les équipes risquent de **ne plus croire** un système qui crie au loup.
- **À s'en méfier** :
  - **Seule**, elle ne vaut rien : un modèle qui ne lance qu'une alerte, juste, a une précision de 100 % et manque
    toutes les autres pannes.
  - Elle dépend de la **prévalence** : à modèle égal, elle baisse quand les positifs se raréfient. Entre deux
    périodes, elle n'est donc pas directement comparable.
- **Attention au vocabulaire** : en français, « précision » désigne parfois l'accuracy dans le langage courant. Ici,
  c'est la *precision* anglaise.
- **scikit-learn** : `precision_score`.

### 2.4 Rappel (sensibilité, taux de vrais positifs)

- **Calcul** : `rappel = VP / (VP + FN)`.
- **Ce qu'elle mesure** : **parmi les positifs réels, quelle part le modèle détecte-t-il ?** Un rappel de 0,8 signifie
  que 8 pannes sur 10 sont annoncées.
- **Problème** : classification.
- **À privilégier** : quand **manquer un positif coûte cher**. Panne non anticipée, maladie non dépistée, fraude non
  bloquée.
- **À s'en méfier** :
  - **Seul**, il ne vaut rien : un modèle qui donne toujours l'alerte a un rappel de 100 %.
  - Il faut toujours le lire avec la précision ou le nombre d'alertes.
- **scikit-learn** : `recall_score`.

### 2.5 Spécificité (taux de vrais négatifs) et taux de faux positifs

- **Calcul** : `spécificité = VN / (VN + FP)` ; `taux de faux positifs = 1 − spécificité`.
- **Ce qu'elle mesure** : la part des négatifs correctement reconnus comme tels.
- **Problème** : classification, en particulier le dépistage médical, en paire avec la sensibilité.
- **À privilégier** : pour décrire un test de dépistage, en paire avec la sensibilité.
- **À s'en méfier** : avec une classe négative écrasante, elle reste presque toujours proche de 1. 99 % de
  spécificité sur 100 000 négatifs, c'est tout de même **1 000 fausses alertes**. Il vaut mieux compter les fausses
  alertes en nombre absolu, ou regarder la précision.
- **scikit-learn** : pas de fonction dédiée ; on la lit dans `confusion_matrix` ou on la calcule avec
  `recall_score(y, ŷ, pos_label=0)`.

### 2.6 F1 et Fβ

- **Calcul** :
  - `F1 = 2 · précision · rappel / (précision + rappel)`, la moyenne harmonique des deux ;
  - `Fβ = (1 + β²) · précision · rappel / (β² · précision + rappel)`.

  Avec `β = 2`, le rappel compte deux fois plus que la précision ; avec `β = 0,5`, c'est l'inverse.
- **Ce qu'elle mesure** : un compromis entre détecter les positifs et ne pas multiplier les fausses alertes. La
  moyenne harmonique est **basse dès qu'un des deux est bas** : pas de bon F1 avec un rappel nul.
- **Problème** : classification, surtout déséquilibrée.
- **À privilégier** :
  - pour résumer précision et rappel en un nombre ;
  - pour **choisir un seuil**. Le F2 est retenu pour InduSense (M7), parce qu'une panne manquée coûte plus qu'une
    inspection inutile.
- **À s'en méfier** :
  - Il ignore les vrais négatifs.
  - Il dépend du seuil et de la prévalence.
  - Le choix de β est une hypothèse de coût, souvent implicite : il vaut mieux l'expliciter, voire calculer
    directement un coût métier.
  - En multiclasse, il faut préciser la moyenne utilisée (voir 2.12).
- **scikit-learn** : `f1_score`, `fbeta_score`, `precision_recall_fscore_support`.

### 2.7 MCC — coefficient de corrélation de Matthews

- **Calcul** : `MCC = (VP·VN − FP·FN) / √[(VP+FP)(VP+FN)(VN+FP)(VN+FN)]`, entre −1 et +1.
- **Ce qu'elle mesure** : la corrélation entre prédiction et réalité, en utilisant **les quatre cases** de la matrice.
  - `+1` : parfait ;
  - `0` : pas mieux que le hasard ;
  - `−1` : tout faux.
- **Problème** : classification, en binaire surtout ; il existe une version multiclasse.
- **À privilégier** :
  - avec des classes déséquilibrées, quand on veut **un seul nombre fiable** à un seuil donné ;
  - il ne peut être bon que si le modèle réussit à la fois sur les positifs et sur les négatifs.
- **À s'en méfier** : sa lecture est moins intuitive pour le métier, et il traite les deux types d'erreur de façon
  symétrique.
- **scikit-learn** : `matthews_corrcoef`.

### 2.8 Kappa de Cohen

- **Calcul** : `κ = (accord observé − accord attendu par hasard) / (1 − accord attendu par hasard)`.
- **Ce qu'elle mesure** : l'accord entre le modèle et la vérité **au-delà de ce que le hasard donnerait**, compte tenu
  des fréquences de chaque classe.
- **Problème** : classification, et accord entre annotateurs humains.
- **À privilégier** : pour comparer un modèle à des **annotateurs humains**, ou mesurer leur accord entre eux. La
  version pondérée convient aux classes ordonnées (gravité 1 à 5).
- **À s'en méfier** : il est très sensible à la prévalence (paradoxe du kappa : accord élevé mais κ faible) ; ses
  seuils d'interprétation (« bon » au-dessus de 0,6) sont arbitraires.
- **scikit-learn** : `cohen_kappa_score`.

### 2.9 ROC-AUC — aire sous la courbe ROC

- **Calcul** : on trace le **rappel** en fonction du **taux de faux positifs** pour tous les seuils possibles ; l'AUC
  est l'aire sous cette courbe.
- **Ce qu'elle mesure** : la **probabilité qu'un positif tiré au hasard ait un score plus élevé qu'un négatif tiré au
  hasard**.
  - `0,5` : hasard ;
  - `1` : classement parfait.

  Elle ne dépend **ni du seuil ni de la prévalence**.
- **Problème** : classification binaire ; en multiclasse, versions un-contre-tous.
- **À privilégier** :
  - pour comparer la capacité de **classement** de plusieurs modèles avant de choisir un seuil ;
  - quand les classes sont modérément déséquilibrées et que les deux types d'erreur comptent.
- **À s'en méfier** :
  - **Avec des positifs très rares, elle est trop optimiste.** Le taux de faux positifs se calcule sur une énorme
    masse de négatifs : 1 % de faux positifs paraît négligeable sur la courbe, mais peut représenter 10 fois plus de
    fausses alertes que de vraies pannes. Une ROC-AUC de 0,90 peut cacher une précision de 10 %.
  - Elle résume aussi des seuils qu'on n'utilisera jamais.
- **scikit-learn** : `roc_auc_score`, `roc_curve`, `RocCurveDisplay`.

### 2.10 PR-AUC — aire sous la courbe précision-rappel (average precision)

- **Calcul** : on trace la **précision** en fonction du **rappel** pour tous les seuils.
  `average precision = Σ (Rₙ − Rₙ₋₁) · Pₙ`, la précision moyenne pondérée par les gains de rappel.
- **Ce qu'elle mesure** : la qualité du classement **vue depuis la classe rare** : quand on descend la liste des
  scores, les vrais positifs arrivent-ils en tête ?
  - Le **plancher** est le taux de positifs (un modèle au hasard) ;
  - `1` : classement parfait.
- **Problème** : classification binaire, surtout **déséquilibrée** ; détection d'anomalies avec vérité terrain.
- **À privilégier** :
  - **dès que les positifs sont rares** (pannes, fraudes, maladies rares) ;
  - quand ce qui compte, c'est la qualité des alertes en tête de liste.

  C'est la métrique principale retenue pour InduSense (M6). Plancher : 0,042 sur le train, 0,028 en validation,
  0,015 sur le test.
- **À s'en méfier** :
  - Elle **dépend de la prévalence** : une PR-AUC de 0,20 est excellente avec 1 % de positifs, médiocre avec 30 %.
    Il faut toujours la comparer à son plancher, et ne jamais comparer telles quelles des PR-AUC de jeux à
    prévalences différentes (valid 2,7 % contre test 1,5 % chez InduSense).
  - Avec très peu de positifs, elle est **instable** : un seul positif bien ou mal classé la fait varier fortement.
    Il faut un intervalle bootstrap.
  - L'interpolation trapézoïdale (`auc` sur la courbe PR) surestime : il faut préférer `average_precision_score`.
- **scikit-learn** : `average_precision_score`, `precision_recall_curve`, `PrecisionRecallDisplay`.

### 2.11 Log loss (entropie croisée) et score de Brier — qualité des probabilités

- **Calcul** :
  - `log loss = −(1/n) · Σ [y · log(p) + (1 − y) · log(1 − p)]` ;
  - `Brier = (1/n) · Σ (p − y)²`.
- **Ce qu'elles mesurent** : si les **probabilités** sont justes, et pas seulement leur ordre.
  - La log loss punit très fortement une erreur commise avec assurance : `p = 0,99` pour un négatif.
  - Le Brier est une erreur quadratique sur les probabilités, entre 0 (parfait) et 1.
- **Problème** : classification probabiliste.
- **À privilégier** :
  - quand la probabilité est utilisée **comme un risque** : planifier selon un risque à 30 %, calculer un coût
    attendu, combiner avec d'autres sources ;
  - pour comparer des modèles **calibrés**.
- **À s'en méfier** :
  - La log loss est dominée par quelques prédictions très confiantes et fausses.
  - Avec des positifs rares, le Brier est dominé par les négatifs : un modèle naïf a déjà un Brier très bas.
  - La pondération des classes (`class_weight="balanced"`) **décalibre volontairement** les probabilités : elles
    surestiment le risque. On ne lit donc pas la log loss d'un modèle pondéré comme une vraie probabilité.
- **Compléments** :
  - la **courbe de calibration** (fiabilité) compare la probabilité prédite et la fréquence observée, par tranches ;
  - l'**ECE** (erreur de calibration attendue) la résume en un nombre.
- **scikit-learn** : `log_loss`, `brier_score_loss`, `calibration_curve`, `CalibrationDisplay`,
  `CalibratedClassifierCV`.

### 2.12 Multiclasse : moyennes macro, micro et pondérée

- **Calcul** : une métrique par classe (précision, rappel, F1…), puis une moyenne :
  - **macro** : moyenne simple, chaque classe compte autant ;
  - **micro** : on additionne les VP, FP et FN de toutes les classes avant de calculer ; en mono-étiquette, cela
    revient à l'accuracy ;
  - **pondérée** : moyenne pondérée par le nombre d'exemples de chaque classe.
- **Ce qu'elles mesurent** : la même métrique, vue soit « par classe » (macro), soit « par exemple » (micro).
- **Problème** : classification multiclasse ou multi-étiquette, par exemple le type d'incident (surchauffe,
  vibration…).
- **À privilégier** :
  - **macro** quand les petites classes comptent autant que les grandes (type d'incident rare mais grave) ;
  - **micro** ou **pondérée** quand on veut la performance moyenne sur l'ensemble des exemples.
- **À s'en méfier** :
  - la moyenne **pondérée** masque l'échec sur les classes rares ;
  - la **macro** est instable quand certaines classes ont très peu d'exemples ;
  - il faut toujours regarder le `classification_report` classe par classe.
- **scikit-learn** : paramètre `average=` de `precision_score`, `recall_score`, `f1_score` ;
  `classification_report`.

### 2.13 Courbes et seuil : comment lire et décider

- **Matrice de confusion** : toujours l'afficher **au seuil retenu**, en nombres absolus. « 4 pannes annoncées sur
  5, 30 fausses alertes en 4 mois » parle davantage qu'un score. Version normalisée par ligne pour lire les taux.
- **Choix du seuil** :
  - Le seuil 0,5 n'a rien de naturel, encore moins avec des poids de classes.
  - On le choisit **sur la validation**, jamais sur le test, selon un critère métier : Fβ maximal, rappel minimal
    visé, budget d'alertes, coût minimal `coût_FN · FN + coût_FP · FP`.
- **Courbe de gain / lift** : la part des positifs captée en inspectant les x % de cas les plus risqués. Utile pour
  parler de **budget d'inspection**.
- **scikit-learn** : `confusion_matrix`, `ConfusionMatrixDisplay`, `TunedThresholdClassifierCV`, `FixedThresholdClassifier`.

---

## 3. Clustering

Deux situations :

- **Pas de vérité connue**, le cas habituel : métriques **internes**, qui jugent la forme des groupes ;
- **Une vérité existe** (jeu de validation étiqueté) : métriques **externes**, qui comparent à la vérité.

Dans les deux cas, la validation finale est **métier** : les groupes ont-ils un sens ?

### 3.1 Inertie (somme des carrés intra-groupe) et méthode du coude

- **Calcul** : `inertie = Σ distance²(point, centre de son groupe)`.
- **Ce qu'elle mesure** : la compacité des groupes. C'est ce que k-means minimise.
- **Problème** : clustering (k-means).
- **À privilégier** : tracer l'inertie en fonction de k et chercher le **coude**, là où ajouter un groupe n'apporte
  presque plus rien.
- **À s'en méfier** :
  - Elle **diminue toujours** quand k augmente (0 avec un groupe par point) : on ne la minimise jamais seule.
  - Le coude est souvent flou.
  - Elle suppose des groupes sphériques et des variables mises à l'échelle.
- **scikit-learn** : attribut `inertia_` de `KMeans`.

### 3.2 Coefficient de silhouette

- **Calcul** : pour chaque point, `s = (b − a) / max(a, b)` :
  - `a` est la distance moyenne aux points de son groupe ;
  - `b` est la distance moyenne aux points du groupe voisin le plus proche.

  On fait ensuite la moyenne sur tous les points ; elle est comprise entre −1 et +1.
- **Ce qu'elle mesure** : si chaque point est **plus proche de son groupe que du groupe voisin**.
  - Proche de 1 : groupes nets ;
  - proche de 0 : groupes qui se chevauchent ;
  - négative : points probablement mal affectés.
- **Problème** : clustering.
- **À privilégier** :
  - pour choisir k et comparer des algorithmes sur les mêmes données ;
  - le **graphique de silhouette** par groupe montre les groupes fragiles.
- **À s'en méfier** :
  - elle favorise les groupes convexes et bien séparés, et pénalise à tort les formes allongées ou de densités
    différentes (DBSCAN) ;
  - elle coûte cher à calculer en `O(n²)` : on échantillonne sur de gros volumes.
- **scikit-learn** : `silhouette_score`, `silhouette_samples`.

### 3.3 Indice de Davies-Bouldin

- **Calcul** : moyenne, sur chaque groupe, du rapport maximal `(dispersion_i + dispersion_j) / distance(centres_i,
  centres_j)` avec les autres groupes ; **plus bas = mieux**, 0 au minimum.
- **Ce qu'elle mesure** : à quel point chaque groupe ressemble à son voisin le plus proche (dispersé et proche =
  mauvais).
- **Problème** : clustering.
- **À privilégier** : pour une comparaison rapide de partitions, avec un calcul plus léger que la silhouette.
- **À s'en méfier** : mêmes biais que la silhouette (groupes convexes, distance euclidienne) ; la valeur seule est
  peu parlante.
- **scikit-learn** : `davies_bouldin_score`.

### 3.4 Indice de Calinski-Harabasz (critère du rapport de variances)

- **Calcul** : `(dispersion entre groupes / (k − 1)) / (dispersion dans les groupes / (n − k))` ; **plus haut =
  mieux**.
- **Ce qu'elle mesure** : le rapport entre la séparation des groupes et leur compacité.
- **Problème** : clustering.
- **À privilégier** : pour choisir k quand on attend des groupes compacts et bien séparés ; le calcul est très rapide.
- **À s'en méfier** : il favorise les groupes sphériques de tailles comparables, et n'a pas de borne supérieure
  interprétable.
- **scikit-learn** : `calinski_harabasz_score`.

### 3.5 Métriques externes : ARI, NMI, homogénéité, complétude, V-measure

- **Calcul** :
  - **ARI** (Adjusted Rand Index) : part des paires de points traitées de la même façon par les deux partitions
    (ensemble / séparés), **corrigée du hasard**. 0 = hasard, 1 = identique.
  - **NMI** (information mutuelle normalisée) : information partagée entre les deux partitions, entre 0 et 1.
  - **Homogénéité** : chaque groupe ne contient qu'une seule vraie classe.
  - **Complétude** : chaque vraie classe est dans un seul groupe.
  - **V-measure** : moyenne harmonique de l'homogénéité et de la complétude.
- **Ce qu'elles mesurent** : l'accord entre les groupes trouvés et une partition de référence, **quels que soient
  les numéros** donnés aux groupes.
- **Problème** : clustering, quand une vérité terrain existe.
- **À privilégier** : pour valider un algorithme sur un jeu étiqueté avant de l'utiliser sur des données sans
  étiquette, ou pour comparer deux partitions entre elles (stabilité).
- **À s'en méfier** :
  - sans vérité terrain, elles sont inutilisables ;
  - la NMI non ajustée favorise les partitions en beaucoup de groupes : il faut préférer l'**AMI**, ajustée du hasard ;
  - si la vérité existe pour tout le jeu, c'est sans doute un problème de classification, pas de clustering.
- **scikit-learn** : `adjusted_rand_score`, `normalized_mutual_info_score`, `adjusted_mutual_info_score`,
  `homogeneity_completeness_v_measure`.

---

## 4. Autres problèmes

### 4.1 Détection d'anomalies : précision@k, rappel@k, PR-AUC

- **Calcul** :
  - **précision@k** : part des vraies anomalies parmi les `k` scores les plus élevés ;
  - **rappel@k** : part des anomalies connues retrouvées dans ces `k` scores.
- **Ce qu'elles mesurent** : la qualité de la liste qu'une équipe va **réellement inspecter**, quand son temps est
  limité à `k` cas.
- **Problème** : détection d'anomalies (non supervisée, mais évaluée sur quelques cas connus), et plus généralement
  toute priorisation.
- **À privilégier** :
  - quand il existe un **budget d'inspection** (k contrôles par semaine) ;
  - quand quelques anomalies confirmées sont connues : on peut alors aussi utiliser la PR-AUC.
- **À s'en méfier** :
  - Le choix de k est arbitraire s'il n'est pas lié à une capacité réelle.
  - Sans aucune anomalie confirmée, il n'y a pas d'évaluation chiffrée possible : seulement une revue d'experts.
  - C'était le cas des valeurs atypiques du Silver (LOF), validées par lecture des graphiques.
- **scikit-learn** : pas de fonction dédiée pour précision@k (tri des scores) ; `average_precision_score`.

### 4.2 Classement et recommandation : NDCG, MAP, MRR

- **Calcul** :
  - **NDCG@k** : gains des documents pertinents, divisés par le logarithme de leur rang, normalisés par le classement
    idéal ; entre 0 et 1.
  - **MAP** : moyenne, sur les requêtes, de l'average precision.
  - **MRR** : moyenne de `1 / rang` du premier résultat pertinent.
- **Ce qu'elles mesurent** : la qualité de **l'ordre** proposé, en donnant plus de poids au **haut de la liste**.
- **Problème** : classement (*learning to rank*), moteurs de recherche, recommandation.
- **À privilégier** : quand l'utilisateur ne regarde que les premiers résultats ; le NDCG gère les pertinences
  graduées (très pertinent / un peu).
- **À s'en méfier** :
  - Les pertinences doivent être définies (souvent à partir des clics, qui sont biaisés).
  - Une bonne métrique hors ligne ne garantit pas un bon résultat réel : il faut un test A/B.
- **scikit-learn** : `ndcg_score`, `dcg_score`, `label_ranking_average_precision_score`.

### 4.3 Prévision de séries temporelles : MASE (et MAE, RMSE, sMAPE)

- **Calcul** : `MASE = MAE du modèle / MAE d'une prévision naïve` (valeur précédente, ou même période la saison
  précédente), calculée sur l'historique d'entraînement.
- **Ce qu'elle mesure** : si le modèle fait **mieux que la prévision naïve**. MASE < 1 : meilleur que « demain comme
  aujourd'hui ». Elle n'a pas d'unité.
- **Problème** : prévision de séries temporelles.
- **À privilégier** : pour comparer des séries d'échelles différentes (plusieurs machines, plusieurs capteurs) ;
  contrairement à la MAPE, elle reste définie quand la série passe par 0.
- **À s'en méfier** :
  - si la prévision naïve est presque parfaite (série constante), on divise par presque 0 ;
  - l'évaluation doit suivre le temps (validation glissante), jamais un découpage aléatoire.
- **scikit-learn** : pas de fonction dédiée (calcul direct, ou bibliothèques `sktime` / `statsforecast`).

### 4.4 Réduction de dimension : variance expliquée, confiance (trustworthiness)

- **Calcul** :
  - **ACP** : part de la variance totale portée par les premiers axes, `explained_variance_ratio_` cumulée ;
  - **trustworthiness** : part des voisins dans la projection qui étaient aussi voisins dans l'espace d'origine.
- **Ce qu'elles mesurent** : l'**information conservée** par la projection.
- **Problème** : réduction de dimension (ACP, t-SNE, UMAP).
- **À privilégier** : la variance expliquée pour choisir le nombre d'axes d'une ACP (souvent 80 à 95 % cumulés) ; la
  confiance pour vérifier qu'une carte en 2D respecte les voisinages.
- **À s'en méfier** :
  - Variance expliquée **n'égale pas information utile** pour la prédiction : un axe de faible variance peut porter le
    signal de panne.
  - Avec t-SNE et UMAP, les **distances entre groupes et la taille des groupes** sur la carte ne veulent rien dire.
- **scikit-learn** : `PCA.explained_variance_ratio_`, `sklearn.manifold.trustworthiness`.

### 4.5 Métriques par événement et métriques métier

- **Calcul** : défini avec le métier, par exemple :
  - **arrêts détectés** = arrêts précédés d'au moins une alerte dans la fenêtre d'anticipation ;
  - **délai d'anticipation** = temps entre la première alerte et l'arrêt ;
  - **fausses alertes par semaine** pour le parc ;
  - **coût total** = `coût_FN · FN + coût_FP · FP`.
- **Ce qu'elles mesurent** : ce que le système apporte **réellement** à l'exploitation, dans l'unité de la décision
  (un arrêt, une intervention, des euros).
- **Problème** : tous ; c'est indispensable en maintenance prédictive. Une panne rend positives plusieurs lignes
  (7 journées chez InduSense) : une métrique par ligne compte 7 fois la même panne et récompense le modèle qui
  devine le même événement plusieurs fois.
- **À privilégier** :
  - pour la **décision finale** et la communication avec le métier ;
  - pour vérifier qu'une bonne métrique statistique correspond à un vrai gain.
- **À s'en méfier** :
  - elles doivent être **définies avant** de regarder les résultats, sinon on choisit la définition qui arrange ;
  - avec peu d'événements (5 arrêts dans le test InduSense), un arrêt de plus ou de moins change tout : il faut
    donner des intervalles.

---

## 5. Bonnes pratiques d'évaluation

### 5.1 Sur quelles données évaluer ?

| Jeu | Rôle | Règle |
|---|---|---|
| **Train** | apprendre les paramètres | une métrique très meilleure ici qu'en validation signale un **sur-apprentissage** |
| **Validation** | choisir le modèle, les hyperparamètres, le seuil | autant de fois que nécessaire |
| **Test** | estimer la performance finale | **une seule fois**, à la fin : chaque regard le contamine |

- **Données dans le temps** : split **temporel** (le passé prédit l'avenir), jamais aléatoire, avec une **purge**
  entre les parties si la cible regarde vers l'avant.
- **Validation croisée** : `KFold` pour des données indépendantes ; `StratifiedKFold` pour des classes
  déséquilibrées ; `TimeSeriesSplit` pour des données temporelles ; `GroupKFold` si plusieurs lignes appartiennent au
  même objet (machine, patient).

### 5.2 Toujours comparer à une référence

Une métrique seule ne dit rien. Comparer au **modèle naïf** :

- **classification** : toujours la classe majoritaire, ou le hasard stratifié ; la PR-AUC du hasard vaut le taux de
  positifs ;
- **régression** : la moyenne ou la médiane du train ;
- **séries** : la valeur précédente ou la saison précédente ;
- **règle métier simple** : seuil sur un capteur, par exemple.

### 5.3 Donner l'incertitude

- Une métrique calculée sur un jeu de test est une **estimation** : avec peu d'exemples ou d'événements, elle peut
  varier énormément.
- **Bootstrap** : on retire avec remise les exemples (ou les **événements** quand ils regroupent plusieurs lignes) et
  on recalcule la métrique des centaines de fois ; on rapporte l'intervalle à 90 % ou 95 %.
- Deux modèles dont les intervalles se chevauchent largement ne sont pas départagés.

### 5.4 Pièges fréquents

| Piège | Symptôme | Remède |
|---|---|---|
| Accuracy sur classes déséquilibrées | 98 % et rien de détecté | PR-AUC, rappel / précision, MCC, matrice de confusion |
| ROC-AUC avec positifs très rares | AUC élevée, alertes presque toutes fausses | PR-AUC, précision au seuil, fausses alertes en nombre |
| Seuil ou modèle réglés sur le test | performance réelle plus basse que prévu | régler sur la validation, test une seule fois |
| **Fuite de données** (variable qui connaît la réponse, mise à l'échelle sur tout le jeu) | performance trop belle pour être vraie | variables strictement antérieures à `t`, prétraitement ajusté sur le train dans un `Pipeline` |
| Comparer des métriques dépendantes de la prévalence entre périodes | baisse « inexpliquée » de la précision ou de la PR-AUC | comparer au plancher de chaque période, ou utiliser ROC-AUC / rappel en complément |
| Probabilités d'un modèle pondéré lues comme des risques | risque surestimé | recalibrer (`CalibratedClassifierCV`) sur la validation |
| Une seule métrique, un seul nombre | décision aveugle aux angles morts | métrique principale + complémentaires + lecture métier |

---

## 6. Choisir une métrique

### Par question posée

| Question | Métrique principale | Compléments |
|---|---|---|
| De combien me trompé-je, dans l'unité métier ? | MAE | RMSE (grosses erreurs), R² |
| Les grosses erreurs sont-elles graves ? | RMSE | MAE, erreur maximale |
| De combien en pourcentage ? | sMAPE ou MASE (si valeurs proches de 0) | MAE |
| Les classes sont équilibrées, les erreurs se valent ? | accuracy | F1, matrice de confusion |
| La classe d'intérêt est rare ? | **PR-AUC** | rappel, précision au seuil, MCC, matrice de confusion |
| Manquer un positif coûte plus qu'une fausse alerte ? | rappel, F2 | précision, alertes par période |
| Une fausse alerte coûte plus qu'un manqué ? | précision, F0,5 | rappel |
| Les probabilités servent de risque ? | log loss, Brier | courbe de calibration |
| Je dois choisir k en clustering ? | silhouette | coude (inertie), Davies-Bouldin, lecture métier |
| J'ai une vérité pour valider un clustering ? | ARI | AMI, V-measure |
| L'équipe ne peut inspecter que k cas ? | précision@k | rappel@k |

### Par situation des données

| Situation | Conseil |
|---|---|
| Classes très déséquilibrées | jamais l'accuracy seule ; PR-AUC plutôt que ROC-AUC ; seuil réglé sur la validation |
| Valeurs atypiques dans la cible (régression) | MAE ou médiane des erreurs plutôt que RMSE |
| Cible proche de 0 | pas de MAPE ; MAE, MASE |
| Peu d'événements | intervalles bootstrap par événement ; métriques par événement |
| Plusieurs lignes par événement | métrique par ligne **et** par événement |
| Données dans le temps | split temporel ; comparer chaque période à son propre plancher |

---

## 7. Application au projet InduSense

Cette section relie chaque métrique du rapport à son usage réel sur notre jeu de données, **gold-v1** : une ligne par
machine et par jour, label « arrêt non planifié dans les 7 jours ». C'est une classification binaire déséquilibrée,
dans le temps.

- Modèle : régression logistique `model-v1`.
- Détail des phases : [PLAN_ML.md](PLAN_ML.md) ; décisions : [FORMULAIRE_ML.md](FORMULAIRE_ML.md) ; notebook
  `IA_ML.ipynb`.
- Valeurs au seuil figé de 0,5957, sauf mention contraire.

### 7.1 Le contexte qui guide le choix des métriques

| Caractéristique de gold-v1 | Valeur | Conséquence sur les métriques |
|---|---|---|
| Type de problème | classification binaire supervisée | familles 2.x (classification) ; régression et clustering non concernés |
| Positifs rares | 4,2 % (train), 2,7 % (valid), 1,5 % (test) | accuracy trompeuse ; **PR-AUC** plutôt que ROC-AUC |
| Prévalence qui baisse dans le temps | 4,2 % → 1,5 % | PR-AUC et précision **comparées à leur plancher**, jamais brutes entre périodes |
| Une panne = 7 lignes positives | 157 lignes positives, mais 24 arrêts seulement | métriques **par arrêt** en plus des métriques par ligne |
| Très peu d'événements | 16 / 3 / 5 arrêts | **intervalles bootstrap par arrêt** ; prudence sur toute différence |
| Coûts asymétriques | panne manquée > inspection inutile | seuil réglé au **F2** (rappel favorisé) |
| Pondération `class_weight="balanced"` | scores décalés vers le haut | log loss et Brier non lus comme des risques ; seuil 0,5 sans sens |

### 7.2 Correspondance métrique par métrique

Statut :

- **Principale** : elle sert à décider (choix du modèle, de `C`, du seuil) ;
- **Complémentaire** : elle couvre un angle mort de la principale ;
- **Démonstration** : utilisée pour montrer un piège ;
- **Non utilisée** : avec la raison.

#### Régression (§ 1)

| # | Métrique | Statut sur le projet | Pourquoi / où elle servirait |
|---|---|---|---|
| 1–6 | MAE, RMSE, R², MAPE, RMSLE, perte quantile | Non utilisées | Notre cible est une classe (0 / 1), pas un nombre. Elles serviraient si l'on prédisait **le délai avant le prochain arrêt** (colonne `hours_to_next_stop`, aujourd'hui interdite comme variable) ou **une mesure future** (température dans 24 h). Pour un délai, la MAE en jours serait la plus lisible ; la perte quantile donnerait une marge de sécurité. |

#### Classification (§ 2) — le cœur du projet

| # | Métrique | Statut | Où | Valeurs sur gold-v1 | Lecture |
|---|---|---|---|---|---|
| 7 | **Accuracy** | Démonstration (écartée) | Phase 2 | « toujours 0 » : **95,8 %** (train), **97,2 %** (valid), **98,5 %** (test) pour **0 panne détectée** | Le piège en chiffres : plus la panne est rare, plus l'accuracy du modèle inutile est haute. |
| 8 | Balanced accuracy | Non utilisée (calculée ici pour illustration) | — | valid **0,594**, test **0,613** (« toujours 0 » : 0,5) | Correcte mais masque le coût : elle ne montre pas que 94 % des alertes du test sont fausses. |
| 9 | **Précision** | Complémentaire | Phases 5 et 6 | valid **0,119** (5 / 42 alertes), test **0,064** (7 / 109) | Une alerte sur 8, puis sur 16, est juste. Elle baisse sur le test surtout parce que la prévalence baisse. Rapportée au taux de positifs, elle reste stable : 4,3 fois en validation, 4,2 fois sur le test. |
| 10 | **Rappel** | Complémentaire | Phases 5 et 6 | valid **0,238**, test **0,292** (« toujours 0 » : 0) | Par ligne, il paraît faible. Mais une seule alerte suffit à annoncer un arrêt : voir la métrique 29, par arrêt. |
| 11 | Spécificité | Non utilisée (calculée ici pour illustration) | — | valid **0,950**, test **0,935** | Illustration du § 2.5 : 93,5 % de spécificité paraît excellent, c'est pourtant **102 fausses alertes** en 15 semaines. |
| 12 | **F1 / F2** | **Principale pour le seuil** (F2, M7) | Phase 5 | seuil 0,5957 ; F2 valid **0,198**, test **0,171** ; F1 donne le même seuil en validation | Le F2 traduit « une panne manquée coûte plus qu'une inspection ». Le seuil 0,5 par défaut donnerait F2 = 0,118 et 4 fois plus de fausses alertes. |
| 13 | MCC | Complémentaire | Phases 5 et 6 | valid **0,135**, test **0,109** | Positif, donc mieux que le hasard, mais modeste : le modèle reste loin d'une séparation nette. |
| 14 | Kappa de Cohen | Non utilisé | — | — | Pas d'annotateurs humains à comparer ; redondant avec le MCC. |
| 15 | **ROC-AUC** | Complémentaire | Phases 3, 4 et 6 | phase 3 : train **0,98** / valid **0,47** ; retenu : valid **0,52**, test **0,79** | Révèle le sur-apprentissage de la phase 3. Indépendante de la prévalence, elle compare validation et test : 0,52 → 0,79 montre la fragilité d'une validation à 3 arrêts. |
| 16 | **PR-AUC** | **Principale** (M6) : choix du modèle et de `C` | Phases 2, 3, 4 et 6 | voir le tableau 7.3 | Toujours lue avec son **plancher** (taux de positifs) et son **intervalle bootstrap par arrêt**. |
| 17 | Log loss | Non utilisée | — | — | La pondération `balanced` décale volontairement les probabilités : la log loss jugerait cette décalibration voulue, pas la capacité à détecter. |
| 18 | Brier / calibration | Non utilisée (reportée en B7) | Phase 6, indirectement | score médian des journées négatives **≈ 0,44**, alors que le vrai taux de panne est de 1,5 à 4 % | Preuve que les scores **ne sont pas des probabilités** : à recalibrer (`CalibratedClassifierCV`) avant de parler de « risque ». |
| 19 | Moyennes macro / micro | Non applicables | — | — | Problème binaire. Elles serviraient pour prédire le **type d'incident** (surchauffe, vibration…), en macro pour ne pas noyer les types rares. |

#### Clustering (§ 3)

| # | Métrique | Statut | Pourquoi / où elle servirait |
|---|---|---|---|
| 20–24 | Inertie, silhouette, Davies-Bouldin, Calinski-Harabasz, ARI / NMI | Non utilisées | Aucun clustering dans le modèle. Elles serviraient à regrouper les machines par profil de fonctionnement (silhouette pour choisir le nombre de groupes). Ces groupes pourraient remplacer l'identité de la machine (retirée en M14), en restant généralisables. |

#### Autres problèmes (§ 4)

| # | Métrique | Statut | Où | Lien avec le projet |
|---|---|---|---|---|
| 25 | Précision@k / rappel@k | Non utilisée en tant que telle ; **proche parente utilisée** | Phases 3 et 4 | La colonne « part des négatifs au-dessus du max » mesure, pour chaque arrêt, s'il ressort **en tête de liste**. Phase 4 : 0,0 à 2,7 %, donc chaque arrêt de validation figure dans les 3 % de scores les plus hauts. Une précision@k aurait du sens avec un budget d'inspection (k machines par jour). Côté Silver (LOF), aucune anomalie confirmée : pas d'évaluation chiffrée possible. |
| 26 | NDCG / MAP | Non utilisées | — | Pas de classement à plusieurs niveaux de pertinence. |
| 27 | MASE | Non utilisée | — | Servirait pour prévoir une **série de télémétrie** (température horaire) contre la prévision « comme hier ». |
| 28 | Variance expliquée | Non utilisée | — | Pas de réduction de dimension dans `model-v1` ; utile si l'on résumait les 112 variables numériques par une ACP (B7). |
| 29 | **Métriques par événement et métier** | **Indispensables** (M8) | Phases 5 et 6 | Voir le tableau 7.3 : arrêts annoncés, anticipation, fausses alertes par semaine. Ce sont elles qui parlent au métier. |

### 7.3 Les chiffres clés, phase par phase

| Phase | Ce qu'on mesure | Métriques | Résultat |
|---|---|---|---|
| 2 — Déséquilibre | le piège de l'accuracy, le plancher | accuracy, PR-AUC du « toujours 0 » | 95,8 à 98,5 % d'accuracy pour 0 panne ; plancher de PR-AUC = taux de positifs (0,042 / 0,028 / 0,015) |
| 3 — Modèle par défaut | le sur-apprentissage | PR-AUC, ROC-AUC train / valid | PR-AUC **0,635 → 0,027** (plancher 0,028) ; ROC-AUC 0,98 → 0,47 |
| 4 — Réglage de `C` | le meilleur `C` sur la validation | **PR-AUC + IC 90 % par arrêt** | `C` = 0,001 : **0,095** (0,038 – 0,166), 3,5 fois le plancher |
| 5 — Seuil (validation) | la décision | F2, matrice de confusion, précision, rappel, MCC, **par arrêt** | seuil 0,5957 ; VP 5, FP 37, FN 16, VN 707 ; **3 / 3 arrêts**, anticipation 1,5 j, 5,1 fausses alertes par semaine |
| 6 — Test (une fois) | la performance réelle | toutes les précédentes | PR-AUC **0,055** (0,025 – 0,113), 3,6 fois le plancher ; ROC-AUC 0,79 ; VP 7, FP 102 ; **3 / 5 arrêts** (2 tronqués par la maturité), anticipation **5,4 j**, 6,7 fausses alertes par semaine |

### 7.4 Les règles du rapport appliquées au projet

| Règle (§ 5) | Application sur gold-v1 |
|---|---|
| Train / validation / test séparés (5.1) | split **temporel** fourni par le Gold, purge de 7 jours ; `C` et seuil réglés sur la validation ; test lu **une seule fois** (phase 6) |
| Toujours comparer à une référence (5.2) | « toujours 0 » (M10) ; chaque PR-AUC rapportée à son plancher |
| Donner l'incertitude (5.3) | bootstrap par **blocs** : un bloc par arrêt pour les positifs, par machine et par semaine pour les négatifs ; 1 000 tirages, intervalle à 90 % |
| Pièges (5.4) | accuracy écartée ; ROC-AUC en complément seulement ; prétraitement dans un `Pipeline` ajusté sur le train ; probabilités pondérées non lues comme des risques |
| Une métrique principale + des compléments (Repères) | PR-AUC (classement) → F2 (seuil) → par arrêt (métier) |

### 7.5 Ce que les métriques disent du modèle, en une phrase chacune

- **PR-AUC / plancher ≈ 3,5** en validation comme sur le test : le modèle classe les journées d'avant-panne bien
  mieux que le hasard, de façon stable dans le temps.
- **Précision ≈ 6 à 12 %** : la plupart des alertes sont fausses. C'est le prix d'un **rappel favorisé** (F2) avec
  des pannes rares.
- **Par arrêt** : 6 arrêts sur 8 annoncés au total. Les 6 arrêts observés en entier le sont tous, souvent plusieurs
  jours avant sur le test.
- **ROC-AUC 0,52 → 0,79** et des intervalles larges : avec 24 arrêts, aucune conclusion fine. B7 devra s'appuyer sur
  une validation croisée temporelle.
