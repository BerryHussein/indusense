"""Connexion à la base PostgreSQL du projet (conteneur Docker de `../tools`).

Les paramètres sont lus dans les variables d'environnement, chargées dans cet ordre (la première valeur gagne) :

1. variables déjà présentes dans l'environnement ;
2. `.env` à la racine du projet (non versionné, optionnel) ;
3. le fichier d'infrastructure `../tools/dock.env` (chemin modifiable via `INDUSENSE_TOOLS_ENV`).

Variables utilisées : `DATABASE_URL` (prioritaire) ou `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`.
Aucun identifiant n'est écrit dans le code.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TOOLS_ENV = PROJECT_ROOT.parent / "tools" / "dock.env"
SCHEMAS = ("bronze", "silver", "gold")


def load_settings() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(Path(os.getenv("INDUSENSE_TOOLS_ENV", DEFAULT_TOOLS_ENV)), override=False)


def database_url() -> URL | str:
    load_settings()
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("DB_USER", "indusense_user"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "indusense_db"),
    )


def get_engine(**kwargs) -> Engine:
    return create_engine(database_url(), pool_pre_ping=True, **kwargs)


def create_schemas(engine: Engine | None = None) -> list[str]:
    """Crée les schémas bronze / silver / gold s'ils n'existent pas (rejouable). Retourne les schémas présents."""
    engine = engine or get_engine()
    with engine.begin() as conn:
        for schema in SCHEMAS:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        rows = conn.execute(
            text("SELECT schema_name FROM information_schema.schemata WHERE schema_name = ANY(:s) ORDER BY 1"),
            {"s": list(SCHEMAS)},
        )
        return [r[0] for r in rows]


def main() -> None:
    engine = get_engine()
    with engine.connect() as conn:
        version = conn.execute(text("SELECT version()")).scalar_one()
    print(f"Connexion OK : {engine.url.render_as_string(hide_password=True)}")
    print(version)
    print("Schémas :", ", ".join(create_schemas(engine)))


if __name__ == "__main__":
    main()
