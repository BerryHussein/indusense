"""Tests de la couche Bronze sans base de données : types, anonymisation, empreinte, structure des colonnes."""

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from indusense import bronze

PROJECT_ROOT = Path(__file__).resolve().parents[1]
IDENTITIES = PROJECT_ROOT / "artifacts" / "ingestion" / "identities"
SALT = "sel-de-test-0123456789"


def _tables():
    return bronze.read_sources(IDENTITIES, PROJECT_ROOT)


def test_sources_lues_et_typees():
    tables = {t.name: t for t in _tables()}
    assert set(tables) == {"releves_incidents", "telemetry", "machine", "maintenance"}
    for t in tables.values():
        assert len(t.data) == t.expected_rows
        assert set(t.columns) <= set(t.types)
    assert tables["machine"].types["is_active"] == "NO DATA"


def test_pseudonymisation():
    assert bronze.pseudonymize("Lucas Bernard", SALT) == hashlib.sha256((SALT + "Lucas Bernard").encode()).hexdigest()
    assert bronze.pseudonymize("Lucas Bernard", SALT) != bronze.pseudonymize("Lucas Bernard", SALT + "x")
    assert bronze.pseudonymize(None, SALT) is None


def test_hash_sans_ambiguite():
    assert bronze.row_hash(["a;b", "c"]) != bronze.row_hash(["a", "b;c"])
    assert bronze.row_hash(["", None]) != bronze.row_hash([None, None])
    assert bronze.row_hash(["é"]) == bronze.row_hash(["é"])


def test_construction_bronze():
    t = next(t for t in _tables() if t.name == "releves_incidents")
    clear = set(t.data["operator_name"])
    bronze.anonymize(t, SALT)
    df = bronze.build(t, "20260101_000000", datetime.now(timezone.utc))

    assert list(df.columns) == bronze.bronze_columns(t)
    assert list(df.columns[:4]) == ["incident_id", "incident_id_type", "date", "date_type"]
    assert (df["operator_name_type"] == "SHA256").all()
    assert not clear & set(df["operator_name"])
    assert df["operator_name"].str.fullmatch(r"[0-9a-f]{64}").all()
    assert df["hash"].is_unique
    # même entrée -> même empreinte (rejouable)
    df2 = bronze.build(t, "20260102_000000", datetime.now(timezone.utc))
    assert df["hash"].equals(df2["hash"])
