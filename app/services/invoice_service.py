from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload
from datetime import date

from app.core.exceptions import NotFoundException, ConflictException, BusinessLogicException
from app.models.invoice import Invoice, InvoiceItem, InvoiceStatus, PaymentMethod
from app.schemas.invoice import InvoiceCreate, InvoiceUpdate, InvoiceSearch
from app.schemas.common import PaginationParams


class InvoiceService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_invoice_by_id(self, invoice_id: int) -> Optional[Invoice]:
        """Obtener factura por ID"""
        result = await self.db.execute(
            select(Invoice)
            .options(
                selectinload(Invoice.client),
                selectinload(Invoice.created_by_user),
                selectinload(Invoice.items)
            )
            .where(Invoice.id == invoice_id)
        )
        return result.scalar_one_or_none()
    
    async def get_invoice_by_number(self, invoice_number: str) -> Optional[Invoice]:
        """Obtener factura por número"""
        result = await self.db.execute(
            select(Invoice).where(Invoice.invoice_number == invoice_number)
        )
        return result.scalar_one_or_none()
    
    async def get_invoices(
        self, 
        pagination: PaginationParams,
        search_params: Optional[InvoiceSearch] = None
    ) -> tuple[List[Invoice], int]:
        """Obtener lista de facturas con paginación"""
        query = select(Invoice).options(
            selectinload(Invoice.client),
            selectinload(Invoice.created_by_user)
        )
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Invoice.invoice_number.ilike(search_term)) |
                    (Invoice.notes.ilike(search_term))
                )
            if search_params.client_id:
                query = query.where(Invoice.client_id == search_params.client_id)
            if search_params.status:
                query = query.where(Invoice.status == search_params.status)
            if search_params.payment_method:
                query = query.where(Invoice.payment_method == search_params.payment_method)
            if search_params.date_from:
                query = query.where(Invoice.issue_date >= search_params.date_from)
            if search_params.date_to:
                query = query.where(Invoice.issue_date <= search_params.date_to)
        
        # Contar total
        count_query = select(Invoice.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        invoices = result.scalars().all()
        
        return invoices, total
    
    async def create_invoice(self, invoice_data: InvoiceCreate, user_id: int) -> Invoice:
        """Crear nueva factura"""
        # Generar número de factura único
        invoice_number = await self._generate_invoice_number()
        
        # Crear factura
        invoice_dict = invoice_data.dict(exclude={'items'})
        invoice = Invoice(
            **invoice_dict,
            invoice_number=invoice_number,
            created_by_user_id=user_id
        )
        
        self.db.add(invoice)
        await self.db.flush()  # Para obtener el ID de la factura
        
        # Crear items de la factura
        for item_data in invoice_data.items:
            item = InvoiceItem(
                **item_data.dict(),
                invoice_id=invoice.id
            )
            self.db.add(item)
        
        await self.db.commit()
        await self.db.refresh(invoice)
        
        return invoice
    
    async def update_invoice(self, invoice_id: int, invoice_data: InvoiceUpdate) -> Invoice:
        """Actualizar factura"""
        invoice = await self.get_invoice_by_id(invoice_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        # Verificar que la factura no esté emitida o pagada
        if invoice.status in [InvoiceStatus.ISSUED, InvoiceStatus.PAID]:
            raise BusinessLogicException("No se puede modificar una factura emitida o pagada")
        
        # Actualizar campos
        update_data = invoice_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(Invoice)
                .where(Invoice.id == invoice_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(invoice)
        
        return invoice
    
    async def delete_invoice(self, invoice_id: int) -> bool:
        """Eliminar factura"""
        invoice = await self.get_invoice_by_id(invoice_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        # Verificar que la factura no esté emitida o pagada
        if invoice.status in [InvoiceStatus.ISSUED, InvoiceStatus.PAID]:
            raise BusinessLogicException("No se puede eliminar una factura emitida o pagada")
        
        # Eliminar items primero
        await self.db.execute(
            delete(InvoiceItem).where(InvoiceItem.invoice_id == invoice_id)
        )
        
        # Eliminar factura
        await self.db.execute(
            delete(Invoice).where(Invoice.id == invoice_id)
        )
        await self.db.commit()
        
        return True
    
    async def issue_invoice(self, invoice_id: int) -> Invoice:
        """Emitir factura"""
        invoice = await self.get_invoice_by_id(invoice_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        if invoice.status != InvoiceStatus.DRAFT:
            raise BusinessLogicException("Solo se pueden emitir facturas en borrador")
        
        # Cambiar estado a emitida
        await self.db.execute(
            update(Invoice)
            .where(Invoice.id == invoice_id)
            .values(status=InvoiceStatus.ISSUED)
        )
        await self.db.commit()
        await self.db.refresh(invoice)
        
        return invoice
    
    async def cancel_invoice(self, invoice_id: int) -> Invoice:
        """Anular factura"""
        invoice = await self.get_invoice_by_id(invoice_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        if invoice.status == InvoiceStatus.PAID:
            raise BusinessLogicException("No se puede anular una factura pagada")
        
        # Cambiar estado a anulada
        await self.db.execute(
            update(Invoice)
            .where(Invoice.id == invoice_id)
            .values(status=InvoiceStatus.CANCELLED)
        )
        await self.db.commit()
        await self.db.refresh(invoice)
        
        return invoice
    
    async def pay_invoice(self, invoice_id: int, payment_method: PaymentMethod) -> Invoice:
        """Marcar factura como pagada"""
        invoice = await self.get_invoice_by_id(invoice_id)
        if not invoice:
            raise NotFoundException("Factura no encontrada")
        
        if invoice.status != InvoiceStatus.ISSUED:
            raise BusinessLogicException("Solo se pueden pagar facturas emitidas")
        
        # Cambiar estado a pagada
        await self.db.execute(
            update(Invoice)
            .where(Invoice.id == invoice_id)
            .values(
                status=InvoiceStatus.PAID,
                payment_method=payment_method,
                payment_date=date.today()
            )
        )
        await self.db.commit()
        await self.db.refresh(invoice)
        
        return invoice
    
    async def _generate_invoice_number(self) -> str:
        """Generar número de factura único"""
        # TODO: Implementar lógica para generar números secuenciales
        # Por ahora usar timestamp
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        return f"FAC-{timestamp}"
