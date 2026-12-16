"""Tests du Gold — phase 1 (réception du Silver), sans base de données."""

import numpy as np
import pandas as pd
import pytest

from indusense import gold

T = lambda s: pd.Timestamp(s, tz="UTC")  # noqa: E731


def frames():
    incidents = pd.DataFrame({
        "incident_id": ["INC-1", "INC-2", "INC-3", "INC-4"],
        "machine_code": ["M1", "M2", "M1", "M2"],
        "occurred_at": [T("2025-06-01 10:00"), T("2025-06-03 08:00"), T("2025-06-05 09:00"), T("2025-06-20 00:00")],
        "severity": [4, 2, 5, 3]})
    maintenance = pd.DataFrame({
        "maintenance_id": [1, 2, 3],
        "machine_code": ["M1", "M2", "M1"],
        "maintenance_at": [T("2025-06-01 12:00"), T("2025-06-10 00:00"), T("2025-06-05 11:00")],
        "maintenance_type": ["reactive", "proactive", "reactive"],
        "related_incident_id": ["INC-1", None, "INC-2"],          # INC-2 est sur M2 : lien incohérent
        "action_type": ["x"] * 3, "duration_hours": [1.0] * 3})
    return incidents, maintenance


def test_source_link_stops_are_reactive_only_and_keep_the_inconsistent_machine():
    incidents, maintenance = frames()
    stops = gold.unplanned_stops_source_link(maintenance, incidents)
    assert stops["maintenance_id"].tolist() == [1, 3]                       # la proactive n'est pas un arrêt
    assert stops["stop_at"].tolist() == [T("2025-06-01 10:00"), T("2025-06-03 08:00")]
    assert stops.loc[1, "machine_code"] == "M2" and stops.loc[1, "maintenance_machine"] == "M1"


def test_unplanned_stops_use_same_machine_incident_within_max_delay():
    """G-Q3 : dernier incident de la même machine au plus 24 h avant la maintenance réactive."""
    incidents, maintenance = frames()
    stops = gold.unplanned_stops(maintenance, incidents)
    assert stops["incident_id"].tolist() == ["INC-1", "INC-3"]
    assert (stops["machine_code"] == stops["maintenance_machine"]).all()
    assert gold.unplanned_stops(maintenance, incidents, max_delay_hours=1).empty   # délais de 2 h > 1 h


def test_link_consistency_flags_other_machine_and_finds_same_machine_incident():
    incidents, maintenance = frames()
    linked = gold.link_consistency(maintenance, incidents).set_index("Maintenance")
    assert bool(linked.loc[1, "Same Machine"]) and not bool(linked.loc[3, "Same Machine"])
    assert linked.loc[3, "Nearest Same-Machine Incident"] == "INC-3" and linked.loc[3, "Nearest Delay (h)"] == 2.0


def test_label_maturity_cutoff_is_maintenance_end_minus_max_delay():
    incidents, maintenance = frames()
    stops = gold.unplanned_stops(maintenance, incidents)                     # délais 2 h et 2 h
    m = gold.label_maturity(stops, maintenance, incidents)                  # délai maximal observé
    assert m["maintenance_end"] == T("2025-06-10 00:00")
    assert m["cutoff"] == T("2025-06-09 22:00")
    assert m["incidents_after_cutoff"] == 1                                 # INC-4 : label inconnu
    m = gold.label_maturity(stops, maintenance, incidents, pd.Timedelta(hours=24))   # délai de la règle G-Q3
    assert m["cutoff"] == T("2025-06-09 00:00")


def test_label_preview_window_is_open_closed_and_immature_is_unknown():
    stops = pd.DataFrame({"machine_code": ["M1"], "stop_at": [T("2025-06-05 09:00")]})
    tel = pd.DataFrame({"machine_code": "M1", "measured_at": pd.date_range("2025-06-01", "2025-06-12 23:00",
                                                                          freq="h", tz="UTC")})
    days = gold.mature_days(tel, cutoff=T("2025-06-12 00:00"), horizon_days=2)
    pv = gold.label_preview(days, stops, horizon_days=2).set_index("day")
    # t = fin du jour : arrêt le 05/06 09:00 dans ]t ; t + 2 j] pour les jours du 03/06 et du 04/06 seulement
    assert pv.loc[T("2025-06-03"), "label"] == 1 and pv.loc[T("2025-06-04"), "label"] == 1
    assert pv.loc[T("2025-06-02"), "label"] == 0 and pv.loc[T("2025-06-05"), "label"] == 0
    assert pd.isna(pv.loc[T("2025-06-10"), "label"])                       # t + 2 j > limite : inconnu, pas 0


