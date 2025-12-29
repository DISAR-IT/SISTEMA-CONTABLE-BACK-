from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, or_
from sqlalchemy.orm import selectinload
from datetime import datetime, date
from decimal import Decimal, InvalidOperation

from app.core.exceptions import NotFoundException, ConflictException
from app.models.received_voucher import ReceivedVoucher, ReceivedVoucherItem, ReceivedVoucherStatus
from app.models.supplier import Supplier
from app.models.client import ClientType
from app.models.establishment import Establishment
from app.schemas.received_voucher import (
    ReceivedVoucherCreate, ReceivedVoucherUpdate, ReceivedVoucherSearch,
    ReceivedVoucherItemCreate, ImportTxtVoucherData
)
from app.schemas.common import PaginationParams
from app.services.supplier_service import SupplierService


class ReceivedVoucherService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_received_voucher_by_id(self, voucher_id: int, company_id: int) -> Optional[ReceivedVoucher]:
        """Obtener comprobante recibido por ID y empresa"""
        result = await self.db.execute(
            select(ReceivedVoucher)
            .options(
                selectinload(ReceivedVoucher.supplier),
                selectinload(ReceivedVoucher.items)
            )
            .where(
                ReceivedVoucher.id == voucher_id,
                ReceivedVoucher.company_id == company_id
            )
        )
        return result.scalar_one_or_none()
    
    async def get_received_voucher_by_authorization_number(
        self, authorization_number: str, company_id: int
    ) -> Optional[ReceivedVoucher]:
        """Obtener comprobante por número de autorización y empresa"""
        result = await self.db.execute(
            select(ReceivedVoucher).where(
                ReceivedVoucher.authorization_number == authorization_number,
                ReceivedVoucher.company_id == company_id
            )
        )
        return result.scalar_one_or_none()
    
    async def get_received_vouchers(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[ReceivedVoucherSearch] = None,
        point_emission_id: Optional[int] = None
    ) -> Tuple[List[ReceivedVoucher], int]:
        """Obtener lista de comprobantes recibidos con paginación filtrados por empresa"""
        query = select(ReceivedVoucher).options(
            selectinload(ReceivedVoucher.supplier),
            selectinload(ReceivedVoucher.items)
        ).where(ReceivedVoucher.company_id == company_id)
        
        if point_emission_id:
            query = query.where(ReceivedVoucher.point_emission_id == point_emission_id)
        
        # Aplicar filtros
        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    or_(
                        ReceivedVoucher.voucher_series.ilike(search_term),
                        ReceivedVoucher.issuer_ruc.ilike(search_term),
                        ReceivedVoucher.issuer_business_name.ilike(search_term),
                        ReceivedVoucher.authorization_number.ilike(search_term)
                    )
                )
            if search_params.status:
                query = query.where(ReceivedVoucher.status == search_params.status)
            if search_params.date_from:
                query = query.where(ReceivedVoucher.issue_date >= search_params.date_from)
            if search_params.date_to:
                query = query.where(ReceivedVoucher.issue_date <= search_params.date_to)
        
        # Contar total evitando cartesian product
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        
        result = await self.db.execute(query)
        vouchers = result.scalars().all()
        
        return vouchers, total
    
    async def _check_supplier_exists(self, ruc: str, company_id: int) -> Optional[int]:
        """Verificar si un proveedor existe por RUC y retornar su ID"""
        supplier_service = SupplierService(self.db)
        supplier = await supplier_service.get_supplier_by_identification(ruc, company_id)
        return supplier.id if supplier else None
    
    async def create_received_voucher(
        self, voucher_data: ReceivedVoucherCreate, company_id: int, establishment_id: int, point_emission_id: Optional[int] = None
    ) -> ReceivedVoucher:
        """Crear nuevo comprobante recibido"""
        # Verificar que el establecimiento pertenezca a la empresa
        est_result = await self.db.execute(
            select(Establishment).where(
                Establishment.id == establishment_id,
                Establishment.company_id == company_id
            )
        )
        establishment = est_result.scalar_one_or_none()
        if not establishment:
            raise NotFoundException("Establecimiento no encontrado para esta empresa")
        
        # Verificar si ya existe un comprobante con el mismo número de autorización
        existing = await self.get_received_voucher_by_authorization_number(
            voucher_data.authorization_number, company_id
        )
        if existing:
            raise ConflictException("Ya existe un comprobante con este número de autorización")
        
        # Verificar si el proveedor existe
        supplier_id = await self._check_supplier_exists(voucher_data.issuer_ruc, company_id)
        
        # Crear comprobante
        voucher_dict = voucher_data.model_dump(exclude={'items'})
        voucher_dict['company_id'] = company_id
        voucher_dict['establishment_id'] = establishment_id
        voucher_dict['point_emission_id'] = point_emission_id
        voucher_dict['supplier_id'] = supplier_id
        
        voucher = ReceivedVoucher(**voucher_dict)
        self.db.add(voucher)
        await self.db.flush()
        
        # Crear items
        for item_data in voucher_data.items:
            item = ReceivedVoucherItem(
                received_voucher_id=voucher.id,
                **item_data.model_dump()
            )
            self.db.add(item)
        
        await self.db.commit()
        await self.db.refresh(voucher)
        
        # Recargar con relaciones
        created_voucher = await self.get_received_voucher_by_id(voucher.id, company_id)
        return created_voucher
    
    async def update_received_voucher(
        self, voucher_id: int, voucher_data: ReceivedVoucherUpdate, company_id: int
    ) -> ReceivedVoucher:
        """Actualizar comprobante recibido"""
        voucher = await self.get_received_voucher_by_id(voucher_id, company_id)
        if not voucher:
            raise NotFoundException("Comprobante no encontrado")
        
        # Actualizar campos del comprobante
        update_data = voucher_data.model_dump(exclude_unset=True, exclude={'items'})
        
        if update_data:
            await self.db.execute(
                update(ReceivedVoucher)
                .where(ReceivedVoucher.id == voucher_id, ReceivedVoucher.company_id == company_id)
                .values(**update_data)
            )
        
        # Actualizar items si se proporcionan
        if voucher_data.items is not None:
            # Eliminar items existentes
            await self.db.execute(
                delete(ReceivedVoucherItem).where(
                    ReceivedVoucherItem.received_voucher_id == voucher_id
                )
            )
            # Crear nuevos items
            for item_data in voucher_data.items:
                item = ReceivedVoucherItem(
                    received_voucher_id=voucher_id,
                    **item_data.model_dump()
                )
                self.db.add(item)
        
        await self.db.commit()
        await self.db.refresh(voucher)
        
        # Recargar con relaciones
        updated_voucher = await self.get_received_voucher_by_id(voucher_id, company_id)
        return updated_voucher
    
    async def delete_received_voucher(self, voucher_id: int, company_id: int) -> bool:
        """Eliminar comprobante recibido permanentemente"""
        voucher = await self.get_received_voucher_by_id(voucher_id, company_id)
        if not voucher:
            raise NotFoundException("Comprobante no encontrado")
        
        await self.db.delete(voucher)
        await self.db.commit()
        
        return True
    
    async def import_txt_file(self, file_content: str, company_id: int) -> List[dict]:
        """Importar archivo TXT y parsear comprobantes"""
        # Manejar diferentes formatos de línea (Windows \r\n, Unix \n)
        lines = file_content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
        vouchers = []
        errors = []
        
        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            if not line:
                continue
            
            # Ignorar la primera línea si es encabezado
            if line_num == 1 and ('RUC_EMISOR' in line.upper() or 'RAZON_SOCIAL' in line.upper()):
                continue
            
            try:
                # Intentar primero con tabs, luego con pipes
                if '\t' in line:
                    parts = line.split('\t')
                else:
                    parts = line.split('|')
                
                # Limpiar partes vacías al final
                while parts and not parts[-1].strip():
                    parts.pop()
                
                # Verificar que tenga al menos 11 campos
                if len(parts) < 11:
                    errors.append(f"Línea {line_num}: Insuficientes campos (esperados 11, encontrados {len(parts)})")
                    continue
                
                # Parsear datos según formato: RUC_EMISOR|RAZON_SOCIAL_EMISOR|TIPO_COMPROBANTE|SERIE_COMPROBANTE|CLAVE_ACCESO|FECHA_AUTORIZACION|FECHA_EMISION|IDENTIFICACION_RECEPTOR|VALOR_SIN_IMPUESTOS|IVA|IMPORTE_TOTAL|NUMERO_DOCUMENTO_MODIFICADO
                issuer_ruc = parts[0].strip()
                issuer_business_name = parts[1].strip()
                voucher_type = parts[2].strip()
                voucher_series = parts[3].strip()
                authorization_number = parts[4].strip()
                authorization_date_str = parts[5].strip()
                issue_date_str = parts[6].strip()
                receiver_identification = parts[7].strip()
                
                # Validar campos requeridos
                if not issuer_ruc or not authorization_number or not issue_date_str:
                    errors.append(f"Línea {line_num}: Campos requeridos vacíos")
                    continue
                
                # Parsear valores numéricos (manejar formato .35 -> 0.35)
                def parse_decimal(value: str) -> Decimal:
                    """Parsear decimal manejando formato .35 -> 0.35"""
                    value = value.strip()
                    if not value:
                        return Decimal('0')
                    # Si empieza con punto, agregar cero al inicio
                    if value.startswith('.'):
                        value = '0' + value
                    # Si termina con punto, agregar cero al final
                    if value.endswith('.'):
                        value = value + '0'
                    return Decimal(value)
                
                try:
                    value_without_taxes = parse_decimal(parts[8])
                    tax = parse_decimal(parts[9])
                    total_amount = parse_decimal(parts[10])
                except (ValueError, InvalidOperation) as e:
                    errors.append(f"Línea {line_num}: Error parseando valores numéricos: {e}")
                    continue
                
                modified_document_number = parts[11].strip() if len(parts) > 11 and parts[11].strip() else None
                
                # Parsear fechas con múltiples formatos (priorizar formato dd/mm/yyyy)
                authorization_date = None
                date_formats = [
                    "%d/%m/%Y %H:%M:%S",  # Formato más común en el archivo
                    "%d/%m/%Y %H:%M",
                    "%d/%m/%Y",
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%d %H:%M",
                    "%Y-%m-%d",
                    "%d-%m-%Y %H:%M:%S",
                    "%d-%m-%Y"
                ]
                
                for date_format in date_formats:
                    try:
                        authorization_date = datetime.strptime(authorization_date_str.strip(), date_format)
                        break
                    except ValueError:
                        continue
                
                if authorization_date is None:
                    errors.append(f"Línea {line_num}: No se pudo parsear fecha de autorización: {authorization_date_str}")
                    continue
                
                # Parsear fecha de emisión (priorizar formato dd/mm/yyyy)
                issue_date = None
                for date_format in ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"]:
                    try:
                        issue_date = datetime.strptime(issue_date_str.strip(), date_format).date()
                        break
                    except ValueError:
                        continue
                
                if issue_date is None:
                    errors.append(f"Línea {line_num}: No se pudo parsear fecha de emisión: {issue_date_str}")
                    continue
                
                # Verificar si el proveedor existe
                supplier_id = await self._check_supplier_exists(issuer_ruc, company_id)
                
                voucher_data = {
                    "voucher_type": voucher_type,
                    "voucher_series": voucher_series,
                    "issue_date": issue_date.isoformat(),
                    "authorization_number": authorization_number,
                    "authorization_date": authorization_date.isoformat(),
                    "issuer_ruc": issuer_ruc,
                    "issuer_business_name": issuer_business_name,
                    "receiver_identification": receiver_identification,
                    "value_without_taxes": float(value_without_taxes),
                    "tax": float(tax),
                    "total_amount": float(total_amount),
                    "modified_document_number": modified_document_number,
                    "supplier_exists": supplier_id is not None,
                    "supplier_id": supplier_id
                }
                
                vouchers.append(voucher_data)
            except Exception as e:
                # Continuar con la siguiente línea si hay error
                error_msg = f"Línea {line_num}: Error inesperado: {str(e)}"
                errors.append(error_msg)
                print(f"Error parseando línea {line_num}: {line[:100]}... Error: {e}")
                continue
        
        # Si hay errores pero también hay vouchers válidos, loguear los errores
        if errors and vouchers:
            print(f"Importación completada con {len(vouchers)} comprobantes válidos y {len(errors)} errores")
            for error in errors[:10]:  # Mostrar solo los primeros 10 errores
                print(f"  - {error}")
        elif errors and not vouchers:
            # Si no hay vouchers válidos, lanzar excepción con los errores
            error_summary = "\n".join(errors[:10])
            raise ValueError(f"No se pudo parsear ningún comprobante. Errores:\n{error_summary}")
        
        return vouchers
    
    async def register_suppliers_from_vouchers(
        self, vouchers: List[ImportTxtVoucherData], company_id: int
    ) -> dict:
        """Registrar proveedores automáticamente desde los vouchers"""
        supplier_service = SupplierService(self.db)
        registered = 0
        failed = 0
        details = []
        
        # Agrupar por RUC para evitar duplicados
        unique_rucs = {}
        for voucher in vouchers:
            if voucher.issuer_ruc not in unique_rucs:
                unique_rucs[voucher.issuer_ruc] = voucher
        
        for ruc, voucher in unique_rucs.items():
            try:
                # Verificar si ya existe
                existing = await supplier_service.get_supplier_by_identification(ruc, company_id)
                if existing:
                    details.append({
                        "ruc": ruc,
                        "success": False,
                        "error": "RUC ya existe en el sistema",
                        "supplier_id": existing.id
                    })
                    failed += 1
                    continue
                
                # Crear nuevo proveedor
                from app.schemas.supplier import SupplierCreate
                supplier_data = SupplierCreate(
                    company_id=company_id,
                    identification=ruc,
                    client_type=ClientType.PERSONA_JURIDICA,
                    full_name=voucher.issuer_business_name,
                    business_name=voucher.issuer_business_name,
                    address="",  # Valor por defecto, se puede actualizar después
                    is_active=True
                )
                
                supplier = await supplier_service.create_supplier(supplier_data, company_id)
                registered += 1
                details.append({
                    "ruc": ruc,
                    "success": True,
                    "supplier_id": supplier.id
                })
            except Exception as e:
                failed += 1
                details.append({
                    "ruc": ruc,
                    "success": False,
                    "error": str(e)
                })
        
        return {
            "registered": registered,
            "failed": failed,
            "details": details
        }
    
    async def load_xml_vouchers(
        self, vouchers: List[ReceivedVoucherCreate], company_id: int, establishment_id: int, point_emission_id: Optional[int] = None
    ) -> List[ReceivedVoucher]:
        """Cargar/guardar comprobantes desde XML (preview guardado)"""
        saved_vouchers = []
        
        for voucher_data in vouchers:
            try:
                # Verificar si ya existe por número de autorización
                existing = await self.get_received_voucher_by_authorization_number(
                    voucher_data.authorization_number, company_id
                )
                
                if existing:
                    # Actualizar existente
                    update_data = ReceivedVoucherUpdate(
                        voucher_series=voucher_data.voucher_series,
                        issue_date=voucher_data.issue_date,
                        status=voucher_data.status,
                        modified_doc=voucher_data.modified_doc,
                        internal_number=voucher_data.internal_number,
                        emission_type=voucher_data.emission_type,
                        purchase_type=voucher_data.purchase_type,
                        omission_code_product_service=voucher_data.omission_code_product_service,
                        value_without_taxes=voucher_data.value_without_taxes,
                        tax=voucher_data.tax,
                        total_amount=voucher_data.total_amount,
                        modified_document_number=voucher_data.modified_document_number,
                        items=voucher_data.items
                    )
                    updated = await self.update_received_voucher(existing.id, update_data, company_id)
                    saved_vouchers.append(updated)
                else:
                    # Crear nuevo
                    created = await self.create_received_voucher(
                        voucher_data, company_id, establishment_id, point_emission_id
                    )
                    saved_vouchers.append(created)
            except Exception as e:
                print(f"Error guardando comprobante {voucher_data.authorization_number}: {e}")
                continue
        
        return saved_vouchers

