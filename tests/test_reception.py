"""Tests de la phase 1 Silver (réception du Bronze) sur des données synthétiques, sans base de données."""

import pandas as pd

from indusense import reception
from indusense.reception import BronzeSnapshot


def snapshot(name: str, rows: list[dict], types: dict[str, str] | None = None) -> BronzeSnapshot:
    df = pd.DataFrame(rows)
    cols = [c for c in df.columns if not c.startswith("_") and c != "hash"]
    return BronzeSnapshot(name, df, cols, types or {c: "TEXT" for c in cols}, set())


def test_source_columns_keep_order_and_skip_technical():
    cols = ["a", "a_type", "b", "b_type", "hash", "_source_line", "_batch_id"]
    assert reception.source_columns(cols) == ["a", "b"]


def test_is_absent_covers_null_and_absence_texts():
    s = pd.Series([None, "", " ", "nan", "NA", "0", "12.5"])
    assert reception.is_absent(s).tolist() == [True, True, True, True, True, False, False]


def test_completeness_ignores_never_fed_columns():
    snap = snapshot("t", [{"a": "1", "b": "nan", "c": None}, {"a": "1", "b": "2", "c": None}],
                    {"a": "INTEGER", "b": "FLOAT", "c": "NO DATA"})
    assert reception.completeness(snap).tolist() == [0.5, 1.0]


def test_key_duplicates_split_copies_and_conflicts():
    rows = [
        {"k": "M1", "t": "00:00", "v": "1", "hash": "h1", "_batch_id": "b"},
        {"k": "M1", "t": "00:00", "v": "1", "hash": "h1", "_batch_id": "b"},   # copie stricte
        {"k": "M2", "t": "00:00", "v": "1", "hash": "h2", "_batch_id": "b"},
        {"k": "M2", "t": "00:00", "v": "9", "hash": "h3", "_batch_id": "b"},   # conflit
        {"k": "M3", "t": "00:00", "v": "1", "hash": "h4", "_batch_id": "b"},
    ]
    out = reception.key_duplicates({"t": snapshot("t", rows)}, {"t": [["k", "t"]]}).iloc[0]
    assert (out["Groups"], out["Rows"], out["Identical Groups"], out["Divergent Groups"]) == (2, 4, 1, 1)
    dup = reception.hash_duplicates({"t": snapshot("t", rows)}).iloc[0]
    assert dup["Rows Dup In Batch"] == 2


def test_plateaus_flag_repeated_extremes():
    rows = [{"machine_id": "M1", "temperature_c": "80.0"}] * reception.PLATEAU_MIN_REPEAT
    rows += [{"machine_id": "M1", "temperature_c": "45.1"}, {"machine_id": "M1", "temperature_c": "nan"}]
    out = reception.plateaus(snapshot("telemetry", rows), ["temperature_c"]).set_index("Bound")
    assert out.loc["max", "Value"] == 80.0 and out.loc["max", "Suspect"] == "oui"
    assert out.loc["min", "Suspect"] == "non"
