from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, desc
from sqlalchemy.orm import selectinload

from app.models.transit import Transit, TransitDetail, TransitStatus
from app.schemas.transit import TransitCreate, TransitResponse, TransitProductResponse
from app.models.user import User
from app.models.product import Product
from fastapi import HTTPException
from app.models.common import TaxType
from app.services.inventory_service import InventoryService
from app.schemas.stock import StockMovementCreate

class TransitService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_transit(self, transit_in: TransitCreate, user_id: int, company_id: int) -> Transit:
        # Create Transit Header
        transit = Transit(
            company_id=company_id,
            created_by=user_id,
            invoice_number=transit_in.invoice_number,
            motivo=transit_in.motivo,
            status=TransitStatus.IN_PROCESS.value
        )
        self.db.add(transit)
        await self.db.flush() # Get ID

        # Create Details
        total_products = 0
        for prod_in in transit_in.products:
            detail = TransitDetail(
                transit_id=transit.id,
                product_id=prod_in.product_id,
                quantity=prod_in.quantity
            )
            self.db.add(detail)
            
        await self.db.commit()
        await self.db.refresh(transit)
        return transit

    async def list_transits(self, company_id: int, invoice_number: Optional[str] = None, created_by: Optional[int] = None, status: Optional[str] = None) -> List[TransitResponse]:
        query = select(Transit).where(
            Transit.company_id == company_id
        )
        
        if invoice_number:
            query = query.where(Transit.invoice_number.ilike(f"%{invoice_number}%"))
        if created_by:
            query = query.where(Transit.created_by == created_by)
        if status:
            query = query.where(Transit.status == status)
            
        query = query.options(
            selectinload(Transit.created_by_user),
            selectinload(Transit.details).selectinload(TransitDetail.product)
        ).order_by(desc(Transit.created_at))

        result = await self.db.execute(query)
        transits = result.scalars().all()

        responses = []
        for t in transits:
            total_qty = sum(d.quantity for d in t.details)
            details_resp = [
                TransitProductResponse(
                    product_id=d.product_id,
                    product_name=d.product.name if d.product else "Producto desconocido",
                    quantity=d.quantity
                ) for d in t.details
            ]
            
            responses.append(TransitResponse(
                id=t.id,
                created_at=t.created_at,
                invoice_number=t.invoice_number,
                motivo=t.motivo,
                status=t.status,
                created_by_name=t.created_by_user.full_name if t.created_by_user else "Desconocido",
                total_products=total_qty,
                products=details_resp
            ))
            
        return responses

    async def delete_transit(self, transit_id: int, company_id: int) -> bool:
        query = select(Transit).where(Transit.id == transit_id, Transit.company_id == company_id)
        result = await self.db.execute(query)
        transit = result.scalar_one_or_none()
        
        if not transit:
            raise HTTPException(status_code=404, detail="Tránsito no encontrado")
            
        if transit.status == TransitStatus.AUTHORIZED.value:
             # Opcional: Impedir borrar si ya está autorizado? 
             # El user no especificó restricción pero suele ser buena práctica.
             # Por ahora permitimos borrar o seguimos lógica simple.
             pass

        await self.db.delete(transit)
        await self.db.commit()
        return True

    async def authorize_transit(self, transit_id: int, company_id: int, user_id: int, warehouse_id: int) -> Transit:
        # Eager load details for stock movement creation
        query = select(Transit).where(Transit.id == transit_id, Transit.company_id == company_id).options(
             selectinload(Transit.details)
        )
        result = await self.db.execute(query)
        transit = result.scalar_one_or_none()

        if not transit:
             raise HTTPException(status_code=404, detail="Tránsito no encontrado")

        if transit.status == TransitStatus.AUTHORIZED.value:
            raise HTTPException(status_code=400, detail="El tránsito ya está autorizado")

        # Register stock movements
        inventory_service = InventoryService(self.db)
        
        for detail in transit.details:
            stock_data = StockMovementCreate(
                warehouse_id=warehouse_id,
                type="INPUT",
                quantity=detail.quantity,
                reason=transit.invoice_number or f"Transito #{transit.id}",
                observation="paso de transito"
            )
            await inventory_service.register_stock_movement(
                company_id=company_id,
                data=stock_data,
                product_id=detail.product_id,
                commit=False # We commit at the end
            )

        transit.status = TransitStatus.AUTHORIZED.value
        
        await self.db.commit()
        await self.db.refresh(transit)
        return transit
