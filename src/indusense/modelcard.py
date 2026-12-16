"""Model card de `model-v2` au format Hugging Face (B8).

Le module remplit le **template officiel** de `huggingface_hub` (`templates/modelcard_template.md`, livré avec le
paquet : aucune sortie réseau). Il ne recopie aucun chiffre à la main : chaque valeur est lue dans une source
versionnée (fiche du modèle, fichier DVC, Gold, rapports de B7). La fiche de collecte
`docs/b8_modelcard/COLLECTE_B8.md` donne la source de chaque champ.

    facts = collect()                 # lit les sources
    card = build_card(facts)          # ModelCard (métadonnées YAML + Markdown)
    write_card(card)                  # docs/b8_modelcard/MODEL_CARD_MODEL_V2.md

Règles (formulaire B8) :
- la fiche est écrite dans `docs/` ; `models/logreg_v2/` (DVC, tag `model-v2`) n'est jamais modifié (B8-Q4) ;
- titres du template en anglais, contenu en français (B8-Q7) ;
- aucun e-mail, aucun nom de personne ni de compte ; contact = issues du dépôt GitHub, sans URL (B8-Q6) ;
- jamais `card.validate()` ni `push_to_hub` : ils appellent le Hub.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pandas as pd

from indusense import config

MODEL_ID = "model-v2"
MODEL_DIR = config.MODEL_V2_DIR
DVC_FILE = config.MODELS_DIR / "logreg_v2.dvc"
CARD_DIR = config.PROJECT_ROOT / "docs" / "b8_modelcard"
CARD_FILE = CARD_DIR / "MODEL_CARD_MODEL_V2.md"
PIPELINE_REPORTS = config.REPORTS_DIR / "pipeline" / "logreg"
CARBON_B7 = config.REPORTS_DIR / "carbon_b7.csv"
TEST_B7 = config.REPORTS_DIR / "test_b7.csv"
ARBITRAGE_B7 = config.REPORTS_DIR / "arbitrage_b7.csv"

AUTHORS = "équipe projet indusense (formation IA)"                  # B8-Q6 : aucun nom de personne
CONTACT = "issues du dépôt GitHub du projet `indusense`"            # B8-Q6 + choix du 16/12 : sans URL
LICENSE = "other"                                                   # B8-Q5
LICENSE_TEXT = "données de formation, usage pédagogique, licence non précisée"

# Étude Optuna du 09/12 qui a produit model-v2. Lue dans optuna.db (local, hors Git) le 16/12 ; le test
# `test_modelcard_optuna_conforme_a_la_base` la recontrôle quand la base est présente.
OPTUNA_STUDY = {"nom": "o3-logistic", "essais": 200,
                "début": "2026-12-09 10:07:32", "fin": "2026-12-09 10:16:55",
                "en parallèle de": "o3-boosting (60 essais, 10:07 – 10:50)"}


# ---------------------------------------------------------------- outils

def template_path() -> Path:
    """Template officiel livré avec huggingface_hub (pas de téléchargement)."""
    import huggingface_hub
    return Path(huggingface_hub.__file__).parent / "templates" / "modelcard_template.md"


def fr(x: float, nd: int = 3) -> str:
    """Nombre au format français : 0.0724 → '0,072' (nd décimales)."""
    return f"{x:.{nd}f}".replace(".", ",")


def fr_date(ts) -> str:
    return pd.Timestamp(ts).strftime("%d/%m/%Y")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=config.PROJECT_ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def dvc_out(path: Path = DVC_FILE) -> dict:
    """md5, taille et nombre de fichiers d'un fichier .dvc (format simple écrit par `dvc add`)."""
    text = path.read_text(encoding="utf-8")
    get = lambda key: re.search(rf"{key}:\s*(\S+)", text).group(1)            # noqa: E731
    return {"md5": get("md5"), "size": int(get("size")), "nfiles": int(get("nfiles"))}


# ---------------------------------------------------------------- collecte (étape 1 de la consigne)

def collect(with_splits: bool = True) -> dict:
    """Rassemble les faits de la fiche depuis les sources versionnées (voir COLLECTE_B8.md)."""
    card = json.loads((MODEL_DIR / "card.json").read_text(encoding="utf-8"))
    facts = {
        "card": card,
        "dvc": dvc_out(),
        "tag_commit": _git("rev-list", "-n", "1", MODEL_ID)[:7],
        "optuna": OPTUNA_STUDY,
        "carbon_b7": pd.read_csv(CARBON_B7).set_index("clé").loc["logistic"].to_dict(),
        "test_b7": pd.read_csv(TEST_B7).iloc[0].to_dict(),
        "arbitrage": pd.read_csv(ARBITRAGE_B7),
        "shap": pd.read_csv(PIPELINE_REPORTS / "shap_importance.csv"),
        "hardware": _hardware(),
    }
    if with_splits:
        from indusense.maintenance import data as md
        facts["splits"] = md.split_summary(md.prepare(md.load_gold())).set_index("partie")
    return facts