def test_target_table_explains_positives_and_flags_immature_rows():
    """Phase 2 : prochain arrêt gardé pour les positifs, motif pour les labels inconnus, contrôles OK."""
    stops = pd.DataFrame({"machine_code": ["M1"], "stop_at": [T("2025-06-05 09:00")], "incident_id": ["INC-9"]})
    tel = pd.DataFrame({"machine_code": "M1", "measured_at": pd.date_range("2025-06-01", "2025-06-12 23:00",
                                                                          freq="h", tz="UTC")})
    cutoff = T("2025-06-12 00:00")
    t = gold.target_table(tel, stops, cutoff, horizon_days=2).set_index("day")
    d3 = pd.Timestamp("2025-06-03").date()
    assert t.loc[d3, "label"] == 1 and t.loc[d3, "next_stop_incident_id"] == "INC-9"
    assert t.loc[d3, "hours_to_next_stop"] == 33.0                           # t = 04/06 00:00 -> 05/06 09:00
    late = t[t["label_status"] == "non mûr"]
    assert late["label"].isna().all() and (late["exclusion_reason"] != "").all()
    assert t.loc[t["label"] == 0, "next_stop_incident_id"].isna().all()
    chk = gold.target_checks(t.reset_index(), stops, cutoff, horizon_days=2)
    assert (chk["Status"] == "OK").all(), chk
    assert set(gold.LEAKAGE_COLUMNS) <= set(t.columns)


def synthetic_silver(days: int = 10) -> dict:
    hours = pd.date_range("2025-06-01", periods=24 * days, freq="h", tz="UTC")
    x = (hours - gold.HOUR0).total_seconds() / 3600
    tel = pd.DataFrame({"machine_code": "M1", "measured_at": hours, "n_missing": 0, "is_atypical": False,
                        "is_physical_limit": False})
    for i, m in enumerate(gold.MEASURES):
        tel[m] = 2.0 * x + i                                         # série linéaire : pente 2 / h
    inc = pd.DataFrame({"incident_id": ["I1", "I2"], "machine_code": "M1", "severity": [3, 5],
                        "occurred_at": [T("2025-06-04 10:00"), T("2025-06-06 00:00")],
                        **{c: [1, 0] for c in gold.INCIDENT_TYPES}})
    mnt = pd.DataFrame({"maintenance_id": [1], "machine_code": "M1", "maintenance_at": [T("2025-06-03 06:00")],
                        "maintenance_type": ["proactive"], "action_type": ["x"], "related_incident_id": [None],
                        "duration_hours": [2.0]})
    mach = pd.DataFrame({"machine_code": ["M1"], "model": ["X"], "production_line": ["Ligne-A"],
                         "criticality": ["LOW"], "max_hourly_capacity_pieces": [10],
                         "commissioning_date": [pd.Timestamp("2025-01-01").date()]})
    return {"telemetry": tel, "incidents": inc, "maintenance": mnt, "machine": mach}


def test_telemetry_windows_mean_slope_and_incomplete_history():
    d = synthetic_silver()
    f = gold.telemetry_features(gold.daily_telemetry(d["telemetry"])).set_index("day")
    day = T("2025-06-05")
    assert abs(f.loc[day, "temperature_c_slope_24h"] - 2.0) < 1e-9
    assert abs(f.loc[T("2025-06-08"), "temperature_c_slope_7d"] - 2.0) < 1e-9          # 7 jours complets
    assert pd.isna(f.loc[day, "temperature_c_slope_7d"])                                # 5 jours seulement
    hours = pd.date_range(day, periods=24, freq="h")
    assert abs(f.loc[day, "temperature_c_mean_24h"] - float(np.mean(2.0 * (hours - gold.HOUR0).total_seconds() / 3600))) < 1e-6
    assert pd.isna(f.loc[T("2025-06-02"), "temperature_c_mean_72h"])               # 2 jours d'historique < 72 h
    assert f.loc[T("2025-06-02"), "history_days"] == 2


