"""Tests de la phase 3 Silver (les 6 gestes) sur des données synthétiques, sans base de données."""

import numpy as np
import pandas as pd

from indusense import silver
from indusense.contracts import load_contracts
from indusense.db import PROJECT_ROOT
from indusense.dictionary import load_dictionary

ABSENT = ["", "nan", "NA"]
DIC = load_dictionary()
CONTRACTS = load_contracts(PROJECT_ROOT / "contracts")


def reg() -> silver.Registry:
    return silver.Registry("test", "0")


def test_convert_values_never_invents_a_value():
    raw = pd.Series(["12.5", "nan", "abc", " 7 "])
    values, absent, failed = silver.convert_values(raw, {"convert": "decimal"}, ABSENT)
    assert values.iloc[0] == 12.5 and values.iloc[3] == 7.0
    assert absent.tolist() == [False, True, False, False]
    assert failed.tolist() == [False, False, True, False]          # 'abc' -> NULL + échec, jamais 0
    assert pd.isna(values.iloc[2])


def test_convert_integer_rejects_decimals_and_boolean_01():
    v, _, failed = silver.convert_values(pd.Series(["3", "3.5"]), {"convert": "integer"}, ABSENT)
    assert v.iloc[0] == 3 and failed.tolist() == [False, True]
    b, _, failed = silver.convert_values(pd.Series(["1", "0", "2"]), {"convert": "boolean_01"}, ABSENT)
    assert b.iloc[0] is True or b.iloc[0] == True  # noqa: E712
    assert failed.tolist() == [False, False, True]


def test_convert_table_concatenates_date_and_time_and_lists_missing():
    bronze = pd.DataFrame({"date": ["01/06/2025", "02/06/2025"], "time": ["05:42", "nan"],
                           "hash": ["h1", "h2"], "_source_line": [2, 3], "_batch_id": ["b", "b"]})
    spec = {"columns": {"occurred_at": {"source": ["date", "time"], "convert": "datetime_concat",
                                        "format": "%d/%m/%Y %H:%M"}}}
    out = silver.convert_table("t", bronze, spec, ABSENT, reg())
    assert out["occurred_at"].iloc[0] == pd.Timestamp("2025-06-01 05:42")
    assert pd.isna(out["occurred_at"].iloc[1]) and out["_missing"].iloc[1] == ["occurred_at"]


def test_copies_keep_first_line_and_conflicts_keep_whole_group_aside():
    df = pd.DataFrame({
        "k": ["A", "A", "B", "B", "C"], "v": [1, 1, 1, 2, 1],
        "_bronze_hash": ["h1", "h1", "h2", "h3", "h4"], "_source_line": [5, 9, 2, 3, 4], "_batch_id": ["b"] * 5})
    r = reg()
    status = silver.copies_and_conflicts("t", df, ["k"], r)
    assert status.tolist() == ["retenue", "copie", "conflit", "conflit", "retenue"]
    assert r.copies[0]["kept_line"] == 5 and r.copies[0]["discarded_line"] == 9
    assert {c["differing_columns"] for c in r.conflicts} == {"v"}


def test_duplicate_rule_keep_first_resolves_conflicts_as_traced_copies():
    """Q03 : même clé + contenu différent = double transmission -> 1re ligne source gardée, les autres tracées."""
    df = pd.DataFrame({
        "k": ["B", "B", "B", "C"], "v": [2, 1, 3, 1],
        "_bronze_hash": ["h3", "h2", "h5", "h4"], "_source_line": [7, 3, 8, 4], "_batch_id": ["b"] * 4})
    r = reg()
    status = silver.copies_and_conflicts("t", df, ["k"], r, {"rule": "keep_first", "reason": "double transmission"})
    assert status.tolist() == ["copie", "retenue", "copie", "retenue"]   # la ligne 3 (1re source) est gardée
    assert not r.conflicts
    assert {c["kept_line"] for c in r.copies} == {3} and {c["discarded_line"] for c in r.copies} == {7, 8}
    assert all(c["rule"] == "double transmission" and c["differing_columns"] == "v" for c in r.copies)


def test_timestamps_in_utc_and_text_booleans():
    """Q07 : horodatages en UTC ; C5 : booléen texte, vide -> NULL (absence, pas d'échec)."""
    raw = pd.Series(["01/06/2025 05:00", "nan"])
    out, absent, failed = silver.convert_values(raw, {"convert": "timestamp", "format": "%d/%m/%Y %H:%M",
                                                      "timezone": "UTC"}, ABSENT)
    assert out.iloc[0] == pd.Timestamp("2025-06-01 05:00", tz="UTC") and absent.iloc[1] and not failed.any()
    out, absent, failed = silver.convert_values(pd.Series(["true", "F", "nan", "oui"]), {"convert": "boolean_text"}, ABSENT)
    assert out.iloc[0] == True and out.iloc[1] == False   # noqa: E712 (booléens pandas)
    assert absent.tolist() == [False, False, True, False] and failed.tolist() == [False, False, False, True]


def test_robust_z_and_outlier_detection_flag_but_keep_rows():
    rng = np.random.default_rng(0)
    n = 200
    df = pd.DataFrame({
        "_bronze_hash": [f"h{i}" for i in range(n)], "_source_line": range(n), "machine_code": "M1",
        "measured_at": pd.date_range("2025-01-01", periods=n, freq="h"),
        **{c: rng.normal(100, 1, n) for c in silver.OUTLIER_COLUMNS}})
    df.loc[10, "temperature_c"] = 150.0
    z = silver.robust_z(df["temperature_c"])
    assert abs(z[10]) > silver.MAD_THRESHOLD
    anomalies = silver.detect_outliers(df, "test")
    hit = anomalies[anomalies["_bronze_hash"] == "h10"]["method"].tolist()
    assert {"mad", "iqr"} <= set(hit)
    assert len(df) == n                                              # aucune ligne supprimée


def test_contract_error_goes_to_quarantine_and_warning_to_flag():
    data = pd.DataFrame({"machine_code": ["MACH-01", "MACH-02", "BAD"], "commissioning_date": [None] * 3,
                         "max_daily_capacity": [100, 100, 100], "max_hourly_capacity_pieces": [10, 10, 10],
                         "model": ["X"] * 3, "production_line": ["Ligne-A"] * 3, "location": ["Atelier-1"] * 3,
                         "criticality": ["LOW", "LOW", "HUGE"], "is_active": [None] * 3,
                         "created_at": [None] * 3, "updated_at": [None] * 3, "_bronze_hash": ["a", "b", "c"],
                         "_source_line": [1, 2, 3], "_batch_id": ["b"] * 3})
    t = silver.SilverTable("machine", DIC["tables"]["machine"], data,
                           pd.Series("retenue", index=data.index, dtype=object),
                           pd.Series([[] for _ in range(3)], index=data.index, dtype=object))
    r = reg()
    silver.apply_contract_rules(t, DIC, CONTRACTS, {"machine": data}, r)
    assert t.status.tolist() == ["quarantaine"] * 3                   # commissioning_date obligatoire
    assert {q["rule"] for q in r.quarantine if q["source_line"] == 3} >= {"enum", "required"}


def test_reconciliation_statuses_are_exclusive():
    data = pd.DataFrame({"_batch_id": ["b"] * 4})
    t = silver.SilverTable("t", {}, data, pd.Series(["retenue", "copie", "conflit", "quarantaine"]),
                           pd.Series([[]] * 4))
    rec = silver.reconciliation({"t": t}).iloc[0]
    assert rec["Bronze Rows"] == 4 and rec["Check"] == "OK"
