# Plan — Machine learning B5 : prédire la panne (régression logistique)

_Projet `indusense` — plan du 07/12/2026, décisions du formulaire reportées le 07/12, phase 0 réalisée. Consigne : `../b5_maintenance_ml_regression.md`.
Choix à faire : [FORMULAIRE_ML.md](FORMULAIRE_ML.md). Référence des algorithmes : [ALGORITHMES_ML.md](ALGORITHMES_ML.md)._

## Objectif

Construire un **premier modèle** qui répond à : « cette machine va-t-elle subir un arrêt non planifié dans les
prochains jours ? ». C'est une **classification binaire supervisée** sur données tabulaires. Le modèle de référence
est la **régression logistique**, malgré « régression » dans son nom (voir `ALGORITHMES_ML.md`).

Deux pièges sont imposés par la consigne : la **fuite temporelle** et le **déséquilibre**, car les pannes sont rares.

## Constats de départ (07/12)

| Constat | Valeur | Conséquence |
|---|---|---|
| Gold disponible | gold-v1 : 5 595 lignes, une par machine et par jour, label `label` = arrêt dans les **7 jours** | Prêt, versionné DVC |
| Lignes avec label connu | train 2 685 · valid 765 · test 1 590 (555 lignes exclues : début de série ou label non mûr) | Seules ces lignes entrent dans le modèle |
| Taux de positifs | train **4,2 %** (112 lignes) · valid **2,7 %** (21) · test **1,5 %** (24) | Déséquilibre réel → pas d'accuracy |
| Arrêts distincts | train 16 · valid 3 · test 5 | **Très peu d'événements** : métriques de valid / test instables |
| Taux qui baisse dans le temps | 4,2 % → 1,5 % | Probabilités du train trop hautes sur le test : le seuil doit être choisi avec soin |

## Une différence à arbitrer : consigne et Gold du projet

La consigne décrit **un autre Gold**, celui du formateur sur Hugging Face (`dacodemaniak/indusense`, fichier
`data/raw/indusense_gold.parquet`) :

| | Consigne B5 (Gold du formateur) | Notre Gold (gold-v1) |
|---|---|---|
| Grain | machine × **heure** | machine × **jour** |
| Label | `label_failure_next_24h` (plusieurs horizons) | `label` = arrêt dans **7 jours** (seul horizon, décidé G-Q1) |
| Split | colonne `split_set` | colonne `split` (train < valid < test, purge de 7 jours) |
| Colonnes de fuite | à exclure | déjà listées (`LEAKAGE_COLUMNS` : `next_stop_*`, `hours_to_next_stop`) |

Le déroulé reste le même dans les deux cas. Il faut choisir le jeu de données (**M1**) et l'horizon (**M2**).
**Recommandation** : notre gold-v1, qui est la suite logique du travail Bronze → Silver → Gold. On peut ajouter en
option une passe de contrôle sur le Gold du formateur, pour comparer.

## Décisions (formulaire rempli le 07/12/2026, section F le 08/12/2026)

Toutes les recommandations sont retenues, sauf M10 et M13 : une seule case cochée alors que plusieurs étaient
possibles (à confirmer, voir plus bas).

| # | Sujet | Décision |
|---|---|---|
| M1 | Jeu de données | gold-v1 du projet |
| M2 | Horizon | 7 jours (celui de gold-v1) |
| M3 | Entrée du modèle | canonique + `Pipeline` scikit-learn (imputation médiane → standardisation → logistique), ajusté sur le train |
| M4 | Déséquilibre | `class_weight="balanced"` ; jamais de SMOTE |
| M5 | Régularisation | L2, `C` choisi sur la validation (petite grille) |
| M6 | Métrique principale | **PR-AUC** (`average_precision_score`) ; ROC-AUC, rappel et précision en complément |
| M7 | Seuil | celui qui maximise le **F2** sur la validation (rappel favorisé) |
| M8 | Unité d'évaluation | par ligne **et par arrêt** (arrêt détecté = au moins une alerte dans les 7 jours avant) |
| M9 | Usage du test | une seule évaluation finale ; modèle ajusté sur le train seul |
| M10 | Modèles de référence | **toujours 0** seulement (hasard stratifié et règle simple non cochés) ❓ |
| M11 | XGBoost | pas dans B5 (prévu pour B7) |
| M12 | Sauvegarde | modèle `joblib` dans `models/`, versionné avec DVC (comme le Gold), tag `model-v1` |
| M13 | Livrables | **notebook `IA_ML.ipynb`** coché seul ; rapports `artifacts/ml/`, `METHODO_ML.md` / `CHOIX_ML.md`, tests non cochés ❓ |
| M14 | Machine parmi les variables (08/12) | **one-hot machine retiré** ; modèle, ligne, criticité et historique propre à chaque machine gardés |
| M15 | Variables sensibles à la saison (08/12) | **toutes gardées**, la régularisation trie ; décalage analysé en phase 6 |

