"""alter banks.type enum to varchar

Revision ID: 040_alter_banks_type_to_varchar
Revises: 039_update_banktype_add_spanish_values
Create Date: 2025-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '040_alter_banks_type_to_varchar'
down_revision = '039_update_banktype_add_spanish_values'
branch_labels = None
depends_on = None


def upgrade():
    # Convert enum to text/varchar
    op.execute("ALTER TABLE banks ALTER COLUMN type TYPE VARCHAR(20) USING type::text;")
    # Optionally drop the enum type if no longer used
    op.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM pg_type t
            JOIN pg_depend d ON d.refobjid = t.oid
            WHERE t.typname = 'banktype'
        ) THEN
            DROP TYPE IF EXISTS banktype;
        END IF;
    END$$;
    """)


def downgrade():
    # Recreate enum and cast back (best-effort, values may not match)
    op.execute("CREATE TYPE banktype AS ENUM ('banco','cooperativa','otros');")
    op.execute("ALTER TABLE banks ALTER COLUMN type TYPE banktype USING type::banktype;")


