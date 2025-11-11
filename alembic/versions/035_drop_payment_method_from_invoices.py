"""drop payment_method from invoices

Revision ID: 035_drop_payment_method_from_invoices
Revises: 034_create_payment_forms_and_add_fk_to_invoices
Create Date: 2025-11-11
"""

from alembic import op


revision = '035_drop_payment_method_from_invoices'
down_revision = '034_create_payment_forms_and_add_fk_to_invoices'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('invoices') as batch_op:
        # Solo eliminar la columna; no eliminar el tipo ENUM porque lo usan otros módulos
        batch_op.drop_column('payment_method')


def downgrade():
    # Restaurar la columna como ENUM existente 'paymentmethod' para compatibilidad si se revierte
    from sqlalchemy import Enum
    import sqlalchemy as sa
    with op.batch_alter_table('invoices') as batch_op:
        batch_op.add_column(sa.Column('payment_method', sa.Enum(name='paymentmethod'), nullable=True))


