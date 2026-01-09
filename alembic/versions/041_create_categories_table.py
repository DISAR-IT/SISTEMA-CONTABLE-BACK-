"""create categories table

Revision ID: 041_create_categories_table
Revises: 040_alter_banks_type_to_varchar
Create Date: 2025-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '041_create_categories_table'
down_revision = '040_alter_banks_type_to_varchar'
branch_labels = None
depends_on = None


def upgrade():
    category_estado = sa.Enum('activo', 'inactivo', name='categoryestado')
    category_estado.create(op.get_bind(), checkfirst=True)
    op.create_table(
        'categories',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False, index=True),
        sa.Column('name', sa.String(length=120), nullable=False, index=True),
        sa.Column('cash', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('estado', category_estado, nullable=False, server_default='activo'),
        sa.Column('invoice_id', sa.Integer(), sa.ForeignKey('invoices.id'), nullable=True, index=True),
        sa.Column('client_id', sa.Integer(), sa.ForeignKey('clients.id'), nullable=True, index=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('company_id', 'name', name='uq_categories_company_name'),
    )


def downgrade():
    op.drop_table('categories')
    # Drop enum type
    op.execute("DROP TYPE IF EXISTS categoryestado;")


