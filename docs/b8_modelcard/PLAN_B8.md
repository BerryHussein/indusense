# Plan d'action — B8 : model card (documenter un modèle)

_Consigne : `b8_modelcard.md` (dossier du TP). Modèle proposé : `model-v2` (recommandé en B7,
[B7_SYNTHESE.md](../b7_optimisation_explicabilite/B7_SYNTHESE.md)). Formulaire : [FORMULAIRE_B8.md](FORMULAIRE_B8.md)._

## 1. La demande en clair

Le PO veut **une fiche de référence** du modèle validé, lisible par le client comme par un auditeur : à quoi il sert,
ce qu'il vaut, ce qu'il ne faut pas lui faire faire. On **ne crée pas de format** : on remplit le **template officiel
Hugging Face** (`modelcard_template.md`), sections obligatoires d'abord, sections **[optionnel]** si on a l'information.

Livrables demandés :
1. une model card au format Hugging Face, sections obligatoires renseignées ;
2. les trois usages explicites : **Direct / Downstream / Out-of-Scope** ;
3. les sections **Bias, Risks, and Limitations** et **Evaluation** complètes (métriques de test + seuil) ;
4. l'**impact environnemental** à partir de notre mesure CodeCarbon ; version, auteurs, contact.

## 2. Constats avant de commencer

- **Quel modèle ?** La consigne dit « le modèle validé ». En B7, la recommandation était que `model-v2` (régression
  logistique optimisée, maintenance prédictive) serve de base à la model card B8. Les exemples de la consigne
  correspondent à ce modèle : « signal faible, faux négatifs », « aucune décision automatique ». Les deux modèles de
  vision (`model-ae-v1`, `model-patchcore-v1`) existent aussi : on peut en faire une seconde fiche (B8-Q1).
- **La décision SHAP de B7 n'est pas confirmée** : on garde `model-v2` et on prévoit un gold-v2 ensuite. La fiche
  cite SHAP dans *Model Examination*, donc cette décision doit être tranchée d'abord (B8-Q2).
- **Rien à télécharger.**
  - `huggingface_hub` 2.7.0 et `jinja2` 3.1.6 sont déjà installés. Le template est livré dans le paquet
    (`huggingface_hub/templates/modelcard_template.md`).
  - `ModelCard.from_template(card_data, template_path=...)` fonctionne hors ligne. À éviter : `card.validate()` et
    `push_to_hub`, qui appellent le Hub. On **ne publie rien** sur Hugging Face.
- **Tous les chiffres existent déjà**, versionnés :

| Élément de la fiche | Source |
|---|---|
| Objectif, tâche, entrées, seuil 0,1950, hyperparamètres | `docs/MODEL_VERSIONS.md` (MODEL-V2), fiche dans `models/logreg_v2/` |
| Données d'entraînement | `gold-v1` (md5 `d415e3c3…`), split temporel avec purge, dictionnaire Gold (`docs/medallion/`) |
| Métriques validation / test (PR-AUC + IC 90 %, ROC-AUC, rappel, fausses alertes / semaine) | `MODEL_VERSIONS.md`, `reports/maintenance/test_b7*.csv` |
| Comparaison et décision | `reports/maintenance/arbitrage_b7.csv`, `B7_SYNTHESE.md` |
| CodeCarbon (durée, Wh, gCO₂eq, pays FRA) | `reports/maintenance/carbon_b7.csv`, `emissions.csv` |
| Explicabilité (coefficients, SHAP) | `reports/maintenance/shap/` |
| Régénération | `scripts/run_maintenance_pipeline.py --model logreg`, tag `model-v2` + `dvc checkout` |

- **Piège de versionnement** : sur le Hub, la fiche est le `README.md` du dossier du modèle. Mais `models/logreg_v2/`
  est suivi par DVC. Y ajouter un fichier changerait son md5 et casserait le tag `model-v2`. La fiche reste donc
  **dans Git** (`docs/b8_modelcard/`), et la fiche DVC n'est pas touchée (B8-Q4).
- **Données personnelles** : la section *Model Card Contact* demande un contact. Aucun e-mail personnel dans la fiche.
  On met un contact fonctionnel, par exemple les issues du dépôt (B8-Q6).
- **Licence** : les données d'usine viennent de la formation et leur licence n'est pas connue. On ne l'invente pas
  (B8-Q5).

## 3. Phases

