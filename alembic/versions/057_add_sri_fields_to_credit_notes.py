"""add sri_message and xml_content to credit_notes

Revision ID: 057_add_sri_fields_to_credit_notes
Revises: 056_create_received_vouchers_tables
Create Date: 2026-01-15

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '057_add_sri_fields_to_credit_notes'
down_revision = '056_create_received_vouchers_tables'
branch_labels = None
depends_on = None


def upgrade():
    # Add sri_message and xml_content columns to credit_notes table
    op.add_column('credit_notes', sa.Column('sri_message', sa.Text(), nullable=True))
    op.add_column('credit_notes', sa.Column('xml_content', sa.Text(), nullable=True))


def downgrade():
    # Remove sri_message and xml_content columns from credit_notes table
    op.drop_column('credit_notes', 'xml_content')
    op.drop_column('credit_notes', 'sri_message')
