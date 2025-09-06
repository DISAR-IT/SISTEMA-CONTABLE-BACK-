"""add no_authorization to invoices

Revision ID: 010
Revises: 009
Create Date: 2025-09-06 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '010'
down_revision = '009'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('invoices', sa.Column('no_authorization', sa.String(length=60), nullable=True))


def downgrade():
    op.drop_column('invoices', 'no_authorization')



