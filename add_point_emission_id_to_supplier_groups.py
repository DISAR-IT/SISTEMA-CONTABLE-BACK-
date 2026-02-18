"""
Migration: add_point_emission_id_to_supplier_groups

Adds the `point_emission_id` column to the existing `supplier_groups` table.

Run with:
    python3 add_point_emission_id_to_supplier_groups.py
"""

from sqlalchemy import create_engine, text
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set")

sync_url = DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://").replace(
    "postgresql+aiopg://", "postgresql://"
)

SQL = """
ALTER TABLE supplier_groups
    ADD COLUMN IF NOT EXISTS point_emission_id INTEGER REFERENCES establishments(id);
"""


def run_migration():
    engine = create_engine(sync_url, echo=True)
    with engine.begin() as conn:
        print("→ Adding point_emission_id to supplier_groups...")
        conn.execute(text(SQL))
    engine.dispose()
    print("✓ Migration completed successfully.")


if __name__ == "__main__":
    run_migration()
