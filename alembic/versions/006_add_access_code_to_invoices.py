"""add access_code to invoices

Revision ID: 006
Revises: 005
Create Date: 2025-08-21 22:40:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '006'
down_revision = '005'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('invoices', sa.Column('access_code', sa.String(length=64), nullable=True))
    op.create_index('ix_invoices_access_code', 'invoices', ['access_code'], unique=True)


def downgrade():
    op.drop_index('ix_invoices_access_code', table_name='invoices')
    op.drop_column('invoices', 'access_code')


