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
        "paired": pd.read_csv(config.REPORTS_DIR / "test_b7_apparie.csv"),
        "shap": pd.read_csv(PIPELINE_REPORTS / "shap_importance.csv"),
        "hardware": _hardware(),
    }
    if with_splits:
        import joblib
        from indusense.maintenance import data as md
        from indusense.maintenance import evaluate as ev
        prepared = md.prepare(md.load_gold())
        facts["splits"] = md.split_summary(prepared).set_index("partie")
        model = joblib.load(MODEL_DIR / "model.joblib")
        facts["events"] = {}                 # lecture par arrêt (code de B5/B7 ; test déjà lu, aucune décision ici)
        for part in ("train", "valid", "test"):
            d = prepared[part]
            per_stop, _ = ev.event_view(d["meta"], d["y"], model.predict_proba(d["X"])[:, 1],
                                        card["decision_threshold"])
            facts["events"][part] = per_stop
    return facts


def _hardware() -> dict:
    """Poste de calcul, tel que CodeCarbon l'a relevé pendant le pipeline de B7."""
    row = pd.read_csv(PIPELINE_REPORTS / "emissions.csv").iloc[-1]
    return {"cpu": row["cpu_model"], "threads": int(row["cpu_count"]), "ram_go": float(row["ram_total_size"]),
            "os": row["os"], "pays": row["country_name"], "codecarbon": row["codecarbon_version"],
            "gpu": None if pd.isna(row["gpu_model"]) else row["gpu_model"]}


# ---------------------------------------------------------------- champs du template (B8-1 faits, B8-2 usages, B8-3 évaluation)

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


def _trust(f: dict) -> dict:
    """Chiffres simples pour l'encadré et les usages (B8-Q9), tous lus dans les sources."""
    t = f["card"]["metrics"]["test"]
    ev = f["events"]["test"]
    missed = ev[~ev["détecté"]]
    stops = pd.concat(f["events"].values())
    s = f["splits"]
    return {"stops": int(t["arrêts"]), "found": int(t["arrêts détectés"]),
            "lead": t["anticipation médiane (j)"], "wrong_share": 1 - t["précision"],
            "false_days_week": t["fausses alertes par semaine (parc)"],
            "episodes_week": t["épisodes par semaine (parc)"],
            "missed_days": sorted(int(x) for x in missed["jours observés avant"]),
            "machines": int(s["machines"].max()), "machines_with_stop": stops["machine"].nunique(),
            "total_stops": int(s["arrêts"].sum()),
            "start": fr_date(s.loc["train", "début"]), "end": fr_date(s.loc["test", "fin"])}


def _shap_share(f: dict, families) -> float:
    sh = f["shap"]
    return float(sh.loc[sh["famille"].isin(families), "part de l'impact"].sum())


def summary_box(f: dict) -> dict:
    """Résumé + encadré « Quand faire confiance / quand se méfier » en tête de fiche (B8-Q9), sans jargon."""
    k = _trust(f)
    missed = " et ".join(str(d) for d in k["missed_days"])
    box = (
        "> **Quand faire confiance / quand se méfier**\n>\n"
        f"> - ✅ **Pour choisir quelles machines inspecter en priorité.** Sur la dernière période de test, le modèle a "
        f"annoncé {k['found']} des {k['stops']} pannes imprévues, environ {fr(k['lead'], 0)} jours à l'avance "
        "(valeur médiane).\n"
        f"> - ⚠️ **Une alerte ne veut pas dire panne.** Environ {round(k['wrong_share'] * 10)} alertes sur 10 ne sont "
        f"suivies d'aucune panne dans la semaine : compter près de {fr(k['false_days_week'], 0)} jours d'alerte "
        "« pour rien » par semaine sur tout le parc.\n"
        f"> - ⚠️ **Pas d'alerte ne veut pas dire pas de risque.** {k['stops'] - k['found']} pannes sur {k['stops']} "
        f"n'ont pas été annoncées (elles tombaient juste après la fin des données : {missed} jours "
        "d'observation seulement).\n"
        "> - ⛔ **Jamais de décision automatique.** Ne pas arrêter une machine, commander une pièce ou juger une "
        "équipe sur la seule base de ce score : une personne de la maintenance décide.\n"
        f"> - ⚠️ **Se méfier davantage si quelque chose change** (machines, capteurs, organisation) : le modèle "
        f"n'a vu que {k['machines']} machines d'un seul parc, du {k['start']} au {k['end']}.")
    return {"model_summary": details(f)["model_summary"] + "\n\n" + box}