> **À confirmer** — M10 et M13 sont des questions à choix multiples où seule la première case est cochée. En attendant,
> le plan applique la lettre du formulaire : référence « toujours 0 » seule, et le notebook comme livrable. Le journal
> de bord et ce plan restent tenus (règles du projet). Si les autres cases étaient voulues, elles s'ajoutent sans rien
> refaire.

## Organisation des fichiers

| Élément | Emplacement |
|---|---|
| Module | `src/indusense/ml.py` : une fonction `run_*` par phase |
| Notebook | `IA_ML.ipynb` : une partie par phase |
| Rapports | `artifacts/ml/<AAAA-MM-JJ>/` : un rapport par phase, plus les figures (PR, matrice de confusion) |
| Modèle | `models/logreg_v1.joblib` + `models/logreg_v1.json` (paramètres, seuil, métriques, md5 du Gold) — DVC |
| Docs | `docs/b5_ml/PLAN_ML.md` (ce fichier), `FORMULAIRE_ML.md`, `METHODO_ML.md`, `CHOIX_ML.md` |
| Tests | `tests/test_ml.py` |
| Branche | `feature/machine-learning` (existante) |

## Phase 0 — Cadrage

- [x] Formulaire rempli et réponses reportées ci-dessus (section « Décisions »)
- [x] Environnement : Python 3.15.2, scikit-learn 1.9.1, matplotlib 3.11.2, pandas 3.1.1, numpy 2.5.5 ; `joblib`
      1.6.0 déclaré explicitement (`uv add`, utilisé pour sauvegarder le modèle) ; `uv pip check` OK ; `xgboost`
      non installé (M11 = non)
- [x] Gold : `dvc status` « up to date », `dvc status -c` cache et réserve synchronisés ; md5 de
      `data/gold/gold.parquet` = `d415e3c3…` = pointeur `gold.parquet.dvc` → c'est bien **gold-v1** (tag présent)
- [x] Gold du formateur : sans objet (M1 = gold-v1 seul)

> **Résultat phase 0 (07/12)** — GO : environnement prêt, données gold-v1 vérifiées. Prochaine étape : phase 1
> (préparation des données).

## Phase 1 — Préparer les données (`load_gold`, `prepare`, `run_prepare`) — ✅ 07/12

- [x] Charger le parquet (version contrôlée par md5 = pointeur DVC) et le trier par machine puis par `predicted_at`
- [x] Garder les lignes `usable` dont le label est connu : 5 040 lignes. 555 écartées, avec des motifs déjà décidés
      dans le Gold : label non mûr 270, purge 180, historique < 8 jours 105.
- [x] **Exclure des variables** :
  - les identifiants temporels (`day`, `predicted_at`) ;
  - le label et ses explications (`label`, `label_status`, `exclusion_reason`, `next_stop_*`, `hours_to_next_stop`) ;
  - les colonnes techniques (`split`, `usable`, `observed_days`).

  Chaque colonne reçoit un rôle (`column_roles`). Résultat : **122 variables**.
- [x] `machine_code` : identifiant **et** variable (one-hot, choix Gold n° 27). Ce n'est pas une fuite, mais le
      risque d'« apprendre la machine » est à surveiller en phase 6.
- [x] Construire `y` (0 / 1) et utiliser le **split fourni**, jamais un split aléatoire
- [x] Contrôles OK / KO (11, tous OK) :
  - version du Gold ;
  - toutes les colonnes classées, aucune colonne interdite parmi les variables ;
  - mêmes colonnes dans les trois parties, label binaire ;
  - ordre temporel avec une fenêtre de 7 jours sans chevauchement, aucune ligne en double ;
  - chaque arrêt dans une seule partie.
- [x] Notebook `IA_ML.ipynb`, partie 1

> **Résultat phase 1 (07/12)** — GO.
>
> | Partie | Lignes | Positifs | Arrêts distincts |
> |---|---|---|---|
> | Train | 2 685 | 112 (4,2 %) | 16 |
> | Valid | 765 | 21 (2,7 %) | 3 |
> | Test | 1 590 | 24 (1,5 %) | 5 |
>
> 15 machines par partie. Les 42 tests existants passent toujours.

## Phase 2 — Déséquilibre (`imbalance_table`, `accuracy_trap`, `class_weights`, `run_imbalance`) — ✅ 07/12

