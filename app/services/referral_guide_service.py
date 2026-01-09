from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, desc, or_
from sqlalchemy.orm import selectinload
from datetime import date

from app.core.exceptions import NotFoundException, ConflictException
from app.models.referral_guide import ReferralGuide, ReferralGuideItem, ReferralGuideStatus, ReferralGuideType
from app.models.product import Product
from app.models.warehouse import Warehouse
from app.models.supplier import Supplier
from app.models.invoice import Invoice
from app.models.sales_note import SalesNote
from app.models.user import User
from app.schemas.referral_guide import ReferralGuideCreate, ReferralGuideUpdate, ReferralGuideSearch
from app.schemas.common import PaginationParams

class ReferralGuideService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_next_sequential(self, company_id: int, establishment_id: int) -> str:
        """
        Genera el siguiente secuencial para la guía de remisión.
        Formato: EEE-PPP-S...S (similar a facturas)
        EEE: Establecimiento (3 dígitos)
        PPP: Punto de emisión (fijo '001')
        S...S: Secuencial (9 dígitos)
        """
        result = await self.db.execute(
            select(ReferralGuide)
            .where(
                ReferralGuide.company_id == company_id,
                ReferralGuide.establishment_id == establishment_id
            )
            .order_by(ReferralGuide.id.desc())
            .limit(1)
        )
        last_guide = result.scalar_one_or_none()
        
        estab_code = str(establishment_id).zfill(3)
        pto_emision = "001"
        
        if not last_guide or not getattr(last_guide, "sequential", None):
            next_seq = "000000001"
            return f"{estab_code}-{pto_emision}-{next_seq}"
        
        try:
            last_seq_str = str(last_guide.sequential)
            # Extraer últimos 9 dígitos
            parts = last_seq_str.split('-')
            if len(parts) == 3:
                last_num = int(parts[2])
                next_seq = str(last_num + 1).zfill(9)
            else:
                 # Fallback
                next_seq = "000000001"
            return f"{estab_code}-{pto_emision}-{next_seq}"
        except Exception:
             return f"{estab_code}-{pto_emision}-000000001"

    async def get_referral_guide_by_id(self, guide_id: int, company_id: int) -> Optional[ReferralGuide]:
        query = select(ReferralGuide).options(
             selectinload(ReferralGuide.items).selectinload(ReferralGuideItem.product),
             selectinload(ReferralGuide.warehouse_origin),
             selectinload(ReferralGuide.warehouse_destination),
             selectinload(ReferralGuide.supplier),
             selectinload(ReferralGuide.invoice),
             selectinload(ReferralGuide.sales_note)
        ).where(ReferralGuide.id == guide_id, ReferralGuide.company_id == company_id)
        
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_referral_guides(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[ReferralGuideSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> Tuple[List[ReferralGuide], int]:
        
        query = select(ReferralGuide).options(
             selectinload(ReferralGuide.items).selectinload(ReferralGuideItem.product),
             selectinload(ReferralGuide.warehouse_origin),
             selectinload(ReferralGuide.warehouse_destination),
             selectinload(ReferralGuide.supplier),
             selectinload(ReferralGuide.invoice),
             selectinload(ReferralGuide.sales_note)
        ).where(ReferralGuide.company_id == company_id)

        if point_emission_id:
            query = query.where(ReferralGuide.point_emission_id == point_emission_id)

        if search_params:
            if search_params.search:
                term = f"%{search_params.search}%"
                query = query.where(
                    or_(
                        ReferralGuide.sequential.ilike(term),
                        ReferralGuide.plate.ilike(term),
                        ReferralGuide.reason.ilike(term)
                    )
                )
            if search_params.start_date:
                query = query.where(ReferralGuide.issue_date >= search_params.start_date)
            if search_params.end_date:
                query = query.where(ReferralGuide.issue_date <= search_params.end_date)
            if search_params.status:
                query = query.where(ReferralGuide.status == search_params.status)
            if search_params.sri_status:
                query = query.where(ReferralGuide.sri_status == search_params.sri_status)
            if search_params.warehouse_origin_id:
                query = query.where(ReferralGuide.warehouse_origin_id == search_params.warehouse_origin_id)
            if search_params.warehouse_destination_id:
                query = query.where(ReferralGuide.warehouse_destination_id == search_params.warehouse_destination_id)

        # Ordenar por fecha descendente
        query = query.order_by(desc(ReferralGuide.issue_date), desc(ReferralGuide.id))

        # Count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()

        # Paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        guides = result.scalars().all()
        
        return guides, total

    async def create_referral_guide(
        self, 
        data: ReferralGuideCreate, 
        company_id: int, 
        user_id: int,
        establishment_id: int,
        point_emission_id: Optional[int] = None
    ) -> ReferralGuide:
        
        # Validar bodegas
        w_origin = await self.db.get(Warehouse, data.warehouse_origin_id)
        if not w_origin or w_origin.company_id != company_id:
             raise NotFoundException("Bodega de origen no encontrada o no pertenece a la empresa")
        
        w_dest = await self.db.get(Warehouse, data.warehouse_destination_id)
        if not w_dest or w_dest.company_id != company_id:
             raise NotFoundException("Bodega de destino no encontrada o no pertenece a la empresa")
             
        # Generar secuencial
        sequential = await self._get_next_sequential(company_id, establishment_id)
        
        # Crear objeto principal
        guide_dict = data.model_dump(exclude={'items', 'note_sale_id'})
        guide_dict['company_id'] = company_id
        guide_dict['created_by_user_id'] = user_id
        guide_dict['establishment_id'] = establishment_id
        guide_dict['point_emission_id'] = point_emission_id
        guide_dict['sequential'] = sequential
        
        # Mapear alias de sales_note_id si viene
        if data.note_sale_id:
            guide_dict['sales_note_id'] = data.note_sale_id
            
        new_guide = ReferralGuide(**guide_dict)
        self.db.add(new_guide)
        await self.db.flush()
        
        # Crear items
        for item_data in data.items:
            product = await self.db.get(Product, item_data.product_id)
            if not product or product.company_id != company_id:
                 raise NotFoundException(f"Producto {item_data.product_id} no encontrado")
            
            new_item = ReferralGuideItem(
                referral_guide_id=new_guide.id,
                product_id=product.id,
                quantity=item_data.quantity,
                code=product.code,
                name=product.name,
                unit_measure=getattr(product, 'unit_measure', None) # Asumiendo que producto tenga este campo, sino None
            )
            self.db.add(new_item)
            
        await self.db.commit()
        await self.db.refresh(new_guide)
        
        return await self.get_referral_guide_by_id(new_guide.id, company_id)

    async def update_referral_guide(
        self,
        guide_id: int,
        data: ReferralGuideUpdate,
        company_id: int
    ) -> ReferralGuide:
        guide = await self.get_referral_guide_by_id(guide_id, company_id)
        if not guide:
            raise NotFoundException("Guía de remisión no encontrada")
            
        update_data = data.model_dump(exclude_unset=True)
        
        # Mapeo de alias si es necesario, aunque en Update usamos el nombre de campo BD directo 'sales_note_id' en el schema
        
        if update_data:
            await self.db.execute(
                update(ReferralGuide)
                .where(ReferralGuide.id == guide_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(guide)
            
        return await self.get_referral_guide_by_id(guide_id, company_id)

    async def delete_referral_guide(self, guide_id: int, company_id: int) -> bool:
        guide = await self.get_referral_guide_by_id(guide_id, company_id)
        if not guide:
             raise NotFoundException("Guía de remisión no encontrada")
             
        # Validar si se puede eliminar (ej. solo si no está autorizada por el SRI)
        if guide.sri_status == 'Autorizado': # O usar Enum
             raise ConflictException("No se puede eliminar una guía autorizada por el SRI")
             
        await self.db.delete(guide)
        await self.db.commit()
        return True
