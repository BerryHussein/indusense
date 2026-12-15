"""Entraînement de l'auto-encodeur (B6 partie 2), suivi par MLflow et mesuré par CodeCarbon.

MLflow et CodeCarbon sont **les mêmes** que pour le ML : `maintenance.train.mlflow_setup` (télémétrie coupée) et
`maintenance.carbon.measure` (hors ligne, France). Seule la boucle d'entraînement est propre au DL.

Règles (B6-Q17) :
- cible = entrée (reconstruction), Adam, lots de 32, nombre d'époques fixe ;
- **augmentation à la volée** : à chaque époque, une nouvelle version augmentée de chaque saine d'entraînement
  (graine = graine + numéro d'époque : reproductible) ; la validation reste **non augmentée** ;
- on garde les poids de la **meilleure époque en validation** (perte de validation la plus basse) ;
- le test n'est jamais vu ici.
"""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from indusense import config
from indusense.vision import augment, model

VISION_EXPERIMENT = "indusense-vision"
PIPELINE_EXPERIMENT = "indusense-vision-pipeline"     # exécutions du script, séparées de l'étude
LEARNING_RATE = 1e-3
TRAINING_DIR = "entrainement"           # sous reports/vision/ : historiques et tableau de l'étude (dans Git)


def fit(net, train_images, valid_images, epochs: int, batch_size: int, seed: int | None = None,
        loss: str = "mse", augmenter=None, lr: float = LEARNING_RATE, verbose: bool = False) -> pd.DataFrame:
    """Entraîne `net` sur les saines `train_images` (n, h, w, c) et suit `valid_images`. Renvoie l'historique par
    époque : perte d'entraînement, perte de validation (même perte), et sur la validation MSE et SSIM (pour
    comparer des modèles entraînés avec des pertes différentes). À la fin, `net` porte les poids de la meilleure
    époque (colonne `meilleure`)."""
    import torch

    if net is None or train_images is None or valid_images is None:
        raise ValueError("fit : modèle, images d'entraînement et de validation requis")
    if epochs < 1 or batch_size < 1:
        raise ValueError("fit : epochs et batch_size doivent valoir au moins 1")
    s = model.setup_torch(seed)
    loss_fn = model.make_loss(loss)
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    gen = torch.Generator().manual_seed(s)
    x_valid = model.to_tensor(valid_images)
    n = len(train_images)
    rows, best, best_state = [], float("inf"), None
    for epoch in range(1, epochs + 1):
        t0 = time.perf_counter()
        imgs = augment.augment_images(train_images, augmenter, copies=1, seed=s + epoch) if augmenter else train_images
        x = model.to_tensor(imgs)
        net.train()
        total = 0.0
        for idx in torch.randperm(n, generator=gen).split(batch_size):
            opt.zero_grad()
            batch = x[idx]
            value = loss_fn(net(batch), batch)
            value.backward()
            opt.step()
            total += value.item() * len(idx)
        net.eval()
        with torch.no_grad():
            r = net(x_valid)
            valid_loss = float(loss_fn(r, x_valid))
            valid_mse = float(((r - x_valid) ** 2).mean())
            valid_ssim = float(model.ssim(r, x_valid).mean())
        rows.append({"époque": epoch, "perte train": total / n, "perte validation": valid_loss,
                     "MSE validation": valid_mse, "SSIM validation": valid_ssim,
                     "durée (s)": time.perf_counter() - t0})
        if valid_loss < best:
            best, best_state = valid_loss, copy.deepcopy(net.state_dict())
        if verbose:
            print(f"époque {epoch:3d} | train {rows[-1]['perte train']:.5f} | validation {valid_loss:.5f}", flush=True)
    net.load_state_dict(best_state)
    net.eval()
    history = pd.DataFrame(rows)
    history["meilleure"] = history["perte validation"] == history["perte validation"].min()
    return history


def reconstruct(net, images, batch_size: int = 64) -> np.ndarray:
    """Images reconstruites, même forme que `images` (n, h, w, c), valeurs dans [0, 1]."""
    import torch

    net.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(images), batch_size):
            out.append(model.to_numpy(net(model.to_tensor(images[i:i + batch_size]))))
    return np.concatenate(out) if out else np.empty_like(images)


