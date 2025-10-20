"""add product stock movements

Revision ID: 022_add_product_stock_movements
Revises: 021_add_payroll_journal_fk_and_reports
Create Date: 2025-10-20 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = '022_add_product_stock_movements'
down_revision = '021_add_payroll_journal_fk_and_reports'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'product_stock_movements',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('products.id'), nullable=False),
        sa.Column('type', sa.Enum('INPUT', 'OUTPUT', name='stockmovementtype'), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('reference', sa.String(length=100)),
        sa.Column('note', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table('product_stock_movements')
    op.execute("DROP TYPE IF EXISTS stockmovementtype")