def test_features_use_only_data_strictly_before_t():
    """Non-fuite : recalcul avec les seules données < t identique ; un incident à t exactement n'est pas compté."""
    d = synthetic_silver()
    stops = pd.DataFrame({"machine_code": pd.Series([], dtype="str"), "incident_id": pd.Series([], dtype="str"),
                          "stop_at": pd.Series([], dtype="datetime64[us, UTC]")})
    targets = gold.target_table(d["telemetry"], stops, T("2025-06-11 00:00"), horizon_days=1)
    g = gold.build_features(d, targets)
    leak = gold.leakage_check(d, targets, g, ["2025-06-05", "2025-06-08"])
    assert (leak["Status"] == "OK").all(), leak
    row = g[g["day"] == pd.Timestamp("2025-06-05").date()].iloc[0]     # t = 06/06 00:00 = instant de I2
    assert row["incidents_7d"] == 1 and row["max_severity_7d"] == 3        # I2 (à t) exclu, I1 compté
    assert row["days_since_maintenance"] == pytest.approx(2.75)            # 03/06 06:00 -> 06/06 00:00
    assert not set(gold.LEAKAGE_COLUMNS) & set(gold.feature_catalog()["feature"])


def test_missing_phase_history_rule_and_structural_fill():
    """Phase 4 : début de série non utilisable (motif) ; « jamais » = borne basse + indicateur, sans statistique."""
    d = synthetic_silver(days=12)
    stops = pd.DataFrame({"machine_code": pd.Series([], dtype="str"), "incident_id": pd.Series([], dtype="str"),
                          "stop_at": pd.Series([], dtype="datetime64[us, UTC]")})
    targets = gold.target_table(d["telemetry"], stops, T("2025-06-13 00:00"), horizon_days=1)
    before = gold.history_rule(gold.build_features(d, targets))
    assert (~before.loc[before["observed_days"] < gold.MIN_HISTORY_DAYS, "usable"]).all()
    assert before.loc[before["observed_days"] < gold.MIN_HISTORY_DAYS, "exclusion_reason"].str.contains("historique").all()
    after, registry = gold.fill_structural(before)
    first = after.iloc[0]                                              # 01/06 : aucun incident ni réactive avant t
    assert first["never_incident"] == 1 and first["days_since_incident"] == pytest.approx(1.0)
    assert first["never_reactive"] == 1                                # aucune maintenance réactive dans les données
    later = after[after["day"] == pd.Timestamp("2025-06-10").date()].iloc[0]
    assert later["never_incident"] == 0 and later["days_since_incident"] == before.loc[later.name, "days_since_incident"]
    assert (registry["Learned From Data"] == "non").all()
    assert after["label"].equals(before["label"])


def test_split_boundaries_avoid_stop_windows_and_purge_horizon():
    """Phase 5 : borne interdite à moins de 7 jours d'un arrêt ; purge des 7 jours avant chaque borne."""
    days = pd.Series(pd.date_range("2025-06-02", periods=60, freq="D", tz="UTC"))
    stops = pd.Series([pd.Timestamp("2025-06-20 10:00")])               # instants naïfs (UTC)
    allowed = gold.allowed_boundaries(days, stops)
    assert T("2025-06-14") not in allowed and T("2025-06-27") not in allowed     # 20/06 ± 7 j
    assert T("2025-06-13") in allowed and T("2025-06-28") in allowed
    df = pd.DataFrame({"machine_code": "M1", "day": days.dt.date, "predicted_at": days, "label": 0,
                       "usable": True, "exclusion_reason": ""})
    out = gold.assign_split(df, T("2025-07-01"), T("2025-07-15"))
    purged = out[out["split"] == ""]
    assert purged["predicted_at"].between(T("2025-06-24 00:01"), T("2025-06-30")).sum() + \
        purged["predicted_at"].between(T("2025-07-08 00:01"), T("2025-07-14")).sum() == len(purged) == 12
    assert purged["exclusion_reason"].str.startswith("purge").all() and not purged["usable"].any()
    tr, va, te = (out[out["split"] == s]["predicted_at"] for s in gold.SPLITS)
    assert tr.max() + pd.Timedelta(days=7) <= T("2025-07-01") and va.min() == T("2025-07-01")
    assert va.max() + pd.Timedelta(days=7) <= T("2025-07-15") and te.min() == T("2025-07-15")


