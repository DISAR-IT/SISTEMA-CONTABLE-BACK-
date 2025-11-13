"""create credit_types and add relation to clients and invoices

Revision ID: 043_create_credit_types_and_add_fk
Revises: 042_update_category_relations
Create Date: 2025-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '043_create_credit_types_and_add_fk'
down_revision = '042_update_category_relations'
branch_labels = None
depends_on = None


def upgrade():
    credit_estado = sa.Enum('activo', 'inactivo', name='credittypeestado')
    credit_estado.create(op.get_bind(), checkfirst=True)
    op.create_table(
        'credit_types',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False, index=True),
        sa.Column('name', sa.String(length=120), nullable=False, index=True),
        sa.Column('cuotas', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('aplica_compra', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('aplica_venta', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('estado', credit_estado, nullable=False, server_default='activo'),
        sa.Column('orden', sa.Integer(), nullable=False, server_default=sa.text('0')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('company_id', 'name', name='uq_credit_types_company_name'),
    )

    # Agregar credit_type_id a invoices y clients (opcional)
    op.add_column('invoices', sa.Column('credit_type_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_invoices_credit_type_id', 'invoices', 'credit_types', ['credit_type_id'], ['id'])
    op.create_index('ix_invoices_credit_type_id', 'invoices', ['credit_type_id'])

    op.add_column('clients', sa.Column('credit_type_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_clients_credit_type_id', 'clients', 'credit_types', ['credit_type_id'], ['id'])
    op.create_index('ix_clients_credit_type_id', 'clients', ['credit_type_id'])


def downgrade():
    # Eliminar FKs y columnas en clients e invoices
    op.drop_index('ix_clients_credit_type_id', table_name='clients')
    op.drop_constraint('fk_clients_credit_type_id', 'clients', type_='foreignkey')
    op.drop_column('clients', 'credit_type_id')

    op.drop_index('ix_invoices_credit_type_id', table_name='invoices')
    op.drop_constraint('fk_invoices_credit_type_id', 'invoices', type_='foreignkey')
    op.drop_column('invoices', 'credit_type_id')

    # Eliminar tabla y enum
    op.drop_table('credit_types')
    op.execute("DROP TYPE IF EXISTS credittypeestado;")


