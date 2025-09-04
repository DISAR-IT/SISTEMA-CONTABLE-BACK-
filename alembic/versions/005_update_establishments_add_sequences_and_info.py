"""add sequences and info to establishments

Revision ID: 005
Revises: 004
Create Date: 2025-08-21 22:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '005'
down_revision = '004'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('establishments', sa.Column('invoice_seq', sa.BigInteger(), nullable=False, server_default='0'))
    op.add_column('establishments', sa.Column('credit_note_seq', sa.BigInteger(), nullable=False, server_default='0'))
    op.add_column('establishments', sa.Column('debit_note_seq', sa.BigInteger(), nullable=False, server_default='0'))
    op.add_column('establishments', sa.Column('retention_seq', sa.BigInteger(), nullable=False, server_default='0'))
    op.add_column('establishments', sa.Column('purchase_liq_seq', sa.BigInteger(), nullable=False, server_default='0'))
    op.add_column('establishments', sa.Column('shipping_guide_seq', sa.BigInteger(), nullable=False, server_default='0'))
    op.add_column('establishments', sa.Column('info', sa.Text(), nullable=True))

    # Eliminar server_default tras la migración para futuras inserciones
    op.alter_column('establishments', 'invoice_seq', server_default=None)
    op.alter_column('establishments', 'credit_note_seq', server_default=None)
    op.alter_column('establishments', 'debit_note_seq', server_default=None)
    op.alter_column('establishments', 'retention_seq', server_default=None)
    op.alter_column('establishments', 'purchase_liq_seq', server_default=None)
    op.alter_column('establishments', 'shipping_guide_seq', server_default=None)


def downgrade():
    op.drop_column('establishments', 'info')
    op.drop_column('establishments', 'shipping_guide_seq')
    op.drop_column('establishments', 'purchase_liq_seq')
    op.drop_column('establishments', 'retention_seq')
    op.drop_column('establishments', 'debit_note_seq')
    op.drop_column('establishments', 'credit_note_seq')
    op.drop_column('establishments', 'invoice_seq')


