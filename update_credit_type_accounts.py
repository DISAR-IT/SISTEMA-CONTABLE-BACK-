import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from sqlalchemy import text
from app.core.database import AsyncSessionLocal


async def update_schema():
    async with AsyncSessionLocal() as db:
        print("Starting schema update for CreditType...")

        # 1. Add sell_account_id column to credit_types
        try:
            print("Attempting to add column 'sell_account_id' to 'credit_types'...")
            await db.execute(
                text(
                    "ALTER TABLE credit_types ADD COLUMN IF NOT EXISTS sell_account_id INTEGER"
                )
            )
            print("Successfully added 'sell_account_id' column.")
        except Exception as e:
            print(f"Warning adding column sell_account_id: {e}")

        # 2. Add buy_account_id column to credit_types
        try:
            print("Attempting to add column 'buy_account_id' to 'credit_types'...")
            await db.execute(
                text(
                    "ALTER TABLE credit_types ADD COLUMN IF NOT EXISTS buy_account_id INTEGER"
                )
            )
            print("Successfully added 'buy_account_id' column.")
        except Exception as e:
            print(f"Warning adding column buy_account_id: {e}")

        # 3. Add foreign key constraint for sell_account_id
        try:
            print("Attempting to add constraint 'fk_credit_types_sell_account_id'...")
            await db.execute(
                text(
                    "ALTER TABLE credit_types ADD CONSTRAINT fk_credit_types_sell_account_id FOREIGN KEY (sell_account_id) REFERENCES accounts(id)"
                )
            )
            print("Successfully added foreign key constraint for sell_account_id.")
        except Exception as e:
            print(f"Warning adding constraint fk_credit_types_sell_account_id: {e}")

        # 4. Add foreign key constraint for buy_account_id
        try:
            print("Attempting to add constraint 'fk_credit_types_buy_account_id'...")
            await db.execute(
                text(
                    "ALTER TABLE credit_types ADD CONSTRAINT fk_credit_types_buy_account_id FOREIGN KEY (buy_account_id) REFERENCES accounts(id)"
                )
            )
            print("Successfully added foreign key constraint for buy_account_id.")
        except Exception as e:
            print(f"Warning adding constraint fk_credit_types_buy_account_id: {e}")

        await db.commit()
        print("Schema update operations completed.")


if __name__ == "__main__":
    asyncio.run(update_schema())