def uses(f: dict) -> dict:
    """Les trois usages de la consigne : direct, en aval, hors périmètre (étape 3)."""
    k, c = _trust(f), f["card"]
    return {
        "direct_use": (
            "**Liste quotidienne des machines à surveiller.** Chaque nuit à 00:00 UTC, à partir des données "
            "jusqu'à la veille, le modèle donne un score par machine ; les machines au-dessus du seuil "
            f"({fr(c['decision_threshold'], 4)}) forment une liste d'inspections à prioriser.\n\n"
            "- **Utilisateurs prévus** : responsable et techniciens de maintenance, pour **planifier** des contrôles "
            "(visite, mesure, graissage) ; ils restent seuls juges de l'action.\n"
            "- **Entrées** : les colonnes `input_columns` du Gold canonique `gold-v1`, lignes `usable` uniquement "
            "(une ligne par machine et par jour).\n"
            "- **Sortie** : un score entre 0 et 1, **non calibré**, et une alerte oui / non. Le score sert à "
            "**classer** les machines, pas à lire une probabilité de panne."),
        "downstream_use": (
            "- **Tableau de bord de maintenance (GMAO)** : afficher la liste du jour à côté de l'historique de la "
            "machine (incidents, dernières interventions), pour que la personne qui décide voie pourquoi elle est "
            "signalée.\n"
            "- **Point de comparaison** : `model-v2` est la référence que tout futur modèle doit battre, avec le même "
            "découpage et les mêmes métriques. Piste retenue après l'analyse SHAP de B7 : un **gold-v2** avec des "
            "variables relatives à chaque machine (écart à sa propre normale) et à la saison.\n"
            "- Toute intégration en aval garde les règles d'usage de cette fiche (seuil, contrôle humain, hors "
            "périmètre)."),
        "out_of_scope_use": (
            "- **Toute décision automatique** : arrêt ou redémarrage de machine, commande de pièces, report d'une "
            "maintenance planifiée, sans validation humaine.\n"
            "- **Lire le score comme une probabilité de panne** : il n'est pas calibré (les arrêts pèsent "
            f"{fr(c['pipeline']['class_weight']['1'], 1)} fois plus à l'apprentissage). « 0,40 » ne veut pas dire "
            "« 40 % de risque ».\n"
            "- **Garantir l'absence de panne** : une machine sans alerte peut tomber en panne "
            f"({k['stops'] - k['found']} pannes sur {k['stops']} manquées au test).\n"
            "- **Évaluer des personnes** (opérateurs, équipes, prestataires) : le modèle ne mesure ni le travail ni "
            "la responsabilité de quiconque, et n'a pas été conçu pour cela.\n"
            f"- **Autres usines, autres machines, autre horizon** : le modèle ne connaît que {k['machines']} machines "
            f"d'un seul parc et l'horizon de 7 jours ; il faut le réévaluer avant tout autre usage.\n"
            "- **Données d'entrée d'une autre version du Gold** (gold-v2 ou suivant) : les colonnes et leur "
            "préparation doivent être exactement celles de `gold-v1`.\n"
            "- **Sécurité des personnes** : ce n'est pas un dispositif de sécurité ; il ne remplace aucune alarme "
            "ni aucune consigne."),
    }