- [x] Négatifs par positif : 23 dans le train, 35 dans la validation, 65 dans le test.
- [x] Lignes positives par arrêt : 7, sauf dans le test (4,8). Deux arrêts de fin mai sont tronqués par la limite de
      maturité ; les lignes non mûres sont exclues pour les deux classes, sinon le taux serait biaisé.
- [x] Arrêts par machine :
  - 13 machines touchées, MACH-13 et MACH-14 jamais ;
  - 2 des 3 arrêts de validation sont sur des machines sans arrêt dans le train, ce qui teste vraiment la
    généralisation.
- [x] Piège de l'accuracy, avec la référence « toujours 0 » (M10) : 95,8 % / 97,2 % / 98,5 % d'accuracy et
      **0 panne détectée**. Sa PR-AUC est égale au taux de positifs : c'est le plancher à battre.
- [x] Poids calculés **sur le train** (`compute_class_weight("balanced")`) : w0 = 0,522, w1 = 11,99, soit un rapport
      de 23. `scale_pos_weight` = 23,0 est calculé pour mémoire, non utilisé (M11 = non).
- [x] 5 contrôles OK :
  - poids conformes à la formule ;
  - classes à poids égal après pondération ;
  - poids appris sur le train seul ;
  - piège démontré ;
  - pas de SMOTE.
- [x] Notebook `IA_ML.ipynb`, partie 2

> **Résultat phase 2 (07/12)** — GO. L'accuracy est écartée. Plancher de PR-AUC : 0,042 (train), 0,028 (valid),
> 0,015 (test).

## Phase 3 — Référence et régression logistique (`make_model`, `fit_model`, `run_train`) — ✅ 08/12

- [x] Référence « toujours 0 » (M10, seule cochée)
- [x] `Pipeline` (M3) : `gold.make_preprocessor()` (médiane → `RobustScaler`, one-hot, criticité ordinale) →
      `LogisticRegression(C=1, class_weight="balanced", max_iter=5000)` ; 122 variables en entrée, 141 après
      prétraitement ; convergence en 331 itérations
- [x] Ajustement sur le **train uniquement** ; métriques de classement sur le train et la validation ; test non lu
- [x] 7 contrôles techniques OK :
  - médianes = médianes du train ;
  - aucune colonne interdite ;
  - Pipeline identique à l'export « prêt pour le modèle » du Gold, lignes alignées sur (machine, jour) ;
  - convergence, reproductibilité, probabilités valides ;
  - test non lu.
- [x] Notebook `IA_ML.ipynb`, partie 3

> **Résultat phase 3 (08/12)** — chaîne technique GO, mais **sur-apprentissage net** du modèle par défaut :
>
> | Partie | PR-AUC | Plancher | ROC-AUC |
> |---|---|---|---|
> | Train | 0,635 | 0,042 | 0,98 |
> | Valid | 0,027 | 0,028 | 0,47 |
>
> En validation, le modèle ne fait pas mieux que le hasard. Causes observées :
> 1. **La machine domine** les coefficients. MACH-02 et MACH-03, sans arrêt dans le train, reçoivent un fort
>    coefficient négatif, or 2 des 3 arrêts de validation sont sur ces machines. C'est le risque relevé en phase 1.
> 2. **Régularisation trop faible** : 141 variables pour 16 arrêts.
> 3. **Décalage automne → hiver** : beaucoup de journées négatives de validation reçoivent un score très haut.
>
> Diagnostic rapide sur la validation (aucun choix figé) : `C` = 0,001 → PR-AUC 0,091 (3,3 fois le plancher), mais
> ROC-AUC 0,51. Questions M14 et M15 ajoutées au formulaire pour la phase 4.

## Phase 4 — Réglage sur la validation (`tune`, `bootstrap_by_stop`, `run_tune`) — ✅ 08/12

- [x] Retirer le one-hot machine du modèle (M14) : `gold.make_preprocessor(one_hot=…)`. Le paramètre est
      facultatif, donc l'export du Gold est inchangé. `machine_code` reste dans `meta` pour l'évaluation par arrêt.
      Toutes les autres variables sont gardées (M15) : 126 variables après prétraitement.
- [x] Grille de `C` (M5) choisie sur la **PR-AUC de validation**. Règle fixée avant de regarder : maximum, puis le
      plus petit `C` à 0,001 près.
- [x] Intervalle bootstrap à 90 % (1 000 tirages, graine 0), par **blocs** : un par arrêt pour les positifs, un par
      machine et par semaine pour les négatifs (M9).
