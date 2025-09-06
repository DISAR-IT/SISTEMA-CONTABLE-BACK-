"""add type_emission_invoice to credit_notes

Revision ID: 012
Revises: 011
Create Date: 2025-09-06 01:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '012'
down_revision = '011'
branch_labels = None
depends_on = None


def upgrade():
    # Agregar columna con valor por defecto temporal para no romper filas existentes
    op.add_column('credit_notes', sa.Column('type_emission_invoice', sa.String(length=20), nullable=True))
    # Normalizar valores nulos a 'fisico' como valor por defecto inicial
    op.execute("UPDATE credit_notes SET type_emission_invoice = 'fisico' WHERE type_emission_invoice IS NULL")
    # Alterar a NOT NULL
    op.alter_column('credit_notes', 'type_emission_invoice', nullable=False)
    # Agregar restricci3n CHECK para valores permitidos
    op.create_check_constraint(
        constraint_name='ck_credit_notes_type_emission_invoice_allowed',
        table_name='credit_notes',
        condition="type_emission_invoice IN ('fisico','electronico')"
    )


def downgrade():
    # Eliminar la restricci3n CHECK y la columna
    op.drop_constraint('ck_credit_notes_type_emission_invoice_allowed', 'credit_notes', type_='check')
    op.drop_column('credit_notes', 'type_emission_invoice')


