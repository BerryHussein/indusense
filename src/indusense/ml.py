"""Façade de compatibilité (B7-5) : le code est désormais dans `indusense.maintenance.phases.b5`
(enchaînement des phases) et dans les briques `indusense.maintenance.*`. Les notebooks et commandes
existants (`from indusense import ml`) continuent de fonctionner sans modification.
"""

from indusense.maintenance.phases.b5 import *  # noqa: F401,F403
from indusense.maintenance.phases.b5 import __all__  # noqa: F401
