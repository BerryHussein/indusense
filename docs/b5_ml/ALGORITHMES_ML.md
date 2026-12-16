# Rapport de référence — Principaux algorithmes de machine learning

_Projet `indusense` — 07/12/2026 — document de formation._

## Objet

Ce rapport recense les principaux algorithmes de machine learning et répond, pour chacun, à trois questions :

1. **Comment fonctionne-t-il ?** — le principe, sans formalisme inutile.
2. **À quel type de problème s'applique-t-il ?** — régression, classification, clustering ou autre (réduction de
   dimension, détection d'anomalies, règles d'association, prévision, décision séquentielle).
3. **Dans quelle famille se range-t-il ?** — supervisé ou non supervisé (et, pour mémoire, semi-supervisé ou par
   renforcement).

Chaque fiche ajoute les points forts, les limites, les réglages principaux et la classe scikit-learn correspondante,
pour passer de la théorie à la pratique.

## Repères

### Les familles

| Famille | Données d'apprentissage | Ce que l'algorithme apprend | Exemple InduSense |
|---------|-------------------------|-----------------------------|-------------------|
| **Supervisé** | exemples **avec** la réponse attendue (label, cible) | une fonction entrée → réponse | prédire un arrêt non planifié à 7 jours (Gold) |
| **Non supervisé** | exemples **sans** réponse | une structure cachée (groupes, axes, anomalies) | repérer des heures de télémétrie atypiques (Silver, LOF) |
| Semi-supervisé | quelques exemples avec réponse, beaucoup sans | une fonction, en profitant des exemples non étiquetés | peu d'arrêts confirmés, beaucoup de jours non qualifiés |
| Par renforcement | pas d'exemples : un agent agit et reçoit des récompenses | une stratégie (quelle action dans quelle situation) | planifier une maintenance pour minimiser les arrêts |

### Les types de problèmes

| Type | La réponse est… | Exemple |
|------|-----------------|---------|
| **Régression** | un nombre continu | température dans 24 h, pièces produites demain |
| **Classification** | une catégorie (binaire ou multiclasse) | arrêt dans les 7 jours : oui / non ; type d'incident |
| **Clustering** | un groupe découvert par l'algorithme (pas de catégorie connue à l'avance) | familles de comportements de machines |
| Réduction de dimension | une représentation plus compacte des données | résumer 118 variables en quelques axes |
| Détection d'anomalies | un score d'anomalie | heure de télémétrie anormale |
| Règles d'association | des règles « si A alors B » | « surchauffe » souvent suivie de « défaut qualité » |
| Prévision de séries temporelles | les valeurs futures d'une série | pression des 48 prochaines heures |

## Tableau de synthèse

