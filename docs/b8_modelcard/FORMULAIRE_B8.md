# Formulaire — B8 : model card (documenter un modèle)

_Projet `indusense`, version du 16/12/2026. Plan : [PLAN_B8.md](PLAN_B8.md). Consigne : `../b8_modelcard.md`._

## Mode d'emploi

1. Ouvrir ce fichier en mode **édition** (pas l'aperçu).
2. Cocher une réponse en remplaçant `[ ]` par `[x]`. Une seule case par question, sauf si la question indique
   « plusieurs choix ».
3. Compléter les `____` si besoin. La ligne **Commentaire** est libre.
4. Une fois le formulaire rempli, demander à Claude de « reporter les réponses du formulaire ». Elles seront recopiées
   dans `PLAN_B8.md` (section « Décisions ») avant de lancer la phase B8-0.

Repères : **(recommandé)** signale la proposition argumentée dans le plan ; ⭐ marque une question prioritaire.

- Formulaire rempli par : l'utilisateur (apprenant)
- Date : 16/12/2026 — réponses reportées dans `PLAN_B8.md` (section « Décisions ») le même jour

---

## A. Le modèle documenté

### B8-Q1 — Modèle(s) documenté(s) ⭐ prioritaire

La consigne parle du « modèle validé ». Le projet en a trois.

- [x] **`model-v2` seul** (régression logistique, maintenance prédictive) **(recommandé)**
  - C'est le modèle validé : B7 l'a désigné comme base de la model card B8.
  - Les exemples de la consigne s'appliquent à lui : « signal faible, faux négatifs », « aucune décision
    automatique ».
- [ ] `model-v2` **et** une seconde fiche pour `model-patchcore-v1` (vision, `metal_nut`)
  - Le même module produit les deux fiches. La seconde montre le format sur un modèle très différent : réseau
    pré-entraîné, licences des poids et des données MVTec.
  - Compter environ une phase de plus.
- [ ] `model-patchcore-v1` seul
  - Il a les meilleurs résultats, mais ce n'est pas le modèle « validé » au sens de B7, et la consigne vise les cas
    de signal faible.

Commentaire : ____

### B8-Q2 — Décision SHAP de B7 (encore en suspens) ⭐ prioritaire

En B7, l'explication SHAP a conduit à une proposition : garder `model-v2` et prévoir un gold-v2 (variables relatives
à la machine et à la saison). Cette proposition n'a jamais été confirmée. La fiche la cite dans *Model Examination*
et *Recommendations*.

- [x] **La confirmer : `model-v2` reste le modèle de référence, gold-v2 est une piste notée dans la fiche**
      **(recommandé)**
- [ ] La confirmer, mais sans mentionner gold-v2 dans la fiche
- [ ] Ne pas la confirmer : la fiche décrit SHAP sans conclusion (à préciser en commentaire)

Commentaire : ____

## B. Organisation

### B8-Q3 — Branche

- [x] **Nouvelle branche `feature/b8-modelcard`, créée depuis `feature/b6-patchcore`** **(recommandé)**
  - `feature/b6-patchcore` contient déjà B7 (donc `model-v2` et ses rapports), B6 et le rangement de `docs/`.
  - Une branche par sujet, comme jusqu'ici.
- [ ] Nouvelle branche créée depuis `feature/b7-optimisation-explicabilite`
  - Plus proche du modèle, mais sans le rangement de `docs/` : il faudrait refaire les chemins.
- [ ] Continuer sur `feature/b6-patchcore`

Commentaire : ____

### B8-Q4 — Emplacement de la fiche

Sur Hugging Face, la fiche est le `README.md` du dossier du modèle. Ici, `models/logreg_v2/` est suivi par DVC : y
ajouter un fichier changerait son empreinte et casserait le tag `model-v2`.

- [x] **`docs/b8_modelcard/MODEL_CARD_MODEL_V2.md`, dans Git ; `models/logreg_v2/` inchangé** **(recommandé)**
  - Lisible sur GitHub, comparable d'une version à l'autre (diff), aucune empreinte DVC modifiée.
