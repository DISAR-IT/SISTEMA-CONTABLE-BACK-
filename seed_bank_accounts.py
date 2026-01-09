#!/usr/bin/env python3
"""
Seeder para poblar la tabla bank_accounts para la empresa techcorp
"""

import asyncio
import sys
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models import Company
from app.models.treasury import BankAccount, BankAccountType

async def seed_bank_accounts():
    async with AsyncSessionLocal() as session:
        # 1. Buscar la empresa 'techcorp'
        stmt = select(Company).where(Company.slug == "techcorp")
        result = await session.execute(stmt)
        company = result.scalar_one_or_none()

        if not company:
            print("Error: La empresa 'techcorp' no existe. Ejecuta primero seed_multi_tenant.py")
            return

        print(f"Encontrada empresa: {company.name} (ID: {company.id})")

        # 2. Definir los datos a insertar
        # Banco | Numero Cuenta | Tipo Cuenta | Cuenta Contable | Pago Tarjeta | Cash
        accounts_data = [
            {
                "bank_name": "Banco Del Pacifico",
                "account_number": "7785135",
                "type": BankAccountType.CHECKING, # Corriente
                "accounting_account": "1110202 - B.PACIFICO CTA 07785135",
                "allows_card_payment": False,
                "is_cash": True
            },
            {
                "bank_name": "Banecuador",
                "account_number": "3001245866",
                "type": BankAccountType.CHECKING,
                "accounting_account": "1110201 - B.BANECUADOR CTA CTE 3001245866",
                "allows_card_payment": False,
                "is_cash": True
            },
            {
                "bank_name": "Banco Bolivariano",
                "account_number": "5065016966",
                "type": BankAccountType.CHECKING,
                "accounting_account": "1110208 - B BOLIVARIANO CTA CTE 5065016966",
                "allows_card_payment": False,
                "is_cash": False
            },
            {
                "bank_name": "Banco Internacional",
                "account_number": "800638421",
                "type": BankAccountType.CHECKING,
                "accounting_account": "1110203 - B.INTERNACIONAL CTA CTE 0800638421",
                "allows_card_payment": False,
                "is_cash": True
            },
            {
                "bank_name": "Banco De Guayaquil",
                "account_number": "41320907",
                "type": BankAccountType.CHECKING,
                "accounting_account": "1110212 - BANCO GUAYAQUIL 41320907",
                "allows_card_payment": False,
                "is_cash": True
            },
            {
                "bank_name": "Banco Produbanco",
                "account_number": "2005301579",
                "type": BankAccountType.CHECKING,
                "accounting_account": "1110211 - BANCO PRODUBANCO CTA CTE 02005301579",
                "allows_card_payment": False,
                "is_cash": False
            },
            {
                "bank_name": "Banco Pichincha",
                "account_number": "2100215153",
                "type": BankAccountType.CHECKING,
                "accounting_account": "1110204 - PICHINCHA",
                "allows_card_payment": False,
                "is_cash": True
            },
            {
                "bank_name": "Banco De Machala",
                "account_number": "1140157011",
                "type": BankAccountType.SAVINGS, # Ahorros
                "accounting_account": "1110205 - B.MACHALA CTA CTE",
                "allows_card_payment": False,
                "is_cash": True
            },
            {
                "bank_name": "Banco Pichincha",
                "account_number": "2100295323",
                "type": BankAccountType.SAVINGS,
                "accounting_account": "1120212 - MARIA ALBAN",
                "allows_card_payment": False,
                "is_cash": False
            },
            {
                "bank_name": "Banco Del Pacifico",
                "account_number": "1050809636",
                "type": BankAccountType.SAVINGS,
                "accounting_account": "1120212 - MARIA ALBAN",
                "allows_card_payment": False,
                "is_cash": False
            }
        ]

        # 3. Insertar registros
        count = 0
        for data in accounts_data:
            # Verificar si ya existe para evitar duplicados (opcional, pero buena práctica)
            stmt = select(BankAccount).where(
                BankAccount.company_id == company.id,
                BankAccount.account_number == data["account_number"]
            )
            result = await session.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                print(f"La cuenta {data['account_number']} ya existe, actualizando...")
                for key, value in data.items():
                    setattr(existing, key, value)
            else:
                print(f"Creando cuenta {data['account_number']} - {data['bank_name']}")
                new_account = BankAccount(
                    company_id=company.id,
                    **data
                )
                session.add(new_account)
                count += 1
        
        await session.commit()
        print(f"Se proceso correctamente. {count} cuentas nuevas insertadas.")

if __name__ == "__main__":
    asyncio.run(seed_bank_accounts())
