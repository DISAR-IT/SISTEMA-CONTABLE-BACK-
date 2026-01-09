"""update sales notes to match invoices

Revision ID: 053_update_sales_notes_to_match_invoices
Revises: 052_add_weight_and_price_types
Create Date: 2025-01-28
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '053_update_sales_notes_to_match_invoices'
down_revision = '052_add_weight_and_price_types'
branch_labels = None
depends_on = None


def upgrade():
    # El enum salesnotestatus ya existe, lo vamos a reemplazar
    # Primero renombrar el enum antiguo si existe
    op.execute("""
        DO $$ 
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'salesnotestatus') THEN
                ALTER TYPE salesnotestatus RENAME TO salesnotestatus_old;
            END IF;
        END $$;
    """)
    
    # Crear el nuevo enum
    sales_note_status_new = postgresql.ENUM('draft', 'sent', 'authorized', 'rejected', 'paid', 'overdue', 'cancelled', name='salesnotestatus')
    sales_note_status_new.create(op.get_bind(), checkfirst=True)
    
    # Agregar nuevas columnas a sales_notes
    op.add_column('sales_notes', sa.Column('sales_note_number', sa.String(length=20), nullable=True))
    op.add_column('sales_notes', sa.Column('seller_id', sa.Integer(), nullable=True))
    op.add_column('sales_notes', sa.Column('category_id', sa.Integer(), nullable=True))
    op.add_column('sales_notes', sa.Column('credit_type_id', sa.Integer(), nullable=True))
    op.add_column('sales_notes', sa.Column('created_by_user_id', sa.Integer(), nullable=True))
    op.add_column('sales_notes', sa.Column('warehouse_id', sa.Integer(), nullable=True))
    op.add_column('sales_notes', sa.Column('issue_date', sa.Date(), nullable=True))
    op.add_column('sales_notes', sa.Column('due_date', sa.Date(), nullable=True))
    op.add_column('sales_notes', sa.Column('payment_date', sa.Date(), nullable=True))
    op.add_column('sales_notes', sa.Column('subtotal_15', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('subtotal_5', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('subtotal_0', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('subtotal_objeto', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('subtotal_exento', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('iva_amount_15', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('iva_amount_5', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('ice_amount', sa.String(length=50), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('irbpnr_amount', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('discount_amount', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_notes', sa.Column('total_amount', sa.Numeric(12, 2), nullable=True))
    op.add_column('sales_notes', sa.Column('payment_form_id', sa.Integer(), nullable=True))
    op.add_column('sales_notes', sa.Column('notes', sa.Text(), nullable=True))
    op.add_column('sales_notes', sa.Column('terms_conditions', sa.Text(), nullable=True))
    op.add_column('sales_notes', sa.Column('journal_id', sa.Integer(), nullable=True))
    
    # Migrar datos existentes: copiar emission_date a issue_date y due_date
    op.execute("""
        UPDATE sales_notes 
        SET issue_date = emission_date,
            due_date = emission_date,
            sales_note_number = 'NV-' || id::text,
            total_amount = total,
            subtotal_15 = subtotal,
            iva_amount_15 = tax
        WHERE issue_date IS NULL
    """)
    
    # Hacer campos obligatorios
    op.alter_column('sales_notes', 'sales_note_number', nullable=False)
    op.alter_column('sales_notes', 'issue_date', nullable=False)
    op.alter_column('sales_notes', 'due_date', nullable=False)
    op.alter_column('sales_notes', 'created_by_user_id', nullable=False)
    op.alter_column('sales_notes', 'warehouse_id', nullable=False)
    op.alter_column('sales_notes', 'subtotal_15', nullable=False)
    op.alter_column('sales_notes', 'subtotal_5', nullable=False)
    op.alter_column('sales_notes', 'subtotal_0', nullable=False)
    op.alter_column('sales_notes', 'subtotal_objeto', nullable=False)
    op.alter_column('sales_notes', 'subtotal_exento', nullable=False)
    op.alter_column('sales_notes', 'iva_amount_15', nullable=False)
    op.alter_column('sales_notes', 'iva_amount_5', nullable=False)
    op.alter_column('sales_notes', 'ice_amount', nullable=False)
    op.alter_column('sales_notes', 'irbpnr_amount', nullable=False)
    op.alter_column('sales_notes', 'discount_amount', nullable=False)
    op.alter_column('sales_notes', 'total_amount', nullable=False)
    
    # Cambiar el tipo de status al nuevo enum (mapear valores antiguos a nuevos)
    # Primero renombrar el enum antiguo
    op.execute("ALTER TYPE salesnotestatus RENAME TO salesnotestatus_old")
    
    # Crear el nuevo enum
    sales_note_status_new = postgresql.ENUM('draft', 'sent', 'authorized', 'rejected', 'paid', 'overdue', 'cancelled', name='salesnotestatus')
    sales_note_status_new.create(op.get_bind(), checkfirst=True)
    
    # Mapear valores y cambiar tipo
    op.execute("""
        ALTER TABLE sales_notes 
        ALTER COLUMN status TYPE VARCHAR USING 
        CASE status::text
            WHEN 'DRAFT' THEN 'draft'
            WHEN 'ISSUED' THEN 'sent'
            WHEN 'CANCELED' THEN 'cancelled'
            ELSE 'draft'
        END
    """)
    op.execute("ALTER TABLE sales_notes ALTER COLUMN status TYPE salesnotestatus USING status::salesnotestatus")
    
    # Eliminar el enum antiguo
    op.execute("DROP TYPE IF EXISTS salesnotestatus_old")
    
    # Agregar foreign keys
    op.create_foreign_key('fk_sales_notes_seller', 'sales_notes', 'sellers', ['seller_id'], ['id'])
    op.create_foreign_key('fk_sales_notes_category', 'sales_notes', 'categories', ['category_id'], ['id'])
    op.create_foreign_key('fk_sales_notes_credit_type', 'sales_notes', 'credit_types', ['credit_type_id'], ['id'])
    op.create_foreign_key('fk_sales_notes_user', 'sales_notes', 'users', ['created_by_user_id'], ['id'])
    op.create_foreign_key('fk_sales_notes_warehouse', 'sales_notes', 'warehouses', ['warehouse_id'], ['id'])
    op.create_foreign_key('fk_sales_notes_payment_form', 'sales_notes', 'payment_forms', ['payment_form_id'], ['id'])
    op.create_foreign_key('fk_sales_notes_journal', 'sales_notes', 'journal_entries', ['journal_id'], ['id'])
    
    # Crear índices
    op.create_index('ix_sales_notes_sales_note_number', 'sales_notes', ['sales_note_number'])
    op.create_index('ix_sales_notes_seller_id', 'sales_notes', ['seller_id'])
    op.create_index('ix_sales_notes_category_id', 'sales_notes', ['category_id'])
    op.create_index('ix_sales_notes_credit_type_id', 'sales_notes', ['credit_type_id'])
    op.create_index('ix_sales_notes_created_by_user_id', 'sales_notes', ['created_by_user_id'])
    op.create_index('ix_sales_notes_warehouse_id', 'sales_notes', ['warehouse_id'])
    op.create_index('ix_sales_notes_payment_form_id', 'sales_notes', ['payment_form_id'])
    
    # Actualizar sales_note_items para que sea similar a invoice_items
    op.add_column('sales_note_items', sa.Column('service_id', sa.Integer(), nullable=True))
    op.add_column('sales_note_items', sa.Column('description', sa.String(length=500), nullable=True))
    op.add_column('sales_note_items', sa.Column('discount_percentage', sa.Numeric(5, 2), server_default='0', nullable=True))
    op.add_column('sales_note_items', sa.Column('subtotal', sa.Numeric(12, 2), nullable=True))
    op.add_column('sales_note_items', sa.Column('iva_amount', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_note_items', sa.Column('ice_amount', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_note_items', sa.Column('irbpnr_amount', sa.Numeric(12, 2), server_default='0', nullable=True))
    op.add_column('sales_note_items', sa.Column('total_amount', sa.Numeric(12, 2), nullable=True))
    
    # Hacer product_id opcional (puede ser producto o servicio)
    op.alter_column('sales_note_items', 'product_id', nullable=True)
    
    # Migrar datos existentes
    op.execute("""
        UPDATE sales_note_items 
        SET description = (SELECT name FROM products WHERE products.id = sales_note_items.product_id),
            subtotal = (quantity * unit_price) - discount,
            iva_amount = tax_value,
            ice_amount = 0,
            irbpnr_amount = 0,
            total_amount = total,
            discount_percentage = CASE 
                WHEN unit_price > 0 THEN (discount / (quantity * unit_price)) * 100 
                ELSE 0 
            END
        WHERE description IS NULL
    """)
    
    # Hacer campos obligatorios
    op.alter_column('sales_note_items', 'description', nullable=False)
    op.alter_column('sales_note_items', 'subtotal', nullable=False)
    op.alter_column('sales_note_items', 'iva_amount', nullable=False)
    op.alter_column('sales_note_items', 'ice_amount', nullable=False)
    op.alter_column('sales_note_items', 'irbpnr_amount', nullable=False)
    op.alter_column('sales_note_items', 'total_amount', nullable=False)
    op.alter_column('sales_note_items', 'discount_percentage', nullable=False)
    
    # Agregar foreign key para service_id
    op.create_foreign_key('fk_sales_note_items_service', 'sales_note_items', 'services', ['service_id'], ['id'])
    
    # Eliminar columnas antiguas que ya no se usan
    op.drop_column('sales_notes', 'emission_date')
    op.drop_column('sales_notes', 'subtotal')
    op.drop_column('sales_notes', 'tax')
    op.drop_column('sales_notes', 'total')
    op.drop_column('sales_notes', 'observation')
    
    # Eliminar columnas antiguas de sales_note_items
    op.drop_column('sales_note_items', 'discount')
    op.drop_column('sales_note_items', 'tax_value')
    op.drop_column('sales_note_items', 'total')


def downgrade():
    # Restaurar columnas antiguas
    op.add_column('sales_notes', sa.Column('emission_date', sa.Date(), nullable=True))
    op.add_column('sales_notes', sa.Column('subtotal', sa.Numeric(12, 2), nullable=True))
    op.add_column('sales_notes', sa.Column('tax', sa.Numeric(12, 2), nullable=True))
    op.add_column('sales_notes', sa.Column('total', sa.Numeric(12, 2), nullable=True))
    op.add_column('sales_notes', sa.Column('observation', sa.Text(), nullable=True))
    
    op.add_column('sales_note_items', sa.Column('discount', sa.Numeric(12, 2), nullable=True))
    op.add_column('sales_note_items', sa.Column('tax_value', sa.Numeric(12, 2), nullable=True))
    op.add_column('sales_note_items', sa.Column('total', sa.Numeric(12, 2), nullable=True))
    
    # Migrar datos de vuelta
    op.execute("""
        UPDATE sales_notes 
        SET emission_date = issue_date,
            subtotal = subtotal_15,
            tax = iva_amount_15,
            total = total_amount,
            observation = notes
    """)
    
    op.execute("""
        UPDATE sales_note_items 
        SET discount = (discount_percentage / 100) * (quantity * unit_price),
            tax_value = iva_amount,
            total = total_amount
    """)
    
    # Eliminar foreign keys
    op.drop_constraint('fk_sales_note_items_service', 'sales_note_items', type_='foreignkey')
    op.drop_constraint('fk_sales_notes_journal', 'sales_notes', type_='foreignkey')
    op.drop_constraint('fk_sales_notes_payment_form', 'sales_notes', type_='foreignkey')
    op.drop_constraint('fk_sales_notes_warehouse', 'sales_notes', type_='foreignkey')
    op.drop_constraint('fk_sales_notes_user', 'sales_notes', type_='foreignkey')
    op.drop_constraint('fk_sales_notes_credit_type', 'sales_notes', type_='foreignkey')
    op.drop_constraint('fk_sales_notes_category', 'sales_notes', type_='foreignkey')
    op.drop_constraint('fk_sales_notes_seller', 'sales_notes', type_='foreignkey')
    
    # Eliminar índices
    op.drop_index('ix_sales_notes_payment_form_id', 'sales_notes')
    op.drop_index('ix_sales_notes_warehouse_id', 'sales_notes')
    op.drop_index('ix_sales_notes_created_by_user_id', 'sales_notes')
    op.drop_index('ix_sales_notes_credit_type_id', 'sales_notes')
    op.drop_index('ix_sales_notes_category_id', 'sales_notes')
    op.drop_index('ix_sales_notes_seller_id', 'sales_notes')
    op.drop_index('ix_sales_notes_sales_note_number', 'sales_notes')
    
    # Eliminar columnas nuevas
    op.drop_column('sales_note_items', 'irbpnr_amount')
    op.drop_column('sales_note_items', 'ice_amount')
    op.drop_column('sales_note_items', 'iva_amount')
    op.drop_column('sales_note_items', 'subtotal')
    op.drop_column('sales_note_items', 'discount_percentage')
    op.drop_column('sales_note_items', 'description')
    op.drop_column('sales_note_items', 'service_id')
    op.drop_column('sales_note_items', 'total_amount')
    
    op.drop_column('sales_notes', 'journal_id')
    op.drop_column('sales_notes', 'terms_conditions')
    op.drop_column('sales_notes', 'notes')
    op.drop_column('sales_notes', 'payment_form_id')
    op.drop_column('sales_notes', 'total_amount')
    op.drop_column('sales_notes', 'discount_amount')
    op.drop_column('sales_notes', 'irbpnr_amount')
    op.drop_column('sales_notes', 'ice_amount')
    op.drop_column('sales_notes', 'iva_amount_5')
    op.drop_column('sales_notes', 'iva_amount_15')
    op.drop_column('sales_notes', 'subtotal_exento')
    op.drop_column('sales_notes', 'subtotal_objeto')
    op.drop_column('sales_notes', 'subtotal_0')
    op.drop_column('sales_notes', 'subtotal_5')
    op.drop_column('sales_notes', 'subtotal_15')
    op.drop_column('sales_notes', 'payment_date')
    op.drop_column('sales_notes', 'due_date')
    op.drop_column('sales_notes', 'issue_date')
    op.drop_column('sales_notes', 'warehouse_id')
    op.drop_column('sales_notes', 'created_by_user_id')
    op.drop_column('sales_notes', 'credit_type_id')
    op.drop_column('sales_notes', 'category_id')
    op.drop_column('sales_notes', 'seller_id')
    op.drop_column('sales_notes', 'sales_note_number')
    
    # Restaurar enum antiguo
    op.execute("""
        CREATE TYPE salesnotestatus_old AS ENUM ('DRAFT', 'ISSUED', 'CANCELED')
    """)
    op.execute("""
        ALTER TABLE sales_notes 
        ALTER COLUMN status TYPE VARCHAR USING 
        CASE status::text
            WHEN 'draft' THEN 'DRAFT'
            WHEN 'sent' THEN 'ISSUED'
            WHEN 'authorized' THEN 'ISSUED'
            WHEN 'rejected' THEN 'DRAFT'
            WHEN 'paid' THEN 'ISSUED'
            WHEN 'overdue' THEN 'ISSUED'
            WHEN 'cancelled' THEN 'CANCELED'
            ELSE 'DRAFT'
        END
    """)
    op.execute("ALTER TABLE sales_notes ALTER COLUMN status TYPE salesnotestatus_old USING status::salesnotestatus_old")
    op.execute("DROP TYPE IF EXISTS salesnotestatus")
    op.execute("ALTER TYPE salesnotestatus_old RENAME TO salesnotestatus")

