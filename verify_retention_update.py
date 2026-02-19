import asyncio
import httpx
import sys
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, text
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.models.company import Company
from app.models.retention import RetentionType

BASE_URL = "http://0.0.0.0:8002/api/v1"

# Database setup for user creation
DATABASE_URL = str(settings.DATABASE_URL)
if DATABASE_URL.startswith("sqlite"):
    DATABASE_URL = DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")
else:
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")

engine = create_async_engine(DATABASE_URL)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

TEST_USER_EMAIL = "test_updater@example.com"
TEST_PASSWORD = "password123"


async def create_test_user_and_company():
    async with AsyncSessionLocal() as session:
        # Check if user exists
        result = await session.execute(
            select(User).where(User.email == TEST_USER_EMAIL)
        )
        user = result.scalar_one_or_none()

        company_id = 1

        # Check/Create Company if needed (assuming company 1 exists or we create it)
        # For simplicity, we assume company 1 exists as per user context usually.
        # But let's check.
        result = await session.execute(select(Company).where(Company.id == 1))
        company = result.scalar_one_or_none()
        if not company:
            company = Company(
                id=1,
                name="Test Company",
                ruc="1234567890001",
                email="test@company.com",
                address="Test Address",
                phone="1234567890",
            )
            session.add(company)
            await session.commit()
            company_id = company.id
        else:
            company_id = company.id

        if not user:
            print("Creating test user...")
            user = User(
                email=TEST_USER_EMAIL,
                username="test_updater",
                full_name="Test Updater",
                hashed_password=get_password_hash(TEST_PASSWORD),
                role=UserRole.ADMIN,
                is_active=True,
                is_verified=True,
                company_id=company_id,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
        else:
            print("Test user already exists.")
            # Ensure password matches
            user.hashed_password = get_password_hash(TEST_PASSWORD)
            session.add(user)
            await session.commit()

        # Ensure at least one retention type exists for testing
        result = await session.execute(
            select(RetentionType).where(RetentionType.company_id == company_id)
        )
        rt = result.scalars().first()
        if not rt:
            print("Creating test retention type...")
            rt = RetentionType(
                name="Test Ret Type",
                code="312",
                percentage=10.0,
                type="RENTA",
                company_id=company_id,
                description="Test",
            )
            session.add(rt)
            await session.commit()

        return rt.id


async def login(client):
    try:
        resp = await client.post(
            f"{BASE_URL}/login/access-token",
            data={"username": TEST_USER_EMAIL, "password": TEST_PASSWORD},
        )
        if resp.status_code == 200:
            token = resp.json()["access_token"]
            return {"Authorization": f"Bearer {token}"}
        else:
            print(f"Login failed: {resp.status_code} {resp.text}")
    except Exception as e:
        print(f"Login exception: {e}")
    return {}


async def main():
    try:
        retention_type_id = await create_test_user_and_company()
    except Exception as e:
        print(f"Failed to setup test user/data: {e}")
        return

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Attempt login
        headers = await login(client)
        if not headers:
            print("Could not login. Exiting.")
            return

        # 1. Get a supplier
        supplier_id = 1
        try:
            resp = await client.get(f"{BASE_URL}/suppliers/", headers=headers)
            if resp.status_code == 200 and resp.json()["data"]:
                supplier_id = resp.json()["data"][0]["id"]
            else:
                print("No suppliers found, creating one...")
                # Create supplier logic if needed, but likely one exists.
                # Just fail if none.
                if not resp.json().get("data"):
                    print("Cannot test without supplier.")
                    return
        except Exception as e:
            print(f"Error fetching suppliers: {e}")
            return

        print(f"Using supplier_id: {supplier_id}")
        print(f"Using retention_type_id: {retention_type_id}")

        create_payload = {
            "supplier_id": supplier_id,
            "issue_date": "2025-01-01",
            "items": [
                {
                    "retention_type_id": retention_type_id,
                    "tax_base": 100,
                    "percentage": 10,
                    "retained_value": 10,
                }
            ],
            "subtotal": 100,
            "taxable_total": 100,
            "replaceable_total": 0,
            "iva": 12,
        }

        print("Creating retention...")
        resp = await client.post(
            f"{BASE_URL}/retentions/", json=create_payload, headers=headers
        )
        if resp.status_code not in [200, 201]:
            print(f"Failed to create retention: {resp.text}")
            return

        retention = resp.json()["data"]
        retention_id = retention["id"]
        print(f"Created retention ID: {retention_id}")

        # 2. Update the retention
        update_payload = {
            "issue_date": "2025-12-29",
            "items": [
                {
                    "retention_type_id": retention_type_id,
                    "tax_base": 200,
                    "percentage": 10,
                    "retained_value": 20,
                }
            ],
            "subtotal": 200,
            "taxable_total": 200,
            "replaceable_total": 0,
            "iva": 24,
            "supplier_id": supplier_id,
        }

        print("Updating retention...")
        resp = await client.put(
            f"{BASE_URL}/retentions/{retention_id}",
            json=update_payload,
            headers=headers,
        )

        if resp.status_code != 200:
            print(f"Failed to update: {resp.status_code} {resp.text}")

            # Additional debug info
            if resp.status_code == 422:
                print("Validation Error Details:")
                print(resp.json())
            return

        updated = resp.json()["data"]
        print("Update successful!")
        print(
            f"Old Issue Date: {retention['issue_date']} -> New Issue Date: {updated['issue_date']}"
        )
        print(
            f"Old Retained Value: {retention['items'][0]['retained_value']} -> New Retained Value: {updated['items'][0]['retained_value']}"
        )

        # 3. Clean up (delete)
        print("Deleting retention...")
        await client.delete(f"{BASE_URL}/retentions/{retention_id}", headers=headers)
        print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
