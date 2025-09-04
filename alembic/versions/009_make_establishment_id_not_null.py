"""make establishment_id not null

Revision ID: 009
Revises: 008
Create Date: 2025-08-21 22:55:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '009'
down_revision = '008'
branch_labels = None
depends_on = None


def upgrade():
    # Asegurar valores existentes nulos -> setear 0 o lanzar error; aquí imponemos NOT NULL asumiendo ya poblado
    op.alter_column('invoices', 'establishment_id', existing_type=sa.Integer(), nullable=False)


def downgrade():
    op.alter_column('invoices', 'establishment_id', existing_type=sa.Integer(), nullable=True)


