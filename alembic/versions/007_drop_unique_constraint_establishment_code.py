"""drop unique constraint on establishments (company_id, code)

Revision ID: 007
Revises: 006
Create Date: 2025-08-21 22:45:00.000000

"""
from alembic import op


revision = '007'
down_revision = '006'
branch_labels = None
depends_on = None


def upgrade():
    try:
        op.drop_constraint('uq_establishments_company_code', 'establishments', type_='unique')
    except Exception:
        # Si no existe, no hacer nada
        pass


def downgrade():
    try:
        op.create_unique_constraint('uq_establishments_company_code', 'establishments', ['company_id', 'code'])
    except Exception:
        pass


