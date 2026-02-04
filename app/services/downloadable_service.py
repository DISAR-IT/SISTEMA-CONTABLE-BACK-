from typing import List, Optional, Union
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from datetime import date

from app.models.invoice import Invoice
from app.models.credit_note import CreditNote
from app.models.retention import Retention
from app.models.purchase import Purchase
from app.models.referral_guide import ReferralGuide
from app.models.sales_note import SalesNote
from app.models.supplier_credit_note import SupplierCreditNote
from app.models.client import Client
from app.models.supplier import Supplier
from app.schemas.downloadable import (
    DownloadableType, 
    DownloadableSearch,
    InvoiceDownloadable,
    InvoiceItemDownloadable,
    CreditNoteDownloadable,
    CreditNoteItemDownloadable,
    RetentionDownloadable,
    RetentionItemDownloadable,
    PurchaseDownloadable,
    PurchaseItemDownloadable,
    ReferralGuideDownloadable,
    ReferralGuideItemDownloadable,
    SalesNoteDownloadable,
    SalesNoteItemDownloadable,
    SupplierCreditNoteDownloadable,
    SupplierCreditNoteItemDownloadable
)
from app.schemas.common import PaginationParams
from app.core.exceptions import ValidationException


class DownloadableService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_downloadables(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[Union[
        InvoiceDownloadable,
        CreditNoteDownloadable,
        RetentionDownloadable,
        PurchaseDownloadable,
        ReferralGuideDownloadable,
        SalesNoteDownloadable,
        SupplierCreditNoteDownloadable
    ]], int]:
        """
        Obtener documentos descargables según el tipo especificado.
        Aplica filtros de fecha y paginación.
        """
        document_type = search_params.document_type
        
        if document_type == DownloadableType.INVOICES:
            return await self._get_invoices(company_id, pagination, search_params, point_emission_id)
        elif document_type == DownloadableType.CREDIT_NOTES:
            return await self._get_credit_notes(company_id, pagination, search_params, point_emission_id)
        elif document_type == DownloadableType.RETENTIONS:
            return await self._get_retentions(company_id, pagination, search_params, point_emission_id)
        elif document_type == DownloadableType.PURCHASES:
            return await self._get_purchases(company_id, pagination, search_params, point_emission_id)
        elif document_type == DownloadableType.REFERRAL_GUIDES:
            return await self._get_referral_guides(company_id, pagination, search_params, point_emission_id)
        elif document_type == DownloadableType.SALES_NOTES:
            return await self._get_sales_notes(company_id, pagination, search_params, point_emission_id)
        elif document_type == DownloadableType.SUPPLIER_CREDIT_NOTES:
            return await self._get_supplier_credit_notes(company_id, pagination, search_params, point_emission_id)
        else:
            raise ValidationException(f"Tipo de documento no soportado: {document_type}")
    
    async def _get_invoices(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[InvoiceDownloadable], int]:
        """Obtener facturas con filtros"""
        from app.models.invoice import InvoiceItem
        
        query = select(Invoice).options(
            selectinload(Invoice.client),
            selectinload(Invoice.items)
        ).where(Invoice.company_id == company_id)
        
        if point_emission_id:
            query = query.where(Invoice.point_emission_id == point_emission_id)
        
        # Filtros de fecha
        if search_params.date_from:
            query = query.where(Invoice.issue_date >= search_params.date_from)
        if search_params.date_to:
            query = query.where(Invoice.issue_date <= search_params.date_to)
        
        # Búsqueda por texto
        if search_params.search:
            search_term = f"%{search_params.search}%"
            query = query.where(
                (Invoice.invoice_number.ilike(search_term)) |
                (Invoice.notes.ilike(search_term))
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Aplicar paginación y ordenar por fecha descendente
        query = query.order_by(Invoice.issue_date.desc(), Invoice.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        invoices = result.scalars().all()
        
        # Convertir a schema de respuesta
        downloadables = []
        for invoice in invoices:
            client_name = invoice.client.display_name if invoice.client else None
            items = [InvoiceItemDownloadable(
                id=item.id,
                product_id=item.product_id,
                service_id=item.service_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                subtotal=item.subtotal,
                iva_amount=item.iva_amount,
                ice_amount=item.ice_amount,
                irbpnr_amount=item.irbpnr_amount,
                total_amount=item.total_amount
            ) for item in (invoice.items or [])]
            
            downloadables.append(InvoiceDownloadable(
                id=invoice.id,
                invoice_number=invoice.invoice_number,
                client_name=client_name,
                issue_date=invoice.issue_date,
                due_date=invoice.due_date,
                status=invoice.status.value if hasattr(invoice.status, 'value') else invoice.status,
                subtotal_15=invoice.subtotal_15,
                subtotal_5=invoice.subtotal_5,
                subtotal_0=invoice.subtotal_0,
                subtotal_objeto=invoice.subtotal_objeto,
                subtotal_exento=invoice.subtotal_exento,
                iva_amount_15=invoice.iva_amount_15,
                iva_amount_5=invoice.iva_amount_5,
                ice_amount=invoice.ice_amount,
                irbpnr_amount=invoice.irbpnr_amount,
                discount_amount=invoice.discount_amount,
                total_amount=invoice.total_amount,
                access_code=invoice.access_code,
                no_authorization=invoice.no_authorization,
                xml_content=invoice.xml_content,
                created_at=invoice.created_at,
                items=items
            ))
        
        return downloadables, total
    
    async def _get_credit_notes(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[CreditNoteDownloadable], int]:
        """Obtener notas de crédito con filtros"""
        from app.models.credit_note import CreditNoteItem
        
        query = select(CreditNote).options(
            selectinload(CreditNote.items)
        ).where(CreditNote.company_id == company_id)
        
        if point_emission_id:
            query = query.where(CreditNote.point_emission_id == point_emission_id)
        
        # Filtros de fecha
        if search_params.date_from:
            query = query.where(CreditNote.issue_date >= search_params.date_from)
        if search_params.date_to:
            query = query.where(CreditNote.issue_date <= search_params.date_to)
        
        # Búsqueda por texto
        if search_params.search:
            search_term = f"%{search_params.search}%"
            query = query.where(
                (CreditNote.credit_note_number.ilike(search_term)) |
                (CreditNote.notes.ilike(search_term))
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Aplicar paginación y ordenar por fecha descendente
        query = query.order_by(CreditNote.issue_date.desc(), CreditNote.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        credit_notes = result.scalars().all()
        
        # Convertir a schema de respuesta
        downloadables = []
        for cn in credit_notes:
            items = [CreditNoteItemDownloadable(
                id=item.id,
                product_id=item.product_id,
                service_id=item.service_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                subtotal=item.subtotal,
                iva_amount=item.iva_amount,
                ice_amount=item.ice_amount,
                irbpnr_amount=item.irbpnr_amount,
                total_amount=item.total_amount
            ) for item in (cn.items or [])]
            
            downloadables.append(CreditNoteDownloadable(
                id=cn.id,
                credit_note_number=cn.credit_note_number,
                document_type=cn.document_type,
                issue_date=cn.issue_date,
                due_date=cn.due_date,
                status=cn.status.value if hasattr(cn.status, 'value') else cn.status,
                subtotal_15=cn.subtotal_15,
                subtotal_5=cn.subtotal_5,
                subtotal_0=cn.subtotal_0,
                subtotal_objeto=cn.subtotal_objeto,
                subtotal_exento=cn.subtotal_exento,
                subtotal_sin_impuestos=cn.subtotal_sin_impuestos,
                iva_amount_15=cn.iva_amount_15,
                iva_amount_5=cn.iva_amount_5,
                ice_amount=cn.ice_amount,
                irbpnr_amount=cn.irbpnr_amount,
                discount_amount=cn.discount_amount,
                total_amount=cn.total_amount,
                access_code=cn.access_code,
                no_authorization=cn.no_authorization,
                xml_content=cn.xml_content,
                created_at=cn.created_at,
                items=items
            ))
        
        return downloadables, total
    
    async def _get_retentions(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[RetentionDownloadable], int]:
        """Obtener retenciones con filtros"""
        from app.models.retention import RetentionItem
        
        query = select(Retention).options(
            selectinload(Retention.supplier),
            selectinload(Retention.items)
        ).where(Retention.company_id == company_id)
        
        if point_emission_id:
            query = query.where(Retention.point_emission_id == point_emission_id)
        
        # Filtros de fecha
        if search_params.date_from:
            query = query.where(Retention.issue_date >= search_params.date_from)
        if search_params.date_to:
            query = query.where(Retention.issue_date <= search_params.date_to)
        
        # Búsqueda por texto
        if search_params.search:
            search_term = f"%{search_params.search}%"
            query = query.where(
                (Retention.access_code.ilike(search_term)) |
                (Retention.no_authorization.ilike(search_term))
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Aplicar paginación y ordenar por fecha descendente
        query = query.order_by(Retention.issue_date.desc(), Retention.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        retentions = result.scalars().all()
        
        # Convertir a schema de respuesta
        downloadables = []
        for retention in retentions:
            supplier_name = retention.supplier.display_name if retention.supplier else None
            items = [RetentionItemDownloadable(
                id=item.id,
                retention_type_id=item.retention_type_id,
                tax_base=item.tax_base,
                percentage=item.percentage,
                retained_value=item.retained_value
            ) for item in (retention.items or [])]
            
            downloadables.append(RetentionDownloadable(
                id=retention.id,
                supplier_name=supplier_name,
                issue_date=retention.issue_date,
                status=retention.status.value if hasattr(retention.status, 'value') else retention.status,
                subtotal=retention.subtotal,
                taxable_total=retention.taxable_total,
                access_code=retention.access_code,
                no_authorization=retention.no_authorization,
                xml_content=retention.xml_content,
                authorized_date=retention.authorized_date,
                created_at=retention.created_at,
                items=items
            ))
        
        return downloadables, total
    
    async def _get_purchases(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[PurchaseDownloadable], int]:
        """Obtener compras con filtros"""
        from app.models.purchase import PurchaseItem
        
        query = select(Purchase).options(
            selectinload(Purchase.supplier),
            selectinload(Purchase.items)
        ).where(Purchase.company_id == company_id)
        
        if point_emission_id:
            query = query.where(Purchase.point_emission_id == point_emission_id)
        
        # Filtros de fecha
        if search_params.date_from:
            query = query.where(Purchase.issue_date >= search_params.date_from)
        if search_params.date_to:
            query = query.where(Purchase.issue_date <= search_params.date_to)
        
        # Búsqueda por texto
        if search_params.search:
            search_term = f"%{search_params.search}%"
            query = query.where(
                (Purchase.invoice_number.ilike(search_term)) |
                (Purchase.notes.ilike(search_term))
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Aplicar paginación y ordenar por fecha descendente
        query = query.order_by(Purchase.issue_date.desc(), Purchase.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        purchases = result.scalars().all()
        
        # Convertir a schema de respuesta
        downloadables = []
        for purchase in purchases:
            supplier_name = purchase.supplier.display_name if purchase.supplier else None
            items = [PurchaseItemDownloadable(
                id=item.id,
                product_id=item.product_id,
                service_id=item.service_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                is_transit=item.is_transit,
                subtotal=item.subtotal,
                iva_amount=item.iva_amount,
                ice_amount=item.ice_amount,
                irbpnr_amount=item.irbpnr_amount,
                total_amount=item.total_amount
            ) for item in (purchase.items or [])]
            
            downloadables.append(PurchaseDownloadable(
                id=purchase.id,
                invoice_number=purchase.invoice_number,
                supplier_name=supplier_name,
                issue_date=purchase.issue_date,
                due_date=purchase.due_date,
                status=purchase.status.value if hasattr(purchase.status, 'value') else purchase.status,
                subtotal_15=purchase.subtotal_15,
                subtotal_5=purchase.subtotal_5,
                subtotal_0=purchase.subtotal_0,
                subtotal_objeto=purchase.subtotal_objeto,
                subtotal_exento=purchase.subtotal_exento,
                iva_amount_15=purchase.iva_amount_15,
                iva_amount_5=purchase.iva_amount_5,
                ice_amount=purchase.ice_amount,
                irbpnr_amount=purchase.irbpnr_amount,
                discount_amount=purchase.discount_amount,
                total_amount=purchase.total_amount,
                authorization_number=purchase.authorization_number,
                created_at=purchase.created_at,
                items=items
            ))
        
        return downloadables, total
    
    async def _get_referral_guides(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[ReferralGuideDownloadable], int]:
        """Obtener guías de remisión con filtros"""
        from app.models.referral_guide import ReferralGuideItem
        
        query = select(ReferralGuide).options(
            selectinload(ReferralGuide.client),
            selectinload(ReferralGuide.supplier),
            selectinload(ReferralGuide.items)
        ).where(ReferralGuide.company_id == company_id)
        
        if point_emission_id:
            query = query.where(ReferralGuide.point_emission_id == point_emission_id)
        
        # Filtros de fecha
        if search_params.date_from:
            query = query.where(ReferralGuide.issue_date >= search_params.date_from)
        if search_params.date_to:
            query = query.where(ReferralGuide.issue_date <= search_params.date_to)
        
        # Búsqueda por texto
        if search_params.search:
            search_term = f"%{search_params.search}%"
            query = query.where(
                (ReferralGuide.sequential.ilike(search_term)) |
                (ReferralGuide.access_code.ilike(search_term))
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Aplicar paginación y ordenar por fecha descendente
        query = query.order_by(ReferralGuide.issue_date.desc(), ReferralGuide.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        guides = result.scalars().all()
        
        # Convertir a schema de respuesta
        downloadables = []
        for guide in guides:
            client_name = guide.client.display_name if guide.client else None
            supplier_name = guide.supplier.display_name if guide.supplier else None
            items = [ReferralGuideItemDownloadable(
                id=item.id,
                product_id=item.product_id,
                code=item.code,
                name=item.name,
                quantity=item.quantity,
                unit_measure=item.unit_measure
            ) for item in (guide.items or [])]
            
            downloadables.append(ReferralGuideDownloadable(
                id=guide.id,
                sequential=guide.sequential,
                type=guide.type.value if hasattr(guide.type, 'value') else guide.type,
                issue_date=guide.issue_date,
                start_date=guide.start_date,
                end_date=guide.end_date,
                client_name=client_name,
                supplier_name=supplier_name,
                status=guide.status.value if hasattr(guide.status, 'value') else guide.status,
                sri_status=guide.sri_status.value if hasattr(guide.sri_status, 'value') else guide.sri_status,
                access_code=guide.access_code,
                authorization_date=guide.authorization_date,
                created_at=guide.created_at,
                items=items
            ))
        
        return downloadables, total
    
    async def _get_sales_notes(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[SalesNoteDownloadable], int]:
        """Obtener notas de venta con filtros"""
        from app.models.sales_note import SalesNoteItem
        
        query = select(SalesNote).options(
            selectinload(SalesNote.client),
            selectinload(SalesNote.items)
        ).where(SalesNote.company_id == company_id)
        
        if point_emission_id:
            query = query.where(SalesNote.point_emission_id == point_emission_id)
        
        # Filtros de fecha
        if search_params.date_from:
            query = query.where(SalesNote.issue_date >= search_params.date_from)
        if search_params.date_to:
            query = query.where(SalesNote.issue_date <= search_params.date_to)
        
        # Búsqueda por texto
        if search_params.search:
            search_term = f"%{search_params.search}%"
            query = query.where(
                (SalesNote.sales_note_number.ilike(search_term)) |
                (SalesNote.notes.ilike(search_term))
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Aplicar paginación y ordenar por fecha descendente
        query = query.order_by(SalesNote.issue_date.desc(), SalesNote.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        sales_notes = result.scalars().all()
        
        # Convertir a schema de respuesta
        downloadables = []
        for sn in sales_notes:
            client_name = sn.client.display_name if sn.client else None
            items = [SalesNoteItemDownloadable(
                id=item.id,
                product_id=item.product_id,
                service_id=item.service_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                subtotal=item.subtotal,
                iva_amount=item.iva_amount,
                ice_amount=item.ice_amount,
                irbpnr_amount=item.irbpnr_amount,
                total_amount=item.total_amount
            ) for item in (sn.items or [])]
            
            downloadables.append(SalesNoteDownloadable(
                id=sn.id,
                sales_note_number=sn.sales_note_number,
                client_name=client_name,
                issue_date=sn.issue_date,
                due_date=sn.due_date,
                status=sn.status.value if hasattr(sn.status, 'value') else sn.status,
                subtotal_15=sn.subtotal_15,
                subtotal_5=sn.subtotal_5,
                subtotal_0=sn.subtotal_0,
                subtotal_objeto=sn.subtotal_objeto,
                subtotal_exento=sn.subtotal_exento,
                iva_amount_15=sn.iva_amount_15,
                iva_amount_5=sn.iva_amount_5,
                ice_amount=sn.ice_amount,
                irbpnr_amount=sn.irbpnr_amount,
                discount_amount=sn.discount_amount,
                total_amount=sn.total_amount,
                created_at=sn.created_at,
                items=items
            ))
        
        return downloadables, total
    
    async def _get_supplier_credit_notes(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: DownloadableSearch,
        point_emission_id: Optional[int] = None
    ) -> tuple[List[SupplierCreditNoteDownloadable], int]:
        """Obtener notas de crédito de proveedores con filtros"""
        from app.models.supplier_credit_note import SupplierCreditNoteItem
        
        query = select(SupplierCreditNote).options(
            selectinload(SupplierCreditNote.supplier),
            selectinload(SupplierCreditNote.items)
        ).where(SupplierCreditNote.company_id == company_id)
        
        if point_emission_id:
            query = query.where(SupplierCreditNote.point_emission_id == point_emission_id)
        
        # Filtros de fecha
        if search_params.date_from:
            query = query.where(SupplierCreditNote.issue_date >= search_params.date_from)
        if search_params.date_to:
            query = query.where(SupplierCreditNote.issue_date <= search_params.date_to)
        
        # Búsqueda por texto
        if search_params.search:
            search_term = f"%{search_params.search}%"
            query = query.where(
                (SupplierCreditNote.credit_note_number.ilike(search_term)) |
                (SupplierCreditNote.notes.ilike(search_term))
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)
        
        # Aplicar paginación y ordenar por fecha descendente
        query = query.order_by(SupplierCreditNote.issue_date.desc(), SupplierCreditNote.id.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        supplier_credit_notes = result.scalars().all()
        
        # Convertir a schema de respuesta
        downloadables = []
        for scn in supplier_credit_notes:
            supplier_name = scn.supplier.display_name if scn.supplier else None
            items = [SupplierCreditNoteItemDownloadable(
                id=item.id,
                product_id=item.product_id,
                service_id=item.service_id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                subtotal=item.subtotal,
                iva_amount=item.iva_amount,
                ice_amount=item.ice_amount,
                irbpnr_amount=item.irbpnr_amount,
                total_amount=item.total_amount
            ) for item in (scn.items or [])]
            
            downloadables.append(SupplierCreditNoteDownloadable(
                id=scn.id,
                credit_note_number=scn.credit_note_number,
                document_type=scn.document_type,
                supplier_name=supplier_name,
                issue_date=scn.issue_date,
                due_date=scn.due_date,
                status=scn.status.value if hasattr(scn.status, 'value') else scn.status,
                subtotal_15=scn.subtotal_15,
                subtotal_5=scn.subtotal_5,
                subtotal_0=scn.subtotal_0,
                subtotal_objeto=scn.subtotal_objeto,
                subtotal_exento=scn.subtotal_exento,
                subtotal_sin_impuestos=scn.subtotal_sin_impuestos,
                iva_amount_15=scn.iva_amount_15,
                iva_amount_5=scn.iva_amount_5,
                ice_amount=scn.ice_amount,
                irbpnr_amount=scn.irbpnr_amount,
                discount_amount=scn.discount_amount,
                total_amount=scn.total_amount,
                authorization_number=scn.authorization_number,
                access_code=scn.access_code,
                no_authorization=scn.no_authorization,
                xml_content=scn.xml_content,
                created_at=scn.created_at,
                items=items
            ))
        
        return downloadables, total