def _hardware() -> dict:
    """Poste de calcul, tel que CodeCarbon l'a relevé pendant le pipeline de B7."""
    row = pd.read_csv(PIPELINE_REPORTS / "emissions.csv").iloc[-1]
    return {"cpu": row["cpu_model"], "threads": int(row["cpu_count"]), "ram_go": float(row["ram_total_size"]),
            "os": row["os"], "pays": row["country_name"], "codecarbon": row["codecarbon_version"],
            "gpu": None if pd.isna(row["gpu_model"]) else row["gpu_model"]}


# ---------------------------------------------------------------- champs du template (B8-1 : sections factuelles)

def details(f: dict) -> dict:
    c, p, o = f["card"], f["card"]["pipeline"], f["card"]["optimization"]
    return {
        "model_id": f"{MODEL_ID} — alerte d'arrêt non planifié à 7 jours (indusense)",
        "model_summary": (
            "Régression logistique qui signale chaque jour, pour chaque machine du parc, un risque d'**arrêt non "
            "planifié dans les 7 jours**. C'est une aide à la planification de la maintenance : elle dit *quelles "
            "machines regarder*, pas *quand elles vont tomber en panne*."),
        "model_description": (
            f"`{MODEL_ID}` répond à la tâche suivante : {c['task']}. Il remplace `{c['replaces']}` (règle "
            f"d'adoption : {o['adoption_rule']}).\n\n"
            f"Il a été produit le 09/12/2026 par le TP d'optimisation des hyperparamètres (suite de B5) : "
            f"{o['method']}, essai {o['trial']} de "
            f"l'étude `{o['study']}`. Le module B7 (14/12/2026) l'a ensuite confirmé comme modèle de référence, "
            f"contre XGBoost, avec une mesure CodeCarbon et une explication SHAP."),
        "developers": AUTHORS,
        "shared_by": AUTHORS,
        "model_type": (f"classification binaire sur données tabulaires ; {p['model']} elastic net "
                       f"(scikit-learn, solveur `{p['solver']}`)"),
        "language": "non applicable (données tabulaires de capteurs et de maintenance)",
        "license": f"`{LICENSE}` : {LICENSE_TEXT}",
        "base_model": "aucun (modèle appris de zéro sur le Gold du projet)",
        "repo": (f"dépôt Git du projet `indusense` : tag `{MODEL_ID}` (commit `{f['tag_commit']}`), code "
                 f"`{c['code_commit']}` ; octets du modèle dans DVC (`models/logreg_v2`, md5 `{f['dvc']['md5']}`)"),
    }


def get_started(f: dict) -> dict:
    c = f["card"]
    code = (
        "```python\n"
        "import json\n"
        "import joblib          # pickle : ne charger que des fichiers de confiance\n"
        "import pandas as pd\n\n"
        "model = joblib.load(\"models/logreg_v2/model.joblib\")\n"
        "card = json.load(open(\"models/logreg_v2/card.json\", encoding=\"utf-8\"))\n\n"
        "gold = pd.read_parquet(\"data/gold/gold.parquet\")             # Gold canonique (gold-v1)\n"
        "X = gold.loc[gold[\"usable\"], card[\"input_columns\"]]          # lignes utilisables seulement\n"
        "score = model.predict_proba(X)[:, 1]                          # score non calibré\n"
        f"alerte = score >= card[\"decision_threshold\"]                 # {fr(c['decision_threshold'], 4)}\n"
        "```\n\n"
        "Retrouver exactement cette version :\n\n"
        "```bash\n"
        f"git switch --detach {MODEL_ID}\n"
        "uv run dvc checkout            # ou : uv run dvc pull, si le cache est vide\n"
        "```\n\n"
        "Régénérer le modèle à l'identique (mêmes probabilités) : "
        "`uv run python scripts/run_maintenance_pipeline.py --model logreg`.")
    return {"get_started_code": code}


