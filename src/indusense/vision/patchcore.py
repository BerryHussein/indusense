"""PatchCore (Roth et al., 2022) : détection d'anomalies par plus proche voisin dans une banque de caractéristiques.

Essai « pour aller plus loin » de B6 (plan `docs/PLAN_B6_PATCHCORE.md`, décisions Q27 à Q38).

Le réseau pré-entraîné (WideResNet-50-2, ImageNet, poids torchvision) n'est **jamais réentraîné** : il sert
seulement à décrire les zones de l'image. Ses poids sont téléchargés **une seule fois** (décision Q28) dans
`models/backbones/`, vérifiés par leur empreinte SHA-256, versionnés avec DVC (Q37), puis chargés **depuis ce
fichier, sans réseau**. `torchvision.models.*(weights=...)` n'est jamais appelé : il irait sur Internet.

Phase B6-11 : chargement du réseau. Phase B6-12 : caractéristiques, coreset, score.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from indusense import config

BACKBONES_DIR = config.PROJECT_ROOT / "models" / "backbones"

# Poids officiels torchvision (Wide_ResNet50_2_Weights.IMAGENET1K_V1) : licence BSD-3, appris sur ImageNet.
BACKBONES = {
    "wide_resnet50_2": {
        "url": "https://download.pytorch.org/models/wide_resnet50_2-95faca4d.pth",
        "fichier": "wide_resnet50_2-95faca4d.pth",
        "sha256": "95faca4d11227dddf8633dbb5ff6c8a9003c1aa5b8945c73834b8007b10950b8",
        "paramètres": 68_883_240,
    },
}
DEFAULT_BACKBONE = "wide_resnet50_2"                     # B6-Q30
LAYERS = ("layer2", "layer3")                            # couches intermédiaires de l'article


def backbone_file(name: str = DEFAULT_BACKBONE, backbones_dir: Path | None = None) -> Path:
    return Path(backbones_dir or BACKBONES_DIR) / BACKBONES[name]["fichier"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_backbone(name: str = DEFAULT_BACKBONE, backbones_dir: Path | None = None) -> Path:
    """**Seule sortie réseau de PatchCore** (B6-Q28) : télécharge les poids si le fichier manque, puis vérifie
    l'empreinte. Ne fait rien si le fichier est déjà là et conforme. En temps normal, `dvc pull` suffit."""
    import torch

    path = backbone_file(name, backbones_dir)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        spec = BACKBONES[name]
        torch.hub.download_url_to_file(spec["url"], str(path), hash_prefix=spec["sha256"][:8], progress=False)
    check_backbone(name, backbones_dir)
    return path


def check_backbone(name: str = DEFAULT_BACKBONE, backbones_dir: Path | None = None) -> None:
    path = backbone_file(name, backbones_dir)
    if not path.exists():
        raise FileNotFoundError(f"{path} absent : `dvc pull models/backbones` (ou `patchcore.download_backbone()`)")
    if sha256_file(path) != BACKBONES[name]["sha256"]:
        raise ValueError(f"{path} : empreinte SHA-256 inattendue, fichier corrompu ou remplacé")


def backbone(name: str = DEFAULT_BACKBONE, backbones_dir: Path | None = None, check: bool = True):
    """Réseau pré-entraîné figé (mode évaluation, aucun gradient), chargé depuis le fichier local, sans réseau."""
    import torch
    import torchvision

    if check:
        check_backbone(name, backbones_dir)
    net = getattr(torchvision.models, name)(weights=None)          # architecture seule : aucun téléchargement
    state = torch.load(backbone_file(name, backbones_dir), map_location="cpu", weights_only=True)
    net.load_state_dict(state)
    net.eval()
    for p in net.parameters():
        p.requires_grad_(False)
    return net
