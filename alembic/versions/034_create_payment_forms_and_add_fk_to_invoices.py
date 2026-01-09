"""create payment_forms and add fk to invoices

Revision ID: 034_create_payment_forms_and_add_fk_to_invoices
Revises: 033_update_clients_add_multi_contacts_and_location
Create Date: 2025-11-11
"""

from alembic import op
import sqlalchemy as sa


revision = '034_create_payment_forms_and_add_fk_to_invoices'
down_revision = '033_update_clients_add_multi_contacts_and_location'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'payment_forms',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('code', sa.String(length=30), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('company_id', 'code', name='uq_payment_forms_company_code'),
    )
    op.create_index('ix_payment_forms_id', 'payment_forms', ['id'])
    op.create_index('ix_payment_forms_company_id', 'payment_forms', ['company_id'])
    
    with op.batch_alter_table('invoices') as batch_op:
        batch_op.add_column(sa.Column('payment_form_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(None, 'payment_forms', ['payment_form_id'], ['id'])
        batch_op.create_index('ix_invoices_payment_form_id', ['payment_form_id'], unique=False)


def downgrade():
    with op.batch_alter_table('invoices') as batch_op:
        batch_op.drop_index('ix_invoices_payment_form_id')
        batch_op.drop_constraint(None, type_='foreignkey')
        batch_op.drop_column('payment_form_id')
    op.drop_index('ix_payment_forms_company_id', table_name='payment_forms')
    op.drop_index('ix_payment_forms_id', table_name='payment_forms')
    op.drop_table('payment_forms')


