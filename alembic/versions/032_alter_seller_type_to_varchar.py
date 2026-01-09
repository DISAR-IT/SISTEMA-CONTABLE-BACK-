"""alter sellers.seller_type to varchar and drop enum

Revision ID: 032_alter_seller_type_to_varchar
Revises: 031_fix_sellertype_labels_to_lowercase
Create Date: 2025-11-11
"""

from alembic import op


revision = '032_alter_seller_type_to_varchar'
down_revision = '031_fix_sellertype_labels_to_lowercase'
branch_labels = None
depends_on = None


def upgrade():
    # Convert column to VARCHAR using text cast
    op.execute("ALTER TABLE sellers ALTER COLUMN seller_type TYPE VARCHAR USING seller_type::text;")
    
    # Drop enum type sellertype if no longer used
    op.execute(
        """
        DO $$
        DECLARE
            usage_count integer;
        BEGIN
            SELECT COUNT(*) INTO usage_count
            FROM pg_attribute a
            JOIN pg_class c ON a.attrelid = c.oid
            JOIN pg_type t ON a.atttypid = t.oid
            WHERE t.typname = 'sellertype'
              AND c.relkind = 'r';
            
            IF usage_count = 0 THEN
                -- Ensure type exists before drop
                IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'sellertype') THEN
                    EXECUTE 'DROP TYPE sellertype';
                END IF;
            END IF;
        END
        $$;
        """
    )


def downgrade():
    # No-op: restoring enum type and values is not trivial
    pass