def risks(f: dict) -> dict:
    """Biais, risques et limites, puis recommandations (étape 3)."""
    k, c = _trust(f), f["card"]
    t, v = c["metrics"]["test"], c["metrics"]["valid"]
    fa = sorted((v["fausses alertes par semaine (parc)"], t["fausses alertes par semaine (parc)"]))
    lim = c["limits"]
    gain = next(x for x in lim if x.startswith("gain sur model-v1"))
    peak = next(x for x in lim if x.startswith("réglage retenu"))
    incidents = _shap_share(f, ["incidents"])
    quality = _shap_share(f, ["qualité Silver"])
    machine = _shap_share(f, [x for x in f["shap"]["famille"].unique() if x.startswith("machine")])
    top5 = float(f["shap"]["part cumulée"].iloc[4])
    missed = " et ".join(str(d) for d in k["missed_days"])
    pct = lambda x: f"{round(100 * x)} %"                                                  # noqa: E731
    return {
        "bias_risks_limitations": (
            "**Limites techniques**\n\n"
            f"- **Signal faible.** PR-AUC test {fr(t['PR-AUC'])} (IC 90 % {fr(t['IC 90 % bas'])} – "
            f"{fr(t['IC 90 % haut'])}) pour un hasard à {fr(t['plancher'])} : le modèle classe nettement mieux que le "
            f"hasard (× {fr(t['PR-AUC'] / t['plancher'], 1)}), mais reste loin d'un détecteur fiable "
            f"(validation : {fr(v['PR-AUC'])}).\n"
            f"- **Très peu de pannes pour apprendre et pour juger.** {k['total_stops']} arrêts au total "
            f"({' / '.join(str(int(f['splits'].loc[p, 'arrêts'])) for p in ('train', 'valid', 'test'))} en "
            f"entraînement / validation / test), sur {k['machines_with_stop']} des {k['machines']} machines : tous "
            f"les intervalles sont larges ; {gain}.\n"
            f"- **Faux négatifs.** {k['stops'] - k['found']} pannes sur {k['stops']} manquées au test ; rappel "
            f"{pct(t['rappel'])} des jours à risque. Les 2 pannes manquées tombaient juste après la fin des données "
            f"({missed} jours observés au lieu de 7) : le test ne dit donc pas si elles auraient été vues à temps.\n"
            f"- **Fausses alertes.** Précision {pct(t['précision'])} : {fr(t['fausses alertes par semaine (parc)'], 1)} "
            f"jours d'alerte à tort par semaine pour le parc, regroupés en {fr(t['épisodes par semaine (parc)'], 1)} "
            "épisodes : risque de **lassitude** (on finit par ignorer les alertes).\n"
            "- **Score non calibré** : il classe, il ne mesure pas un risque.\n"
            f"- **Réglage fragile** : {peak}.\n\n"
            "**Ce que le modèle regarde (SHAP, B7)**\n\n"
            f"- Impact **diffus** (les 5 premières variables font {pct(top5)}) : pas de variable unique à surveiller, "
            "mais pas non plus de signal fort.\n"
            f"- **Incidents déjà survenus** ({pct(incidents)} de l'impact) : une partie des alertes annonce une "
            "machine *déjà* en difficulté, que l'équipe connaît peut-être.\n"
            f"- **Qualité des données** ({pct(quality)} de l'impact, heures de mesure atypiques) : un capteur en "
            "panne ou une donnée manquante peut déclencher ou masquer une alerte.\n\n"
            "**Biais et risques socio-techniques**\n\n"
            f"- **Périmètre étroit** : un seul parc, {k['machines']} machines, du {k['start']} au {k['end']} (moins "
            "d'un an : une saison n'est vue qu'une fois). Toute dérive (nouvelles machines, capteurs remplacés, "
            "organisation de la maintenance modifiée) peut dégrader le modèle sans bruit.\n"
            f"- **Attention inégale entre machines** : la machine n'est pas une entrée, mais son modèle, sa ligne, "
            f"son âge et sa capacité le sont ({pct(machine)} de l'impact). Les familles de machines qui ont souvent "
            "eu des pannes dans le passé peuvent être plus signalées, et les autres moins surveillées.\n"
            "- **Excès de confiance** : un score affiché peut sembler plus sûr qu'il ne l'est ; le risque principal "
            "est de **relâcher la maintenance préventive** des machines sans alerte.\n"
            "- **Personnes** : aucune donnée personnelle en entrée ; le risque est un détournement du score pour "
            "juger des équipes (hors périmètre).\n"
            "- **Fichier du modèle** : `joblib` repose sur pickle ; charger un fichier modifié peut exécuter du code."),
        "bias_recommendations": (
            "- **Garder un humain dans la boucle** : chaque alerte est une *proposition d'inspection*, validée par la "
            "maintenance. Le plan de maintenance préventive reste en place pour **toutes** les machines.\n"
            "- **Montrer le contexte avec le score** : derniers incidents, qualité des mesures, interventions "
            "récentes, pour repérer les alertes « déjà connues » ou dues à un capteur.\n"
            "- **Suivre le modèle chaque mois** : pannes annoncées et manquées, fausses alertes par semaine. "
            f"Réévaluer si les fausses alertes sortent nettement de la plage mesurée ({fr(fa[0], 1)} à "
            f"{fr(fa[1], 1)} jours par semaine pour le parc) ou si une panne observable plusieurs jours n'a pas été "
            "annoncée.\n"
            "- **Réévaluer à chaque nouvelle version du Gold**, à chaque changement de parc ou de capteurs, et avant "
            "tout usage hors du parc d'origine.\n"
            "- **Ne pas changer le seuil sur un coup d'œil** : le seuil se règle sur une période de validation, "
            "jamais sur les pannes qu'on vient de vivre.\n"
            "- **Ne charger que le fichier versionné** (`git switch --detach model-v2` + `dvc checkout`, empreinte "
            "md5 vérifiée par DVC).\n"
            "- **Améliorer les données avant le modèle** : plus d'historique de pannes, et le gold-v2 prévu "
            "(variables relatives à chaque machine et à la saison)."),
    }


