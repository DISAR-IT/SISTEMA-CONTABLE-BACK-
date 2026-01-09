"""add fecha_nacimiento to clients and observaciones to client_bank_accounts

Revision ID: 044_add_fecha_nacimiento_and_observaciones
Revises: 043_create_credit_types_and_add_fk
Create Date: 2025-11-13
"""

from alembic import op
import sqlalchemy as sa


revision = '044_add_fecha_nacimiento_and_observaciones'
down_revision = '043_create_credit_types_and_add_fk'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('clients', sa.Column('fecha_nacimiento', sa.Date(), nullable=True))
    op.add_column('client_bank_accounts', sa.Column('observaciones', sa.Text(), nullable=True))


def downgrade():
    op.drop_column('client_bank_accounts', 'observaciones')
    op.drop_column('clients', 'fecha_nacimiento')


