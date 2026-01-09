"""add code_sri column to accounts table

Revision ID: 047_add_code_sri_to_accounts
Revises: 046_add_type_gestion_and_operation_to_banks
Create Date: 2025-01-27
"""

from alembic import op
import sqlalchemy as sa


revision = '047_add_code_sri_to_accounts'
down_revision = '046_add_type_gestion_and_operation_to_banks'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('accounts', sa.Column('code_sri', sa.String(length=50), nullable=True))


def downgrade():
    op.drop_column('accounts', 'code_sri')

