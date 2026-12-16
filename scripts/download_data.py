"""Téléchargement des jeux de données externes du projet (B6-1).

    uv run python scripts/download_data.py --mvtec              # MVTec AD, catégorie metal_nut
    uv run python scripts/download_data.py --mvtec --check      # vérifie seulement (aucun accès réseau)

MVTec AD est récupéré depuis le miroir Hugging Face `config.MVTEC_HF_REPO`, à la révision figée
`config.MVTEC_HF_REVISION` : la même commande redonne les mêmes fichiers. Le manifeste md5
(`data/manifests/mvtec_<catégorie>.csv`, dans Git) sert de référence :

- fichiers déjà présents et conformes au manifeste → rien n'est téléchargé (idempotence, aucun accès réseau) ;
- sinon téléchargement, puis comparaison au manifeste ; s'il n'existe pas encore (premier téléchargement), il est créé.

Licence MVTec AD : CC BY-NC-SA 4.0 (usage non commercial, citation obligatoire), voir `docs/b6_deep_learning/DONNEES_MVTEC.md`.
Les images restent hors de Git (`data/mvtec/`, suivi par DVC).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from indusense import config
from indusense.vision import dataset


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Téléchargement des données externes (MVTec AD).",
                                formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument("--mvtec", action="store_true", help="télécharger MVTec AD (une catégorie)")
    p.add_argument("--category", default=config.MVTEC_CATEGORY, help="catégorie MVTec AD")
    p.add_argument("--revision", default=config.MVTEC_HF_REVISION, help="révision (commit) du miroir Hugging Face")
    p.add_argument("--data-dir", type=Path, default=config.MVTEC_DIR, help="dossier de destination")
    p.add_argument("--check", action="store_true", help="vérifier les fichiers présents sans télécharger")
    args = p.parse_args(argv)
    if not args.mvtec:
        p.error("préciser le jeu de données à télécharger (--mvtec)")
    return args


def report(v: dict) -> None:
    print(f"      attendus {v['attendus']} | présents {v['présents']} | manquants {len(v['manquants'])} | "
          f"en trop {len(v['en trop'])} | modifiés {len(v['modifiés'])}")
    for k in ("manquants", "en trop", "modifiés"):
        if v[k]:
            print(f"      {k} : {v[k][:5]}{' …' if len(v[k]) > 5 else ''}")


def main(argv=None) -> int:
    args = parse_args(argv)
    root = Path(args.data_dir) / args.category
    mf = dataset.manifest_file(args.category)
    expected = pd.read_csv(mf) if mf.exists() else None
    print(f"MVTec AD « {args.category} » → {root}\n  miroir {config.MVTEC_HF_REPO} @ {args.revision[:12]}")

    if expected is not None:
        v = dataset.verify(root, expected)
        if v["ok"]:
            print("  déjà présent et conforme au manifeste : rien à télécharger")
            report(v)
            return 0
        if args.check:
            print("  NON conforme au manifeste")
            report(v)
            return 1
    elif args.check:
        print("  pas de manifeste : rien à vérifier (lancer d'abord sans --check)")
        return 1

    print("  téléchargement…", flush=True)
    dataset.download(args.category, args.revision, args.data_dir)
    if expected is None:
        m = dataset.build_manifest(root)
        mf.parent.mkdir(parents=True, exist_ok=True)
        m.to_csv(mf, index=False)
        print(f"  manifeste créé : {mf.relative_to(config.PROJECT_ROOT).as_posix()} ({len(m)} images, "
              f"{m['octets'].sum() / 1e6:.1f} Mo)")
        return 0
    v = dataset.verify(root, expected)
    report(v)
    if not v["ok"]:
        print("  ÉCHEC : les fichiers téléchargés ne correspondent pas au manifeste")
        return 1
    print("  conforme au manifeste")
    return 0


if __name__ == "__main__":
    sys.exit(main())
