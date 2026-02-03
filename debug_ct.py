
import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from app.core.database import SessionLocal
from sqlalchemy import select
from app.models.credit_type import CreditType

async def main():
    async with SessionLocal() as db:
        res = await db.execute(select(CreditType))
        cts = res.scalars().all()
        print("--- CREDIT TYPES ---")
        for ct in cts:
            print(f"ID: {ct.id}, Name: {ct.name}, AplicaCompra: {ct.aplica_compra}, Cuotas: {ct.cuotas}")
        print("--------------------")

if __name__ == "__main__":
    asyncio.run(main())
