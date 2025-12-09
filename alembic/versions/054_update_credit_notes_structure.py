"""update credit notes structure

Revision ID: 054_update_credit_notes_structure
Revises: 053_update_sales_notes_to_match_invoices
Create Date: 2025-01-28
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '054_update_credit_notes_structure'
down_revision = '053_update_sales_notes_to_match_invoices'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar nuevas columnas (nullable primero)
    op.add_column('credit_notes', sa.Column('credit_note_number', sa.String(length=20), nullable=True))
    op.add_column('credit_notes', sa.Column('sales_note_id', sa.Integer(), nullable=True))
    op.add_column('credit_notes', sa.Column('document_type', sa.String(length=20), nullable=True))
    op.add_column('credit_notes', sa.Column('document_number', sa.String(length=20), nullable=True))
    op.add_column('credit_notes', sa.Column('tipo_nc', sa.String(length=20), nullable=True))
    op.add_column('credit_notes', sa.Column('subtotal_sin_impuestos', sa.Numeric(12, 2), nullable=True, server_default='0'))
    
    # Migrar datos existentes
    # Asumir que las notas de crédito existentes son de tipo "invoice"
    op.execute("""
        UPDATE credit_notes 
        SET document_type = 'invoice',
            document_number = invoice_number,
            credit_note_number = 'NC-' || id::text,
            tipo_nc = 'valorada'
        WHERE document_type IS NULL
    """)
    
    # Hacer invoice_id nullable (ya que puede ser sales_note)
    op.alter_column('credit_notes', 'invoice_id', nullable=True)
    
    # Hacer campos obligatorios
    op.alter_column('credit_notes', 'credit_note_number', nullable=False)
    op.alter_column('credit_notes', 'document_type', nullable=False)
    op.alter_column('credit_notes', 'document_number', nullable=False)
    op.alter_column('credit_notes', 'tipo_nc', nullable=False)
    op.alter_column('credit_notes', 'subtotal_sin_impuestos', nullable=False)
    
    # Agregar foreign key para sales_note_id
    op.create_foreign_key('fk_credit_notes_sales_note', 'credit_notes', 'sales_notes', ['sales_note_id'], ['id'])
    
    # Crear índices
    op.create_index('ix_credit_notes_credit_note_number', 'credit_notes', ['credit_note_number'])
    op.create_index('ix_credit_notes_document_number', 'credit_notes', ['document_number'])
    op.create_index('ix_credit_notes_sales_note_id', 'credit_notes', ['sales_note_id'])


def downgrade():
    # Eliminar índices
    op.drop_index('ix_credit_notes_sales_note_id', 'credit_notes')
    op.drop_index('ix_credit_notes_document_number', 'credit_notes')
    op.drop_index('ix_credit_notes_credit_note_number', 'credit_notes')
    
    # Eliminar foreign key
    op.drop_constraint('fk_credit_notes_sales_note', 'credit_notes', type_='foreignkey')
    
    # Hacer invoice_id not null de nuevo
    op.execute("""
        UPDATE credit_notes 
        SET invoice_id = (SELECT id FROM invoices LIMIT 1)
        WHERE invoice_id IS NULL
    """)
    op.alter_column('credit_notes', 'invoice_id', nullable=False)
    
    # Eliminar columnas nuevas
    op.drop_column('credit_notes', 'subtotal_sin_impuestos')
    op.drop_column('credit_notes', 'tipo_nc')
    op.drop_column('credit_notes', 'document_number')
    op.drop_column('credit_notes', 'document_type')
    op.drop_column('credit_notes', 'sales_note_id')
    op.drop_column('credit_notes', 'credit_note_number')

