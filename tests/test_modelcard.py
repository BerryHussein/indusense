"""Tests de la model card de `model-v2` (B8) : template local, aucune sortie réseau, chiffres égaux à leurs
sources, aucune donnée personnelle, régénération identique.

Les tests qui lisent le Gold ou le modèle sont sautés si les fichiers DVC ne sont pas présents (`uv run dvc pull`)."""

from __future__ import annotations

import json
import re
import socket
import sqlite3

import pandas as pd
import pytest

from indusense import config
from indusense import modelcard as mc

HAS_DATA = config.GOLD_FILE.exists() and (mc.MODEL_DIR / "card.json").exists()
needs_data = pytest.mark.skipif(not HAS_DATA, reason="Gold ou model-v2 absent : uv run dvc pull")


@pytest.fixture(scope="module")
def facts():
    return mc.collect()


@pytest.fixture(scope="module")
def card_text(facts):
    return str(mc.build_card(facts))


def test_template_local_et_format_francais():
    assert mc.template_path().exists()
    assert mc.fr(0.07241, 3) == "0,072" and mc.fr(1.8354, 1) == "1,8"
    assert mc.fr_date("2026-02-06") == "06/02/2026"


@needs_data
def test_modelcard_generee_sans_reseau(facts, monkeypatch):
    def blocked(*args, **kwargs):
        raise RuntimeError("réseau bloqué")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    text = str(mc.build_card(facts))
    assert text.startswith("---\n") and "# Model Card for model-v2" in text


@needs_data
def test_modelcard_metadonnees_relues(card_text):
    from huggingface_hub import ModelCard
    data = ModelCard(card_text).data
    assert data.license == "other" and data.library_name == "sklearn"
    assert data.pipeline_tag == "tabular-classification"


@needs_data
def test_modelcard_aucun_champ_jinja_ni_donnee_personnelle(card_text):
    assert not re.search(r"\{\{\s*[a-z_]+\s*(\|[^}]*)?\}\}", card_text), "variable du template non remplie"
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", card_text), "aucune adresse e-mail"
    assert "github.com" not in card_text, "contact sans URL (pas de nom de compte)"
    assert mc.CONTACT in card_text and mc.AUTHORS in card_text


@needs_data
def test_modelcard_chiffres_egaux_aux_sources(facts, card_text):
    card = json.loads((mc.MODEL_DIR / "card.json").read_text(encoding="utf-8"))
    assert facts["dvc"]["md5"] in (config.MODELS_DIR / "logreg_v2.dvc").read_text(encoding="utf-8")
    assert facts["dvc"]["md5"] in card_text and card["gold"]["md5"] in card_text
    assert mc.fr(card["decision_threshold"], 4) in card_text
    assert mc.fr(card["pipeline"]["C"], 5) in card_text
    assert f"essai {card['optimization']['trial']}" in card_text
    s = facts["splits"]
    for part in ("train", "valid", "test"):
        assert f"| {int(s.loc[part, 'lignes'])} | {int(s.loc[part, 'positifs'])} | {int(s.loc[part, 'arrêts'])} |" \
            in card_text
    assert int(s["arrêts"].sum()) == 24
    assert f"`{card['code_commit']}`" in card_text and f"`{facts['tag_commit']}`" in card_text


@needs_data
def test_modelcard_exemple_de_code_redonne_les_scores(facts):
    """Le code de « How to Get Started » (Gold brut, lignes usable) donne les mêmes scores que le pipeline."""
    import joblib
    from indusense.maintenance import data as md
    card = facts["card"]
    model = joblib.load(mc.MODEL_DIR / "model.joblib")
    gold = pd.read_parquet(config.GOLD_FILE)
    usable = gold.loc[gold["usable"]]
    a = usable[["machine_code", "predicted_at"]].assign(s=model.predict_proba(usable[card["input_columns"]])[:, 1])
    test = md.prepare(md.load_gold())["test"]
    b = test["meta"][["machine_code", "predicted_at"]].assign(r=model.predict_proba(test["X"])[:, 1])
    j = b.merge(a, on=["machine_code", "predicted_at"])
    assert len(j) == len(b) and (j["r"] - j["s"]).abs().max() < 1e-12


