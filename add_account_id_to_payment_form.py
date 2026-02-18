import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from sqlalchemy import text
from app.core.database import AsyncSessionLocal


async def fix_schema():
    async with AsyncSessionLocal() as db:
        print("Starting schema update for PaymentForm...")

        # 1. Add account_id column to payment_forms
        try:
            print("Attempting to add column 'account_id' to 'payment_forms'...")
            await db.execute(
                text(
                    "ALTER TABLE payment_forms ADD COLUMN IF NOT exists account_id INTEGER"
                )
            )
            print("Successfully added 'account_id' column.")
        except Exception as e:
            print(f"Warning adding column: {e}")

        # 2. Add foreign key constraint to accounts table
        try:
            print("Attempting to add constraint 'fk_payment_forms_account_id'...")
            await db.execute(
                text(
                    "ALTER TABLE payment_forms ADD CONSTRAINT fk_payment_forms_account_id FOREIGN KEY (account_id) REFERENCES accounts(id)"
                )
            )
            print("Successfully added foreign key constraint.")
        except Exception as e:
            print(f"Warning adding constraint: {e}")
            if "already exists" in str(e):
                print("Constraint likely already exists.")

        # 3. Create index for the new column
        try:
            print("Attempting to create index 'ix_payment_forms_account_id'...")
            await db.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_payment_forms_account_id ON payment_forms (account_id)"
                )
            )
            print("Successfully created index.")
        except Exception as e:
            print(f"Warning creating index: {e}")

        await db.commit()
        print("Schema update operations completed.")


if __name__ == "__main__":
    asyncio.run(fix_schema())
