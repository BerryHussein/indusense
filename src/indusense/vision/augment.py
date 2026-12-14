"""Augmentation des pièces saines (B6) : rotations / retournements légers, luminosité, contraste.

Règle : n'augmenter que le **train** (jamais la validation ni le test), et jamais au point de fabriquer un défaut
(pas de rayure, de tache ou de déformation forte). Bibliothèque prévue par la consigne : Albumentations.
"""

from __future__ import annotations

from indusense.vision import B6_TODO


def make_augmenter(img_size: int, seed: int | None = None):
    raise NotImplementedError(B6_TODO)