| # | Algorithme | Famille | Type de problème | Principe en une phrase |
|---|------------|---------|------------------|------------------------|
| 1 | Régression linéaire (et Ridge, Lasso, Elastic Net) | Supervisé | Régression | Droite (hyperplan) qui minimise les erreurs au carré, éventuellement pénalisée |
| 2 | Régression logistique | Supervisé | Classification | Combinaison linéaire passée dans une sigmoïde pour donner une probabilité |
| 3 | k plus proches voisins (KNN) | Supervisé | Classification, régression | Réponse des k exemples les plus proches |
| 4 | Naive Bayes | Supervisé | Classification | Théorème de Bayes en supposant les variables indépendantes |
| 5 | Analyse discriminante (LDA, QDA) | Supervisé | Classification (+ réduction de dimension) | Modèle gaussien par classe, frontière linéaire ou quadratique |
| 6 | Machines à vecteurs de support (SVM, SVR) | Supervisé | Classification, régression | Frontière de marge maximale, non linéaire grâce aux noyaux |
| 7 | Arbre de décision (CART) | Supervisé | Classification, régression | Questions successives qui découpent les données en groupes homogènes |
| 8 | Forêt aléatoire (Random Forest) | Supervisé | Classification, régression | Vote de nombreux arbres entraînés sur des échantillons différents |
| 9 | Gradient boosting (XGBoost, LightGBM, CatBoost) | Supervisé | Classification, régression | Arbres ajoutés un à un, chacun corrigeant les erreurs des précédents |
| 10 | AdaBoost | Supervisé | Classification (régression) | Modèles faibles successifs qui insistent sur les exemples mal classés |
| 11 | Réseau de neurones (MLP) et apprentissage profond | Supervisé | Classification, régression | Couches de neurones apprises par rétropropagation du gradient |
| 12 | ARIMA (et lissage exponentiel) | Supervisé (statistique) | Prévision de séries temporelles | La valeur future dépend des valeurs et erreurs passées |
| 13 | k-means | Non supervisé | Clustering | k centres déplacés jusqu'à stabilité |
| 14 | Classification hiérarchique (CAH) | Non supervisé | Clustering | Fusion progressive des groupes les plus proches (dendrogramme) |
| 15 | DBSCAN (et HDBSCAN) | Non supervisé | Clustering (+ anomalies) | Groupes = zones denses ; points isolés = bruit |
| 16 | Mélange de gaussiennes (GMM) | Non supervisé | Clustering (probabiliste) | Données vues comme un mélange de lois normales, estimé par EM |
| 17 | Analyse en composantes principales (ACP / PCA) | Non supervisé | Réduction de dimension | Nouveaux axes orthogonaux qui gardent le maximum de variance |
| 18 | t-SNE et UMAP | Non supervisé | Réduction de dimension (visualisation) | Projection en 2D / 3D qui préserve les voisinages |
| 19 | Isolation Forest | Non supervisé | Détection d'anomalies | Une anomalie s'isole en peu de coupes aléatoires |
| 20 | Local Outlier Factor (LOF) | Non supervisé | Détection d'anomalies | Point moins dense que ses voisins = anomalie |
| 21 | Apriori (et FP-Growth) | Non supervisé | Règles d'association | Ensembles fréquents puis règles « si… alors… » |
| 22 | Autoencodeur | Non supervisé | Réduction de dimension, anomalies | Réseau qui apprend à reconstruire son entrée via un goulot |
| 23 | Propagation d'étiquettes | Semi-supervisé | Classification | Les étiquettes connues se diffusent aux voisins non étiquetés |
| 24 | Q-learning (et apprentissage par renforcement profond) | Par renforcement | Décision séquentielle | Valeur de chaque action apprise par essais et récompenses |

---

## 1. Algorithmes supervisés

### 1.1 Régression linéaire (et régularisations Ridge, Lasso, Elastic Net)

- **Fonctionnement** : la réponse est modélisée comme une somme pondérée des variables plus une constante,
  `ŷ = w₀ + w₁x₁ + … + wₚxₚ`. Les poids sont choisis pour minimiser la somme des carrés des écarts entre prédictions
  et valeurs observées (moindres carrés), par une formule directe ou par descente de gradient. Les variantes
  régularisées ajoutent une pénalité sur la taille des poids : **Ridge** (L2) les réduit tous, **Lasso** (L1) en
  annule certains (sélection de variables), **Elastic Net** combine les deux. Des termes polynomiaux ou des
  interactions permettent de capter des relations courbes tout en restant linéaire dans les poids.
