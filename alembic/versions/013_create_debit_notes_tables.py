"""create debit_notes and debit_note_reason tables

Revision ID: 013
Revises: 012
Create Date: 2025-09-08 00:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '013'
down_revision = '012'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'debit_notes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('invoice_id', sa.Integer(), nullable=False),
        sa.Column('invoice_number', sa.String(length=20), nullable=False),
        sa.Column('client_id', sa.Integer(), nullable=False),
        sa.Column('created_by_user_id', sa.Integer(), nullable=False),
        sa.Column('establishment_id', sa.Integer(), nullable=False),
        sa.Column('access_code', sa.String(length=64), nullable=True),
        sa.Column('no_authorization', sa.String(length=60), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('type_emission_invoice', sa.String(length=20), nullable=False),
        sa.Column('issue_date', sa.Date(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('payment_date', sa.Date(), nullable=True),
        sa.Column('subtotal_15', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_5', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_0', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_objeto', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('subtotal_exento', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('iva_amount_15', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('iva_amount_5', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('ice_amount', sa.String(length=50), nullable=False, server_default='0'),
        sa.Column('irbpnr_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('discount_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('total_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('status', sa.Enum('draft','sent','paid','overdue','cancelled', name='invoicestatus'), nullable=False, server_default='draft'),
        sa.Column('payment_method', sa.Enum('cash','transfer','card','check', name='paymentmethod'), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('terms_conditions', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_debit_notes_id', 'debit_notes', ['id'])
    op.create_index('ix_debit_notes_invoice_number', 'debit_notes', ['invoice_number'])
    op.create_index('ix_debit_notes_access_code', 'debit_notes', ['access_code'])

    op.create_check_constraint(
        constraint_name='ck_debit_notes_type_emission_invoice_allowed',
        table_name='debit_notes',
        condition="type_emission_invoice IN ('fisico','electronico')"
    )

    op.create_foreign_key(None, 'debit_notes', 'companies', ['company_id'], ['id'])
    op.create_foreign_key(None, 'debit_notes', 'invoices', ['invoice_id'], ['id'])
    op.create_foreign_key(None, 'debit_notes', 'clients', ['client_id'], ['id'])
    op.create_foreign_key(None, 'debit_notes', 'users', ['created_by_user_id'], ['id'])
    op.create_foreign_key(None, 'debit_notes', 'establishments', ['establishment_id'], ['id'])

    op.create_table(
        'debit_note_reason',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('debit_note_id', sa.Integer(), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=False),
        sa.Column('quantity', sa.Numeric(10, 2), nullable=False),
        sa.Column('unit_price', sa.Numeric(10, 2), nullable=False),
        sa.Column('discount_percentage', sa.Numeric(5, 2), nullable=False, server_default='0'),
        sa.Column('subtotal', sa.Numeric(12, 2), nullable=False),
        sa.Column('iva_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('ice_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('irbpnr_amount', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('total_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_debit_note_reason_id', 'debit_note_reason', ['id'])
    op.create_foreign_key(None, 'debit_note_reason', 'debit_notes', ['debit_note_id'], ['id'])


def downgrade():
    op.drop_table('debit_note_reason')
    op.drop_constraint('ck_debit_notes_type_emission_invoice_allowed', 'debit_notes', type_='check')
    op.drop_index('ix_debit_notes_access_code', table_name='debit_notes')
    op.drop_index('ix_debit_notes_invoice_number', table_name='debit_notes')
    op.drop_index('ix_debit_notes_id', table_name='debit_notes')
    op.drop_table('debit_notes')


