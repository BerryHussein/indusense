"""Tests du dictionnaire Silver (phase 2) : fichier réel et cas d'erreur synthétiques, sans base de données."""

import copy

from indusense import dictionary as d
from indusense.contracts import load_contracts
from indusense.db import PROJECT_ROOT

CONTRACTS = load_contracts(PROJECT_ROOT / "contracts")
DIC = d.load_dictionary()
QUESTIONS = d.question_status()


def bronze_from_contracts() -> dict[str, dict[str, str]]:
    """Colonnes Bronze simulées : champs des contrats + colonnes exclues déclarées dans le dictionnaire."""
    out = {}
    for table, spec in DIC["tables"].items():
        fields = CONTRACTS[spec["contract"]]["models"][table]["fields"]
        out[table] = {c: "TEXT" for c in [*fields, *(spec.get("excluded") or {})]}
    return out


def failed(checks, check_prefix: str) -> list[str]:
    return checks[(checks.Status == "KO") & checks.Check.str.startswith(check_prefix)]["Table"].tolist()


def test_real_dictionary_is_consistent():
    checks = d.check_dictionary(DIC, CONTRACTS, bronze_from_contracts(), QUESTIONS)
    assert (checks.Status == "OK").all(), checks[checks.Status == "KO"].to_string()


def test_unmapped_bronze_column_is_detected():
    bronze = bronze_from_contracts()
    bronze["telemetry"]["new_sensor"] = "FLOAT"
    checks = d.check_dictionary(DIC, CONTRACTS, bronze, QUESTIONS)
    assert failed(checks, "Chaque colonne Bronze") == ["telemetry"]


def test_unknown_conversion_and_missing_format_are_detected():
    dic = copy.deepcopy(DIC)
    dic["tables"]["telemetry"]["columns"]["pressure_bar"]["convert"] = "magic"
    del dic["tables"]["telemetry"]["columns"]["measured_at"]["format"]
    checks = d.check_dictionary(dic, CONTRACTS, bronze_from_contracts(), QUESTIONS)
    assert failed(checks, "Conversion connue") == ["telemetry"]
    assert failed(checks, "Format présent") == ["telemetry"]


def test_personal_column_must_stay_pseudonymised():
    dic = copy.deepcopy(DIC)
    dic["tables"]["releves_incidents"]["columns"]["operator_pseudo"].pop("pii")
    checks = d.check_dictionary(dic, CONTRACTS, bronze_from_contracts(), QUESTIONS)
    assert failed(checks, "Données personnelles") == ["releves_incidents"]


def test_dictionary_table_hides_source_constraint_of_pseudonyms():
    table = d.dictionary_table(DIC, CONTRACTS, bronze_from_contracts(), QUESTIONS)
    badge = table[table["Silver Column"] == "badge_pseudo"].iloc[0]
    assert "OP" not in badge["Contract Constraints"] and "SHA-256" in badge["Contract Constraints"]