def training(f: dict) -> dict:
    c, p, o, s = f["card"], f["card"]["pipeline"], f["card"]["optimization"], f["splits"]
    g, tr = c["gold"], c["training"]
    rows = "\n".join(
        f"| {name} | {fr_date(s.loc[k, 'début'])} – {fr_date(s.loc[k, 'fin'])} | {int(s.loc[k, 'lignes'])} | "
        f"{int(s.loc[k, 'positifs'])} | {int(s.loc[k, 'arrêts'])} |"
        for k, name in (("train", "entraînement"), ("valid", "validation"), ("test", "test")))
    data = (
        f"Gold `{g['tag']}` du projet (`{g['file']}`, md5 `{g['md5']}`, versionné par DVC) : une ligne par "
        f"machine et par jour, {int(s['machines'].max())} machines, variables calculées sur les 24 h, 72 h et 7 "
        "jours précédents (télémétrie, production, incidents, qualité des données). Aucune donnée personnelle.\n\n"
        "Découpage **temporel**, avec une purge de 7 jours entre les parties (pas de fuite du futur) :\n\n"
        "| Partie | Période | Lignes | Lignes positives | Arrêts |\n|---|---|---|---|---|\n" + rows +
        f"\n\nLe modèle est appris sur la partie entraînement seule ({tr['rows']} lignes, {tr['positives']} "
        "positives). Une ligne est positive si un arrêt non planifié survient dans les 7 jours.")
    w = p["class_weight"]
    hyper = (
        f"float64 sur CPU. `C` = {fr(p['C'], 5)} ; `l1_ratio` = {fr(p['l1_ratio'], 4)} ; solveur `{p['solver']}` ; "
        f"poids des classes {{0 : {fr(w['0'], 1)} ; 1 : {fr(w['1'], 3)}}} ; `max_iter` = {p['max_iter']} ; "
        f"`tol` = {p['tol']:.0e}. Recherche : {o['method']} ; espace : {o['space']} ; {o['cross_validation']} ; "
        f"critère : {o['metric']} ({fr(o['cv_pr_auc_before'], 4)} avant, {fr(o['cv_pr_auc'], 4)} après).")
    cb, opt = f["carbon_b7"], f["optuna"]
    start, end = pd.Timestamp(opt["début"]), pd.Timestamp(opt["fin"])
    minutes, seconds = divmod(int((end - start).total_seconds()), 60)
    size = f"{f['dvc']['size']:,}".replace(",", "\u202f")              # 35 236 (espace fine insécable)
    sizes = (
        f"- Étude Optuna du 09/12 ({opt['essais']} essais) : {minutes} min {seconds:02d} s, en parallèle d'une "
        f"autre étude : {opt['en parallèle de']}.\n"
        f"- Validation croisée et entraînement final, rejoués en B7 : {fr(cb['durée totale (s)'], 1)} s.\n"
        f"- Modèle : {size} octets ({f['dvc']['nfiles']} fichiers : `model.joblib`, `card.json`)." +
        f"\n- Entrées : {len(c['input_columns'])} colonnes du Gold, {c['features_after_preprocessing']} après "
        "prétraitement.")
    code, _, steps = c["pipeline"]["preprocessing"].partition(" : ")
    prep = (f"Appris sur l'entraînement seul (`{code}`) : {steps}. La machine elle-même n'est pas une entrée "
            "(pas de one-hot sur la machine), pour que le modèle ne retienne pas « quelle machine tombe en panne ».")
    return {"training_data": data, "preprocessing": prep,
            "training_regime": hyper, "speeds_sizes_times": sizes}


def technical(f: dict) -> dict:
    c, h, p = f["card"], f["hardware"], f["card"]["pipeline"]
    env = c["environment"]
    import huggingface_hub
    return {
        "model_specs": (
            f"Pipeline scikit-learn : prétraitement (voir *Preprocessing*) puis {p['model']} elastic net "
            f"(`l1_ratio` = {fr(p['l1_ratio'], 4)}, donc presque une pénalité L2). Objectif : log-loss pondérée "
            "(les arrêts pèsent davantage). La décision se prend en comparant le score au seuil."),
        "compute_infrastructure": "poste local, sans cloud ni GPU",
        "hardware_requirements": (
            f"Calcul : {h['cpu']} ({h['threads']} threads), {fr(h['ram_go'], 0)} Go de RAM, "
            f"{'aucun GPU' if h['gpu'] is None else h['gpu']}. Utilisation : tout processeur suffit (modèle de "
            f"{round(f['dvc']['size'] / 1000)} Ko)."),
        "software": (
            f"Python {env['python']}, scikit-learn {env['scikit-learn']}, pandas {env['pandas']} ; versions "
            f"figées par `uv.lock`. Mesures : CodeCarbon {h['codecarbon']} (hors ligne). Fiche : huggingface_hub "
            f"{huggingface_hub.__version__} (template local). Système : {h['os']}."),
    }


