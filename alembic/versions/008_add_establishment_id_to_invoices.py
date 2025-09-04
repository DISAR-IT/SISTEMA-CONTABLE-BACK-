"""add establishment_id to invoices

Revision ID: 008
Revises: 007
Create Date: 2025-08-21 22:50:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '008'
down_revision = '007'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('invoices', sa.Column('establishment_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_invoices_establishment_id', 'invoices', 'establishments', ['establishment_id'], ['id'],
        ondelete='SET NULL'
    )


def downgrade():
    op.drop_constraint('fk_invoices_establishment_id', 'invoices', type_='foreignkey')
    op.drop_column('invoices', 'establishment_id')