- [ ] Dans `models/logreg_v2/README.md`, avec une nouvelle version DVC et un nouveau tag (`model-v2.1`)
  - Format exact du Hub, mais nouvelle version du modèle pour un simple ajout de documentation.

Commentaire : ____

## C. Contenu de la fiche

### B8-Q5 — Licence (métadonnée `license`)

Les données d'usine viennent de la formation ; leur licence n'est indiquée nulle part.

- [x] **`other`, avec la phrase « données de formation, usage pédagogique, licence non précisée »**
      **(recommandé)**
  - Honnête : on n'invente pas une licence.
- [ ] Une licence précise : ____ (ex. `mit` pour le code, si vous la connaissez)
- [ ] Laisser le champ vide (`[More Information Needed]`)

Commentaire : ____

### B8-Q6 — Auteurs et contact

La consigne demande auteurs et contact. Règle du projet : aucune adresse e-mail personnelle dans les fichiers.

- [x] **Auteur : « équipe projet indusense (formation IA) » ; contact : les issues GitHub du dépôt** **(recommandé)**
  - Aucune donnée personnelle ; le contact reste valable si la personne change.
- [ ] Auteur : votre nom (déjà présent dans l'historique Git) ; contact : les issues GitHub du dépôt
- [ ] Autre (préciser, **sans e-mail personnel**) : ____

Commentaire : ____

### B8-Q7 — Langue

- [x] **Titres du template en anglais, contenu en français** **(recommandé)**
  - Les titres restent ceux du format standard, que tout le monde reconnaît ; le client et l'auditeur lisent le
    contenu en français.
- [ ] Tout en français (titres traduits)
  - Plus homogène, mais on s'éloigne du « template officiel » demandé.
- [ ] Tout en anglais

Commentaire : ____

### B8-Q8 — Livrables (plusieurs choix)

- [x] **Module `src/indusense/modelcard.py` : il lit les sources versionnées, sans chiffre recopié à la main**
      **(recommandé)**
- [x] **Script `scripts/build_model_card.py` : il regénère la fiche à l'identique** **(recommandé)**
- [x] **La fiche `MODEL_CARD_MODEL_V2.md`** **(recommandé)**
- [x] **Tests pytest** **(recommandé)** :
  - plus aucun `{{` ;
  - sections obligatoires remplies ;
  - chiffres égaux à leurs sources ;
  - aucun e-mail ;
  - regénération identique.
- [x] **Lien vers la fiche dans `docs/MODEL_VERSIONS.md` et le README** **(recommandé)**
- [x] Notebook `IA_B8_ModelCard.ipynb` (les quatre étapes de la consigne, pas à pas)
- [x] Support pour l'oral

Commentaire : ____

### B8-Q9 — Lisibilité pour un lecteur non technique

C'est le « point de réflexion » de la consigne : quand faire confiance au modèle, quand s'en méfier.

- [x] **Encadré « Quand faire confiance / quand se méfier » en tête de la fiche, 5 lignes sans jargon**
      **(recommandé)**
  - Exemple de ligne : « Une alerte veut dire *regarder cette machine*, pas *elle va tomber en panne* :
    environ 9 alertes sur 10 ne sont suivies d'aucun arrêt. »
- [ ] Seulement dans *Recommendations*, à l'endroit prévu par le template
- [ ] Les deux : l'encadré en tête, et le détail dans *Recommendations*

Commentaire : ____

### B8-Q10 — Sections optionnelles

- [x] **Remplir celles qu'on peut sourcer, laisser vides les autres** **(recommandé)**
  - À remplir, car on a les sources :
    - Model Sources (dépôt) ;
    - Preprocessing ;
    - Speeds, Sizes, Times ;
    - Model Examination (coefficients et SHAP) ;
    - Technical Specifications ;
    - Glossary ;
    - Citation.
  - À laisser vides, car on n'a pas l'information : Funded by, Demo, Paper.
- [ ] Sections obligatoires seulement (v1 minimale, autorisée par la consigne)
- [ ] Toutes, en écrivant « non applicable » quand il n'y a rien

Commentaire : ____

---

## Questions libres

- ____
