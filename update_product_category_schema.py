import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from sqlalchemy import text
from app.core.database import AsyncSessionLocal


async def update_schema():
    async with AsyncSessionLocal() as db:
        print("Starting schema update for ProductCategory (English columns)...")

        columns = [
            "purchase_iva_account_id",
            "purchase_iva_0_account_id",
            "sale_iva_account_id",
            "sale_iva_0_account_id",
            "cost_account_id",
        ]

        for col in columns:
            # 1. Add column
            try:
                print(f"Attempting to add column '{col}' to 'product_categories'...")
                await db.execute(
                    text(
                        f"ALTER TABLE product_categories ADD COLUMN IF NOT EXISTS {col} INTEGER"
                    )
                )
                print(f"Successfully added '{col}' column.")
            except Exception as e:
                print(f"Warning adding column {col}: {e}")

            # 2. Add foreign key constraint
            try:
                # Use a shortened or hashed name if needed, but here simple descriptive names should work
                constraint_name = f"fk_prod_cat_{col}"
                print(f"Attempting to add constraint '{constraint_name}'...")
                await db.execute(
                    text(
                        f"ALTER TABLE product_categories ADD CONSTRAINT {constraint_name} FOREIGN KEY ({col}) REFERENCES accounts(id)"
                    )
                )
                print(f"Successfully added foreign key constraint for {col}.")
            except Exception as e:
                print(f"Warning adding constraint for {col}: {e}")

        await db.commit()
        print("Schema update operations completed.")


if __name__ == "__main__":
    asyncio.run(update_schema())