def test_preprocessing_is_fitted_on_train_only():
    """Phase 6 : médiane / IQR et catégories appris sur le train, appliqués tels quels à valid / test."""
    d = synthetic_silver(days=40)
    rng = np.random.default_rng(1)
    d["telemetry"]["temperature_c"] = rng.normal(50, 5, len(d["telemetry"]))
    stops = pd.DataFrame({"machine_code": pd.Series([], dtype="str"), "incident_id": pd.Series([], dtype="str"),
                          "stop_at": pd.Series([], dtype="datetime64[us, UTC]")})
    targets = gold.target_table(d["telemetry"], stops, T("2025-07-15 00:00"), horizon_days=1)
    g, _ = gold.fill_structural(gold.history_rule(gold.build_features(d, targets)))
    g = gold.assign_split(g, T("2025-06-25"), T("2025-07-03"))
    ready, pre = gold.model_ready(g)
    col = "temperature_c_mean_24h"
    tr, va = g[g["split"] == "train"][col], g[g["split"] == "valid"][col]
    med, iqr = tr.median(), tr.quantile(0.75) - tr.quantile(0.25)
    assert abs(ready["train"][col].median()) < 1e-9
    assert np.allclose(ready["valid"][col].to_numpy(), ((va - med) / iqr).to_numpy())    # réglages du train
    params = gold.preprocessing_params(pre, int((g["split"] == "train").sum()))
    assert params["fitted_rows"] == len(ready["train"]) and params["one_hot"]["machine_code"] == ["M1"]
    assert not set(gold.LEAKAGE_COLUMNS) & set(ready["test"].columns)
    assert ready["valid"]["criticality"].eq(0).all()                                    # LOW = 0 (ordre métier)


def test_export_parquet_rereads_identically_and_respects_contract(tmp_path):
    """Phase 7 : parquet relu à l'identique, contrat Gold respecté, écriture reproductible (même md5)."""
    import shutil
    d = synthetic_silver(days=40)
    for k in ("telemetry", "incidents", "maintenance", "machine"):        # code conforme au contrat (MACH-NN)
        d[k]["machine_code"] = "MACH-01"
    stops = pd.DataFrame({"machine_code": pd.Series([], dtype="str"), "incident_id": pd.Series([], dtype="str"),
                          "stop_at": pd.Series([], dtype="datetime64[us, UTC]")})
    targets = gold.target_table(d["telemetry"], stops, T("2025-07-15 00:00"), horizon_days=1)
    g, _ = gold.fill_structural(gold.history_rule(gold.build_features(d, targets)))
    g = gold.assign_split(g, T("2025-06-25"), T("2025-07-03"))
    ready, pre = gold.model_ready(g)
    params = gold.preprocessing_params(pre, int((g["split"] == "train").sum()))
    (tmp_path / "contracts" / "gold").mkdir(parents=True)
    shutil.copy(gold.PROJECT_ROOT / gold.GOLD_CONTRACT, tmp_path / gold.GOLD_CONTRACT)
    files = gold.export_gold(g, ready, params, tmp_path)
    assert files["Re-read Identical"].all()
    contract = gold.check_gold_contract(tmp_path)
    assert (contract["Status"] == "OK").all(), contract[contract["Status"] != "OK"]
    assert (gold.determinism_check(g)["Status"] == "OK").all()
    can = pd.read_parquet(tmp_path / gold.CANONICAL_FILE)
    assert str(can["label"].dtype) == "Int8" and str(can["predicted_at"].dtype).endswith("UTC]")


def test_versions_doc_puts_latest_version_first(tmp_path):
    """Phase 8 : fiche de version ajoutée en tête de docs/medallion/GOLD_VERSIONS.md, anciennes fiches conservées."""
    (tmp_path / "docs").mkdir()
    gold.write_versions_doc("## GOLD-V1 — fiche 1\n", tmp_path)
    path = gold.write_versions_doc("## GOLD-V2 — fiche 2\n", tmp_path)
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# Versions du Gold")
    assert text.index("GOLD-V2") < text.index("GOLD-V1") and text.count("# Versions du Gold") == 1
