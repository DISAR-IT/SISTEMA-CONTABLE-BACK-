"""create ice_items table

Revision ID: 015
Revises: 014
Create Date: 2025-09-11 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '015'
down_revision = '014'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'ice_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('description', sa.String(length=255), nullable=False),
        sa.Column('rate_type', sa.Enum('specific','ad_valorem', name='ratetype'), nullable=False),
        sa.Column('rate_value', sa.Numeric(12, 4), nullable=False),
        sa.Column('effective_year', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_ice_items_id', 'ice_items', ['id'])
    op.create_index('ix_ice_items_code', 'ice_items', ['code'])

    # Opcional: índice único por (code, effective_year)
    op.create_unique_constraint('uq_ice_items_code_year', 'ice_items', ['code', 'effective_year'])


def downgrade():
    op.drop_constraint('uq_ice_items_code_year', 'ice_items', type_='unique')
    op.drop_index('ix_ice_items_code', table_name='ice_items')
    op.drop_index('ix_ice_items_id', table_name='ice_items')
    op.drop_table('ice_items')


