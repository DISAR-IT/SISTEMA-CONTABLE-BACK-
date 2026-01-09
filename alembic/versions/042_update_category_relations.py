"""move category relation to invoices and clients

Revision ID: 042_update_category_relations
Revises: 041_create_categories_table
Create Date: 2025-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '042_update_category_relations'
down_revision = '041_create_categories_table'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar category_id a invoices y clients (opcional)
    op.add_column('invoices', sa.Column('category_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_invoices_category_id', 'invoices', 'categories', ['category_id'], ['id'])
    op.create_index('ix_invoices_category_id', 'invoices', ['category_id'])

    op.add_column('clients', sa.Column('category_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_clients_category_id', 'clients', 'categories', ['category_id'], ['id'])
    op.create_index('ix_clients_category_id', 'clients', ['category_id'])

    # Eliminar columnas invoice_id y client_id de categories
    # Primero eliminar posibles índices implícitos
    with op.batch_alter_table('categories') as batch_op:
        # Algunas bases pueden tener índices implícitos por ForeignKey; usamos batch para seguridad
        if op.get_bind().dialect.name != 'sqlite':
            pass
        batch_op.drop_constraint(constraint_name=None, type_='foreignkey') if False else None
        # Intentar eliminar columnas (si existen)
        try:
            batch_op.drop_column('invoice_id')
        except Exception:
            pass
        try:
            batch_op.drop_column('client_id')
        except Exception:
            pass


def downgrade():
    # Re-crear columnas en categories
    with op.batch_alter_table('categories') as batch_op:
        batch_op.add_column(sa.Column('invoice_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('client_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_categories_invoice_id', 'invoices', ['invoice_id'], ['id'])
        batch_op.create_foreign_key('fk_categories_client_id', 'clients', ['client_id'], ['id'])

    # Eliminar category_id de clients e invoices
    op.drop_index('ix_clients_category_id', table_name='clients')
    op.drop_constraint('fk_clients_category_id', 'clients', type_='foreignkey')
    op.drop_column('clients', 'category_id')

    op.drop_index('ix_invoices_category_id', table_name='invoices')
    op.drop_constraint('fk_invoices_category_id', 'invoices', type_='foreignkey')
    op.drop_column('invoices', 'category_id')