def save(net, model_dir, card: dict) -> dict:
    """Écrit `model.pt` (poids) et `card.json` (fiche) dans `model_dir` (écrasés à chaque relance)."""
    import torch

    from indusense.maintenance.data import md5_file

    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    f, c = model_dir / "model.pt", model_dir / "card.json"
    torch.save(net.state_dict(), f)
    card = {**card, "architecture": net.config, "fichier": f.name}
    c.write_text(json.dumps(card, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return {"model": f, "card": c, "model_md5": md5_file(f), "model_size": f.stat().st_size}


def load(model_dir):
    """Reconstruit le réseau décrit par `card.json` et charge ses poids. Renvoie (réseau, fiche)."""
    import torch

    model_dir = Path(model_dir)
    card = json.loads((model_dir / "card.json").read_text(encoding="utf-8"))
    arch = card["architecture"]
    net = model.make_autoencoder(arch["img_size"], arch["channels"], filters=tuple(arch["filters"]))
    net.load_state_dict(torch.load(model_dir / "model.pt", weights_only=True))
    net.eval()
    return net, card


# ------------------------------------------------------------------ une variante de bout en bout (B6-7)

def run_name(variant: str, loss: str) -> str:
    return f"ae-{variant}-{loss}"


def train_variant(variant: str, loss: str, prep: dict, epochs: int = config.EPOCHS,
                  batch_size: int = config.BATCH_SIZE, seed: int | None = None, use_mlflow: bool = True,
                  use_carbon: bool = True, models_dir: Path | None = None, reports_dir: Path | None = None,
                  verbose: bool = False, mlflow_root: Path | None = None,
                  experiment: str = VISION_EXPERIMENT) -> dict:
    """Construit, entraîne (CodeCarbon), sauvegarde et journalise (MLflow) une variante. Relancé, il redonne les
    mêmes poids et remplace son run MLflow (nom déterministe `ae-<variante>-<perte>`)."""
    from indusense.maintenance import carbon

    s = config.RANDOM_SEED if seed is None else int(seed)
    name = run_name(variant, loss)
    category = Path(prep["root"]).name
    reports = Path(reports_dir or config.VISION_REPORTS_DIR) / TRAINING_DIR
    model_dir = Path(models_dir or config.VISION_MODELS_DIR) / category / name
    reports.mkdir(parents=True, exist_ok=True)
    images = prep["images"]
    net = model.make_autoencoder(prep["img_size"], filters=variant, seed=s)
    augmenter = augment.make_augmenter(prep["img_size"], s, augment.background_color(images["train"]))
    history, measure = carbon.measure(name, fit, net, images["train"], images["valid"], epochs, batch_size, s,
                                      loss=loss, augmenter=augmenter, verbose=verbose, output_dir=reports,
                                      enabled=use_carbon)
    best = history.loc[history["meilleure"]].iloc[0]
    hist_file = reports / f"{name}_historique.csv"
    history.round(6).to_csv(hist_file, index=False)
    b = model.bottleneck(net)
    params = {"variante": variant, "canaux": list(model.VARIANTS[variant]), "perte": loss, "époques": epochs,
              "lots": batch_size, "taux d'apprentissage": LEARNING_RATE, "graine": s, "img_size": prep["img_size"],
              "images d'entraînement": len(images["train"]), "images de validation": len(images["valid"]),
              "augmentation": augment.transform_names(augmenter)}
    result = {"run": name, "variante": variant, "perte": loss, "paramètres": model.parameter_count(net),
              "goulot": b["goulot"], "ratio": b["ratio"], "meilleure époque": int(best["époque"]),
              "perte validation": float(best["perte validation"]), "MSE validation": float(best["MSE validation"]),
              "SSIM validation": float(best["SSIM validation"]), "durée (s)": measure["durée (s)"],
              "énergie (Wh)": measure["énergie (Wh)"], "gCO2eq": measure["gCO2eq"]}
    saved = save(net, model_dir, {"run": name, "catégorie": category, "paramètres": params, "résultat": result})
    result["md5 du modèle"] = saved["model_md5"]
    if use_mlflow:
        result["run MLflow"] = log_run(name, params, history, result, [hist_file, saved["card"]], mlflow_root,
                                       experiment)
    return {"résultat": result, "historique": history, "modèle": net, "fichiers": saved}


def log_run(name: str, params: dict, history: pd.DataFrame, result: dict, artifacts: list[Path],
            project_root=None, experiment: str = VISION_EXPERIMENT) -> str:
    """Un run par variante dans l'expérience `indusense-vision` : paramètres, pertes par époque (courbes dans
    l'interface MLflow), résultat final, fichiers. Un run précédent du même nom est supprimé (idempotence)."""
    import math

    from indusense.maintenance import train as mtrain

    client = mtrain.mlflow_setup(project_root, experiment)
    import mlflow

    exp = client.get_experiment_by_name(experiment)
    for old in client.search_runs([exp.experiment_id], filter_string=f"attributes.run_name = '{name}'"):
        client.delete_run(old.info.run_id)
    # MLflow n'accepte dans les noms que lettres, chiffres, _ - . / et espaces : noms techniques en anglais
    param_keys = {"variante": "variant", "canaux": "filters", "perte": "loss", "époques": "epochs",
                  "lots": "batch_size", "taux d'apprentissage": "learning_rate", "graine": "seed",
                  "img_size": "img_size", "images d'entraînement": "n_train", "images de validation": "n_valid",
                  "augmentation": "augmentation"}
    keys = {"perte train": "train_loss", "perte validation": "valid_loss", "MSE validation": "valid_mse",
            "SSIM validation": "valid_ssim"}
    with mlflow.start_run(run_name=name) as run:
        mlflow.set_tags({"phase": "B6-7", "category": "metal_nut", "framework": "pytorch"})
        mlflow.log_params({param_keys.get(k, k): str(v) for k, v in params.items()})
        for _, row in history.iterrows():
            mlflow.log_metrics({v: float(row[k]) for k, v in keys.items()}, step=int(row["époque"]))
        final = {"best_epoch": result["meilleure époque"], "best_valid_loss": result["perte validation"],
                 "best_valid_mse": result["MSE validation"], "best_valid_ssim": result["SSIM validation"],
                 "duration_s": result["durée (s)"], "energy_wh": result["énergie (Wh)"], "gco2eq": result["gCO2eq"],
                 "params": result["paramètres"], "compression_ratio": result["ratio"]}
        mlflow.log_metrics({k: float(v) for k, v in final.items() if v is not None and not math.isnan(float(v))})
        for a in artifacts:
            mlflow.log_artifact(str(a))
    return run.info.run_id


def prerequisites(category: str | None, data_dir) -> list[dict]:
    """Ce qui manque pour lancer la pipeline DL : catégorie choisie, données MVTec présentes, framework installé,
    auto-encodeur écrit, entraînement écrit. Chaque ligne : {prérequis, ok, détail}."""
    import importlib.util

    root = Path(data_dir or config.MVTEC_DIR) / category if category else None
    frameworks = [n for n in ("torch", "tensorflow") if importlib.util.find_spec(n) is not None]

    def written(fn, *args) -> bool:
        try:
            fn(*args)
        except NotImplementedError:
            return False
        except Exception:          # écrit, mais l'appel a besoin d'autre chose : il existe bien
            return True
        return True

    model_ok = bool(frameworks) and written(model.make_autoencoder, config.IMG_SIZE)
    fit_ok = written(fit, None, None, None, 0, 0)
    return [
        {"prérequis": "catégorie MVTec choisie (--category)", "ok": bool(category), "détail": category or "aucune"},
        {"prérequis": "données MVTec AD présentes (train/good)", "ok": bool(root and (root / "train" / "good").is_dir()),
         "détail": root.as_posix() if root else "—"},
        {"prérequis": "framework DL installé (torch ou tensorflow)", "ok": bool(frameworks),
         "détail": ", ".join(frameworks) or "aucun (TensorFlow indisponible pour Python 3.15)"},
        {"prérequis": "auto-encodeur écrit (vision/model.py, B6)", "ok": model_ok,
         "détail": "écrit" if model_ok else "à écrire (B6-6)"},
        {"prérequis": "entraînement écrit (vision/train.py, B6)", "ok": fit_ok,
         "détail": "écrit" if fit_ok else "à écrire (B6-7)"},
        {"prérequis": "variante retenue (model.CHOSEN, B6-8)", "ok": model.CHOSEN is not None,
         "détail": "-".join(model.CHOSEN) if model.CHOSEN else "à choisir sur les faux défauts de validation (B6-8)"},
    ]


# ------------------------------------------------------------------ étude 2 goulots × 2 pertes (B6-Q15, B6-Q16)

STUDY_FILE = "etude.csv"


def study_runs() -> list[tuple[str, str]]:
    return [(v, l) for v in model.VARIANTS for l in model.LOSSES]


def run_study(prep: dict, epochs: int = config.EPOCHS, batch_size: int = config.BATCH_SIZE, seed: int | None = None,
              use_mlflow: bool = True, use_carbon: bool = True, models_dir: Path | None = None,
              reports_dir: Path | None = None, verbose: bool = True) -> pd.DataFrame:
    """Entraîne les 4 variantes (mêmes graine, époques, lots), repart d'un `emissions.csv` neuf, écrit le tableau
    `reports/vision/entrainement/etude.csv`. Relancée, l'étude redonne les mêmes modèles et remplace ses runs."""
    from indusense.maintenance import carbon

    reports = Path(reports_dir or config.VISION_REPORTS_DIR) / TRAINING_DIR
    reports.mkdir(parents=True, exist_ok=True)
    if use_carbon:
        carbon.reset(reports)
    rows = []
    for variant, loss in study_runs():
        out = train_variant(variant, loss, prep, epochs, batch_size, seed, use_mlflow, use_carbon, models_dir,
                            reports_dir)
        rows.append(out["résultat"])
        if verbose:
            r = out["résultat"]
            print(f"{r['run']:12s} | {r['durée (s)']:6.0f} s | meilleure époque {r['meilleure époque']:3d} | "
                  f"MSE val {r['MSE validation']:.5f} | SSIM val {r['SSIM validation']:.4f}", flush=True)
    table = pd.DataFrame(rows)
    table.to_csv(reports / STUDY_FILE, index=False)
    return table


def read_study(reports_dir: Path | None = None) -> pd.DataFrame:
    return pd.read_csv(Path(reports_dir or config.VISION_REPORTS_DIR) / TRAINING_DIR / STUDY_FILE)


# ------------------------------------------------------------------ choix de la variante sans le test (B6-8)

SELECTION_RULE = ("AUROC image la plus haute sur les faux défauts de validation, parmi les 4 modèles × 2 cartes "
                  "d'erreur (MSE, SSIM) ; si les deux premières sont à moins de 0,01, la moins coûteuse (moins de "
                  "paramètres, puis perte MSE, puis carte MSE)")
TIE = 0.01


def loss_of(run: str) -> str:
    return run.rsplit("-", 1)[-1]


def evaluate_runs(nets: dict, images: np.ndarray, rows: pd.DataFrame, masks: np.ndarray,
                  map_kinds=("mse", "ssim")) -> dict:
    """Pour chaque modèle et chaque carte d'erreur (B6-8 : la carte SSIM se révèle instable sur le fond noir, d'où
    la comparaison des deux) : score par image, seuil au 99e centile des **saines** de `rows` (étiquette 0), AUROC
    image (globale et par type de défaut), AUROC pixel, lecture au seuil, part du « 1 % pire » tombée sur le fond.
    Renvoie {"table", "scores", "maps", "thresholds"} ; les dictionnaires sont indexés par (run, carte)."""
    from indusense.vision import anomaly
    from sklearn.metrics import roc_auc_score

    labels = rows["label"].to_numpy()
    background = (np.asarray(images).mean(axis=-1) <= 0.25).reshape(len(images), -1)
    out = {"scores": {}, "maps": {}, "thresholds": {}}
    table = []
    for run, net in nets.items():
        rec = reconstruct(net, images)
        for kind in map_kinds:
            maps = anomaly.error_map(images, rec, kind=kind)
            scores = anomaly.image_scores(maps)
            thr = anomaly.choose_threshold(scores[labels == 0])
            ev = anomaly.evaluate(scores, labels, thr)
            flat = maps.reshape(len(maps), -1)
            k = max(1, int(np.ceil(anomaly.TOP_SHARE * flat.shape[1])))
            top = np.argsort(flat, axis=1)[:, -k:]
            row = {"run": run, "carte": kind, "paramètres": model.parameter_count(net), "AUROC image": ev["AUROC"],
                   "AUROC pixel": anomaly.pixel_auroc(maps, masks)}
            for d in [x for x in rows["type"].unique() if x != "saine"]:
                keep = (rows["type"] == d) | (labels == 0)
                row[f"AUROC {d}"] = float(roc_auc_score(labels[keep], scores[keep]))
            row.update({"seuil": thr, "défauts détectés": ev["défauts détectés"], "défauts": ev["défauts"],
                        "fausses alertes": ev["fausses alertes"], "saines": ev["saines"],
                        "1 % pire sur le fond": float(np.take_along_axis(background, top, axis=1).mean())})
            table.append(row)
            key = (run, kind)
            out["scores"][key], out["maps"][key], out["thresholds"][key] = scores, maps, thr
    out["table"] = pd.DataFrame(table)
    return out


def choose_run(table: pd.DataFrame, tie: float = TIE) -> tuple[str, str]:
    """Applique `SELECTION_RULE`. Renvoie (run, carte)."""
    best = table["AUROC image"].max()
    close = table[table["AUROC image"] >= best - tie].copy()
    close["perte ssim"] = close["run"].map(lambda r: int(loss_of(r) == "ssim"))
    close["carte ssim"] = (close["carte"] == "ssim").astype(int)
    pick = close.sort_values(["paramètres", "perte ssim", "carte ssim", "AUROC image"],
                             ascending=[True, True, True, False]).iloc[0]
    return pick["run"], pick["carte"]


# ------------------------------------------------------------------ évaluation finale sur le test (B6-9)

def image_scores_for(net, images: np.ndarray, kind: str) -> tuple[np.ndarray, np.ndarray]:
    """(cartes d'erreur, scores par image) d'un modèle sur des images, pour une carte donnée."""
    from indusense.vision import anomaly

    maps = anomaly.error_map(images, reconstruct(net, images), kind=kind)
    return maps, anomaly.image_scores(maps)


def evaluate_test(nets: dict, prep: dict, map_kinds=("mse", "ssim"), bootstrap: int = 2000) -> dict:
    """Lecture **unique** du test. Pour chaque (modèle, carte) : seuil réglé sur les 44 saines de **validation**
    (jamais sur le test), AUROC image (avec intervalle à 90 %), AUROC pixel (masques), lecture au seuil, détection
    par type de défaut. Renvoie {"table", "by_type", "scores", "maps", "thresholds"} indexés par (run, carte)."""
    from indusense.vision import anomaly

    test, valid = prep["images"]["test"], prep["images"]["valid"]
    rows = prep["rows"]["test"].reset_index(drop=True)
    labels, masks = rows["label"].to_numpy(), prep["test_masks"]
    out = {"scores": {}, "maps": {}, "thresholds": {}}
    table, by_type = [], []
    for run, net in nets.items():
        for kind in map_kinds:
            _, valid_scores = image_scores_for(net, valid, kind)
            thr = anomaly.choose_threshold(valid_scores)
            maps, scores = image_scores_for(net, test, kind)
            ev = anomaly.evaluate(scores, labels, thr)
            low, high = anomaly.bootstrap_auroc(scores, labels, n=bootstrap)
            key = (run, kind)
            table.append({"run": run, "carte": kind, "retenu": key == chosen_key(), "AUROC image": ev["AUROC"],
                          "IC 90 % bas": low, "IC 90 % haut": high, "AUROC pixel": anomaly.pixel_auroc(maps, masks),
                          "seuil (validation)": thr, "défauts détectés": ev["défauts détectés"],
                          "défauts": ev["défauts"], "fausses alertes": ev["fausses alertes"], "saines": ev["saines"]})
            for cls in sorted(rows["classe"].unique()):
                sel = (rows["classe"] == cls).to_numpy()
                by_type.append({"run": run, "carte": kind, "classe": cls, "images": int(sel.sum()),
                                "au-dessus du seuil": int((scores[sel] >= thr).sum()),
                                "score médian": float(np.median(scores[sel]))})
            out["scores"][key], out["maps"][key], out["thresholds"][key] = scores, maps, thr
    out["table"], out["by_type"] = pd.DataFrame(table), pd.DataFrame(by_type)
    return out


def chosen_key() -> tuple[str, str]:
    """(run, carte) retenu en B6-8 : `model.CHOSEN` = (variante, perte, carte)."""
    v, loss, kind = model.CHOSEN
    return run_name(v, loss), kind