- [x] Comparaison avec le one-hot machine, pour mémoire ; lecture par arrêt de validation.
- [x] 6 contrôles OK :
  - machine absente ;
  - prétraitement sur le train seul ;
  - grille complète et convergée ;
  - règle de choix appliquée ;
  - bootstrap reproductible ;
  - test non lu.
- [x] Notebook `IA_ML.ipynb`, partie 4

> **Résultat phase 4 (08/12)** — GO, **`C` = 0,001** retenu.
>
> | `C` | PR-AUC valid | IC 90 % | ROC-AUC valid | PR-AUC train |
> |---|---|---|---|---|
> | **0,001** | **0,095** | 0,038 – 0,166 | 0,52 | 0,229 |
> | 0,01 | 0,090 | 0,030 – 0,163 | 0,51 | 0,311 |
> | 0,1 | 0,094 | 0,030 – 0,184 | 0,50 | 0,376 |
> | 1 | 0,061 | 0,027 – 0,143 | 0,50 | 0,446 |
> | 10 | 0,041 | 0,026 – 0,086 | 0,52 | 0,467 |
>
> Plancher de validation : 0,028.
>
> - **Sur-apprentissage réduit** : l'écart train / validation baisse avec `C`. Sans la machine, la PR-AUC de
>   validation est meilleure ou égale pour chaque `C` (0,026 → 0,061 à `C` = 1).
> - **3,5 fois le plancher**, avec une borne basse de l'intervalle au-dessus du plancher. Mais l'intervalle est très
>   large (3 arrêts), et les `C` de 0,001 à 0,1 sont à égalité.
> - `C` = 0,001 est en bord de grille. La grille n'est pas étendue pour ne pas sur-ajuster la validation ; ce sera
>   repris en B7.
> - **ROC-AUC proche de 0,5** : le modèle ne classe bien que le haut de la liste.
> - **Par arrêt** : pour les 3 arrêts de validation, la journée la plus alarmante dépasse 97 à 100 % des journées
>   négatives, y compris pour MACH-02 et MACH-03, sans arrêt dans le train.

## Phase 5 — Seuil et matrice de confusion (`threshold_curve`, `choose_threshold`, `event_view`, `run_threshold`) — ✅ 08/12

- [x] Courbe précision-rappel sur la validation. Seuil selon M7 (F2 maximal, à égalité le plus haut) :
      **0,5957**, figé pour la phase 6 avec `C` = 0,001.
- [x] Matrice de confusion sur la validation, lue en coût métier : un faux négatif est une journée d'avant-panne
      sans alerte, un faux positif une inspection inutile.
- [x] Évaluation **par arrêt** (M8) : arrêts détectés, délai d'anticipation, fausses alertes et épisodes par semaine.
- [x] Comparaison de seuils pour lecture : F2, F1, 0,5.
- [x] 5 contrôles OK :
  - règle appliquée sur la validation seule ;
  - matrice complète, positifs cohérents ;
  - arrêts cohérents ;
  - test non lu.
- [x] Notebook `IA_ML.ipynb`, partie 5

> **Résultat phase 5 (08/12)** — GO. Modèle figé : `C` = 0,001, sans machine, seuil 0,5957.
>
> | | Prédit alerte | Prédit calme |
> |---|---|---|
> | Arrêt dans les 7 j | 5 (VP) | 16 (FN) |
> | Pas d'arrêt | 37 (FP) | 707 (VN) |
>
> - Par ligne : précision 0,119 (4,3 fois le taux de positifs), rappel 0,238, F2 0,198, MCC 0,135.
> - **Par arrêt : 3 / 3 détectés**, mais **tard** : anticipation de 0,5, 1,7 et 1,5 jour (médiane 1,5), pour un
>   horizon de 7 jours.
> - **5,1 fausses alertes par semaine** pour le parc de 15 machines, soit 3,3 épisodes par semaine.
> - Le seuil 0,5 détecterait aussi les 3 arrêts, avec 22,6 fausses alertes par semaine.
> - **Prudence** : seuil réglé sur 3 arrêts, donc optimiste par construction. La phase 6 (test, 5 arrêts) tranche.

## Phase 6 — Évaluation finale sur le test (`test_metrics`, `coefficient_reading`, `score_drift`, `run_test`) — ✅ 08/12

- [x] **Une seule fois**, avec le modèle et le seuil figés en phase 5 (`C` = 0,001, sans machine, seuil 0,5957,
      ajusté sur le train seul)
- [x] PR-AUC avec intervalle bootstrap par arrêt, ROC-AUC, rappel, précision, F2, MCC, matrice de confusion, lecture
      par arrêt, comparaison à la référence « toujours 0 » et à la validation