@needs_data
def test_modelcard_regeneree_a_l_identique(facts, card_text, tmp_path):
    p1 = mc.write_card(card_text, tmp_path / "a.md")
    p2 = mc.write_card(str(mc.build_card(facts)), tmp_path / "b.md")
    assert p1.read_bytes() == p2.read_bytes()
    if mc.CARD_FILE.exists():                        # la fiche versionnée est à jour
        assert mc.CARD_FILE.read_text(encoding="utf-8") == card_text


@pytest.mark.skipif(not config.OPTUNA_DB.exists(), reason="optuna.db absent (local, hors Git)")
def test_modelcard_optuna_conforme_a_la_base():
    con = sqlite3.connect(config.OPTUNA_DB)
    n, start, end = con.execute(
        "select count(*), min(t.datetime_start), max(t.datetime_complete) from trials t "
        "join studies s using(study_id) where s.study_name = ?", (mc.OPTUNA_STUDY["nom"],)).fetchone()
    con.close()
    assert n == mc.OPTUNA_STUDY["essais"]
    assert start[:19] == mc.OPTUNA_STUDY["début"] and end[:19] == mc.OPTUNA_STUDY["fin"]


@needs_data
def test_modelcard_usages_limites_et_encadre(facts, card_text):
    """B8-2 : trois usages, limites et recommandations remplis ; encadré en tête ; chiffres cohérents."""
    missing = mc.missing_sections(card_text)
    for section in ("Direct Use", "Downstream Use [optional]", "Out-of-Scope Use",
                    "Bias, Risks, and Limitations", "Recommendations"):
        assert section not in missing
    head = card_text.split("## Model Details")[0]
    assert "Quand faire confiance / quand se méfier" in head
    assert head.count("\n> - ") == 5, "encadré de 5 lignes (B8-Q9)"
    t = facts["card"]["metrics"]["test"]
    events = facts["events"]["test"]
    assert int(events["détecté"].sum()) == int(t["arrêts détectés"]) and len(events) == int(t["arrêts"])
    assert f"{int(t['arrêts détectés'])} des {int(t['arrêts'])} pannes" in head
    assert sorted(events.loc[~events["détecté"], "jours observés avant"]) == [1, 2]
    assert "décision automatique" in card_text.split("### Out-of-Scope Use")[1].split("## Bias")[0]


@needs_data
def test_modelcard_evaluation_impact_et_metadonnees(facts, card_text):
    """B8-3 : plus aucun champ vide hors Funded by / Paper / Demo (B8-Q10) ; résultats = fiche du modèle ;
    CO₂ mesuré et estimé distingués ; model-index relu."""
    from huggingface_hub import ModelCard
    assert mc.missing_sections(card_text) == ["Funded by [optional]", "Paper [optional]", "Demo [optional]"]
    t = facts["card"]["metrics"]["test"]
    assert f"| PR-AUC (IC 90 %) | {mc.fr(facts['card']['metrics']['valid']['PR-AUC'])}" in card_text
    assert f"{mc.fr(t['PR-AUC'])} ({mc.fr(t['IC 90 % bas'])} – {mc.fr(t['IC 90 % haut'])})" in card_text
    assert mc.fr(facts["carbon_b7"]["gCO2eq"], 4) in card_text
    env = card_text.split("## Environmental Impact")[1].split("## Technical")[0]
    assert "**mesuré**" in env and "**estimé**" in env and "Ordre de grandeur" in env
    results = ModelCard(card_text).data.eval_results
    test_ap = next(r for r in results if r.dataset_split == "test" and r.metric_type == "average_precision")
    assert test_ap.metric_value == round(t["PR-AUC"], 4)


def test_missing_sections_repere_les_champs_vides():
    text = "## Uses\n### Direct Use\n[More Information Needed]\n- **Hours used:** [More Information Needed]\n" \
           "### Recommendations\nUsers ... More information needed for further recommendations.\n"
    assert mc.missing_sections(text) == ["Direct Use", "Hours used", "Recommendations"]


def test_script_options():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_model_card",
                                                  config.PROJECT_ROOT / "scripts" / "build_model_card.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.parse_args([]).check is False and mod.parse_args(["--check"]).check is True


def test_section_extrait_une_section_sans_commentaires():
    text = "## A\n<!-- aide -->\ntexte A\n### A1\nsous A\n## B\ntexte B\n"
    assert mc.section(text, "A") == "texte A\n### A1\nsous A"
    assert mc.section(text, "A1") == "sous A"
    with pytest.raises(KeyError):
        mc.section(text, "C")
