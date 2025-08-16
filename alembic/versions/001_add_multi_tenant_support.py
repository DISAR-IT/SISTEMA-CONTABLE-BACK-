"""Add multi-tenant support

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Crear tabla companies
    op.create_table('companies',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=100), nullable=False),
        sa.Column('ruc', sa.String(length=13), nullable=False),
        sa.Column('address', sa.Text(), nullable=False),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('website', sa.String(length=255), nullable=True),
        sa.Column('iva_rate', sa.Integer(), nullable=False),
        sa.Column('ice_rate', sa.Integer(), nullable=False),
        sa.Column('irbpnr_rate', sa.Integer(), nullable=False),
        sa.Column('invoice_prefix', sa.String(length=10), nullable=False),
        sa.Column('invoice_sequence', sa.Integer(), nullable=False),
        sa.Column('invoice_footer', sa.Text(), nullable=True),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('language', sa.String(length=5), nullable=False),
        sa.Column('timezone', sa.String(length=50), nullable=False),
        sa.Column('logo_path', sa.String(length=255), nullable=True),
        sa.Column('signature_path', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('is_verified', sa.Boolean(), nullable=False),
        sa.Column('subscription_plan', sa.String(length=50), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Crear índices para companies
    op.create_index(op.f('ix_companies_id'), 'companies', ['id'], unique=False)
    op.create_index(op.f('ix_companies_slug'), 'companies', ['slug'], unique=True)
    op.create_index(op.f('ix_companies_ruc'), 'companies', ['ruc'], unique=True)
    
    # Crear empresa por defecto
    op.execute("""
        INSERT INTO companies (
            name, slug, ruc, address, iva_rate, ice_rate, irbpnr_rate,
            invoice_prefix, invoice_sequence, currency, language, timezone,
            is_active, is_verified, subscription_plan
        ) VALUES (
            'Empresa por Defecto', 'default', '1234567890001', 'Dirección por defecto',
            12, 0, 0, '001', 1, 'USD', 'es', 'America/Guayaquil',
            true, true, 'basic'
        )
    """)
    
    # Obtener el ID de la empresa por defecto
    result = op.execute("SELECT id FROM companies WHERE slug = 'default'")
    default_company_id = result.fetchone()[0]
    
    # Agregar company_id a users
    op.add_column('users', sa.Column('company_id', sa.Integer(), nullable=True))
    op.create_foreign_key(None, 'users', 'companies', ['company_id'], ['id'])
    op.create_index(op.f('ix_users_company_id'), 'users', ['company_id'], unique=False)
    
    # Actualizar usuarios existentes para asignarlos a la empresa por defecto
    op.execute(f"UPDATE users SET company_id = {default_company_id}")
    
    # Hacer company_id NOT NULL en users
    op.alter_column('users', 'company_id', nullable=False)
    
    # Remover índices únicos globales de users
    op.drop_index('ix_users_email', table_name='users')
    op.drop_index('ix_users_username', table_name='users')
    
    # Crear índices únicos por empresa en users
    op.create_index('ix_users_email_company', 'users', ['email', 'company_id'], unique=True)
    op.create_index('ix_users_username_company', 'users', ['username', 'company_id'], unique=True)
    
    # Agregar company_id a clients
    op.add_column('clients', sa.Column('company_id', sa.Integer(), nullable=True))
    op.create_foreign_key(None, 'clients', 'companies', ['company_id'], ['id'])
    op.create_index(op.f('ix_clients_company_id'), 'clients', ['company_id'], unique=False)
    
    # Actualizar clientes existentes para asignarlos a la empresa por defecto
    op.execute(f"UPDATE clients SET company_id = {default_company_id}")
    
    # Hacer company_id NOT NULL en clients
    op.alter_column('clients', 'company_id', nullable=False)
    
    # Remover índice único global de clients
    op.drop_index('ix_clients_identification', table_name='clients')
    
    # Crear índice único por empresa en clients
    op.create_index('ix_clients_identification_company', 'clients', ['identification', 'company_id'], unique=True)
    
    # Agregar company_id a product_categories
    op.add_column('product_categories', sa.Column('company_id', sa.Integer(), nullable=True))
    op.create_foreign_key(None, 'product_categories', 'companies', ['company_id'], ['id'])
    op.create_index(op.f('ix_product_categories_company_id'), 'product_categories', ['company_id'], unique=False)
    
    # Actualizar categorías existentes para asignarlas a la empresa por defecto
    op.execute(f"UPDATE product_categories SET company_id = {default_company_id}")
    
    # Hacer company_id NOT NULL en product_categories
    op.alter_column('product_categories', 'company_id', nullable=False)
    
    # Agregar company_id a products
    op.add_column('products', sa.Column('company_id', sa.Integer(), nullable=True))
    op.create_foreign_key(None, 'products', 'companies', ['company_id'], ['id'])
    op.create_index(op.f('ix_products_company_id'), 'products', ['company_id'], unique=False)
    
    # Actualizar productos existentes para asignarlos a la empresa por defecto
    op.execute(f"UPDATE products SET company_id = {default_company_id}")
    
    # Hacer company_id NOT NULL en products
    op.alter_column('products', 'company_id', nullable=False)
    
    # Remover índices únicos globales de products
    op.drop_index('ix_products_code', table_name='products')
    op.drop_index('ix_products_barcode', table_name='products')
    
    # Crear índices únicos por empresa en products
    op.create_index('ix_products_code_company', 'products', ['code', 'company_id'], unique=True)
    op.create_index('ix_products_barcode_company', 'products', ['barcode', 'company_id'], unique=True)
    
    # Agregar company_id a services
    op.add_column('services', sa.Column('company_id', sa.Integer(), nullable=True))
    op.create_foreign_key(None, 'services', 'companies', ['company_id'], ['id'])
    op.create_index(op.f('ix_services_company_id'), 'services', ['company_id'], unique=False)
    
    # Actualizar servicios existentes para asignarlos a la empresa por defecto
    op.execute(f"UPDATE services SET company_id = {default_company_id}")
    
    # Hacer company_id NOT NULL en services
    op.alter_column('services', 'company_id', nullable=False)
    
    # Remover índice único global de services
    op.drop_index('ix_services_code', table_name='services')
    
    # Crear índice único por empresa en services
    op.create_index('ix_services_code_company', 'services', ['code', 'company_id'], unique=True)
    
    # Agregar company_id a invoices
    op.add_column('invoices', sa.Column('company_id', sa.Integer(), nullable=True))
    op.create_foreign_key(None, 'invoices', 'companies', ['company_id'], ['id'])
    op.create_index(op.f('ix_invoices_company_id'), 'invoices', ['company_id'], unique=False)
    
    # Actualizar facturas existentes para asignarlas a la empresa por defecto
    op.execute(f"UPDATE invoices SET company_id = {default_company_id}")
    
    # Hacer company_id NOT NULL en invoices
    op.alter_column('invoices', 'company_id', nullable=False)
    
    # Remover índice único global de invoices
    op.drop_index('ix_invoices_invoice_number', table_name='invoices')
    
    # Crear índice único por empresa en invoices
    op.create_index('ix_invoices_invoice_number_company', 'invoices', ['invoice_number', 'company_id'], unique=True)


def downgrade():
    # Remover índices únicos por empresa
    op.drop_index('ix_invoices_invoice_number_company', table_name='invoices')
    op.drop_index('ix_services_code_company', table_name='services')
    op.drop_index('ix_products_barcode_company', table_name='products')
    op.drop_index('ix_products_code_company', table_name='products')
    op.drop_index('ix_clients_identification_company', table_name='clients')
    op.drop_index('ix_users_username_company', table_name='users')
    op.drop_index('ix_users_email_company', table_name='users')
    
    # Restaurar índices únicos globales
    op.create_index('ix_invoices_invoice_number', 'invoices', ['invoice_number'], unique=True)
    op.create_index('ix_services_code', 'services', ['code'], unique=True)
    op.create_index('ix_products_barcode', 'products', ['barcode'], unique=True)
    op.create_index('ix_products_code', 'products', ['code'], unique=True)
    op.create_index('ix_clients_identification', 'clients', ['identification'], unique=True)
    op.create_index('ix_users_username', 'users', ['username'], unique=True)
    op.create_index('ix_users_email', 'users', ['email'], unique=True)
    
    # Remover company_id de todas las tablas
    op.drop_column('invoices', 'company_id')
    op.drop_column('services', 'company_id')
    op.drop_column('products', 'company_id')
    op.drop_column('product_categories', 'company_id')
    op.drop_column('clients', 'company_id')
    op.drop_column('users', 'company_id')
    
    # Remover tabla companies
    op.drop_table('companies')
