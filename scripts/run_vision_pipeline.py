"""Pipeline DL de détection d'anomalies en une commande (B7-7, étape 13) — **squelette**.

    charger MVTec + normaliser + split → augmenter → construire l'auto-encodeur → entraîner (MLflow, CodeCarbon)
    → score / seuil / AUROC → heatmaps → sauvegarder modèle et figures

Symétrique de `scripts/run_maintenance_pipeline.py` : mêmes conventions (chemins dans `indusense.config`, argparse,
graine, MLflow local télémétrie coupée, CodeCarbon hors ligne, aucune logique dans le script).

Décision B7-Q13 (option a) : B6 (auto-encodeur) n'est pas encore fait. Le script contrôle d'abord ses prérequis et
s'arrête proprement (code 3) en disant ce qui manque. Il deviendra exécutable de bout en bout avec B6.

    uv run python scripts/run_vision_pipeline.py --category bottle --epochs 30 --img-size 128
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from indusense import config
from indusense.vision import anomaly, augment, dataset, model, train

MISSING_PREREQUISITES = 3
PIPELINE_READY = False          # B6-10 : enchaînement aligné sur les briques de B6 (données, modèle, choix)


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Pipeline DL de détection d'anomalies (B7, squelette).",
                                formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument("--category", default=config.MVTEC_CATEGORY, help="catégorie MVTec AD (choisie en B6)")
    p.add_argument("--epochs", type=int, default=config.EPOCHS, help="nombre d'époques")
    p.add_argument("--img-size", type=int, default=config.IMG_SIZE, help="côté des images en pixels")
    p.add_argument("--batch-size", type=int, default=config.BATCH_SIZE, help="taille des lots")
    p.add_argument("--loss", choices=["mse", "ssim"], default="mse", help="perte de reconstruction")
    p.add_argument("--seed", type=int, default=config.RANDOM_SEED, help="graine")
    p.add_argument("--no-mlflow", action="store_true", help="ne pas journaliser dans MLflow")
    p.add_argument("--no-carbon", action="store_true", help="ne pas mesurer avec CodeCarbon")
    p.add_argument("--data-dir", type=Path, default=None, help="dossier MVTec AD (par défaut data/mvtec)")
    p.add_argument("--out-dir", type=Path, default=None, help="dossier de sortie (par défaut reports/ et models/)")
    args = p.parse_args(argv)
    for name in ("epochs", "img_size", "batch_size"):
        if getattr(args, name) < 1:
            p.error(f"--{name.replace('_', '-')} doit valoir au moins 1")
    return args


def step(n: int, text: str) -> None:
    print(f"[{n}/7] {text}", flush=True)


def main(argv=None) -> dict:
    args = parse_args(argv)
    config.set_seed(args.seed)

    step(0, "prérequis")
    checks = train.prerequisites(args.category, args.data_dir)
    checks.append({"prérequis": "pipeline de bout en bout réécrit (B6-10)", "ok": PIPELINE_READY,
                   "détail": "fait" if PIPELINE_READY else "les briques sont prêtes ; enchaînement réécrit en B6-10"})
    for c in checks:
        print(f"      [{'OK' if c['ok'] else '--'}] {c['prérequis']} : {c['détail']}")
    if not all(c["ok"] for c in checks):
        missing = [c["prérequis"] for c in checks if not c["ok"]]
        print("\nPipeline DL non exécutable pour l'instant : la partie 2 de B6 (auto-encodeur) n'est pas faite.\n"
              "Il manque : " + " ; ".join(missing) + ".")
        sys.exit(MISSING_PREREQUISITES)

    # ---- à partir d'ici, exécuté quand B6 sera fait (même ordre que la consigne, étape 13)
    from indusense.maintenance import carbon
    from indusense.maintenance import train as mtrain

    root = dataset.category_dir(args.category, args.data_dir)
    reports = (args.out_dir / "reports") if args.out_dir else config.VISION_REPORTS_DIR / args.category
    model_dir = (args.out_dir / "model") if args.out_dir else config.VISION_MODELS_DIR / args.category
    reports.mkdir(parents=True, exist_ok=True)
    on = not args.no_carbon

    step(1, "inventaire MVTec, split et normalisation")
    inv = dataset.inventory(root)
    chk = dataset.inventory_checks(inv)
    if not chk["ok"].all():
        print(chk.to_string(index=False))
        sys.exit("NO-GO : données MVTec incomplètes")
    parts = dataset.split(inv, args.seed)
    images = {k: dataset.load_images(root, v, args.img_size) for k, v in parts.items()}

    step(2, "augmentation (train seulement)")
    augmenter = augment.make_augmenter(args.img_size, args.seed)

    step(3, "construction de l'auto-encodeur")
    ae = model.make_autoencoder(args.img_size, loss=args.loss)

    step(4, "entraînement (CodeCarbon" + (", MLflow)" if not args.no_mlflow else ")"))
    history, measure = carbon.measure("entraînement", train.fit, ae, (images["train"], augmenter), images["valid"],
                                      args.epochs, args.batch_size, args.seed, output_dir=reports, enabled=on)

    step(5, "score, seuil (saines de validation) et AUROC (test, lu une fois)")
    maps = {k: anomaly.error_map(images[k], train.reconstruct(ae, images[k])) for k in ("valid", "test")}
    threshold = anomaly.choose_threshold(anomaly.image_scores(maps["valid"]))
    result = anomaly.evaluate(anomaly.image_scores(maps["test"]), parts["test"]["label"].to_numpy(), threshold)

    step(6, "heatmaps")
    heatmaps = [anomaly.heatmap(m) for m in maps["test"]]

    step(7, "sauvegarde et MLflow")
    card = {"category": args.category, "epochs": args.epochs, "img_size": args.img_size, "loss": args.loss,
            "seed": args.seed, "threshold": threshold, "metrics": result}
    saved = train.save(ae, model_dir, card)
    if not args.no_mlflow:
        mtrain.mlflow_setup(experiment=train.VISION_EXPERIMENT)
    return {"résultat": result, "mesure": measure, "historique": history, "heatmaps": len(heatmaps), "modèle": saved}


if __name__ == "__main__":
    main()
