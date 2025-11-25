"""create payment_form_sri table and add payment_form_sri_id to payment_forms

Revision ID: 049_create_payment_form_sri_table
Revises: 048_create_audit_logs_table
Create Date: 2025-01-27
"""

from alembic import op
import sqlalchemy as sa


revision = '049_create_payment_form_sri_table'
down_revision = '048_create_audit_logs_table'
branch_labels = None
depends_on = None


def upgrade():
    # Crear tabla payment_form_sri
    op.create_table(
        'payment_form_sri',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=30), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_payment_form_sri_id'), 'payment_form_sri', ['id'], unique=False)
    op.create_unique_constraint('uq_payment_form_sri_code', 'payment_form_sri', ['code'])
    
    # Agregar campo payment_form_sri_id a payment_forms
    op.add_column('payment_forms', sa.Column('payment_form_sri_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_payment_forms_payment_form_sri_id', 'payment_forms', 'payment_form_sri', ['payment_form_sri_id'], ['id'])


def downgrade():
    # Remover foreign key y columna de payment_forms
    op.drop_constraint('fk_payment_forms_payment_form_sri_id', 'payment_forms', type_='foreignkey')
    op.drop_column('payment_forms', 'payment_form_sri_id')
    
    # Remover tabla payment_form_sri
    op.drop_constraint('uq_payment_form_sri_code', 'payment_form_sri', type_='unique')
    op.drop_index(op.f('ix_payment_form_sri_id'), table_name='payment_form_sri')
    op.drop_table('payment_form_sri')


