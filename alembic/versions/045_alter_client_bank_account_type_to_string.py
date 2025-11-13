"""alter client_bank_accounts.account_type to string and drop enum

Revision ID: 045_alter_client_bank_account_type_to_string
Revises: 044_add_fecha_nacimiento_and_observaciones
Create Date: 2025-11-13
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '045_alter_client_bank_account_type_to_string'
down_revision = '044_add_fecha_nacimiento_and_observaciones'
branch_labels = None
depends_on = None


def upgrade():
    # Cambiar tipo de columna a VARCHAR(20) sin depender del nombre del enum
    op.execute("ALTER TABLE client_bank_accounts ALTER COLUMN account_type TYPE VARCHAR(20) USING account_type::text;")
    # Eliminar el tipo ENUM si existe (PostgreSQL)
    op.execute("DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'clientaccounttype') THEN DROP TYPE clientaccounttype; END IF; END $$;")


def downgrade():
    # Recrear enum y volver a castear (asumiendo sólo 'savings' y 'checking' como valores permitidos)
    client_enum = postgresql.ENUM('savings', 'checking', name='clientaccounttype')
    client_enum.create(op.get_bind(), checkfirst=True)
    op.alter_column(
        'client_bank_accounts',
        'account_type',
        existing_type=sa.String(length=20),
        type_=client_enum,
        postgresql_using="CASE LOWER(account_type) WHEN 'savings' THEN 'savings'::clientaccounttype WHEN 'checking' THEN 'checking'::clientaccounttype ELSE 'savings'::clientaccounttype END"
    )