def evaluation(f: dict) -> dict:
    """Évaluation (étape 4) : données de test, facteurs, métriques, résultats ; aucun nouveau calcul de décision."""
    c, s = f["card"], f["splits"]
    t, v = c["metrics"]["test"], c["metrics"]["valid"]
    ev = f["events"]["test"].sort_values("arrêt le")
    rows = "\n".join(
        f"| {r['machine']} | {r['arrêt le'][:10]} | {int(r['jours observés avant'])} | "
        f"{'oui' if r['détecté'] else 'non'} | "
        f"{'' if pd.isna(r['anticipation (j)']) else fr(r['anticipation (j)'], 1) + ' j'} |"
        for _, r in ev.iterrows())
    metric_rows = [
        ("PR-AUC (IC 90 %)", lambda m: f"{fr(m['PR-AUC'])} ({fr(m['IC 90 % bas'])} – {fr(m['IC 90 % haut'])})"),
        ("Plancher (hasard)", lambda m: fr(m["plancher"])),
        ("ROC-AUC", lambda m: fr(m["ROC-AUC"], 2)),
        ("Précision / rappel (jours)", lambda m: f"{fr(m['précision'])} / {fr(m['rappel'])}"),
        ("F2", lambda m: fr(m["F2"])),
        ("Arrêts annoncés", lambda m: f"{int(m['arrêts détectés'])} / {int(m['arrêts'])}"),
        ("Anticipation médiane", lambda m: f"{fr(m['anticipation médiane (j)'], 1)} j"),
        ("Fausses alertes / semaine (parc)", lambda m: f"{fr(m['fausses alertes par semaine (parc)'], 1)} jours, "
                                                       f"{fr(m['épisodes par semaine (parc)'], 1)} épisodes"),
        ("Période", lambda m: f"{fr(m['semaines'], 1)} semaines, {int(m['machines'])} machines"),
    ]
    results = ("| Mesure | Validation | Test |\n|---|---|---|\n" +
               "\n".join(f"| {name} | {fn(v)} | {fn(t)} |" for name, fn in metric_rows))
    arb = f["arbitrage"]
    comp = ("| Modèle | PR-AUC VC | PR-AUC validation | PR-AUC test (IC 90 %) | Arrêts annoncés (test) | "
            "Fausses alertes / semaine (test) | Décision B7 |\n|---|---|---|---|---|---|---|\n" +
            "\n".join(f"| {r['modèle']} | {fr(r['PR-AUC VC'])} | {fr(r['PR-AUC valid'])} | {fr(r['PR-AUC test'])} "
                      f"{r['IC 90 % test'].replace('.', ',')} | {r['arrêts annoncés (test)']} | "
                      f"{fr(r['fausses alertes / semaine (test)'], 1)} | {r['décision'].split(' :')[0]} |"
                      for _, r in arb.iterrows()))
    sign = lambda x: ("+" if x >= 0 else "−") + fr(abs(x))                                  # noqa: E731
    pairs = "\n".join(
        f"- {r['comparaison']} : {sign(r['écart de PR-AUC'])} "
        f"(IC 90 % {sign(r['IC 90 % bas'])} ; {sign(r['IC 90 % haut'])}) : {r['sens']}."
        for _, r in f["paired"].iterrows())
    return {
        "testing_data": (
            f"Partie **test** du Gold `gold-v1` : du {fr_date(s.loc['test', 'début'])} au "
            f"{fr_date(s.loc['test', 'fin'])}, {int(s.loc['test', 'lignes'])} lignes (machine × jour), "
            f"{int(s.loc['test', 'machines'])} machines, {int(s.loc['test', 'arrêts'])} arrêts non planifiés "
            f"({int(s.loc['test', 'positifs'])} lignes positives). Période postérieure à l'entraînement et à la "
            "validation, séparée par une purge de 7 jours. **Lue une seule fois** le 09/12/2026, après le choix du "
            "modèle et du seuil ; relue à l'identique en B7 et en B8, sans aucun réglage."),
        "testing_factors": (
            "Les résultats sont détaillés **par arrêt** : c'est l'unité qui compte pour la maintenance (une panne "
            "annoncée ou non, et combien de jours avant).\n\n"
            "| Machine | Arrêt le | Jours observés avant | Annoncé | Anticipation |\n|---|---|---|---|---|\n"
            + rows + "\n\n"
            f"Pas de détail **par machine** ni **par famille de machines** : {int(t['arrêts'])} arrêts au test sur "
            f"{int(t['machines'])} machines (au plus un par machine) ne permettent aucune conclusion à ce niveau. "
            "Les 2 arrêts non annoncés sont tronqués par la fin des données (moins de 7 jours observés)."),
        "testing_metrics": (
            f"- **PR-AUC** (métrique principale) : les arrêts sont rares ({fr(100 * t['plancher'], 1)} % des "
            "lignes au test) ; l'exactitude serait trompeuse (un modèle qui ne prévient jamais aurait "
            f"{fr(100 * (1 - t['plancher']), 1)} % d'exactitude). Le **plancher** est la PR-AUC du hasard.\n"
            "- **Intervalle de confiance à 90 %** : bootstrap **par arrêt** (1 000 tirages, graine 0), car les jours "
            "qui précèdent un même arrêt ne sont pas indépendants.\n"
            "- **Seuil de décision** : "
            f"**{fr(c['decision_threshold'], 4)}**, règle : {c['threshold_rule']} ; fixé avant de lire le test. "
            "**F2** privilégie le rappel : rater une panne coûte plus qu'une inspection inutile.\n"
            "- **Lecture métier** au seuil : arrêts annoncés, anticipation (arrêt − première alerte), fausses alertes "
            "par semaine pour le parc (jours, et épisodes = jours consécutifs d'une même machine).\n"
            "- **ROC-AUC** : donnée pour information ; peu informative quand les positifs sont rares."),
        "results": (
            results + "\n\n**Comparaison (B7 : même découpage, même règle de seuil)**\n\n" + comp + "\n\n"
            "Écarts sur le test, bootstrap apparié par arrêt :\n\n" + pairs),
        "results_summary": (
            f"`{MODEL_ID}` classe les jours à risque {fr(t['PR-AUC'] / t['plancher'], 1)} fois mieux que le hasard "
            f"sur le test et annonce {int(t['arrêts détectés'])} arrêts sur {int(t['arrêts'])}, "
            f"{fr(t['anticipation médiane (j)'], 1)} jours avant (médiane), au prix de "
            f"{fr(t['fausses alertes par semaine (parc)'], 1)} jours de fausse alerte par semaine pour le parc. "
            "Il a été retenu parce qu'il est le meilleur en validation croisée **et** en validation (règle fixée "
            "avant le test) ; sur le test, aucun écart avec les autres modèles n'est significatif."),
    }