def references(f: dict) -> dict:
    return {
        "citation_bibtex": (
            "```bibtex\n@misc{indusense_model_v2_2026,\n"
            "  title  = {indusense model-v2 : alerte d'arrêt non planifié à 7 jours},\n"
            "  author = {{Équipe projet indusense}},\n  year   = {2026},\n"
            "  note   = {Model card au format Hugging Face (Mitchell et al., 2019)}\n}\n```"),
        "citation_apa": ("Équipe projet indusense. (2026). *indusense model-v2 : alerte d'arrêt non planifié à 7 "
                         "jours* [Model card]. Format : Mitchell, M. et al. (2019). Model Cards for Model "
                         "Reporting. FAT* '19."),
        "glossary": (
            "- **Arrêt non planifié** : arrêt de machine hors maintenance prévue.\n"
            "- **Alerte** : jour où le score d'une machine atteint le seuil.\n"
            "- **Fausse alerte** : alerte non suivie d'un arrêt dans les 7 jours.\n"
            "- **PR-AUC** : aire sous la courbe précision–rappel. Elle résume la qualité du classement des "
            "jours à risque ; le **plancher** est la valeur obtenue au hasard (part des lignes positives).\n"
            "- **Seuil** : score à partir duquel on alerte ; choisi sur la validation (F2), jamais sur le test.\n"
            "- **F2** : compromis précision–rappel où le rappel (ne pas rater d'arrêt) compte double.\n"
            "- **Validation croisée temporelle** : réglage testé sur plusieurs périodes successives du passé.\n"
            "- **Purge** : jours retirés entre deux parties pour qu'aucune information ne passe de l'une à "
            "l'autre.\n"
            "- **SHAP** : méthode qui attribue à chaque variable sa part dans un score."),
        "more_information": (
            "- Registre des versions : `docs/MODEL_VERSIONS.md` (section MODEL-V2).\n"
            "- Optimisation : `docs/b5_ml/OPTIMISATION_ML.md` ; décisions : `docs/b5_ml/PLAN_ML_OPTIMISATION.md` "
            "(la fiche `card.json` du modèle cite les anciens chemins `docs/…`, d'avant le rangement du "
            "16/12/2026).\n"
            "- Arbitrage, CO₂ et SHAP : `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md`.\n"
            "- Sources de chaque champ de cette fiche : `docs/b8_modelcard/COLLECTE_B8.md`."),
        "model_card_authors": AUTHORS,
        "model_card_contact": CONTACT,
    }


def card_data(f: dict):
    from huggingface_hub import ModelCardData
    return ModelCardData(
        model_name=f"indusense-{MODEL_ID}", license=LICENSE, license_name="donnees-de-formation",
        library_name="sklearn", pipeline_tag="tabular-classification",
        tags=["tabular-classification", "predictive-maintenance", "logistic-regression", "scikit-learn"],
        metrics=["average_precision", "roc_auc", "recall", "precision"])


def fields(f: dict) -> dict:
    """Tous les champs connus du template. Ceux qui manquent gardent la valeur par défaut du template."""
    out = {}
    for part in (details, get_started, training, technical, references):
        out.update(part(f))
    return out


# ---------------------------------------------------------------- génération

def build_card(f: dict | None = None):
    """ModelCard remplie à partir du template local (aucune sortie réseau)."""
    from huggingface_hub import ModelCard
    f = collect() if f is None else f
    return ModelCard.from_template(card_data(f), template_path=str(template_path()), **fields(f))


def write_card(card, path: Path = CARD_FILE) -> Path:
    """Écrit la fiche (UTF-8, fins de ligne LF) ; le contenu ne dépend que des sources : relance identique."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(str(card).encode("utf-8"))
    return path


MISSING = "[More Information Needed]"
DEFAULT_RECOMMENDATIONS = "More information needed for further recommendations."


def missing_sections(text: str) -> list[str]:
    """Titres des sections dont le contenu est encore la valeur par défaut du template."""
    out, title = [], None
    for line in text.splitlines():
        if line.startswith("#"):
            title = line.lstrip("#").strip()
        elif MISSING in line or DEFAULT_RECOMMENDATIONS in line:
            label = line.split(":**")[0].strip("- *") if ":**" in line else title
            if label not in out:
                out.append(label)
    return out
