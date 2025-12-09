"""increase credit note string lengths

Revision ID: 055_increase_credit_note_string_lengths
Revises: 054_update_credit_notes_structure
Create Date: 2025-01-28
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '055_increase_credit_note_string_lengths'
down_revision = '054_update_credit_notes_structure'
branch_labels = None
depends_on = None


def upgrade():
    # Aumentar el tamaño de credit_note_number y document_number de 20 a 30 caracteres
    op.alter_column('credit_notes', 'credit_note_number',
                    existing_type=sa.String(length=20),
                    type_=sa.String(length=30),
                    existing_nullable=False)
    
    op.alter_column('credit_notes', 'document_number',
                    existing_type=sa.String(length=20),
                    type_=sa.String(length=30),
                    existing_nullable=False)


def downgrade():
    # Revertir el tamaño de las columnas a 20 caracteres
    op.alter_column('credit_notes', 'credit_note_number',
                    existing_type=sa.String(length=30),
                    type_=sa.String(length=20),
                    existing_nullable=False)
    
    op.alter_column('credit_notes', 'document_number',
                    existing_type=sa.String(length=30),
                    type_=sa.String(length=20),
                    existing_nullable=False)

