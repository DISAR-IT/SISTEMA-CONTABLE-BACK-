"""multi-warehouse inventory and kardex by warehouse

Revision ID: 028_create_warehouses_and_multi_inventory
Revises: 027_add_adjustment_to_stock_movement_type
Create Date: 2025-11-05
"""

from alembic import op
import sqlalchemy as sa


revision = '028_create_warehouses_and_multi_inventory'
down_revision = '027_add_adjustment_to_stock_movement_type'
branch_labels = None
depends_on = None


def upgrade():
    # warehouses
    op.create_table(
        'warehouses',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('location', sa.String(length=255)),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
    )

    # product_stocks
    op.create_table(
        'product_stocks',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('products.id'), nullable=False),
        sa.Column('warehouse_id', sa.Integer(), sa.ForeignKey('warehouses.id'), nullable=False),
        sa.Column('quantity', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('min_stock', sa.Numeric(12, 2), nullable=False, server_default='0'),
        sa.Column('max_stock', sa.Numeric(12, 2)),
        sa.Column('updated_at', sa.DateTime(timezone=True)),
    )
    op.create_index('ix_product_stocks_product_warehouse', 'product_stocks', ['product_id', 'warehouse_id'], unique=True)

    # add columns to product_stock_movements
    with op.batch_alter_table('product_stock_movements') as batch_op:
        batch_op.add_column(sa.Column('warehouse_id', sa.Integer(), sa.ForeignKey('warehouses.id'), nullable=True))
        batch_op.add_column(sa.Column('balance_after', sa.Numeric(12, 2)))
        batch_op.add_column(sa.Column('cost_unit', sa.Numeric(12, 4)))
        batch_op.add_column(sa.Column('cost_total', sa.Numeric(12, 4)))

    # index for faster kardex queries
    op.create_index('ix_psm_product_warehouse', 'product_stock_movements', ['product_id', 'warehouse_id'], unique=False)

    # add TRANSFER to stockmovementtype enum if not exists
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname = 'stockmovementtype'
                  AND e.enumlabel = 'TRANSFER'
            ) THEN
                ALTER TYPE stockmovementtype ADD VALUE 'TRANSFER';
            END IF;
        END
        $$;
        """
    )


def downgrade():
    # remove indexes
    op.drop_index('ix_psm_product_warehouse', table_name='product_stock_movements')
    op.drop_index('ix_product_stocks_product_warehouse', table_name='product_stocks')

    # drop added columns (note: dropping fk may require explicit constraint names in some DBs)
    with op.batch_alter_table('product_stock_movements') as batch_op:
        batch_op.drop_column('cost_total')
        batch_op.drop_column('cost_unit')
        batch_op.drop_column('balance_after')
        batch_op.drop_column('warehouse_id')

    # drop created tables
    op.drop_table('product_stocks')
    op.drop_table('warehouses')

    # cannot safely remove enum value TRANSFER; no-op
    pass