### Phase B8-0 — Cadrage et collecte (étape 1 de la consigne) — ✅ 16/12
- Branche (B8-Q3) ; formulaire reporté ; index `docs/README.md` complété (dossier `docs/b8_modelcard/`).
- Vérifier, **avec le réseau bloqué**, que `ModelCard.from_template` produit le squelette depuis le template local.
- **Fiche de collecte** : un tableau des faits de la fiche, chacun avec sa source (fichier et ligne). On relit
  `model-v2` (`dvc checkout` dans un dossier temporaire si besoin). On contrôle que la PR-AUC test vaut toujours
  0,0724.
- Trancher la décision SHAP de B7 (B8-Q2).

**Résultats (16/12)**
- Branche `feature/b8-modelcard` créée depuis `feature/b6-patchcore` ; plan et formulaire commités (`5d4f09e`).
- **Template hors ligne** : `ModelCard.from_template` avec le template local de `huggingface_hub` 2.7.0 fonctionne,
  le réseau étant bloqué. Il laisse 36 champs « [More Information Needed] » à remplir, et les métadonnées YAML se
  relisent.
- **`model-v2` relu** (`dvc status` à jour, Gold md5 `d415e3c3…`) : PR-AUC test 0,0724, ROC-AUC 0,803, 3 / 5 arrêts,
  4,7 fausses alertes par semaine. Ce sont les chiffres du 09/12 et de B7, à l'identique.
- **Fiche de collecte** [COLLECTE_B8.md](COLLECTE_B8.md) : chaque champ du template avec sa valeur et sa source.
  Faits ajoutés :
  - les dates du découpage (test : 06/02 – 22/05/2026) ;
  - le matériel (Ryzen 5 PRO 5650U, aucun GPU) ;
  - la durée de l'étude Optuna du 09/12 (9 min 23 s, lue dans `optuna.db`) ;
  - le top 5 SHAP.
- **Décision SHAP de B7 confirmée** : notée dans `B7_SYNTHESE.md` et dans `CONTEXTE.md`.
- **Écarts relevés, sans rien modifier** :
  - `card.json` (sous DVC) cite des chemins d'avant le rangement de `docs/` ;
  - le commit du code (`baf7bda`) diffère de celui du tag (`e92ec17`) ;
  - l'énergie de l'étude du 09/12 n'a pas été mesurée (estimation étiquetée proposée pour B8-3) ;
  - l'URL du dépôt contient le nom du compte GitHub (choix à faire en B8-1).
- **Choix faits le 16/12, après B8-0** :
  - contact : « issues du dépôt GitHub du projet », **sans URL** (pas de nom de compte dans la fiche) ;
  - CO₂ de l'étude Optuna du 09/12 : **estimation étiquetée** (durée × puissance mesurée sur ce poste), avec sa
    méthode, à côté des mesures CodeCarbon de B7.

### Phase B8-1 — Remplir le template (étape 2) — ✅ 16/12
- Module `src/indusense/modelcard.py`.
  - Il lit les sources ci-dessus, **sans recopier les chiffres à la main**.
  - Il construit `ModelCardData` (métadonnées YAML : licence, tags, `metrics`, `model-index` avec les résultats du
    test).
  - Il remplit les champs `{{ }}` du template.
- Sortie : `docs/b8_modelcard/MODEL_CARD_MODEL_V2.md` (B8-Q4), langue selon B8-Q7.
- Sections obligatoires d'abord :
  - Model Details ;
  - Uses ;
  - Bias, Risks, and Limitations ;
  - How to Get Started (code de chargement + seuil) ;
  - Training Details ;
  - Evaluation ;
  - Environmental Impact ;
  - Model Card Contact.
- Sections optionnelles remplies quand on a l'information :
  - Model Sources (dépôt) ;
  - Preprocessing ;
  - Speeds/Sizes ;
  - Model Examination (SHAP) ;
  - Technical Specifications ;
  - Glossary.
- Script `scripts/build_model_card.py` (ou option du pipeline, B8-Q8) : regénère la fiche à l'identique.

**Résultats (16/12)**
- `src/indusense/modelcard.py` :
  - `collect()` lit les sources versionnées :
    - `card.json` et `logreg_v2.dvc` ;
    - le tag Git ;
    - le Gold (découpage) ;
    - `carbon_b7.csv`, `test_b7.csv`, `arbitrage_b7.csv` ;
    - SHAP et `emissions.csv` (matériel).
  - Seule l'étude Optuna du 09/12 est une constante : elle est lue dans `optuna.db`, qui est hors Git, et un test
    la recontrôle.
  - `build_card()` remplit le template local avec `ModelCard.from_template` ; `write_card()` écrit la fiche ;
    `missing_sections()` liste les champs encore vides.
