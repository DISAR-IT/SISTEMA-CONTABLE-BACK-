"""update clients: add multi-contacts and location; relax legacy address

Revision ID: 033_update_clients_add_multi_contacts_and_location
Revises: 032_alter_seller_type_to_varchar
Create Date: 2025-11-11
"""

from alembic import op
import sqlalchemy as sa


revision = '033_update_clients_add_multi_contacts_and_location'
down_revision = '032_alter_seller_type_to_varchar'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('clients') as batch_op:
        # Ubicación
        batch_op.add_column(sa.Column('province', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('canton', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('parish', sa.String(length=100), nullable=True))
        # Contactos múltiples
        batch_op.add_column(sa.Column('addresses', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('phones', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('emails', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('primary_address_index', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('primary_phone_index', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('primary_email_index', sa.Integer(), nullable=True))
        # Relajar legacy address a nullable
        batch_op.alter_column('address', existing_type=sa.Text(), nullable=True)


def downgrade():
    with op.batch_alter_table('clients') as batch_op:
        # Revertir legacy address a NOT NULL (siempre que existan datos)
        batch_op.alter_column('address', existing_type=sa.Text(), nullable=False)
        # Eliminar columnas añadidas
        batch_op.drop_column('primary_email_index')
        batch_op.drop_column('primary_phone_index')
        batch_op.drop_column('primary_address_index')
        batch_op.drop_column('emails')
        batch_op.drop_column('phones')
        batch_op.drop_column('addresses')
        batch_op.drop_column('parish')
        batch_op.drop_column('canton')
        batch_op.drop_column('province')


