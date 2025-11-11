"""create sellers table and add seller_id to invoices

Revision ID: 029_create_sellers_and_add_to_invoices
Revises: 028_create_warehouses_and_multi_inventory
Create Date: 2025-11-11
"""

from alembic import op
import sqlalchemy as sa


revision = '029_create_sellers_and_add_to_invoices'
down_revision = '028_create_warehouses_and_multi_inventory'
branch_labels = None
depends_on = None


def upgrade():
    # Create enum for seller type if not exists
    seller_type_enum = sa.Enum('persona_natural', 'persona_juridica', name='sellertype')
    seller_type_enum.create(op.get_bind(), checkfirst=True)

    # Create sellers table
    op.create_table(
        'sellers',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('identification', sa.String(length=13), nullable=False, index=True),
        sa.Column('seller_type', seller_type_enum, nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('business_name', sa.String(length=255)),
        # Ubicación
        sa.Column('province', sa.String(length=100)),
        sa.Column('canton', sa.String(length=100)),
        sa.Column('parish', sa.String(length=100)),
        # Contactos múltiples
        sa.Column('addresses', sa.JSON()),
        sa.Column('phones', sa.JSON()),
        sa.Column('emails', sa.JSON()),
        sa.Column('primary_address_index', sa.Integer()),
        sa.Column('primary_phone_index', sa.Integer()),
        sa.Column('primary_email_index', sa.Integer()),
        # Información fiscal
        sa.Column('tax_address', sa.Text()),
        sa.Column('tax_phone', sa.String(length=20)),
        sa.Column('tax_email', sa.String(length=255)),
        # Config
        sa.Column('is_taxpayer', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('retention_percentage', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('notes', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
    )

    # Add seller_id to invoices
    with op.batch_alter_table('invoices') as batch_op:
        batch_op.add_column(sa.Column('seller_id', sa.Integer(), sa.ForeignKey('sellers.id'), nullable=True))
        batch_op.create_index('ix_invoices_seller_id', ['seller_id'], unique=False)


def downgrade():
    # Remove seller_id from invoices
    with op.batch_alter_table('invoices') as batch_op:
        batch_op.drop_index('ix_invoices_seller_id')
        batch_op.drop_column('seller_id')

    # Drop sellers table
    op.drop_table('sellers')

    # Drop enum if exists (Postgres-safe)
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if 'sellertype' in [e['name'] for e in insp.get_enums()]:
        op.execute("DROP TYPE sellertype")


