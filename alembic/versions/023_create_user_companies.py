"""create user_companies

Revision ID: 023_create_user_companies
Revises: 022_add_product_stock_movements
Create Date: 2025-10-20 10:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = '023_create_user_companies'
down_revision = '022_add_product_stock_movements'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'user_companies',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False, index=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False, index=True),
        sa.Column('role', sa.Enum('ADMIN', 'VENDEDOR', 'CONTADOR', 'USUARIO', name='userrole'), nullable=True),
    )
    op.create_index('ix_user_companies_user_company', 'user_companies', ['user_id', 'company_id'], unique=True)


def downgrade():
    op.drop_index('ix_user_companies_user_company', table_name='user_companies')
    op.drop_table('user_companies')

