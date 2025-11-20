"""add type_gestion and operation columns to banks table

Revision ID: 046_add_type_gestion_and_operation_to_banks
Revises: 045_alter_client_bank_account_type_to_string
Create Date: 2025-01-27
"""

from alembic import op
import sqlalchemy as sa


revision = '046_add_type_gestion_and_operation_to_banks'
down_revision = '045_alter_client_bank_account_type_to_string'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('banks', sa.Column('type_gestion', sa.String(length=50), nullable=False, server_default=''))
    op.add_column('banks', sa.Column('operation', sa.String(length=50), nullable=False, server_default=''))


def downgrade():
    op.drop_column('banks', 'operation')
    op.drop_column('banks', 'type_gestion')

