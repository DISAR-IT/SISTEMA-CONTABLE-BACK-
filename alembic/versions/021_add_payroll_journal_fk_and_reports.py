"""add payroll journal fk

Revision ID: 021_add_payroll_journal_fk_and_reports
Revises: 020_add_treasury_payroll_fixed_assets
Create Date: 2025-10-15 00:20:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = '021_add_payroll_journal_fk_and_reports'
down_revision = '020_add_treasury_payroll_fixed_assets'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('payrolls', sa.Column('journal_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_payrolls_journal_id', 'payrolls', 'journal_entries', ['journal_id'], ['id'])


def downgrade():
    op.drop_constraint('fk_payrolls_journal_id', 'payrolls', type_='foreignkey')
    op.drop_column('payrolls', 'journal_id')


