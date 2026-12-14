"""Façade de compatibilité (B7-5) : le code est désormais dans `indusense.maintenance.phases.optimization`
(enchaînement des phases) et dans les briques `indusense.maintenance.*`. Les notebooks et commandes
existants (`from indusense import ml_optimize`) continuent de fonctionner sans modification.
"""

from indusense.maintenance.phases.optimization import *  # noqa: F401,F403
from indusense.maintenance.phases.optimization import __all__  # noqa: F401

if __name__ == "__main__":       # uv run python -m indusense.ml_optimize logistic|boosting
    import sys
    optimize(sys.argv[1], progress=True)