- `scripts/build_model_card.py` (option `--check`) : la fiche se régénère **à l'identique**, réseau bloqué, en 5 s.
- [MODEL_CARD_MODEL_V2.md](MODEL_CARD_MODEL_V2.md) : métadonnées YAML (licence `other`, `sklearn`,
  `tabular-classification`). Sections remplies :
  - Model Details et Model Sources ;
  - How to Get Started (code de chargement, seuil 0,1950, retrouver et régénérer la version) ;
  - Training Data (tableau du découpage temporel) ;
  - Preprocessing, Hyperparameters, Speeds/Sizes ;
  - Technical Specifications ;
  - Citation, Glossary, More Information ;
  - auteurs et contact (sans URL).
- **Contrôle** : le code de *How to Get Started*, appliqué au Gold brut (lignes `usable`), redonne exactement les
  scores du pipeline sur les 3 parties.
- **Restent vides (18), comme prévu** :
  - B8-2 : les trois usages, Bias/Risks/Limitations, Recommendations ;
  - B8-3 : Testing Data, Factors, Metrics, Results, Model Examination, les 5 champs Environmental Impact ;
  - par décision (B8-Q10) : Funded by, Paper, Demo.
- `tests/test_modelcard.py` (10 tests) :
  - génération sans réseau, métadonnées relues ;
  - aucune variable du template restante, aucun e-mail ni URL GitHub ;
  - chiffres égaux aux sources, exemple de code exact ;
  - régénération identique, étude Optuna conforme à la base ;
  - script.

  **122 passed.**

### Phase B8-2 — Usages, biais, risques, limites (étape 3) — ✅ 16/12
- Rédiger les trois usages.
  - **Direct Use** : liste quotidienne des machines à surveiller, par machine et par jour, comme aide à la
    planification de maintenance.
  - **Downstream Use** : intégration dans un tableau de bord de GMAO, ou base de comparaison pour un gold-v2.
  - **Out-of-Scope Use** :
    - aucune décision automatique (arrêt de machine, commande de pièces) ;
    - pas d'usage comme probabilité de panne (score non calibré, poids 1,8) ;
    - pas d'usage sur d'autres usines ou machines sans revalidation ;
    - pas d'évaluation du personnel.
- **Bias, Risks, and Limitations** :
  - 24 arrêts au total (5 au test), donc des intervalles larges ;
  - signal faible : PR-AUC test 0,072 pour un plancher de 0,015 ;
  - faux négatifs : 2 arrêts sur 5 manqués au test, tous les deux tronqués ;
  - 4,7 fausses alertes par semaine ;
  - alertes souvent fondées sur des incidents déjà survenus ;
  - gain sur `model-v1` non significatif ;
  - réglage = pic isolé ;
  - dérive possible.
- **Recommendations** : un humain valide chaque alerte, suivi mensuel des fausses alertes et des arrêts manqués,
  réévaluation à chaque nouveau Gold, `joblib` = pickle (fichiers de confiance seulement).
- **Point de réflexion de la consigne** : un encadré en langage simple, « Quand faire confiance / quand se méfier »,
  relu comme par un lecteur non technique (B8-Q9).

**Résultats (16/12)**
- `modelcard.py` :
  - `summary_box`, `uses`, `risks` : chaque chiffre du texte est calculé depuis `card.json`, les rapports SHAP et
    la lecture par arrêt (`evaluate.event_view`, le code de B5 et B7) ;
  - le test n'est pas relu pour décider quoi que ce soit.
- **Encadré « Quand faire confiance / quand se méfier »**, en tête de fiche, 5 lignes sans jargon (B8-Q9) :
  - 3 pannes annoncées sur 5, environ 4 jours avant ;
  - environ 9 alertes sur 10 sans panne, près de 5 jours d'alerte « pour rien » par semaine ;
  - 2 pannes manquées, qui tombaient juste après la fin des données (1 et 2 jours observés) ;
  - jamais de décision automatique ;
  - méfiance si quelque chose change (15 machines, du 09/06/2025 au 22/05/2026).
- **Direct Use** : liste quotidienne des machines à inspecter, pour la maintenance, qui décide. **Downstream** :
  tableau de bord GMAO, référence pour gold-v2. **Out-of-Scope** (7 cas) :
  - aucune décision automatique ;
  - le score n'est pas une probabilité ;
  - il ne garantit pas l'absence de panne ;
  - il ne sert pas à évaluer des personnes ;
  - il ne vaut pas pour une autre usine ou un autre horizon ;
  - il ne prend pas un autre Gold en entrée ;
  - ce n'est pas un dispositif de sécurité.