def examination(f: dict) -> dict:
    sh = f["shap"].head(5)
    share = "part de l'impact"
    rows = "\n".join(f"| {int(r['rang'])} | `{r['variable']}` | {r['famille']} | {fr(100 * r[share], 1)} % | "
                     f"{r['lecture']} |" for _, r in sh.iterrows())
    return {"model_examination": (
        f"**SHAP exact** (`LinearExplainer`, B7) sur la validation ({int(f['splits'].loc['valid', 'lignes'])} lignes) : "
        "part de chaque variable dans les scores.\n\n"
        "| Rang | Variable | Famille | Part de l'impact | Lecture |\n|---|---|---|---|---|\n" + rows + "\n\n"
        f"Impact **diffus** : les 5 premières variables font {fr(100 * float(f['shap']['part cumulée'].iloc[4]), 0)} % "
        "de l'impact ; aucune fuite (aucune variable ne connaît l'avenir). Le modèle lit surtout des **contrastes "
        "récents** (24 h comparées aux 7 jours précédents). Décision tirée en B7 et **confirmée le 16/12/2026** : "
        f"garder `{MODEL_ID}` ; la piste d'amélioration est un gold-v2 avec des variables relatives à chaque "
        "machine et à la saison. Détail : `docs/b7_optimisation_explicabilite/B7_SYNTHESE.md` (partie C).")}


