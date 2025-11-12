"""add spanish values to banktype enum

Revision ID: 039_update_banktype_add_spanish_values
Revises: 038_add_bank_interbanks_and_adjust_columns
Create Date: 2025-11-12
"""

from alembic import op


revision = '039_update_banktype_add_spanish_values'
down_revision = '038_add_bank_interbanks_and_adjust_columns'
branch_labels = None
depends_on = None


def upgrade():
    # Add spanish enum values if not exist (safe for existing DBs with english values)
    op.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_enum WHERE enumlabel = 'banco' AND enumtypid = 'banktype'::regtype) THEN
            ALTER TYPE banktype ADD VALUE 'banco';
        END IF;
    END$$;
    """)
    op.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_enum WHERE enumlabel = 'cooperativa' AND enumtypid = 'banktype'::regtype) THEN
            ALTER TYPE banktype ADD VALUE 'cooperativa';
        END IF;
    END$$;
    """)
    op.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_enum WHERE enumlabel = 'otros' AND enumtypid = 'banktype'::regtype) THEN
            ALTER TYPE banktype ADD VALUE 'otros';
        END IF;
    END$$;
    """)


def downgrade():
    # No easy/safe way to remove enum values; leave as is
    pass


