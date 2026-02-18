"""
Migration: add_account_id_to_retention_types

Adds the `account_id` column (FK → accounts) to the existing `retention_types` table.

Run with:
    python3 add_account_id_to_retention_types.py
"""

import asyncio
import sys
import os

sys.path.append(os.getcwd())

from sqlalchemy import text
from app.core.database import AsyncSessionLocal


async def update_schema():
    async with AsyncSessionLocal() as db:
        print("Starting schema update for retention_types...")

        try:
            print("Adding column 'account_id' to 'retention_types'...")
            await db.execute(
                text(
                    "ALTER TABLE retention_types "
                    "ADD COLUMN IF NOT EXISTS account_id INTEGER "
                    "REFERENCES accounts(id)"
                )
            )
            print("✓ Column added.")
        except Exception as e:
            print(f"Warning: {e}")

        await db.commit()
        print("✓ Migration completed successfully.")


if __name__ == "__main__":
    asyncio.run(update_schema())
