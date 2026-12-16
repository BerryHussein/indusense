"""Génère la model card de `model-v2` au format Hugging Face (B8).

    uv run python scripts/build_model_card.py            # écrit docs/b8_modelcard/MODEL_CARD_MODEL_V2.md
    uv run python scripts/build_model_card.py --check    # vérifie que la fiche versionnée est à jour

Le script enchaîne les briques de `indusense.modelcard` : collecte des sources versionnées, remplissage du
template local de huggingface_hub, écriture. Aucune sortie réseau, aucune modification de `models/` (DVC).
Idempotent : une relance redonne la même fiche, octet pour octet.
"""

from __future__ import annotations

import argparse
import sys

from indusense import modelcard as mc


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Model card de model-v2 (template Hugging Face).")
    p.add_argument("--check", action="store_true",
                   help="ne rien écrire ; code de sortie 1 si la fiche versionnée diffère de la fiche régénérée")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    text = str(mc.build_card())
    if args.check:
        current = mc.CARD_FILE.read_text(encoding="utf-8") if mc.CARD_FILE.exists() else ""
        if current != text:
            print(f"{mc.CARD_FILE.relative_to(mc.config.PROJECT_ROOT)} n'est pas à jour : relancer sans --check")
            return 1
        print("fiche à jour")
        return 0
    path = mc.write_card(text)
    missing = mc.missing_sections(text)
    print(f"écrit : {path.relative_to(mc.config.PROJECT_ROOT)} ({len(text)} caractères)")
    print(f"champs encore vides ({len(missing)}) : {', '.join(missing) if missing else 'aucun'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
