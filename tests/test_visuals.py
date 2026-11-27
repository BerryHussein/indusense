"""Tests des calculs de la phase 4 (graphiques), sur des données synthétiques, sans base de données."""

import json

import numpy as np
import pandas as pd

from indusense import visuals


def test_method_overlap_counts_each_row_once():
    d = {"anomalies": pd.DataFrame({"bronze_hash": ["a", "a", "b", "c"], "method": ["mad", "iqr", "lof", "mad"]})}
    out = visuals.method_overlap(d).set_index("Methods")["Rows"].to_dict()
    assert out == {"iqr + mad": 1, "lof": 1, "mad": 1}


def test_conflict_gaps_measure_spread_inside_groups():
    rows = [{"temperature_c": 10.0, "pressure_bar": 1, "voltage_mean_v": 1, "rotation_mean_rpm": 1, "pieces_produced": 5},
            {"temperature_c": 10.5, "pressure_bar": 1, "voltage_mean_v": 1, "rotation_mean_rpm": 1, "pieces_produced": 5}]
    d = {"conflicts": pd.DataFrame({"group_id": [1, 1], "row_data": [json.dumps(r) for r in rows]}),
         "telemetry": pd.DataFrame({c: np.arange(10, dtype=float) for c in visuals.MEASURES})}
    gaps = visuals.conflict_gaps(d).set_index("Measure")
    assert gaps.loc["temperature_c", "Gap"] == 0.5
    assert gaps.loc["pieces_produced", "Gap"] == 0


def test_correlations_report_present_pairs():
    t = pd.DataFrame({c: np.arange(6, dtype=float) for c in visuals.MEASURES})
    t.loc[0, "temperature_c"] = np.nan
    pearson, spearman, pairs = visuals.correlations({"telemetry": t})
    assert pearson.loc["pressure_bar", "voltage_mean_v"] == 1.0
    assert pairs.loc["temperature_c", "pressure_bar"] == 5 and pairs.loc["pressure_bar", "voltage_mean_v"] == 6
