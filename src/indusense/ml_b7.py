"""Façade de compatibilité (B7-5) : le code est désormais dans `indusense.maintenance.phases.b7`
(enchaînement des phases) et dans les briques `indusense.maintenance.*`. Les notebooks et commandes
existants (`from indusense import ml_b7`) continuent de fonctionner sans modification.
"""

from indusense.maintenance.phases.b7 import *  # noqa: F401,F403
from indusense.maintenance.phases.b7 import __all__  # noqa: F401

if __name__ == "__main__":      # uv run python -m indusense.ml_b7 study
    import sys
    if sys.argv[1:] == ["study"]:
        r = run_study_main()
        print(f"étude {STUDY_MAIN} : {len(r['study'].trials)} essais en {r['duration_s'] / 60:.1f} min")
    elif sys.argv[1:2] == ["carbon"]:          # uv run python -m indusense.ml_b7 carbon [clé ...]
        out = run_measures(only=sys.argv[2:] or None)
        print(out.drop(columns="réglage").round(4).to_string(index=False))