- **Problème** : régression.
- **Famille** : supervisé.
- **Points forts** : rapide, interprétable (chaque poids a un sens), bonne référence de départ.
- **Limites** : suppose une relation linéaire ; sensible aux valeurs atypiques et aux variables très corrélées
  (d'où Ridge) ; demande des variables mises à l'échelle pour les versions régularisées.
- **Réglages** : force de régularisation `alpha`, mélange L1 / L2 `l1_ratio`.
- **scikit-learn** : `LinearRegression`, `Ridge`, `Lasso`, `ElasticNet`.

### 1.2 Régression logistique

- **Fonctionnement** : malgré son nom, c'est un classifieur. Elle calcule une combinaison linéaire des variables puis
  la transforme par la fonction sigmoïde, `p = 1 / (1 + e^-(w·x + b))`, ce qui donne une probabilité entre 0 et 1.
  Les poids sont appris en maximisant la vraisemblance (minimisation de la perte logarithmique). Un seuil
  (0,5 par défaut, à ajuster) transforme la probabilité en décision. En multiclasse : une sigmoïde par classe
  (un-contre-tous) ou la fonction softmax.
- **Problème** : classification (binaire ou multiclasse).
- **Famille** : supervisé.
- **Points forts** : probabilités bien calibrées en général, interprétable (rapports de cotes), rapide, robuste avec
  régularisation ; gère le déséquilibre par pondération des classes (`class_weight`).
- **Limites** : frontière linéaire (sauf variables construites) ; demande des variables mises à l'échelle.
- **Réglages** : régularisation `C` (inverse de la force), pénalité L1 / L2, `class_weight`.
- **scikit-learn** : `LogisticRegression`.

### 1.3 k plus proches voisins (KNN)

- **Fonctionnement** : aucun modèle n'est construit à l'entraînement (« apprentissage paresseux ») : les exemples sont
  simplement mémorisés. Pour prédire, on cherche les k exemples les plus proches selon une distance (euclidienne,
  Manhattan…) ; en classification, la classe majoritaire parmi eux ; en régression, la moyenne de leurs valeurs
  (éventuellement pondérée par la proximité).
- **Problème** : classification et régression.
- **Famille** : supervisé.
- **Points forts** : très simple, aucune hypothèse sur la forme des données, s'adapte aux frontières complexes.
- **Limites** : prédiction lente sur de gros volumes ; inefficace en grande dimension (les distances perdent leur
  sens) ; **mise à l'échelle indispensable** ; sensible aux variables inutiles.
- **Réglages** : `n_neighbors` (k), distance, pondération.
- **scikit-learn** : `KNeighborsClassifier`, `KNeighborsRegressor`.

### 1.4 Naive Bayes

- **Fonctionnement** : applique le théorème de Bayes pour calculer la probabilité de chaque classe sachant les
  variables, en faisant l'hypothèse « naïve » que les variables sont indépendantes entre elles à classe connue. La
  probabilité d'un exemple devient alors le produit des probabilités de chaque variable, estimées sur l'apprentissage
  (loi normale pour des variables continues, comptages pour des mots ou des catégories). La classe la plus probable
  l'emporte.
- **Problème** : classification.
- **Famille** : supervisé.
- **Points forts** : extrêmement rapide, peu de données nécessaires, très bon sur le texte (filtres anti-spam).
- **Limites** : l'hypothèse d'indépendance est rarement vraie ; probabilités souvent mal calibrées.
- **Réglages** : variante (`GaussianNB`, `MultinomialNB`, `BernoulliNB`), lissage `alpha`.
- **scikit-learn** : `GaussianNB`, `MultinomialNB`, `BernoulliNB`.

### 1.5 Analyse discriminante linéaire et quadratique (LDA, QDA)

- **Fonctionnement** : chaque classe est modélisée par une loi normale multivariée. La **LDA** suppose la même
  matrice de covariance pour toutes les classes, ce qui donne des frontières linéaires ; la **QDA** autorise une
  covariance par classe, d'où des frontières courbes. Un nouvel exemple est attribué à la classe la plus probable. La
  LDA sert aussi à réduire la dimension : elle projette les données sur les axes qui séparent le mieux les classes
  (variance entre classes maximale, variance intra-classe minimale).
- **Problème** : classification ; réduction de dimension supervisée.
- **Famille** : supervisé.
- **Points forts** : rapide, stable sur petits échantillons, peu de réglages.
- **Limites** : hypothèse de normalité ; la QDA demande beaucoup de données par classe.
- **scikit-learn** : `LinearDiscriminantAnalysis`, `QuadraticDiscriminantAnalysis`.

### 1.6 Machines à vecteurs de support (SVM, SVR)

- **Fonctionnement** : en classification, le SVM cherche la frontière (hyperplan) qui sépare les classes avec la
  **marge la plus large** possible ; seuls les exemples proches de la frontière (les « vecteurs de support »)
  la déterminent. Une marge souple tolère quelques erreurs (paramètre `C`). L'**astuce du noyau** (gaussien RBF,
  polynomial) projette implicitement les données dans un espace plus riche où une séparation linéaire devient
  possible, ce qui produit des frontières non linéaires. En régression (**SVR**), on cherche une fonction qui reste
  dans un « tube » de largeur ε autour des points, en ignorant les petites erreurs.
- **Problème** : classification et régression.
- **Famille** : supervisé.
- **Points forts** : performant en grande dimension et avec peu d'exemples ; frontières complexes via les noyaux.
- **Limites** : lent au-delà de quelques dizaines de milliers d'exemples ; mise à l'échelle indispensable ; réglages
  sensibles ; probabilités non natives.
- **Réglages** : `C`, noyau `kernel`, `gamma` (RBF), `epsilon` (SVR).
- **scikit-learn** : `SVC`, `LinearSVC`, `SVR`.

### 1.7 Arbre de décision (CART)

