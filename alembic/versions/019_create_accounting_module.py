"""create accounting module

Revision ID: 019_create_accounting_module
Revises: 018_add_ice_item_id_to_debit_note_reason
Create Date: 2025-10-15 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '019_create_accounting_module'
down_revision = '018_add_ice_item_id_to_debit_note_reason'
branch_labels = None
depends_on = None


def upgrade():
    # Accounts
    op.create_table(
        'accounts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('type', sa.Enum('ASSET', 'LIABILITY', 'EQUITY', 'INCOME', 'EXPENSE', name='accounttype'), nullable=False),
        sa.Column('parent_id', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['parent_id'], ['accounts.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_accounts_id'), 'accounts', ['id'], unique=False)
    op.create_index(op.f('ix_accounts_code'), 'accounts', ['code'], unique=False)
    op.create_unique_constraint('uq_accounts_company_code', 'accounts', ['company_id', 'code'])

    # Journal Entries
    op.create_table(
        'journal_entries',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('reference_id', sa.Integer(), nullable=True),
        sa.Column('origin', sa.Enum('SALE', 'PURCHASE', 'RETENTION', 'PAYROLL', 'MANUAL', name='journalorigin'), nullable=False, server_default='MANUAL'),
        sa.Column('total_debit', sa.Numeric(14, 2), nullable=False, server_default='0'),
        sa.Column('total_credit', sa.Numeric(14, 2), nullable=False, server_default='0'),
        sa.Column('created_by', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_journal_entries_id'), 'journal_entries', ['id'], unique=False)

    # Journal Lines
    op.create_table(
        'journal_lines',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('journal_id', sa.Integer(), nullable=False),
        sa.Column('account_id', sa.Integer(), nullable=False),
        sa.Column('description', sa.String(length=255), nullable=True),
        sa.Column('debit', sa.Numeric(14, 2), nullable=False, server_default='0'),
        sa.Column('credit', sa.Numeric(14, 2), nullable=False, server_default='0'),
        sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
        sa.ForeignKeyConstraint(['journal_id'], ['journal_entries.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_journal_lines_id'), 'journal_lines', ['id'], unique=False)

    # Taxes
    op.create_table(
        'taxes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('type', sa.Enum('IVA', 'ICE', 'IR', name='taxtype'), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_unique_constraint('uq_taxes_company_code', 'taxes', ['company_id', 'code'])

    # Retentions
    op.create_table(
        'retentions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('company_id', sa.Integer(), nullable=False),
        sa.Column('type', sa.Enum('IVA', 'RENTA', name='retentiontype'), nullable=False),
        sa.Column('base_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('percentage', sa.Numeric(5, 2), nullable=False),
        sa.Column('retained_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('authorization_number', sa.String(length=60), nullable=True),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('journal_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['company_id'], ['companies.id'], ),
        sa.ForeignKeyConstraint(['journal_id'], ['journal_entries.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_retentions_id'), 'retentions', ['id'], unique=False)

    # Add journal_id FKs to documents
    op.add_column('invoices', sa.Column('journal_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_invoices_journal_id', 'invoices', 'journal_entries', ['journal_id'], ['id'])

    op.add_column('credit_notes', sa.Column('journal_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_credit_notes_journal_id', 'credit_notes', 'journal_entries', ['journal_id'], ['id'])

    op.add_column('debit_notes', sa.Column('journal_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_debit_notes_journal_id', 'debit_notes', 'journal_entries', ['journal_id'], ['id'])


def downgrade():
    # Drop FKs from documents first
    op.drop_constraint('fk_debit_notes_journal_id', 'debit_notes', type_='foreignkey')
    op.drop_column('debit_notes', 'journal_id')

    op.drop_constraint('fk_credit_notes_journal_id', 'credit_notes', type_='foreignkey')
    op.drop_column('credit_notes', 'journal_id')

    op.drop_constraint('fk_invoices_journal_id', 'invoices', type_='foreignkey')
    op.drop_column('invoices', 'journal_id')

    op.drop_table('retentions')
    op.execute('DROP TYPE IF EXISTS retentiontype')

    op.drop_table('taxes')
    op.execute('DROP TYPE IF EXISTS taxtype')

    op.drop_table('journal_lines')
    op.drop_table('journal_entries')
    op.execute('DROP TYPE IF EXISTS journalorigin')

    op.drop_table('accounts')
    op.execute('DROP TYPE IF EXISTS accounttype')