- **Bias, Risks, and Limitations** :
  - limites techniques : signal faible (0,072 contre 0,015), 24 arrêts sur 13 machines, faux négatifs, fausses
    alertes (lassitude), score non calibré, réglage fragile ;
  - ce que dit SHAP : impact diffus, 10 % de l'impact sur les incidents déjà survenus, 11 % sur la qualité des
    données ;
  - risques socio-techniques : périmètre étroit et dérive, attention inégale entre familles de machines (5 % de
    l'impact), excès de confiance, détournement contre des équipes, pickle.
- **Recommendations** (7) :
  - un humain dans la boucle, la maintenance préventive gardée pour toutes les machines ;
  - le contexte affiché à côté du score ;
  - un suivi mensuel, avec réévaluation si les fausses alertes sortent de la plage de 4,3 à 4,7 par semaine ;
  - une réévaluation à chaque nouveau Gold ou changement de parc ;
  - un seuil jamais réglé sur les pannes récentes ;
  - seulement le fichier versionné ;
  - améliorer les données d'abord (gold-v2).
- **Point de réflexion de la consigne** : un lecteur non technique trouve la réponse dans l'encadré, avant toute
  métrique. Chaque ligne commence par la règle d'usage (en gras), puis donne le chiffre qui la justifie, en mots
  courants (« pannes », « jours d'alerte pour rien »).
- Test ajouté (usages, limites, encadré, cohérence avec la fiche du modèle) ; `test_modelcard.py` : **11 passed**.
  Restent vides : B8-3 (évaluation, examen, impact) et Funded by, Paper, Demo.

### Phase B8-3 — Évaluation, impact, contact (étape 4) — ✅ 16/12
- **Evaluation** :
  - Testing Data : période et taille du test, 5 arrêts.
  - Factors : par machine et par période, si les effectifs le permettent ; sinon on écrit pourquoi on ne le fait pas.
  - Metrics : PR-AUC, et pourquoi pas l'exactitude.
  - Results : validation et test, avec intervalles de confiance, et le seuil 0,1950 et sa règle (F2 maximal en
    validation, fixé avant le test).
- **Environmental Impact** à partir de CodeCarbon : matériel (CPU du poste, pas de GPU), heures, « pas de cloud »,
  région France (41 gCO₂/kWh), gCO₂eq. On le présente dans le format de la calculatrice ML CO2 Impact citée par la
  consigne.
- **Version** (`model-v2`, commit `baf7bda`, md5 DVC), **auteurs** (B8-Q6), **contact**, **citation** (Mitchell
  et al. pour le format).

**Résultats (16/12)**
- `modelcard.py` : `evaluation`, `examination`, `environment`, `eval_results`. Tout est lu dans `card.json`,
  `arbitrage_b7.csv`, `test_b7_apparie.csv`, SHAP, `carbon_b7.csv` et la lecture par arrêt. Aucun chiffre n'est
  recalculé pour décider.
- **Evaluation** :
  - Testing Data : 06/02 – 22/05/2026, 1 590 lignes, 5 arrêts ; lu une fois le 09/12, puis relu à l'identique.
  - **Factors** : détail **par arrêt** (machine, date, jours observés, annoncé, anticipation 1,0 / 6,0 / 4,4 j) ;
    pas de détail par machine (5 arrêts sur 15 machines), et c'est écrit.
  - Metrics : pourquoi la PR-AUC, puisque l'exactitude d'un modèle muet serait de 98,5 % ; bootstrap par arrêt ;
    seuil 0,1950 et sa règle F2 ; lecture métier ; ROC-AUC pour information.
  - Results : tableau validation / test (9 mesures) ; comparaison B7 avec les 2 XGBoost ; écarts appariés
    « non départagés » ; résumé en 2 phrases.
- **Model Examination** : top 5 SHAP (part de l'impact, sens), impact diffus (19 %), décision confirmée le 16/12.
- **Environmental Impact** (format de la calculatrice ML CO2 Impact) :
  - Ryzen 5 PRO 5650U, sans GPU ; 0,16 h ; aucun cloud ; France à 41,44 gCO₂eq/kWh ;
  - **environ 0,19 gCO₂eq au total**, dont :
    - **mesuré** 0,0033 g (validation croisée + entraînement final, B7) ;
    - **estimé** environ 0,19 g pour l'étude Optuna du 09/12 : 29 W mesurés sur ce poste × 563 s = 4,6 Wh ;
      ordre de grandeur seulement, car le processeur était partagé avec une autre étude.
- **Métadonnées** `model-index` : PR-AUC, ROC-AUC, rappel, précision, en test et en validation (relues par
  `ModelCard`). Version, auteurs et contact sont déjà remplis en B8-1.
- **Champs vides : 3**, ceux décidés en B8-Q10 (Funded by, Paper, Demo).
- Relecture : un « 98 % » écrit en dur est maintenant calculé ; une phrase de comparaison non mesurée est retirée ;
  les signes des intervalles sont harmonisés.
- Test ajouté ; `test_modelcard.py` : **12 passed**. Suite complète, lancée juste avant les dernières retouches de
  texte : 123 passed.

### Phase B8-4 — Contrôles et livraison — ✅ 16/12
- Tests pytest :
  - il ne reste aucun `{{` ;
  - aucun `[More Information Needed]` dans les sections obligatoires ;
  - les métadonnées YAML se relisent (`ModelCard.load` local) ;
  - chaque chiffre de la fiche est égal à sa source ;
  - aucun e-mail ;
  - la fiche est regénérée à l'identique.
- Notebook `IA_B8_ModelCard.ipynb` (les 4 étapes de la consigne, exécuté de bout en bout) ; support pour l'oral
  `SUPPORT_ORAL_B8.md` ; README ; `docs/MODEL_VERSIONS.md` (lien vers la fiche) ; index `docs/README.md` ;
  journal ; `CONTEXTE.md` ; push avec votre accord.

**Résultats (16/12)**
- **Notebook `IA_B8_ModelCard.ipynb`** (22 cellules, réseau coupé dans la première, exécuté sans erreur) :
  - les 4 étapes de la consigne : collecte ; squelette vide (38 champs) puis fiche remplie (3 vides) ; usages,
    limites et point de réflexion ; évaluation, impact et contact ;
  - écriture de la fiche et tableau de contrôles : régénération identique, aucune variable de template, aucun
    e-mail ni URL GitHub, métadonnées relues.
- `modelcard.section()` : extrait une section de la fiche ; utilisée par le notebook et testée.
- **Support pour l'oral** [SUPPORT_ORAL_B8.md](SUPPORT_ORAL_B8.md) :
  - contexte ;
  - les 5 phases ;
  - 8 choix argumentés ;
  - 4 messages forts ;
  - 7 questions probables ;
  - démonstration en 2 minutes.
- **Liens** :
  - `docs/MODEL_VERSIONS.md` : ligne « Model card » dans la section MODEL-V2. Le code ajoute les nouvelles
    versions en tête de fichier et garde la suite : la ligne ne sera pas effacée.
  - README : arborescence, et section « B8 — Model card de `model-v2` » avec les commandes.
  - Index `docs/README.md`.
- **Contrôles** :
  - aucun lien cassé ;
  - notebook valide ;
  - aucun secret ni e-mail ;
  - `build_model_card.py --check` : fiche à jour ;
  - **125 passed** (13 tests de la model card).
- Push de `feature/b8-modelcard` : **avec votre accord**.

## 4. Questions pour le formulaire

| # | Question | Recommandation |
|---|---|---|
| B8-Q1 ⭐ | Modèle(s) documenté(s) | **`model-v2`** (le validé, recommandé en B7) ; en plus, si vous voulez, une 2ᵉ fiche pour `model-patchcore-v1` |
| B8-Q2 ⭐ | Décision SHAP de B7 | **la confirmer** : garder `model-v2`, gold-v2 plus tard ; la fiche la cite |
| B8-Q3 | Branche | **`feature/b8-modelcard`** depuis `feature/b6-patchcore` (qui contient B7 et B6) |
| B8-Q4 | Emplacement de la fiche | **`docs/b8_modelcard/MODEL_CARD_MODEL_V2.md` dans Git**, `models/logreg_v2/` (DVC) inchangé |
| B8-Q5 | Licence (métadonnée `license`) | **`other`** + phrase « données de formation, usage pédagogique, licence non précisée » |
| B8-Q6 | Auteurs et contact | **rôle et dépôt** (« équipe projet indusense », issues GitHub) ; aucun e-mail ; nom de l'auteur seulement si vous le voulez |
| B8-Q7 | Langue | **titres du template en anglais** (format reconnu), **contenu en français** |
| B8-Q8 | Livrables (plusieurs choix) | **module + script de génération, fiche, tests, lien dans MODEL_VERSIONS** ; notebook en option |
| B8-Q9 | Lisibilité | **encadré « quand faire confiance / se méfier »** en tête de la fiche, 5 lignes sans jargon |
| B8-Q10 | Sections optionnelles | **remplir celles qu'on peut sourcer** (Model Examination, Preprocessing, Speeds, Glossary) ; laisser vides Funded by, Demo, Paper |

## 4 bis. Décisions (formulaire rempli le 16/12/2026)

Toutes les recommandations sont retenues. S'y ajoutent deux livrables : le notebook et le support pour l'oral. Aucun
commentaire ni question libre.

| # | Décision |
|---|---|
| B8-Q1 | **`model-v2` seul** (régression logistique, maintenance prédictive) |
| B8-Q2 | **Décision SHAP de B7 confirmée** : `model-v2` reste le modèle de référence ; gold-v2 (variables relatives à la machine et à la saison) est une piste notée dans la fiche |
| B8-Q3 | Nouvelle branche `feature/b8-modelcard`, créée depuis `feature/b6-patchcore` |
| B8-Q4 | Fiche `docs/b8_modelcard/MODEL_CARD_MODEL_V2.md` dans Git ; `models/logreg_v2/` et le tag `model-v2` inchangés |
| B8-Q5 | Licence `other` + « données de formation, usage pédagogique, licence non précisée » |
| B8-Q6 | Auteur : « équipe projet indusense (formation IA) » ; contact : les issues GitHub du dépôt ; aucun e-mail |
| B8-Q7 | Titres du template en anglais, contenu en français |
| B8-Q8 | Voir la liste sous le tableau |
| B8-Q9 | Encadré « Quand faire confiance / quand se méfier » en tête de la fiche, 5 lignes sans jargon |
| B8-Q10 | Sections optionnelles remplies quand on peut les sourcer (voir la liste sous le tableau) ; Funded by, Demo et Paper restent vides |

**B8-Q8, livrables retenus :**
- module `src/indusense/modelcard.py` ;
- script `scripts/build_model_card.py` ;
- fiche `MODEL_CARD_MODEL_V2.md` ;
- tests pytest ;
- liens dans `docs/MODEL_VERSIONS.md` et le README ;
- **notebook `IA_B8_ModelCard.ipynb`** ;
- **support pour l'oral**.

**B8-Q10, sections optionnelles remplies :**
- Model Sources ;
- Preprocessing ;
- Speeds, Sizes, Times ;
- Model Examination ;
- Technical Specifications ;
- Glossary ;
- Citation.

**Origine du modèle, à citer exactement dans la fiche** :
- `model-v2` a été produit le 09/12 par le TP d'optimisation des hyperparamètres (suite de B5) : Optuna, essai 31
  sur 200, branche `feature/ml-optimisation`, commit `e92ec17`, tag `model-v2` ;
- B7 l'a confirmé le 14/12 (comparaison avec XGBoost, CodeCarbon, SHAP).

**Conséquences sur les phases** :
- B8-4 ajoute le notebook `IA_B8_ModelCard.ipynb`. Il déroule les 4 étapes de la consigne et génère la fiche avec
  le module.
- B8-4 ajoute aussi `docs/b8_modelcard/SUPPORT_ORAL_B8.md`, sur le modèle de `SUPPORT_ORAL_B7.md`.
- La décision SHAP est consignée dans B8-0, et dans le journal / `CONTEXTE.md` (point ouvert de B7 fermé).

## 5. Ordre et durée indicative

B8-0 → B8-1 → B8-2 → B8-3 → B8-4, une phase à la fois, chacune commitée avant la suivante. Il n'y a ni
entraînement ni calcul long : le seul temps notable est le `dvc checkout` éventuel de `model-v2`.

## 6. Règles maintenues

- Aucun secret ni e-mail personnel dans la fiche, le code, la documentation ou le journal ; recherche de secrets avant
  chaque commit.
- **Aucune sortie réseau** : template local, pas de `validate()` ni de `push_to_hub`. Rien n'est publié sur
  Hugging Face.
- Modèles et données jamais dans Git ; `models/logreg_v2/` et le tag `model-v2` ne sont pas modifiés.
- Aucun chiffre nouveau calculé sur le test : la fiche reprend les mesures déjà faites (test lu une seule fois en B7).
- Aucun commit sur `main` ; aucun push, tag poussé ou PR sans accord.
