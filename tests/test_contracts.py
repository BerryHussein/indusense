"""Tests du validateur de data contracts : les vraies données passent, des données corrompues échouent."""

import shutil
from pathlib import Path

import pytest

from indusense.contracts import main, validate_all

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _rules(result, status):
    return {(r.model, r.column, r.rule.split()[0]) for r in result.results if r.status == status}


def test_sources_reelles_sans_erreur():
    results = validate_all(PROJECT_ROOT)
    assert {r.name for r in results} == {"machine", "releves_incidents", "telemetry"}
    assert all(r.status != "NON CONFORME" for r in results)


@pytest.fixture
def projet_corrompu(tmp_path: Path) -> Path:
    """Copie du projet (contrats + données) avec quelques défauts injectés dans les incidents."""
    shutil.copytree(PROJECT_ROOT / "contracts", tmp_path / "contracts")
    shutil.copytree(PROJECT_ROOT / "datas", tmp_path / "datas")
    csv = tmp_path / "datas" / "releves_incidents.csv"
    lines = csv.read_text(encoding="utf-8").splitlines()
    header, first, second = lines[0], lines[1].split(";"), lines[2].split(";")
    first[1] = "31/02/2025"   # date impossible
    first[4] = "MACH-99"      # machine inconnue
    first[5] = "9"            # sévérité hors plage
    second[0] = first[0]      # incident_id en double
    second[8] = "soir"        # équipe hors liste
    csv.write_text("\n".join([header, ";".join(first), ";".join(second), *lines[3:]]) + "\n", encoding="utf-8")
    return tmp_path


def test_defauts_detectes(projet_corrompu: Path):
    results = {r.name: r for r in validate_all(projet_corrompu)}
    incidents = results["releves_incidents"]
    assert incidents.status == "NON CONFORME"
    ko = _rules(incidents, "KO")
    m = "releves_incidents"
    assert (m, "date", "type=date") in ko
    assert (m, "machine_id", "references") in ko
    assert (m, "severity", "maximum") in ko
    assert (m, "incident_id", "unique") in ko
    assert (m, "shift", "enum") in ko
    # la référence incident cassée par le doublon ne concerne pas les autres contrats
    # (avertissement attendu depuis le 30/11 : maintenance réactive / incident lié sur des machines différentes, G-Q3)
    assert results["machine"].status in ("CONFORME", "CONFORME AVEC AVERTISSEMENTS")


def test_main_code_retour(projet_corrompu: Path):
    assert main(projet_corrompu) == 1
    assert list((projet_corrompu / "artifacts" / "contracts").glob("*/releves_incidents_*.md"))
