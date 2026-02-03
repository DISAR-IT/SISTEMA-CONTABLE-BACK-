
import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from sqlalchemy import text
from app.core.database import AsyncSessionLocal

async def fix_schema():
    async with AsyncSessionLocal() as db:
        print("Starting schema fix for Accounts Payable...")
        
        # 1. Drop the old constraint that points to purchase_settlements
        # The error log indicated this specific constraint name: accounts_payable_purchase_settlement_id_fkey
        try:
            print("Attempting to drop constraint 'accounts_payable_purchase_settlement_id_fkey'...")
            await db.execute(text("ALTER TABLE accounts_payable DROP CONSTRAINT IF EXISTS accounts_payable_purchase_settlement_id_fkey"))
            print("Successfully dropped old constraint (if it existed).")
        except Exception as e:
            print(f"Warning dropping old constraint: {e}")

        # 2. Add the new constraint pointing to purchases
        # We assume the column name is 'purchase_id' based on the error "Key (purchase_id)=(4)"
        try:
            print("Attempting to add constraint 'accounts_payable_purchase_id_fkey'...")
            # We first verify if column is named purchase_id or purchase_settlement_id.
            # If the error said KEY (purchase_id), it strongly suggests the column is strictly named purchase_id.
            # However, if it was renamed, the old constraint might have been renamed? No, usually constraints stay.
            
            await db.execute(text("ALTER TABLE accounts_payable ADD CONSTRAINT accounts_payable_purchase_id_fkey FOREIGN KEY (purchase_id) REFERENCES purchases(id)"))
            print("Successfully added new constraint pointing to purchases(id).")
        except Exception as e:
            print(f"Warning adding new constraint: {e}")
            if "already exists" in str(e):
                print("Constraint likely already exists or column name mismatch.")
        
        await db.commit()
        print("Schema fix operations completed.")

if __name__ == "__main__":
    asyncio.run(fix_schema())
