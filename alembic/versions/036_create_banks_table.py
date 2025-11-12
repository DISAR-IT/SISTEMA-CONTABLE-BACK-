"""create banks table

Revision ID: 036_create_banks_table
Revises: 035_drop_payment_method_from_invoices
Create Date: 2025-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '036_create_banks_table'
down_revision = '035_drop_payment_method_from_invoices'
branch_labels = None
depends_on = None


def upgrade():
    # Usar valores en español para alinear con la BD existente
    banktype = sa.Enum('banco', 'cooperativa', 'otros', name='banktype')
    banktype.create(op.get_bind(), checkfirst=True)

    op.create_table(
        'banks',
        sa.Column('id', sa.String(length=36), primary_key=True, index=True, nullable=False),
        sa.Column('bce_code', sa.String(length=10), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('type', banktype, nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_banks_id', 'banks', ['id'], unique=False)
    op.create_index('ix_banks_bce_code', 'banks', ['bce_code'], unique=True)


def downgrade():
    op.drop_index('ix_banks_bce_code', table_name='banks')
    op.drop_index('ix_banks_id', table_name='banks')
    op.drop_table('banks')

    banktype = sa.Enum(name='banktype')
    banktype.drop(op.get_bind(), checkfirst=True)


