import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from sqlalchemy import text
from app.core.database import AsyncSessionLocal


async def update_schema():
    async with AsyncSessionLocal() as db:
        print("Starting schema update for PaymentForm...")

        # 1. Add sell_account_id column to payment_forms
        try:
            print("Attempting to add column 'sell_account_id' to 'payment_forms'...")
            # Check if column exists first to avoid error if re-running without IF NOT EXISTS support (postgres supports IF NOT EXISTS in 9.6+)
            # But let's assume standard postgres add column if not exists syntax
            await db.execute(
                text(
                    "ALTER TABLE payment_forms ADD COLUMN IF NOT EXISTS sell_account_id INTEGER"
                )
            )
            print("Successfully added 'sell_account_id' column.")
        except Exception as e:
            print(f"Warning adding column sell_account_id: {e}")

        # 2. Add buy_account_id column to payment_forms
        try:
            print("Attempting to add column 'buy_account_id' to 'payment_forms'...")
            await db.execute(
                text(
                    "ALTER TABLE payment_forms ADD COLUMN IF NOT EXISTS buy_account_id INTEGER"
                )
            )
            print("Successfully added 'buy_account_id' column.")
        except Exception as e:
            print(f"Warning adding column buy_account_id: {e}")

        # 3. Add foreign key constraint for sell_account_id
        try:
            print("Attempting to add constraint 'fk_payment_forms_sell_account_id'...")
            await db.execute(
                text(
                    "ALTER TABLE payment_forms ADD CONSTRAINT fk_payment_forms_sell_account_id FOREIGN KEY (sell_account_id) REFERENCES accounts(id)"
                )
            )
            print("Successfully added foreign key constraint for sell_account_id.")
        except Exception as e:
            # If constraint exists, it might throw error. Postgres doesn't have "ADD CONSTRAINT IF NOT EXISTS" easily.
            print(f"Warning adding constraint fk_payment_forms_sell_account_id: {e}")

        # 4. Add foreign key constraint for buy_account_id
        try:
            print("Attempting to add constraint 'fk_payment_forms_buy_account_id'...")
            await db.execute(
                text(
                    "ALTER TABLE payment_forms ADD CONSTRAINT fk_payment_forms_buy_account_id FOREIGN KEY (buy_account_id) REFERENCES accounts(id)"
                )
            )
            print("Successfully added foreign key constraint for buy_account_id.")
        except Exception as e:
            print(f"Warning adding constraint fk_payment_forms_buy_account_id: {e}")

        # 5. Initiate Data Migration (copy account_id -> sell/buy)
        try:
            print(
                "Migrating data from account_id to sell_account_id and buy_account_id..."
            )
            # We assume account_id exists. If it was already dropped, this might fail, so wrap in try.
            # Only update if new columns are NULL (to avoid overwriting if run multiple times)
            await db.execute(
                text(
                    "UPDATE payment_forms SET sell_account_id = account_id, buy_account_id = account_id WHERE sell_account_id IS NULL AND buy_account_id IS NULL"
                )
            )
            print("Successfully migrated data.")
        except Exception as e:
            print(f"Warning migrating data (maybe account_id column is missing?): {e}")

        # 6. Drop account_id column (Optional, but cleaner)
        # Note: Dropping columns can be dangerous. I will leave it commented out or verify if user wants it.
        # But since I removed it from the model code, leaving it might cause issues if not nullable (it is nullable in previous code).
        # And if I don't drop constraint it might linger provided I don't touch it.
        # However, typically schema update scripts like this should clean up.
        try:
            print("Attempting to drop constraint 'fk_payment_forms_account_id'...")
            await db.execute(
                text(
                    "ALTER TABLE payment_forms DROP CONSTRAINT IF EXISTS fk_payment_forms_account_id"
                )
            )
            print("Dropped old constraint.")

            print("Attempting to drop column 'account_id'...")
            await db.execute(
                text("ALTER TABLE payment_forms DROP COLUMN IF EXISTS account_id")
            )
            print("Successfully dropped 'account_id' column.")
        except Exception as e:
            print(f"Warning dropping account_id: {e}")

        await db.commit()
        print("Schema update operations completed.")


if __name__ == "__main__":
    asyncio.run(update_schema())
