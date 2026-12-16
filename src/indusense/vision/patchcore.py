"""PatchCore (Roth et al., 2022) : détection d'anomalies par plus proche voisin dans une banque de caractéristiques.

Essai « pour aller plus loin » de B6 (plan `docs/b6_deep_learning/PLAN_B6_PATCHCORE.md`, décisions Q27 à Q38).

Le réseau pré-entraîné (WideResNet-50-2, ImageNet, poids torchvision) n'est **jamais réentraîné** : il sert
seulement à décrire les zones de l'image. Ses poids sont téléchargés **une seule fois** (décision Q28) dans
`models/backbones/`, vérifiés par leur empreinte SHA-256, versionnés avec DVC (Q37), puis chargés **depuis ce
fichier, sans réseau**. `torchvision.models.*(weights=...)` n'est jamais appelé : il irait sur Internet.

Phase B6-11 : chargement du réseau. Phase B6-12 : caractéristiques, coreset, score.

Réglages de l'article, figés **avant** toute lecture du test (B6-Q36) :

| Étape | Réglage |
|---|---|
| Image | 224 × 224, image entière (Q31), normalisée avec la moyenne / l'écart-type d'ImageNet |
| Caractéristiques | couches `layer2` (28 × 28) et `layer3` (14 × 14, agrandie à 28 × 28), voisinage 3 × 3 moyenné |
| Dimension | réduite à 1 024 par moyennes adaptatives (comme l'implémentation officielle) |
| Banque | patchs des 176 saines d'entraînement, sans augmentation (Q32) |
| Coreset | 10 % (Q33), glouton « point le plus éloigné » après projection aléatoire à 128 dimensions |
| Score d'un patch | distance euclidienne au plus proche patch de la banque |
| Carte | grille 28 × 28 agrandie à l'image, flou gaussien sigma 4 |
| Score de l'image | le pire patch (Q34) |
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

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


# ------------------------------------------------------------------ réglages (article, figés avant le test)

IMG_SIZE = 224                                           # B6-Q31
CORESET_SHARE = 0.10                                     # B6-Q33
EMBED_DIM = 1024
PROJECTION_DIM = 128
NEIGHBORHOOD = 3
BLUR_SIGMA = 4.0
BATCH_SIZE = 8
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)
RUN_PREFIX = "patchcore"
REPORTS_SUBDIR = "patchcore"                             # reports/vision/patchcore/ (dans Git)
SHORT_NAMES = {"wide_resnet50_2": "wrn50"}


def run_name(name: str = DEFAULT_BACKBONE, share: float = CORESET_SHARE) -> str:
    return f"{RUN_PREFIX}-{SHORT_NAMES.get(name, name)}-{round(share * 100):g}pc"


# ------------------------------------------------------------------ caractéristiques des patchs

def _normalize(images: np.ndarray):
    """(n, h, w, 3) dans [0, 1] → tenseur (n, 3, h, w) normalisé comme les images d'ImageNet."""
    import torch

    x = torch.from_numpy(np.ascontiguousarray(images, dtype=np.float32)).permute(0, 3, 1, 2)
    mean = torch.tensor(IMAGENET_MEAN).view(1, 3, 1, 1)
    std = torch.tensor(IMAGENET_STD).view(1, 3, 1, 1)
    return (x - mean) / std


def _layers(net, x) -> tuple:
    """Passe avant arrêtée après `layer3` : `layer4` et la classification ne servent pas."""
    x = net.maxpool(net.relu(net.bn1(net.conv1(x))))
    l2 = net.layer2(net.layer1(x))
    return l2, net.layer3(l2)


def _reduce(feats, dim: int):
    """Moyennes adaptatives sur l'axe des canaux : (m, c) → (m, dim)."""
    import torch.nn.functional as F

    return F.adaptive_avg_pool1d(feats.unsqueeze(1), dim).squeeze(1)