- **Fonctionnement** : l'arbre pose une suite de questions binaires sur les variables (« température max 24 h > 57 °C
  ? »). À chaque nœud, il choisit la variable et le seuil qui rendent les deux sous-groupes les plus homogènes :
  baisse de l'impureté de Gini ou de l'entropie en classification, baisse de la variance en régression. Il découpe
  ainsi récursivement jusqu'à une condition d'arrêt. Chaque feuille donne une classe (vote majoritaire) ou une valeur
  (moyenne).
- **Problème** : classification et régression.
- **Famille** : supervisé.
- **Points forts** : très lisible (règles explicites), aucune mise à l'échelle nécessaire, gère variables
  numériques et catégorielles, capte les interactions.
- **Limites** : sur-apprentissage marqué s'il est profond ; instable (une petite variation des données change
  l'arbre) ; frontières en escalier.
- **Réglages** : `max_depth`, `min_samples_leaf`, critère, élagage `ccp_alpha`.
- **scikit-learn** : `DecisionTreeClassifier`, `DecisionTreeRegressor`.

### 1.8 Forêt aléatoire (Random Forest)

- **Fonctionnement** : méthode d'**ensemble par bagging**. On entraîne des centaines d'arbres, chacun sur un
  échantillon tiré avec remise (bootstrap) et en ne considérant à chaque nœud qu'un sous-ensemble aléatoire de
  variables. Les arbres sont donc différents ; leurs erreurs se compensent. La prédiction est le vote majoritaire
  (classification) ou la moyenne (régression). Les exemples non tirés par un arbre (« out-of-bag ») donnent une
  estimation gratuite de l'erreur.
- **Problème** : classification et régression.
- **Famille** : supervisé.
- **Points forts** : performant sans beaucoup de réglages, robuste au bruit et aux valeurs atypiques, pas de mise à
  l'échelle, importance des variables, gère le déséquilibre (`class_weight="balanced"`).
- **Limites** : moins lisible qu'un arbre seul ; modèle volumineux ; n'extrapole pas hors des valeurs vues.
- **Réglages** : `n_estimators`, `max_depth`, `max_features`, `min_samples_leaf`, `class_weight`.
- **scikit-learn** : `RandomForestClassifier`, `RandomForestRegressor` (et `ExtraTrees*`, plus aléatoires).

### 1.9 Gradient boosting (GBM, XGBoost, LightGBM, CatBoost)

- **Fonctionnement** : méthode d'**ensemble par boosting**. Les arbres, peu profonds, sont ajoutés **les uns après
  les autres** ; chaque nouvel arbre est entraîné à corriger les erreurs résiduelles du modèle courant (plus
  précisément, à suivre le gradient de la fonction de perte). Sa contribution est réduite par un taux
  d'apprentissage pour progresser prudemment. XGBoost, LightGBM et CatBoost en sont des implémentations optimisées
  (régularisation, histogrammes, gestion native des catégories et des valeurs manquantes).
- **Problème** : classification et régression (aussi le classement).
- **Famille** : supervisé.
- **Points forts** : souvent le meilleur sur données tabulaires ; gère les valeurs manquantes (selon la
  bibliothèque) ; importance des variables ; pondération des classes.
- **Limites** : plus de réglages ; risque de sur-apprentissage sans arrêt anticipé ; entraînement séquentiel.
- **Réglages** : `n_estimators`, `learning_rate`, `max_depth`, `subsample`, arrêt anticipé sur un jeu de validation.
- **scikit-learn** : `GradientBoostingClassifier`, `HistGradientBoostingClassifier` (et versions régression) ;
  bibliothèques `xgboost`, `lightgbm`, `catboost`.

### 1.10 AdaBoost

- **Fonctionnement** : premier algorithme de boosting. On entraîne successivement des modèles faibles (souvent des
  arbres à un seul nœud) ; après chaque étape, les exemples mal classés reçoivent un poids plus élevé, de sorte que le
  modèle suivant se concentre sur eux. La prédiction finale est un vote pondéré, chaque modèle comptant selon sa
  précision.
- **Problème** : classification (une variante existe pour la régression).
- **Famille** : supervisé.
- **Points forts** : simple, peu de réglages, bon gain sur des modèles faibles.
- **Limites** : sensible au bruit et aux valeurs atypiques (qui prennent de plus en plus de poids) ; généralement
  dépassé par le gradient boosting.
- **Réglages** : `n_estimators`, `learning_rate`, modèle de base.
- **scikit-learn** : `AdaBoostClassifier`, `AdaBoostRegressor`.

