"""Deployment bootstrap: apply migrations, then seed only if the database is empty."""
from __future__ import annotations

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from app.core.config import BASE_DIR
from app.db.session import SessionLocal, engine
from app.scripts.seed import ensure_seeded, restore_missing_documents


def main() -> None:
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BASE_DIR / "alembic"))
    tables = set(inspect(engine).get_table_names())
    current_revision = None
    if "alembic_version" in tables:
        with engine.connect() as connection:
            current_revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    if current_revision is None and "users" in tables:
        # A database created before Alembic was wired in (or left half-migrated):
        # the schema already exists, so adopt it at head instead of recreating tables.
        command.stamp(config, "head")
    else:
        command.upgrade(config, "head")
    with SessionLocal() as db:
        seeded = ensure_seeded(db)
        restored = restore_missing_documents(db)
    print("Database is ready." + (" Demo data seeded." if seeded else ""))
    if restored:
        print(f"Restored {restored} generated document file(s) lost with the deployment disk.")


if __name__ == "__main__":
    main()