def environment(f: dict) -> dict:
    """Impact environnemental : mesures CodeCarbon de B7 + estimation étiquetée de l'étude du 09/12 (choix du 16/12)."""
    cb, h, opt = f["carbon_b7"], f["hardware"], f["optuna"]
    measured_s, measured_wh, measured_g = cb["durée totale (s)"], cb["énergie (Wh)"], cb["gCO2eq"]
    intensity = cb["intensité (gCO2eq/kWh)"]
    power_w = measured_wh * 3600 / measured_s                         # puissance moyenne mesurée sur ce poste
    study_s = (pd.Timestamp(opt["fin"]) - pd.Timestamp(opt["début"])).total_seconds()
    est_wh = power_w * study_s / 3600
    est_g = est_wh / 1000 * intensity
    hours = (study_s + measured_s) / 3600
    return {
        "hardware_type": f"{h['cpu']} ({h['threads']} threads), {fr(h['ram_go'], 0)} Go de RAM, sans GPU",
        "hours_used": (f"{fr(hours, 2)} h au total : étude Optuna du 09/12 ({fr(study_s / 3600, 2)} h) + "
                       f"validation croisée et entraînement final ({fr(measured_s, 1)} s)"),
        "cloud_provider": "aucun (poste local)",
        "cloud_region": f"{h['pays']} (intensité carbone {fr(intensity, 2)} gCO₂eq/kWh, CodeCarbon hors ligne)",
        "co2_emitted": (
            f"environ **{fr(est_g + measured_g, 2)} gCO₂eq** au total, dont :\n"
            f"  - **mesuré** par CodeCarbon (B7) : validation croisée + entraînement final, "
            f"{fr(measured_wh, 3)} Wh, **{fr(measured_g, 4)} gCO₂eq** ;\n"
            f"  - **estimé** (non mesuré, CodeCarbon installé après) : étude Optuna du 09/12, "
            f"{fr(power_w, 0)} W (puissance moyenne mesurée en B7 sur ce poste) × {int(study_s)} s = "
            f"{fr(est_wh, 1)} Wh, soit **≈ {fr(est_g, 2)} gCO₂eq**. Ordre de grandeur seulement : l'étude tournait "
            "en parallèle d'une autre (processeur partagé), et la puissance réelle n'a pas été relevée."),
    }


def eval_results(f: dict) -> list:
    from huggingface_hub import EvalResult
    t, v = f["card"]["metrics"]["test"], f["card"]["metrics"]["valid"]
    common = dict(task_type="tabular-classification", task_name="Arrêt non planifié à 7 jours",
                  dataset_type="indusense-gold", dataset_name="indusense gold-v1")
    out = []
    for split, m in (("test", t), ("validation", v)):
        out += [EvalResult(**common, dataset_split=split, metric_type="average_precision", metric_name="PR-AUC",
                           metric_value=round(m["PR-AUC"], 4)),
                EvalResult(**common, dataset_split=split, metric_type="roc_auc", metric_name="ROC-AUC",
                           metric_value=round(m["ROC-AUC"], 4)),
                EvalResult(**common, dataset_split=split, metric_type="recall", metric_name="Rappel (jours)",
                           metric_value=round(m["rappel"], 4)),
                EvalResult(**common, dataset_split=split, metric_type="precision", metric_name="Précision (jours)",
                           metric_value=round(m["précision"], 4))]
    return out


def card_data(f: dict):
    from huggingface_hub import ModelCardData
    return ModelCardData(
        model_name=f"indusense-{MODEL_ID}", license=LICENSE, license_name="donnees-de-formation",
        library_name="sklearn", pipeline_tag="tabular-classification",
        tags=["tabular-classification", "predictive-maintenance", "logistic-regression", "scikit-learn"],
        metrics=["average_precision", "roc_auc", "recall", "precision"],
        eval_results=eval_results(f) if "card" in f else None)


def fields(f: dict) -> dict:
    """Tous les champs connus du template. Ceux qui manquent gardent la valeur par défaut du template."""
    out = {}
    for part in (details, summary_box, uses, risks, get_started, training, evaluation, examination,
                 environment, technical, references):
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


def section(text: str, heading: str) -> str:
    """Contenu d'une section de la fiche (titre exact, sans les #), jusqu'au titre suivant de même niveau ou plus
    haut ; commentaires HTML du template retirés. Sert au notebook et aux tests."""
    lines, out, level = text.splitlines(), [], None
    for line in lines:
        if line.startswith("#"):
            hashes = len(line) - len(line.lstrip("#"))
            if level is not None and hashes <= level:
                break
            if level is None and line.lstrip("#").strip() == heading:
                level = hashes
                continue
        if level is not None and not line.strip().startswith("<!--"):
            out.append(line)
    if level is None:
        raise KeyError(heading)
    return "\n".join(out).strip()