### 1.11 Réseau de neurones (perceptron multicouche) et apprentissage profond

- **Fonctionnement** : un réseau empile des couches de « neurones » ; chaque neurone calcule une somme pondérée de ses
  entrées puis applique une fonction d'activation non linéaire (ReLU, sigmoïde…). La sortie est comparée à la réponse
  attendue par une fonction de perte ; l'erreur est **rétropropagée** pour ajuster tous les poids par descente de
  gradient, sur de nombreux passages (époques). L'**apprentissage profond** spécialise l'architecture : réseaux
  convolutifs (CNN) pour les images et signaux, réseaux récurrents (RNN, LSTM) et **Transformers** pour les
  séquences et le texte.
- **Problème** : classification et régression (et bien d'autres selon l'architecture).
- **Famille** : supervisé (les autoencodeurs, § 2.10, en sont une forme non supervisée).
- **Points forts** : approxime des relations très complexes ; état de l'art sur images, son, texte, séquences.
- **Limites** : beaucoup de données et de calcul ; nombreux réglages ; peu interprétable ; sur des données tabulaires
  de taille modeste, souvent battu par le gradient boosting ; mise à l'échelle indispensable.
- **Réglages** : architecture (couches, neurones), activation, taux d'apprentissage, régularisation, époques.
- **scikit-learn** : `MLPClassifier`, `MLPRegressor` ; bibliothèques `pytorch`, `tensorflow` / `keras`.

### 1.12 ARIMA et lissage exponentiel (séries temporelles)

- **Fonctionnement** : modèles statistiques de prévision d'une série à partir de son propre passé. **ARIMA** combine
  une partie autorégressive (la valeur dépend des p valeurs précédentes), une différenciation (d fois, pour rendre la
  série stationnaire) et une moyenne mobile (dépendance aux q erreurs passées) ; SARIMA ajoute la saisonnalité. Le
  **lissage exponentiel** (Holt-Winters) pondère les observations récentes plus fortement, avec tendance et saison.
