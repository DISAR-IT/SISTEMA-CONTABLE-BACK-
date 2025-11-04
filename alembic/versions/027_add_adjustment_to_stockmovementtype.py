"""add ADJUSTMENT to stockmovementtype enum

Revision ID: 027_add_adjustment_to_stock_movement_type
Revises: 026_create_rbac
Create Date: 2025-11-04

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '027_add_adjustment_to_stock_movement_type'
down_revision = '026_create_rbac'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Añadir valor 'ADJUSTMENT' al enum de PostgreSQL stockmovementtype si no existe
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname = 'stockmovementtype'
                  AND e.enumlabel = 'ADJUSTMENT'
            ) THEN
                ALTER TYPE stockmovementtype ADD VALUE 'ADJUSTMENT';
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    # No es trivial eliminar un valor de enum en PostgreSQL; no-op
    pass


