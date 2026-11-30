"""Tests du Gold — phase 1 (réception du Silver), sans base de données."""

import pandas as pd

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
