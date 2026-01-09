"""add persona_natural to sellertype enum

Revision ID: 030_add_persona_natural_to_sellertype
Revises: 029_create_sellers_and_add_to_invoices
Create Date: 2025-11-11
"""

from alembic import op


revision = '030_add_persona_natural_to_sellertype'
down_revision = '029_create_sellers_and_add_to_invoices'
branch_labels = None
depends_on = None


def upgrade():
    # Add enum value if it doesn't exist (PostgreSQL)
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname = 'sellertype'
                  AND e.enumlabel = 'persona_natural'
            ) THEN
                ALTER TYPE sellertype ADD VALUE 'persona_natural';
            END IF;
        END
        $$;
        """
    )


def downgrade():
    # Downgrade of enum removals is not trivial; no-op
    pass






