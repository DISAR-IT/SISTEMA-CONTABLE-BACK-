import asyncio
from unittest.mock import MagicMock, AsyncMock
from app.services.seller_service import SellerService
from app.schemas.common import PaginationParams
from app.schemas.seller import SellerCreate

async def verify_seller_service():
    print("Verifying SellerService...")
    
    # Mock DB Session
    mock_db = AsyncMock()
    service = SellerService(mock_db)
    
    # Test get_sellers with emission_point_id
    print("\nTest 1: get_sellers with emission_point_id")
    company_id = 1
    emission_point_id = 99
    pagination = PaginationParams(page=1, size=10)
    
    # We need to mock the execution result
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_result.fetchall.return_value = []
    mock_db.execute.return_value = mock_result
    
    await service.get_sellers(company_id, pagination, emission_point_id=emission_point_id)
    
    # Verify logic by inspecting calls (simplified, as we can't easily inspect the SQL object construction without more complex mocking, 
    # but we can ensure it runs without error and accepts the argument)
    print("get_sellers executed successfully with emission_point_id argument.")

    # Test create_seller with emission_point_id
    print("\nTest 2: create_seller with emission_point_id")
    seller_data = SellerCreate(
        identification="1722222222",
        full_name="Test Seller",
        seller_type="persona_natural",
        is_taxpayer=True,
        retention_percentage=0
    )
    
    # Mock existing check
    service.get_seller_by_identification = AsyncMock(return_value=None)
    
    await service.create_seller(seller_data, company_id, emission_point_id=emission_point_id)
    
    # Verify that add was called and the object has the correct point_emission_id
    added_obj = mock_db.add.call_args[0][0]
    if added_obj.point_emission_id == emission_point_id:
        print("SUCCESS: Seller created with correct point_emission_id.")
    else:
        print(f"FAILURE: Seller created with point_emission_id={added_obj.point_emission_id}, expected {emission_point_id}")

if __name__ == "__main__":
    asyncio.run(verify_seller_service())
