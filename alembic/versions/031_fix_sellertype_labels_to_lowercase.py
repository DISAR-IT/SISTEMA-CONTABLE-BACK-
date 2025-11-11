"""fix sellertype enum labels to lowercase

Revision ID: 031_fix_sellertype_labels_to_lowercase
Revises: 030_add_persona_natural_to_sellertype
Create Date: 2025-11-11
"""

from alembic import op


revision = '031_fix_sellertype_labels_to_lowercase'
down_revision = '030_add_persona_natural_to_sellertype'
branch_labels = None
depends_on = None


def upgrade():
    # Renombrar valores del enum sellertype a minúsculas si existen en mayúsculas
    op.execute(
        """
        DO $$
        BEGIN
            -- PERSONA_NATURAL -> persona_natural
            IF EXISTS (
                SELECT 1
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname = 'sellertype'
                  AND e.enumlabel = 'PERSONA_NATURAL'
            ) AND NOT EXISTS (
                SELECT 1
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname = 'sellertype'
                  AND e.enumlabel = 'persona_natural'
            ) THEN
                ALTER TYPE sellertype RENAME VALUE 'PERSONA_NATURAL' TO 'persona_natural';
            END IF;
            
            -- PERSONA_JURIDICA -> persona_juridica
            IF EXISTS (
                SELECT 1
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname = 'sellertype'
                  AND e.enumlabel = 'PERSONA_JURIDICA'
            ) AND NOT EXISTS (
                SELECT 1
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname = 'sellertype'
                  AND e.enumlabel = 'persona_juridica'
            ) THEN
                ALTER TYPE sellertype RENAME VALUE 'PERSONA_JURIDICA' TO 'persona_juridica';
            END IF;
        END
        $$;
        """
    )


def downgrade():
    # No hay fácil reversión segura; no-op
    pass


