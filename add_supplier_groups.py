"""
Migration: add_supplier_groups

Creates the `supplier_groups` table and adds `group_id` column to `suppliers`.

Run with:
    python3 add_supplier_groups.py
"""

from sqlalchemy import create_engine, text
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set")

# Convert async URL to sync URL if needed (postgresql+asyncpg -> postgresql)
sync_url = DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://").replace(
    "postgresql+aiopg://", "postgresql://"
)


CREATE_SUPPLIER_GROUPS = """
CREATE TABLE IF NOT EXISTS supplier_groups (
    id                  SERIAL PRIMARY KEY,
    company_id          INTEGER NOT NULL REFERENCES companies(id),
    point_emission_id   INTEGER REFERENCES establishments(id),
    code                VARCHAR(50) NOT NULL,
    name                VARCHAR(255) NOT NULL,
    description         TEXT,
    account_id          INTEGER REFERENCES accounts(id),
    advance_account_id  INTEGER REFERENCES accounts(id),
    discount_account_id INTEGER REFERENCES accounts(id),
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_supplier_groups_id      ON supplier_groups(id);
CREATE INDEX IF NOT EXISTS ix_supplier_groups_code    ON supplier_groups(code);
"""

ADD_GROUP_ID_TO_SUPPLIERS = """
ALTER TABLE suppliers
    ADD COLUMN IF NOT EXISTS group_id INTEGER REFERENCES supplier_groups(id);
"""


def run_migration():
    engine = create_engine(sync_url, echo=True)
    with engine.begin() as conn:
        print("→ Creating supplier_groups table...")
        conn.execute(text(CREATE_SUPPLIER_GROUPS))

        print("→ Adding group_id column to suppliers...")
        conn.execute(text(ADD_GROUP_ID_TO_SUPPLIERS))

    engine.dispose()
    print("✓ Migration completed successfully.")


if __name__ == "__main__":
    run_migration()
