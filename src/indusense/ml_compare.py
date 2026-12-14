"""Façade de compatibilité (B7-5) : le code est désormais dans `indusense.maintenance.phases.comparison`
(enchaînement des phases) et dans les briques `indusense.maintenance.*`. Les notebooks et commandes
existants (`from indusense import ml_compare`) continuent de fonctionner sans modification.
"""

from indusense.maintenance.phases.comparison import *  # noqa: F401,F403
from indusense.maintenance.phases.comparison import __all__  # noqa: F401