- [x] Interprétation : coefficients les plus forts, regroupés par famille de variables
- [x] Limites : arrêts tronqués par la maturité, taux de positifs différent, décalage de température (`score_drift`)
- [x] 4 contrôles OK :
  - modèle figé ;
  - pas de réajustement ;
  - matrice complète ;
  - arrêts cohérents.
- [x] Notebook `IA_ML.ipynb`, partie 6, avec le bilan

> **Résultat phase 6 (08/12)** — GO.
>
> | | Validation (3 arrêts) | Test (5 arrêts) |
> |---|---|---|
> | PR-AUC (IC 90 %) | 0,095 (0,038 – 0,166) | 0,055 (0,025 – 0,113) |
> | Plancher | 0,028 | 0,015 |
> | PR-AUC / plancher | 3,5 fois | 3,6 fois |
> | ROC-AUC | 0,52 | 0,79 |
> | VP / FP / FN | 5 / 37 / 16 | 7 / 102 / 17 |
> | Précision / rappel (lignes) | 0,119 / 0,238 | 0,064 / 0,292 |
> | Arrêts annoncés | 3 / 3 | **3 / 5** |
> | Anticipation médiane | 1,5 j | **5,4 j** (6,0 ; 5,4 ; 1,0) |
> | Fausses alertes par semaine (parc) | 5,1 | 6,7 |
>
> - Les 2 arrêts manqués du test (MACH-07, MACH-12, fin mai) n'ont que 2 et 1 journées observées : la limite de
>   maturité coupe les autres. Sur les 3 arrêts observés en entier, les 3 sont annoncés.
> - **Le risque augmente avec** les incidents récents sur 7 jours (nombre, défauts qualité, alarmes, vibrations).
>   **Il baisse avec** une maintenance récente. Aucune machine ne domine.
> - **Décalage** : la température baisse (49,2 → 46,1 °C) mais le score médian des négatifs reste stable. Les
>   négatifs au-dessus du seuil passent de 5 % à 6,5 %.
> - **Limites** :
>   - 24 arrêts au total ;
>   - alertes souvent fondées sur des incidents déjà survenus ;
>   - probabilités non calibrées ;
>   - `C` en bord de grille.
>
>   Pistes B7 : arbres et XGBoost, calibration, grille élargie, validation croisée temporelle, gold-v2.

## Phase 7 — Sauvegarde, documentation, Git (`run_save`, `model_version_doc`, `run_check_saved`) — ✅ 08/12

- [x] `models/logreg_v1/` = `model.joblib` + `card.json` (M12) :
  - la fiche indique la provenance (commit, md5 du Gold), le pipeline, `C`, le seuil, les colonnes d'entrée, les
    métriques de validation et de test, l'environnement, l'usage et les limites ;
  - 6 contrôles OK : rechargement identique, écriture reproductible (md5 `c9ccef57`), fiche relue, seuil et `C`, Gold
    gold-v1, aucune colonne interdite.
- [x] `dvc add models/logreg_v1` (md5 `14d00df5….dir`, 2 fichiers), `dvc push` vers la réserve locale, puis
      `dvc status` et `dvc status -c` OK. Restauration testée : dossier supprimé, puis `dvc checkout`, même md5.
      `git check-ignore` confirme que les octets ne vont pas dans Git.
- [x] Fiche `docs/MODEL_VERSIONS.md` (MODEL-V1), générée depuis `card.json` et le pointeur DVC
- [x] Notebook `IA_ML.ipynb`, partie 7 : il recharge et vérifie le modèle versionné **sans le réécrire**
      (`run_check_saved`, 4 contrôles OK)
- [x] README (« Étape 5 sexies »), journal, `CONTEXTE.md`
- [x] Commit sur `feature/machine-learning`, tag `model-v1` (local) ; push avec accord
- [—] `docs/METHODO_ML.md`, `docs/CHOIX_ML.md`, `tests/test_ml.py` : non retenus (M13 : notebook seul coché)

> **Résultat phase 7 (08/12)** — GO. **B5 terminé** : premier modèle versionné **model-v1**.

## Règles du process

1. Une phase à la fois : rapport, contrôles OK / KO, partie du notebook, puis commit avec accord.
2. Le **test n'est jamais regardé** avant la phase 6 ; tout réglage (C, seuil) se fait sur la validation.
3. Aucun prétraitement ni aucun poids ajusté hors du train ; pas de SMOTE.
4. Pas d'accuracy comme métrique de décision.
5. Aucun secret, aucune donnée personnelle ; le Gold et le modèle n'entrent jamais dans Git, ils passent par DVC.
6. Pas de push, de tag poussé ni de PR sans accord.
