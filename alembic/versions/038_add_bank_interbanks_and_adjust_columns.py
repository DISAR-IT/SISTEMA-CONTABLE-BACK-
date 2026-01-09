"""add bank_interbanks and adjust columns

Revision ID: 038_add_bank_interbanks_and_adjust_columns
Revises: 037_create_client_bank_accounts_table
Create Date: 2025-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '038_add_bank_interbanks_and_adjust_columns'
down_revision = '037_create_client_bank_accounts_table'
branch_labels = None
depends_on = None


def upgrade():
    # 1) Drop unique index on banks.bce_code (if exists) and column
    try:
        op.drop_index('ix_banks_bce_code', table_name='banks')
    except Exception:
        pass
    with op.batch_alter_table('banks') as batch_op:
        try:
            batch_op.drop_column('bce_code')
        except Exception:
            pass

    # 2) Create bank_interbanks table
    op.create_table(
        'bank_interbanks',
        sa.Column('id', sa.String(length=36), primary_key=True, index=True, nullable=False),
        sa.Column('bank_id', sa.String(length=36), sa.ForeignKey('banks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('interbank_id', sa.String(length=36), sa.ForeignKey('banks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('bce_code', sa.String(length=10), nullable=False),
        sa.Column('relation_type', sa.String(length=50), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('bank_id', 'interbank_id', name='uq_bank_interbank_pair')
    )
    op.create_index('ix_bank_interbanks_id', 'bank_interbanks', ['id'], unique=False)
    op.create_index('ix_bank_interbanks_bank_id', 'bank_interbanks', ['bank_id'], unique=False)
    op.create_index('ix_bank_interbanks_interbank_id', 'bank_interbanks', ['interbank_id'], unique=False)
    op.create_index('ix_bank_interbanks_bce_code', 'bank_interbanks', ['bce_code'], unique=False)

    # 3) Add nullable bank_interbank_id to client_bank_accounts
    with op.batch_alter_table('client_bank_accounts') as batch_op:
        batch_op.add_column(sa.Column('bank_interbank_id', sa.String(length=36), sa.ForeignKey('bank_interbanks.id'), nullable=True))
        batch_op.create_index('ix_client_bank_accounts_bank_interbank_id', ['bank_interbank_id'])


def downgrade():
    # 1) Remove bank_interbank_id column from client_bank_accounts
    with op.batch_alter_table('client_bank_accounts') as batch_op:
        try:
            batch_op.drop_index('ix_client_bank_accounts_bank_interbank_id')
        except Exception:
            pass
        try:
            batch_op.drop_column('bank_interbank_id')
        except Exception:
            pass

    # 2) Drop bank_interbanks table and indexes
    op.drop_index('ix_bank_interbanks_bce_code', table_name='bank_interbanks')
    op.drop_index('ix_bank_interbanks_interbank_id', table_name='bank_interbanks')
    op.drop_index('ix_bank_interbanks_bank_id', table_name='bank_interbanks')
    op.drop_index('ix_bank_interbanks_id', table_name='bank_interbanks')
    op.drop_table('bank_interbanks')

    # 3) Re-add bce_code to banks (without unique index specifics)
    with op.batch_alter_table('banks') as batch_op:
        batch_op.add_column(sa.Column('bce_code', sa.String(length=10), nullable=True))
    # Optional: recreate index
    op.create_index('ix_banks_bce_code', 'banks', ['bce_code'], unique=False)


