"""add apply_sell and apply_get fields to payment_forms

Revision ID: 050_add_apply_sell_apply_get_to_payment_forms
Revises: 049_create_payment_form_sri_table
Create Date: 2025-01-27
"""

from alembic import op
import sqlalchemy as sa


revision = '050_add_apply_sell_apply_get_to_payment_forms'
down_revision = '049_create_payment_form_sri_table'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar campos apply_sell y apply_get a payment_forms
    op.add_column('payment_forms', sa.Column('apply_sell', sa.Boolean(), nullable=False, server_default='true'))
    op.add_column('payment_forms', sa.Column('apply_get', sa.Boolean(), nullable=False, server_default='true'))


def downgrade():
    # Remover campos apply_sell y apply_get de payment_forms
    op.drop_column('payment_forms', 'apply_get')
    op.drop_column('payment_forms', 'apply_sell')


