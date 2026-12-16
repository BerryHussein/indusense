"""Pipeline DL de détection d'anomalies en une commande (B6-10 ; squelette posé en B7-7).

    prérequis → charger MVTec + normaliser + split → augmenter et entraîner (CodeCarbon, MLflow)
    → seuil sur les saines de validation → test (AUROC image / pixel, matrice de confusion, par défaut)
    → heatmaps → fiche et sorties

Symétrique de `scripts/run_maintenance_pipeline.py` : mêmes conventions (chemins dans `indusense.config`, argparse,
graine, MLflow local télémétrie coupée, CodeCarbon hors ligne, aucune logique dans le script : tout vient de
`indusense.vision`). Par défaut, il entraîne la combinaison retenue en B6-8 (`model.CHOSEN` : goulot A, perte SSIM,
carte MSE). Il est **idempotent** : relancé avec les mêmes options, il redonne le même modèle (même md5), les mêmes
scores, et remplace son run MLflow (expérience `indusense-vision-pipeline`).

    uv run python scripts/run_vision_pipeline.py                      # combinaison retenue, ~10 min sur processeur
    uv run python scripts/run_vision_pipeline.py --variant B --loss mse --map mse
    uv run python scripts/run_vision_pipeline.py --method patchcore   # PatchCore (B6-14), ~4 min, 224 px
    uv run python scripts/run_vision_pipeline.py --help

Rappel (B6-9) : l'auto-encodeur ne détecte pas les défauts réels de `metal_nut` (AUROC image 0,30) ; il sert à
reproduire le résultat, pas à trier des pièces. PatchCore (B6-13 : AUROC image 0,998) a besoin des poids du réseau
pré-entraîné dans `models/backbones/` (`dvc pull models/backbones`) ; le script ne télécharge rien.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from indusense import config
from indusense.vision import anomaly, dataset, figures, model, patchcore, train

MISSING_PREREQUISITES = 3
DEFAULT_VARIANT, DEFAULT_LOSS, DEFAULT_MAP = model.CHOSEN
METHODS = ("ae", "patchcore")


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Pipeline DL de détection d'anomalies (B6, auto-encodeur PyTorch).",
                                formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument("--category", default=config.MVTEC_CATEGORY, help="catégorie MVTec AD")
    p.add_argument("--method", choices=METHODS, default="ae",
                   help="ae : auto-encodeur (B6 partie 2) ; patchcore : banque de patchs pré-entraînés (B6-14)")
    p.add_argument("--variant", choices=list(model.VARIANTS), default=DEFAULT_VARIANT, help="goulot (A large, B étroit)")
    p.add_argument("--loss", choices=list(model.LOSSES), default=DEFAULT_LOSS, help="perte d'entraînement")
    p.add_argument("--map", choices=list(anomaly.MAP_KINDS), default=DEFAULT_MAP, help="carte d'erreur du score")
    p.add_argument("--epochs", type=int, default=config.EPOCHS, help="nombre d'époques")
    p.add_argument("--img-size", type=int, default=None,
                   help=f"côté des images en pixels, multiple de 8 (défaut : {config.IMG_SIZE} pour ae, "
                        f"{patchcore.IMG_SIZE} imposé pour patchcore)")
    p.add_argument("--coreset", type=float, default=patchcore.CORESET_SHARE,
                   help="patchcore : part des patchs gardés dans la banque")
    p.add_argument("--batch-size", type=int, default=config.BATCH_SIZE, help="taille des lots")
    p.add_argument("--seed", type=int, default=config.RANDOM_SEED, help="graine")
    p.add_argument("--no-mlflow", action="store_true", help="ne pas journaliser dans MLflow")
    p.add_argument("--no-carbon", action="store_true", help="ne pas mesurer avec CodeCarbon")
    p.add_argument("--data-dir", type=Path, default=None, help="dossier MVTec AD (par défaut data/mvtec)")
    p.add_argument("--out-dir", type=Path, default=None,
                   help="dossier de sortie (par défaut reports/vision/pipeline/ et models/vision/pipeline/)")
    args = p.parse_args(argv)
    if args.img_size is None:
        args.img_size = patchcore.IMG_SIZE if args.method == "patchcore" else config.IMG_SIZE
    if args.method == "patchcore" and args.img_size != patchcore.IMG_SIZE:
        p.error(f"--method patchcore : images de {patchcore.IMG_SIZE} px (décision B6-Q31)")
    if not 0 < args.coreset <= 1:
        p.error("--coreset doit être dans ]0, 1]")
    for name in ("epochs", "img_size", "batch_size"):
        if getattr(args, name) < 1:
            p.error(f"--{name.replace('_', '-')} doit valoir au moins 1")
    if args.img_size % 8:
        p.error("--img-size doit être un multiple de 8 (3 réductions de moitié)")
    return args


def step(n: int, text: str) -> None:
    print(f"[{n}/6] {text}", flush=True)


def _relative(path: Path) -> str:
    """Chemin relatif au projet quand c'est possible : aucun chemin local de la machine dans run.json."""
    try:
        return Path(path).resolve().relative_to(config.PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return Path(path).name


def main(argv=None) -> dict:
    args = parse_args(argv)
    config.set_seed(args.seed)
    pc = args.method == "patchcore"
    run = patchcore.run_name(share=args.coreset) if pc else train.run_name(args.variant, args.loss)
    label = run if pc else f"{run}-{args.map}"

    step(0, "prérequis")
    checks = train.prerequisites(args.category, args.data_dir)
    if pc:
        f = patchcore.backbone_file()
        checks.append({"prérequis": "poids du réseau pré-entraîné (PatchCore)", "ok": f.exists(),
                       "détail": _relative(f) if f.exists() else "absents : dvc pull models/backbones"})
    for c in checks:
        print(f"      [{'OK' if c['ok'] else '--'}] {c['prérequis']} : {c['détail']}")
    if not all(c["ok"] for c in checks):
        missing = [c["prérequis"] for c in checks if not c["ok"]]
        print("\nPipeline DL non exécutable : il manque " + " ; ".join(missing) + ".")
        sys.exit(MISSING_PREREQUISITES)

    out = Path(args.out_dir) if args.out_dir else None
    reports = (out / "reports" if out else config.VISION_REPORTS_DIR / "pipeline") / args.category / label
    models_dir = (out / "models") if out else config.VISION_MODELS_DIR / "pipeline"
    mlflow_root = out if out else None
    reports.mkdir(parents=True, exist_ok=True)

    step(1, "inventaire MVTec, chargement, normalisation, split (saines : train / validation ; test)")
    prep = dataset.prepare(args.category, args.data_dir, args.img_size, args.seed)
    checks = dataset.prepare_checks(prep)
    if not checks["ok"].all():
        print(checks.to_string(index=False))
        sys.exit("NO-GO : données MVTec incomplètes ou incohérentes")
    print(f"      {', '.join(f'{k} {len(v)}' for k, v in prep['images'].items())} images")

    if pc:
        step(2, f"banque {run} (réseau ImageNet figé, coreset {args.coreset:.0%} ; CodeCarbon"
                + (", MLflow)" if not args.no_mlflow else ")"))
        built = patchcore.build(prep, args.coreset, args.seed, use_mlflow=not args.no_mlflow,
                                use_carbon=not args.no_carbon, models_dir=models_dir, reports_dir=reports,
                                mlflow_root=mlflow_root, experiment=train.PIPELINE_EXPERIMENT)
        r = built["résultat"]
        print(f"      {r['patchs']} patchs → {r['banque']} gardés | {r['durée (s)']:.0f} s | md5 {r['md5 de la banque']}")
        step(3, "seuil sur les saines de validation et lecture du test (carte PatchCore)")
        ev = patchcore.evaluate_test(built["banque"], prep, built["réseau"])
        scores, maps, thr, recon = ev["scores"], ev["maps"], ev["threshold"], None
        model_file, model_md5, fmt = built["fichiers"]["bank"], r["md5 de la banque"], ".3f"
    else:
        step(2, f"entraînement {run} ({args.epochs} époques, augmentation à la volée ; CodeCarbon"
                + (", MLflow)" if not args.no_mlflow else ")"))
        trained = train.train_variant(args.variant, args.loss, prep, args.epochs, args.batch_size, args.seed,
                                      use_mlflow=not args.no_mlflow, use_carbon=not args.no_carbon,
                                      models_dir=models_dir, reports_dir=reports, mlflow_root=mlflow_root,
                                      experiment=train.PIPELINE_EXPERIMENT)
        r = trained["résultat"]
        print(f"      meilleure époque {r['meilleure époque']} | MSE validation {r['MSE validation']:.5f} | "
              f"{r['durée (s)']:.0f} s | md5 {r['md5 du modèle']}")
        step(3, f"seuil sur les saines de validation et lecture du test (carte {args.map})")
        ev = train.evaluate_test({run: trained["modèle"]}, prep, map_kinds=(args.map,))
        key = (run, args.map)
        scores, maps, thr = ev["scores"][key], ev["maps"][key], ev["thresholds"][key]
        recon = train.reconstruct(trained["modèle"], prep["images"]["test"])
        model_file, model_md5, fmt = trained["fichiers"]["model"], r["md5 du modèle"], ".4f"
    row = ev["table"].iloc[0]
    labels = prep["rows"]["test"]["label"].to_numpy()
    matrix = anomaly.confusion(scores, labels, thr)
    ev["table"].to_csv(reports / "test_tableau.csv", index=False)
    ev["by_type"].to_csv(reports / "test_par_type.csv", index=False)
    matrix.to_csv(reports / "test_confusion.csv")
    print(f"      AUROC image {row['AUROC image']:.3f} (IC 90 % {row['IC 90 % bas']:.3f} – {row['IC 90 % haut']:.3f}) | "
          f"AUROC pixel {row['AUROC pixel']:.3f} | détectés {row['défauts détectés']}/{row['défauts']} | "
          f"fausses alertes {row['fausses alertes']}/{row['saines']}")

    step(4, "heatmaps (image médiane de chaque classe)")
    import matplotlib

    matplotlib.use("Agg")
    rows_test = prep["rows"]["test"].reset_index(drop=True)
    picks, titles = [], []
    for cls in sorted(rows_test["classe"].unique()):
        idx = [i for i in range(len(rows_test)) if rows_test["classe"].iloc[i] == cls]
        i = sorted(idx, key=lambda j: scores[j])[len(idx) // 2]
        picks.append(i)
        titles.append(f"{cls} — score {scores[i]:{fmt}}")
    extra = {"map_title": "carte PatchCore", "bar_label": "distance à la banque saine"} if pc else {}
    fig = figures.heatmaps(prep["images"]["test"], recon, maps, prep["test_masks"], picks, titles, **extra)
    heat = figures.save(fig, "heatmaps_test.png", reports)

    step(5, "fiche du run")
    co2 = None if r["gCO2eq"] != r["gCO2eq"] else r["gCO2eq"]            # NaN (--no-carbon) → null en JSON
    if pc:
        head = {"run": run, "méthode": "patchcore", "réseau": patchcore.DEFAULT_BACKBONE, "coreset": args.coreset,
                "catégorie": args.category, "img_size": args.img_size, "graine": args.seed, "patchs": r["patchs"],
                "banque": r["banque"]}
    else:
        head = {"run": run, "carte": args.map, "catégorie": args.category, "époques": args.epochs,
                "img_size": args.img_size, "lots": args.batch_size, "graine": args.seed}
    summary = {**head, "md5 du modèle": model_md5, "modèle": _relative(model_file),
               "seuil (validation)": float(row["seuil (validation)"]),
               "AUROC image": float(row["AUROC image"]), "IC 90 %": [float(row["IC 90 % bas"]), float(row["IC 90 % haut"])],
               "AUROC pixel": float(row["AUROC pixel"]), "défauts détectés": int(row["défauts détectés"]),
               "défauts": int(row["défauts"]), "fausses alertes": int(row["fausses alertes"]),
               "saines": int(row["saines"])}
    if pc:
        summary.update({"durée de construction (s)": round(r["durée (s)"], 1), "gCO2eq": co2,
                        "réglages de l'article (B6-Q36)": args.coreset == patchcore.CORESET_SHARE})
    else:
        summary.update({"durée d'entraînement (s)": round(r["durée (s)"], 1), "gCO2eq": co2,
                        "retenu en B6-8": (args.variant, args.loss, args.map) == model.CHOSEN})
    (reports / "run.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n",
                                      encoding="utf-8")
    step(6, f"terminé : {reports.as_posix()}")
    return {"résumé": summary, "rapports": reports, "heatmaps": heat, "évaluation": ev}


if __name__ == "__main__":
    main()