- **Problème** : prévision de séries temporelles (une forme de régression dans le temps).
- **Famille** : supervisé au sens large (la cible est la valeur future, connue sur l'historique) ; ce sont des
  modèles statistiques plutôt que de l'apprentissage automatique « général ».
- **Points forts** : interprétable, efficace sur une série régulière, intervalles de prévision.
- **Limites** : une série à la fois (variables externes limitées, ARIMAX), hypothèse de stationnarité, relations
  linéaires.
- **Outils** : `statsmodels` (`ARIMA`, `ExponentialSmoothing`) ; alternatives : Prophet, ou un modèle supervisé
  (gradient boosting) sur des variables décalées, comme dans le Gold.

---

## 2. Algorithmes non supervisés

### 2.1 k-means

- **Fonctionnement** : on choisit le nombre de groupes k et on place k centres (initialisation k-means++). On
  répète deux étapes jusqu'à stabilité : affecter chaque point au centre le plus proche, puis déplacer chaque centre
  à la moyenne de ses points. L'algorithme minimise la somme des distances au carré entre les points et leur centre
  (inertie). Le choix de k se fait par la méthode du coude ou le score de silhouette.
- **Problème** : clustering.
- **Famille** : non supervisé.
- **Points forts** : simple, rapide, passe à l'échelle.
- **Limites** : k à fixer à l'avance ; suppose des groupes compacts, de tailles et formes proches (sphériques) ;
  sensible aux valeurs atypiques et à l'échelle des variables ; résultat dépendant de l'initialisation.
- **Réglages** : `n_clusters`, `n_init`, `init`.
- **scikit-learn** : `KMeans`, `MiniBatchKMeans`.

### 2.2 Classification ascendante hiérarchique (CAH)

- **Fonctionnement** : au départ, chaque point forme un groupe. À chaque étape, on fusionne les deux groupes les plus
  proches selon un critère de liaison (Ward : plus faible hausse de variance ; liaison simple, complète ou moyenne).
  On obtient un arbre de fusions, le **dendrogramme** ; le couper à une hauteur donnée fournit le nombre de groupes.
- **Problème** : clustering.
- **Famille** : non supervisé.
- **Points forts** : pas de k imposé à l'avance, dendrogramme très lisible, plusieurs niveaux de lecture.
- **Limites** : coûteux en mémoire et en temps (au moins quadratique) : réservé à quelques milliers de points ; une
  fusion ne se défait pas.
- **Réglages** : `linkage`, distance, `n_clusters` ou `distance_threshold`.
- **scikit-learn** : `AgglomerativeClustering` ; dendrogramme avec `scipy.cluster.hierarchy`.

### 2.3 DBSCAN (et HDBSCAN)

- **Fonctionnement** : algorithme fondé sur la **densité**. Un point est « cœur » s'il a au moins `min_samples`
  voisins dans un rayon `eps`. Les points cœurs voisins s'enchaînent pour former un groupe ; les points proches d'un
  cœur s'y rattachent ; les points isolés sont étiquetés **bruit**. **HDBSCAN** explore toutes les densités et
  supprime le choix délicat de `eps`.
- **Problème** : clustering (et repérage d'anomalies : les points de bruit).
- **Famille** : non supervisé.
- **Points forts** : pas de k à fixer, groupes de formes quelconques, identifie le bruit.
- **Limites** : difficile quand les groupes ont des densités très différentes (DBSCAN) ; sensible à `eps` ; peu
  adapté à la grande dimension.
- **Réglages** : `eps`, `min_samples` ; `min_cluster_size` (HDBSCAN).
- **scikit-learn** : `DBSCAN`, `HDBSCAN`.

### 2.4 Modèle de mélange gaussien (GMM)

- **Fonctionnement** : les données sont supposées générées par un mélange de k lois normales, chacune avec sa moyenne,
  sa covariance et son poids. L'algorithme **EM** (espérance-maximisation) alterne : estimer, pour chaque point, la
  probabilité d'appartenir à chaque composante, puis ré-estimer les paramètres de chaque composante. Chaque point
  reçoit une appartenance **probabiliste** (souple), contrairement au k-means.
- **Problème** : clustering probabiliste ; estimation de densité (donc aussi détection d'anomalies : faible densité).
- **Famille** : non supervisé.
- **Points forts** : groupes elliptiques de tailles différentes, probabilités d'appartenance, choix de k par critère
  BIC.
- **Limites** : hypothèse gaussienne, sensibilité à l'initialisation, plus lent que k-means.
- **Réglages** : `n_components`, `covariance_type`.
- **scikit-learn** : `GaussianMixture`.

### 2.5 Analyse en composantes principales (ACP / PCA)

- **Fonctionnement** : cherche de nouveaux axes, combinaisons linéaires des variables, orthogonaux entre eux et
  ordonnés par la part de variance qu'ils expliquent (vecteurs propres de la matrice de covariance). On garde les
  premiers axes, qui résument l'essentiel de l'information avec beaucoup moins de dimensions.
- **Problème** : réduction de dimension (visualisation, compression, débruitage, préparation d'un autre modèle).
- **Famille** : non supervisé.
- **Points forts** : rapide, déterministe, réduit la redondance entre variables corrélées.
- **Limites** : uniquement linéaire ; axes moins interprétables que les variables d'origine ; mise à l'échelle
  indispensable (sinon les variables de grande amplitude dominent).
- **Réglages** : `n_components` (nombre ou part de variance à garder).
- **scikit-learn** : `PCA`.

### 2.6 t-SNE et UMAP

- **Fonctionnement** : méthodes **non linéaires** de projection en 2 ou 3 dimensions. Elles mesurent, dans l'espace
  d'origine, quels points sont voisins, puis cherchent une disposition en basse dimension qui préserve ces voisinages
  (t-SNE par des probabilités de voisinage, UMAP par un graphe des plus proches voisins).
- **Problème** : réduction de dimension, surtout pour la **visualisation**.
- **Famille** : non supervisé.
- **Points forts** : révèle des groupes invisibles à l'ACP.
- **Limites** : distances entre groupes et tailles de groupes non interprétables ; résultats variables selon les
  réglages ; t-SNE lent et non réutilisable sur de nouveaux points (UMAP l'est).
- **Réglages** : `perplexity` (t-SNE), `n_neighbors`, `min_dist` (UMAP).
- **scikit-learn** : `TSNE` ; bibliothèque `umap-learn`.

### 2.7 Isolation Forest

- **Fonctionnement** : construit de nombreux arbres en découpant les données au hasard (variable et seuil
  aléatoires). Un point anormal, isolé, se retrouve seul dans une feuille après **peu de coupes** ; un point normal,
  noyé dans la masse, en demande beaucoup. La profondeur moyenne d'isolement donne le score d'anomalie.
- **Problème** : détection d'anomalies.
- **Famille** : non supervisé.
- **Points forts** : rapide, passe à l'échelle, efficace en dimension moyenne à grande, peu d'hypothèses.
- **Limites** : moins bon sur des anomalies locales (dans une zone dense) ; seuil à choisir (`contamination`).
- **Réglages** : `n_estimators`, `contamination`, `max_samples`.
- **scikit-learn** : `IsolationForest`.

### 2.8 Local Outlier Factor (LOF)

- **Fonctionnement** : compare la **densité locale** d'un point à celle de ses k plus proches voisins. Un facteur
  proche de 1 signifie une densité semblable à celle des voisins ; un facteur nettement supérieur à 1 signale un
  point moins dense que son entourage, donc anormal.
- **Problème** : détection d'anomalies.
- **Famille** : non supervisé.
- **Points forts** : détecte les anomalies **locales**, même au voisinage d'un groupe dense ; multivarié.
- **Limites** : coûteux sur de gros volumes ; sensible à k et à l'échelle des variables.
- **Réglages** : `n_neighbors`, `contamination` ou seuil sur le facteur.
- **scikit-learn** : `LocalOutlierFactor`.
- **Dans le projet** : utilisé au Silver, par machine, avec 20 voisins, un seuil de 1,5 et une mise à l'échelle
  médiane / IQR (`docs/medallion/METHODO_SILVER.md`).

### 2.9 Apriori et FP-Growth (règles d'association)

- **Fonctionnement** : dans des transactions (paniers, listes d'événements), Apriori recherche les ensembles
  d'éléments **fréquents** (support supérieur à un seuil), en exploitant le fait qu'un ensemble fréquent n'a que des
  sous-ensembles fréquents. Il en déduit des règles « si A alors B », mesurées par la **confiance** (probabilité de B
  sachant A) et le **lift** (gain par rapport au hasard). FP-Growth obtient le même résultat plus vite avec un arbre
  compact.
- **Problème** : règles d'association (analyse de paniers, co-occurrences).
- **Famille** : non supervisé.
- **Points forts** : règles directement lisibles par le métier.
- **Limites** : explosion combinatoire si les seuils sont bas ; une association n'est pas une causalité.
- **Réglages** : support minimal, confiance minimale.
- **Outils** : bibliothèque `mlxtend` (`apriori`, `fpgrowth`, `association_rules`).

### 2.10 Autoencodeur

- **Fonctionnement** : réseau de neurones entraîné à **reconstruire son entrée** en passant par une couche
  intermédiaire étroite (le goulot). Pour y parvenir, il doit apprendre une représentation compacte des données.
  L'encodeur fournit une réduction de dimension non linéaire ; l'erreur de reconstruction sert de score d'anomalie
  (un exemple inhabituel est mal reconstruit).
- **Problème** : réduction de dimension, détection d'anomalies, débruitage.
- **Famille** : non supervisé (on parle aussi d'auto-supervisé : la cible est l'entrée elle-même).
- **Points forts** : capte des structures non linéaires complexes ; adapté aux signaux et aux images.
- **Limites** : beaucoup de données et de réglages ; résultats difficiles à interpréter.
- **Outils** : `pytorch`, `tensorflow` / `keras`.

---

## 3. Autres familles (pour mémoire)

### 3.1 Propagation d'étiquettes (semi-supervisé)

- **Fonctionnement** : on construit un graphe de similarité entre tous les exemples, étiquetés ou non. Les
  étiquettes connues se **propagent** de proche en proche aux exemples non étiquetés, jusqu'à stabilité.
- **Problème** : classification.
- **Famille** : semi-supervisé.
- **Intérêt** : profiter d'une grande masse de données non étiquetées quand l'étiquetage est coûteux.
- **scikit-learn** : `LabelPropagation`, `LabelSpreading`, `SelfTrainingClassifier`.

### 3.2 Q-learning et apprentissage par renforcement

- **Fonctionnement** : un **agent** observe un état, choisit une action, reçoit une **récompense** et passe à un
  nouvel état. Le Q-learning apprend, pour chaque couple (état, action), la valeur Q de la récompense cumulée
  attendue, mise à jour à chaque essai : `Q ← Q + α [r + γ max Q(état suivant) − Q]`. L'agent alterne exploration
  (essayer) et exploitation (choisir la meilleure action connue). Le renforcement profond (DQN, PPO) remplace la
  table Q par un réseau de neurones.
- **Problème** : décision séquentielle (contrôle, planification, jeux, robotique).
- **Famille** : apprentissage par renforcement — ni supervisé (aucune bonne réponse fournie), ni non supervisé (il y a
  un signal de récompense).
- **Outils** : `gymnasium`, `stable-baselines3`.

---

## 4. Choisir un algorithme

### Par question posée

| Question | Type | Candidats |
|----------|------|-----------|
| Combien ? quelle valeur ? | Régression | linéaire / Ridge (référence), forêt aléatoire, gradient boosting, SVR, réseau de neurones |
| Quelle catégorie ? oui ou non ? | Classification | logistique (référence), forêt aléatoire, gradient boosting, SVM, KNN, Naive Bayes, réseau de neurones |
| Quels groupes existent ? | Clustering | k-means, CAH, DBSCAN / HDBSCAN, mélange gaussien |
| Comment résumer de nombreuses variables ? | Réduction de dimension | ACP, t-SNE / UMAP (visualisation), autoencodeur |
| Qu'est-ce qui est anormal ? | Détection d'anomalies | Isolation Forest, LOF, DBSCAN, GMM, autoencodeur, règles statistiques (MAD, IQR) |
| Quelles valeurs futures ? | Prévision | ARIMA / lissage exponentiel, ou modèle supervisé sur variables décalées |
| Quels éléments vont ensemble ? | Règles d'association | Apriori, FP-Growth |
| Quelle action choisir ? | Décision séquentielle | Q-learning, renforcement profond |

### Par contrainte

| Contrainte | Privilégier |
|------------|-------------|
| Expliquer chaque décision | régression linéaire ou logistique, arbre de décision (peu profond) |
| Données tabulaires, meilleure performance | gradient boosting, forêt aléatoire |
| Peu d'exemples | modèles simples régularisés, Naive Bayes, SVM, LDA |
| Classes très déséquilibrées | pondération des classes, choix du seuil, métriques adaptées (rappel, précision, PR-AUC) — rééquilibrage (SMOTE) éventuel **sur le train seulement** |
| Variables d'échelles différentes | mise à l'échelle obligatoire pour linéaires, logistique, KNN, SVM, réseaux, k-means, ACP ; inutile pour les arbres |
| Images, son, texte | apprentissage profond (CNN, Transformers) |

### Évaluer correctement

- Régression : MAE, RMSE, R² ; classification : précision, rappel, F1, ROC-AUC, PR-AUC (préférable si les positifs
  sont rares), matrice de confusion ; clustering : silhouette, Davies-Bouldin, et surtout la lecture métier.
- Données dans le temps : **split temporel**, jamais aléatoire ; tout réglage (mise à l'échelle, encodage,
  imputation, sélection de variables) appris **sur le train seulement**.

---

## 5. Application au projet InduSense

| Étape | Problème | Famille | Algorithmes |
|-------|----------|---------|-------------|
| Silver — valeurs atypiques (`silver.py`) | Détection d'anomalies | Non supervisé | LOF (multivarié), règles statistiques MAD et IQR, saturation |
| Gold — arrêt non planifié dans les 7 jours (`gold-v1`) | Classification binaire, déséquilibrée (≈ 3 % de positifs), dans le temps | Supervisé | voir ci-dessous |

Pistes pour un premier modèle sur `gold-v1` :

1. **Référence** : régression logistique avec `class_weight="balanced"` sur le niveau « prêt pour le modèle »
   (`data/gold/model/*.parquet`, déjà encodé et mis à l'échelle).
2. **Modèles à arbres** : forêt aléatoire, puis gradient boosting (`HistGradientBoostingClassifier`, LightGBM) sur le
   niveau **canonique** (`data/gold/gold.parquet`, lignes `usable`) — pas besoin de mise à l'échelle.
3. **Évaluation** : PR-AUC et rappel sur `valid`, choix du seuil sur `valid`, mesure finale **une seule fois** sur
   `test` ; lecture **par arrêt** (combien des 5 arrêts du test sont annoncés au moins un jour à l'avance) grâce aux
   colonnes `next_stop_incident_id` (jamais utilisées comme variables).
4. **Prudence** : très peu d'arrêts (16 / 3 / 5) et un décalage saisonnier de la température entre train et test —
   comparer à une règle simple (par exemple « heures atypiques du jour > 0 ») avant de conclure.
