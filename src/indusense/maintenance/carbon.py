"""Mesure de l'énergie et du CO₂ avec CodeCarbon (B7-3).

- Toujours **hors ligne** (`OfflineEmissionsTracker`, pays `config.COUNTRY_ISO_CODE`) : aucune géolocalisation par
  IP, aucun appel à l'API CodeCarbon (vérifié en B7-0, réseau bloqué).
- Sur ce PC, le processeur est **mesuré** par le compteur d'énergie de Windows (EMI) ; la mémoire est **estimée**
  (puissance constante). Le compteur couvre tout le processeur : les autres programmes ouverts comptent aussi.
- Chaque mesure ajoute une ligne à `emissions.csv` (une ligne par étape, colonne `project_name`).
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from indusense import config

EMISSIONS_FILE = "emissions.csv"


def tracker(step: str, output_dir: Path | None = None):
    from codecarbon import OfflineEmissionsTracker
    from codecarbon.output_methods.base_output import OutputMethod

    out = Path(output_dir or config.REPORTS_DIR)
    out.mkdir(parents=True, exist_ok=True)
    return OfflineEmissionsTracker(country_iso_code=config.COUNTRY_ISO_CODE, project_name=step, output_dir=str(out),
                                   output_file=EMISSIONS_FILE, output_methods=[OutputMethod.CSV],
                                   log_level="error", allow_multiple_runs=True)


def measure(step: str, fn, *args, output_dir: Path | None = None, enabled: bool = True, **kwargs) -> tuple[object, dict]:
    """Exécute `fn(*args, **kwargs)` sous un tracker ; renvoie (résultat, mesure). La mesure est enregistrée même si
    `fn` échoue (l'exception est relancée). `enabled=False` (option `--no-carbon`) : durée seule, énergie inconnue."""
    if not enabled:
        t0 = time.perf_counter()
        result = fn(*args, **kwargs)
        nan = float("nan")
        return result, {"étape": step, "durée (s)": time.perf_counter() - t0, "énergie (Wh)": nan,
                        "dont processeur (Wh)": nan, "dont mémoire (Wh)": nan, "gCO2eq": nan,
                        "intensité (gCO2eq/kWh)": nan}
    t = tracker(step, output_dir)
    t.start()
    t0 = time.perf_counter()
    try:
        result = fn(*args, **kwargs)
    finally:
        seconds = time.perf_counter() - t0
        t.stop()
    d = t.final_emissions_data
    return result, {"étape": step, "durée (s)": seconds, "énergie (Wh)": d.energy_consumed * 1000,
                    "dont processeur (Wh)": d.cpu_energy * 1000, "dont mémoire (Wh)": d.ram_energy * 1000,
                    "gCO2eq": d.emissions * 1000, "intensité (gCO2eq/kWh)": (d.emissions / d.energy_consumed * 1000
                                                                          if d.energy_consumed else float("nan"))}


def reset(output_dir: Path | None = None) -> Path:
    """Supprime `emissions.csv` : une relance repart d'un fichier neuf (pas de lignes accumulées)."""
    f = Path(output_dir or config.REPORTS_DIR) / EMISSIONS_FILE
    f.unlink(missing_ok=True)
    return f


def read_emissions(output_dir: Path | None = None) -> pd.DataFrame:
    """Relit `emissions.csv` (colonnes utiles seulement : pas d'information sur la machine au-delà du processeur)."""
    f = Path(output_dir or config.REPORTS_DIR) / EMISSIONS_FILE
    e = pd.read_csv(f)
    keep = ["timestamp", "project_name", "duration", "energy_consumed", "cpu_energy", "ram_energy", "emissions",
            "country_iso_code", "cpu_model", "tracking_mode"]
    return e[[c for c in keep if c in e.columns]]


def cost_per_point(cost: float, gain: float, point: float = 0.01) -> float:
    """Coût pour un point de PR-AUC (0,01) gagné ; infini si le gain est nul ou négatif."""
    return cost / (gain / point) if gain > 0 else float("inf")
