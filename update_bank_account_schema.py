import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from sqlalchemy import text
from app.core.database import AsyncSessionLocal


async def update_schema():
    async with AsyncSessionLocal() as db:
        print("Starting schema update for BankAccount...")

        # 1. Add account_id column to bank_accounts
        try:
            print("Attempting to add column 'account_id' to 'bank_accounts'...")
            await db.execute(
                text(
                    "ALTER TABLE bank_accounts ADD COLUMN IF NOT EXISTS account_id INTEGER"
                )
            )
            print("Successfully added 'account_id' column.")
        except Exception as e:
            print(f"Warning adding column account_id: {e}")

        # 2. Add foreign key constraint
        try:
            print("Attempting to add constraint 'fk_bank_accounts_account_id'...")
            await db.execute(
                text(
                    "ALTER TABLE bank_accounts ADD CONSTRAINT fk_bank_accounts_account_id FOREIGN KEY (account_id) REFERENCES accounts(id)"
                )
            )
            print("Successfully added foreign key constraint for account_id.")
        except Exception as e:
            print(f"Warning adding constraint fk_bank_accounts_account_id: {e}")

        await db.commit()
        print("Schema update operations completed.")


if __name__ == "__main__":
    asyncio.run(update_schema())