def patch_features(net, images: np.ndarray, batch_size: int = BATCH_SIZE):
    """Un vecteur de `EMBED_DIM` valeurs par patch : tenseur (n, 28, 28, 1024) pour des images 224 × 224.

    Pour chaque couche : moyenne sur le voisinage 3 × 3 (un patch voit un peu autour de lui), `layer3` agrandie à la
    grille de `layer2`, puis chaque couche réduite à 1 024 valeurs, les deux mises bout à bout et réduites à 1 024."""
    import torch
    import torch.nn.functional as F

    pool = torch.nn.AvgPool2d(NEIGHBORHOOD, stride=1, padding=NEIGHBORHOOD // 2)
    out = []
    with torch.no_grad():
        for i in range(0, len(images), batch_size):
            l2, l3 = _layers(net, _normalize(images[i:i + batch_size]))
            l2, l3 = pool(l2), pool(l3)
            l3 = F.interpolate(l3, size=l2.shape[-2:], mode="bilinear", align_corners=False)
            n, _, h, w = l2.shape
            per_layer = [_reduce(f.permute(0, 2, 3, 1).reshape(n * h * w, -1), EMBED_DIM) for f in (l2, l3)]
            both = torch.stack(per_layer, dim=1).reshape(n * h * w, -1)
            out.append(_reduce(both, EMBED_DIM).reshape(n, h, w, EMBED_DIM))
    return torch.cat(out)


# ------------------------------------------------------------------ banque de mémoire et coreset

def coreset(features, share: float = CORESET_SHARE, seed: int | None = None,
            projection_dim: int = PROJECTION_DIM) -> np.ndarray:
    """Indices des patchs gardés : glouton « point le plus éloigné » (k-center), comme l'article.

    On part d'un patch tiré au hasard ; à chaque tour, on ajoute le patch le plus éloigné de tous ceux déjà gardés.
    La banque couvre ainsi toute la diversité des patchs sains avec `share` des points. Les distances sont calculées
    après une projection aléatoire à `projection_dim` dimensions (plus rapide, distances presque conservées)."""
    import torch

    m = len(features)
    k = max(1, int(round(m * share)))
    if k >= m:
        return np.arange(m)
    g = torch.Generator().manual_seed(config.RANDOM_SEED if seed is None else int(seed))
    proj = torch.randn(features.shape[1], projection_dim, generator=g) / projection_dim ** 0.5
    z = features @ proj
    sq = (z * z).sum(dim=1)
    first = int(torch.randint(m, (1,), generator=g))
    chosen = [first]
    mins = (sq + sq[first] - 2 * (z @ z[first])).clamp_min(0)
    for _ in range(k - 1):
        nxt = int(torch.argmax(mins))
        chosen.append(nxt)
        mins = torch.minimum(mins, (sq + sq[nxt] - 2 * (z @ z[nxt])).clamp_min(0))
    return np.array(chosen)


def fit(images: np.ndarray, net=None, share: float = CORESET_SHARE, seed: int | None = None,
        batch_size: int = BATCH_SIZE, name: str = DEFAULT_BACKBONE) -> dict:
    """Banque de mémoire : patchs des images saines, réduits par le coreset. Aucun apprentissage de poids."""
    if images is None or len(images) == 0:
        raise ValueError("images saines requises")
    from indusense.vision import model

    s = model.setup_torch(seed)
    net = net if net is not None else backbone(name)
    t0 = time.perf_counter()
    feats = patch_features(net, images, batch_size)
    t1 = time.perf_counter()
    grid = tuple(feats.shape[1:3])
    flat = feats.reshape(-1, feats.shape[-1])
    idx = coreset(flat, share, s)
    t2 = time.perf_counter()
    return {"banque": flat[idx].clone(), "grille": grid, "img_size": int(images.shape[1]), "réseau": name,
            "part": share, "graine": s, "images": len(images), "patchs": len(flat),
            "durée extraction (s)": t1 - t0, "durée coreset (s)": t2 - t1}


# ------------------------------------------------------------------ score

def patch_scores(bank: dict, feats, chunk: int = 4) -> np.ndarray:
    """Distance de chaque patch à son plus proche voisin dans la banque : (n, 28, 28)."""
    import torch

    memory = bank["banque"]
    n, h, w, d = feats.shape
    out = []
    for i in range(0, n, chunk):
        q = feats[i:i + chunk].reshape(-1, d)
        out.append(torch.cdist(q, memory).min(dim=1).values.reshape(-1, h, w))
    return torch.cat(out).numpy()


def anomaly_maps(scores: np.ndarray, img_size: int, sigma: float = BLUR_SIGMA) -> np.ndarray:
    """Grille de scores agrandie à la taille de l'image (bilinéaire), puis lissée (flou gaussien sigma 4)."""
    import cv2
    from scipy.ndimage import gaussian_filter

    return np.stack([gaussian_filter(cv2.resize(s.astype(np.float32), (img_size, img_size),
                                                interpolation=cv2.INTER_LINEAR), sigma=sigma) for s in scores])


def score(bank: dict, images: np.ndarray, net=None, batch_size: int = BATCH_SIZE) -> dict:
    """Carte d'anomalie (n, h, w), grille des patchs (n, 28, 28) et score de chaque image (pire patch, Q34)."""
    net = net if net is not None else backbone(bank["réseau"])
    grids = []
    for i in range(0, len(images), 32):                   # par paquets : mémoire bornée
        grids.append(patch_scores(bank, patch_features(net, images[i:i + 32], batch_size)))
    grids = np.concatenate(grids)
    return {"cartes": anomaly_maps(grids, images.shape[1]), "patchs": grids,
            "scores": grids.reshape(len(grids), -1).max(axis=1)}


# ------------------------------------------------------------------ contrôle de bon fonctionnement (B6-12)

SYNTHETIC_SIZE = 128                                     # taille à laquelle les faux défauts ont été réglés (B6-8)


def synthetic_check(bank: dict, valid_images_128: np.ndarray, net=None, seed: int | None = None) -> dict:
    """Faux défauts de B6-8 sur les 44 saines de validation : **contrôle de bon fonctionnement, pas un critère de
    choix** (ils ont trompé le choix de l'auto-encodeur). Dessinés à 128 px comme en B6-8, puis agrandis à 224 px
    pour garder leur taille relative. Saines et faux défauts sont agrandis de la même façon (un peu flous)."""
    import cv2
    from sklearn.metrics import roc_auc_score

    from indusense.vision import anomaly, synthetic

    v = synthetic.validation_set(valid_images_128, seed=seed)
    size = bank["img_size"]

    def up(a, interp):
        return np.stack([cv2.resize(x, (size, size), interpolation=interp) for x in a])

    images = up(v["images"], cv2.INTER_LINEAR).clip(0, 1).astype(np.float32)
    masks = up(v["masks"], cv2.INTER_NEAREST)
    s = score(bank, images, net)
    rows, lab = v["rows"], v["rows"]["label"].to_numpy()
    table = [{"faux défaut": "tous", "AUROC image": roc_auc_score(lab, s["scores"]),
              "AUROC pixel": anomaly.pixel_auroc(s["cartes"][lab == 1], masks[lab == 1])}]
    for kind in synthetic.KINDS:
        m = (rows["type"] == kind).to_numpy()
        table.append({"faux défaut": kind, "AUROC image": roc_auc_score(lab[m | (lab == 0)], s["scores"][m | (lab == 0)]),
                      "AUROC pixel": anomaly.pixel_auroc(s["cartes"][m], masks[m])})
    worst = s["cartes"].reshape(len(images), -1).argmax(axis=1)
    on_defect = masks.reshape(len(images), -1)[np.arange(len(images)), worst][lab == 1].mean()
    return {"tableau": pd.DataFrame(table), "scores": s["scores"], "cartes": s["cartes"], "images": images,
            "masques": masks, "lignes": rows, "pire pixel sur le faux défaut": float(on_defect)}


# ------------------------------------------------------------------ lecture unique du test (B6-13)

def evaluate_test(bank: dict, prep: dict, net=None, bootstrap: int = 2000) -> dict:
    """Lecture **unique** du test, à règle égale avec l'auto-encodeur (`train.evaluate_test`) : seuil = 99e centile
    des 44 saines de **validation** (224 px natif, jamais le test), AUROC image (IC 90 % bootstrap), AUROC pixel,
    lecture au seuil, AUROC par type de défaut (contre les saines du test)."""
    from sklearn.metrics import roc_auc_score

    from indusense.vision import anomaly

    run = run_name(bank["réseau"], bank["part"])
    net = net if net is not None else backbone(bank["réseau"])
    valid = score(bank, prep["images"]["valid"], net)
    thr = anomaly.choose_threshold(valid["scores"])
    test = score(bank, prep["images"]["test"], net)
    rows = prep["rows"]["test"].reset_index(drop=True)
    labels, masks, scores = rows["label"].to_numpy(), prep["test_masks"], test["scores"]
    ev = anomaly.evaluate(scores, labels, thr)
    low, high = anomaly.bootstrap_auroc(scores, labels, n=bootstrap)
    table = pd.DataFrame([{"run": run, "carte": "patchcore", "retenu": True, "AUROC image": ev["AUROC"],
                           "IC 90 % bas": low, "IC 90 % haut": high,
                           "AUROC pixel": anomaly.pixel_auroc(test["cartes"], masks), "seuil (validation)": thr,
                           "défauts détectés": ev["défauts détectés"], "défauts": ev["défauts"],
                           "fausses alertes": ev["fausses alertes"], "saines": ev["saines"]}])
    good = (rows["classe"] == "good").to_numpy()
    by_type = []
    for cls in sorted(rows["classe"].unique()):
        sel = (rows["classe"] == cls).to_numpy()
        auc = (roc_auc_score(np.r_[np.zeros(good.sum()), np.ones(sel.sum())], np.r_[scores[good], scores[sel]])
               if cls != "good" else float("nan"))
        by_type.append({"run": run, "carte": "patchcore", "classe": cls, "images": int(sel.sum()),
                        "au-dessus du seuil": int((scores[sel] >= thr).sum()), "score médian": float(np.median(scores[sel])),
                        "AUROC contre les saines": auc})
    return {"table": table, "by_type": pd.DataFrame(by_type), "scores": scores, "maps": test["cartes"],
            "valid_scores": valid["scores"], "threshold": thr}


# ------------------------------------------------------------------ description, sauvegarde

def summary(net=None, img_size: int = IMG_SIZE, name: str = DEFAULT_BACKBONE) -> pd.DataFrame:
    """Ce que voit PatchCore : taille de sortie et paramètres de chaque bloc du réseau, blocs utilisés ou non."""
    import torch

    net = net if net is not None else backbone(name)
    x = torch.zeros(1, 3, img_size, img_size)
    rows = []
    with torch.no_grad():
        x = net.maxpool(net.relu(net.bn1(net.conv1(x))))
        rows.append(("conv1 + maxpool", tuple(x.shape[1:]), sum(p.numel() for m in (net.conv1, net.bn1)
                                                                for p in m.parameters()), "non"))
        for layer in ("layer1", "layer2", "layer3", "layer4"):
            block = getattr(net, layer)
            x = block(x)
            rows.append((layer, tuple(x.shape[1:]), sum(p.numel() for p in block.parameters()),
                         "oui" if layer in LAYERS else "non"))
    rows.append(("fc (classification ImageNet)", (1000,), sum(p.numel() for p in net.fc.parameters()), "non"))
    df = pd.DataFrame(rows, columns=["bloc", "sortie (canaux, h, w)", "paramètres", "sortie gardée"])
    df["stride (pixels par case)"] = [img_size // s[1] if len(s) == 3 else None for s in df["sortie (canaux, h, w)"]]
    return df


def save(bank: dict, model_dir, card: dict | None = None) -> dict:
    """`bank.pt` (banque de patchs, float32) et `card.json` (fiche) ; écrasés à chaque relance."""
    import torch

    from indusense.maintenance.data import md5_file

    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    f, c = model_dir / "bank.pt", model_dir / "card.json"
    torch.save(bank["banque"].contiguous(), f)
    meta = {k: v for k, v in bank.items() if k != "banque"}
    meta.update({"forme de la banque": list(bank["banque"].shape), "fichier": f.name,
                 "poids du réseau": BACKBONES[bank["réseau"]]["fichier"],
                 "sha256 du réseau": BACKBONES[bank["réseau"]]["sha256"]})
    c.write_text(json.dumps({**(card or {}), "banque": meta}, ensure_ascii=False, indent=2, default=str) + "\n",
                 encoding="utf-8")
    return {"bank": f, "card": c, "bank_md5": md5_file(f), "bank_size": f.stat().st_size}


def load(model_dir) -> tuple[dict, dict]:
    """Relit la banque et sa fiche. Renvoie (banque, fiche)."""
    import torch

    model_dir = Path(model_dir)
    card = json.loads((model_dir / "card.json").read_text(encoding="utf-8"))
    meta = card["banque"]
    bank = {k: v for k, v in meta.items() if k not in ("forme de la banque", "fichier", "poids du réseau",
                                                        "sha256 du réseau")}
    bank["grille"] = tuple(bank["grille"])
    bank["banque"] = torch.load(model_dir / meta["fichier"], weights_only=True)
    return bank, card


# ------------------------------------------------------------------ de bout en bout (B6-12)

def build(prep: dict, share: float = CORESET_SHARE, seed: int | None = None, name: str = DEFAULT_BACKBONE,
          use_mlflow: bool = True, use_carbon: bool = True, models_dir: Path | None = None,
          reports_dir: Path | None = None, mlflow_root: Path | None = None, experiment: str | None = None) -> dict:
    """Construit la banque (CodeCarbon), la sauvegarde, journalise le run MLflow `patchcore-wrn50-10pc` (remplacé
    à chaque relance). `prep` vient de `dataset.prepare(img_size=224)`. Le test n'est pas touché."""
    from indusense.maintenance import carbon
    from indusense.vision import train

    if prep["img_size"] != IMG_SIZE:
        raise ValueError(f"images {prep['img_size']} px : PatchCore est réglé pour {IMG_SIZE} px (B6-Q31)")
    run = run_name(name, share)
    category = Path(prep["root"]).name
    reports = Path(reports_dir or config.VISION_REPORTS_DIR) / REPORTS_SUBDIR      # séparé de l'étude AE
    reports.mkdir(parents=True, exist_ok=True)
    model_dir = Path(models_dir or config.VISION_MODELS_DIR) / category / run
    net = backbone(name)
    bank, measure = carbon.measure(run, fit, prep["images"]["train"], net, share, seed, name=name,
                                   output_dir=reports, enabled=use_carbon)
    params = {"backbone": name, "layers": "+".join(LAYERS), "img_size": IMG_SIZE, "embed_dim": EMBED_DIM,
              "neighborhood": NEIGHBORHOOD, "coreset_share": share, "projection_dim": PROJECTION_DIM,
              "blur_sigma": BLUR_SIGMA, "image_score": "max patch", "seed": bank["graine"],
              "n_train": bank["images"], "augmentation": "aucune"}
    result = {"run": run, "patchs": bank["patchs"], "banque": len(bank["banque"]), "grille": bank["grille"],
              "durée extraction (s)": bank["durée extraction (s)"], "durée coreset (s)": bank["durée coreset (s)"],
              "durée (s)": measure["durée (s)"], "énergie (Wh)": measure["énergie (Wh)"], "gCO2eq": measure["gCO2eq"]}
    saved = save(bank, model_dir, {"run": run, "catégorie": category, "paramètres": params, "résultat": result})
    result["md5 de la banque"], result["taille (Mo)"] = saved["bank_md5"], saved["bank_size"] / 1e6
    if use_mlflow:
        result["run MLflow"] = log_run(run, params, result, [saved["card"]], mlflow_root,
                                       experiment or train.VISION_EXPERIMENT)
    return {"résultat": result, "banque": bank, "réseau": net, "fichiers": saved}


def log_run(name: str, params: dict, result: dict, artifacts: list[Path], project_root=None,
            experiment: str | None = None) -> str:
    """Run MLflow (même expérience que l'auto-encodeur) ; un run précédent du même nom est supprimé."""
    import math

    from indusense.maintenance import train as mtrain
    from indusense.vision import train

    experiment = experiment or train.VISION_EXPERIMENT
    client = mtrain.mlflow_setup(project_root, experiment)
    import mlflow

    exp = client.get_experiment_by_name(experiment)
    for old in client.search_runs([exp.experiment_id], filter_string=f"attributes.run_name = '{name}'"):
        client.delete_run(old.info.run_id)
    keys = {"patchs": "n_patches", "banque": "bank_size", "durée extraction (s)": "extraction_s",
            "durée coreset (s)": "coreset_s", "durée (s)": "duration_s", "énergie (Wh)": "energy_wh",
            "gCO2eq": "gco2eq"}
    with mlflow.start_run(run_name=name) as run:
        mlflow.set_tags({"phase": "B6-12", "category": "metal_nut", "framework": "pytorch", "method": "patchcore"})
        mlflow.log_params({k: str(v) for k, v in params.items()})
        mlflow.log_metrics({v: float(result[k]) for k, v in keys.items()
                            if result.get(k) is not None and not math.isnan(float(result[k]))})
        for a in artifacts:
            mlflow.log_artifact(str(a))
    return run.info.run_id
