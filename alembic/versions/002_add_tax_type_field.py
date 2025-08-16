"""Add tax_type field to products and services

Revision ID: 002
Revises: 001
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade():
    # Crear el enum TaxType
    tax_type_enum = postgresql.ENUM('0', '5', 'no_objeto', 'exento_iva', '15', name='taxtype')
    tax_type_enum.create(op.get_bind())
    
    # Agregar tax_type a products
    op.add_column('products', sa.Column('tax_type', sa.Enum('0', '5', 'no_objeto', 'exento_iva', '15', name='taxtype'), nullable=True))
    
    # Establecer valor por defecto para registros existentes
    op.execute("UPDATE products SET tax_type = '15' WHERE tax_type IS NULL")
    
    # Hacer la columna NOT NULL
    op.alter_column('products', 'tax_type', nullable=False)
    
    # Agregar tax_type a services
    op.add_column('services', sa.Column('tax_type', sa.Enum('0', '5', 'no_objeto', 'exento_iva', '15', name='taxtype'), nullable=True))
    
    # Establecer valor por defecto para registros existentes
    op.execute("UPDATE services SET tax_type = '15' WHERE tax_type IS NULL")
    
    # Hacer la columna NOT NULL
    op.alter_column('services', 'tax_type', nullable=False)


def downgrade():
    # Remover tax_type de services
    op.drop_column('services', 'tax_type')
    
    # Remover tax_type de products
    op.drop_column('products', 'tax_type')
    
    # Remover el enum TaxType
    tax_type_enum = postgresql.ENUM('0', '5', 'no_objeto', 'exento_iva', '15', name='taxtype')
    tax_type_enum.drop(op.get_bind())
