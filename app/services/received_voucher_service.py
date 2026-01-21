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
# from app.models.establishment import Establishment
from app.schemas.received_voucher import (
    ReceivedVoucherCreate, ReceivedVoucherUpdate, ReceivedVoucherSearch,
    ReceivedVoucherItemCreate, ImportTxtVoucherData, ReceivedVoucherResponse,
    HomologateItem
)
from app.models.purchase import Purchase, PurchaseItem, PurchaseStatus
from app.schemas.common import PaginationParams
from app.services.supplier_service import SupplierService
import httpx
import os
import json
import asyncio
from lxml import etree

SIGN_SERVICE_BASE_URL = os.getenv("INVOICE_SIGN_SERVICE_URL", "https://autocare.injoe.dev/sri").rstrip("/")
SIGN_API_KEY_SECRET = os.getenv("INVOICE_SIGN_SECRET_KEY", "admin123")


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
        self, voucher_data: ReceivedVoucherCreate, company_id: int, point_emission_id: Optional[int] = None
    ) -> ReceivedVoucher:
        """Crear nuevo comprobante recibido"""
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
        """
        Eliminar comprobante recibido permanentemente.
        Se eliminan los items en cascada, pero SE PRESERVA el proveedor asignado (supplier).
        """
        voucher = await self.get_received_voucher_by_id(voucher_id, company_id)
        if not voucher:
            raise NotFoundException("Comprobante no encontrado")
        
        await self.db.delete(voucher)
        await self.db.commit()
        
        return True

    async def _generate_x_api_key(self, client: httpx.AsyncClient) -> str:
        resp = await client.post(
            f"{SIGN_SERVICE_BASE_URL}/api-key/generate",
            json={"secret_key": SIGN_API_KEY_SECRET, "expiration": "never"},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        api_key = data.get("api_key")
        if not api_key:
            raise RuntimeError("No se recibió api_key desde /api-key/generate")
        return api_key

    async def _fetch_sri_authorization(self, access_key: str, client: httpx.AsyncClient, api_key: str) -> Optional[str]:
        """Consulta la autorización al SRI y retorna el XML autorizado si existe"""
        try:
            resp = await client.post(
                f"{SIGN_SERVICE_BASE_URL}/authorization/check",
                headers={"x-api-key": api_key},
                json={"accessKey": access_key},
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            
            # Estructura: { "result": { "isAuthorized": true, "xmlAuthorized": "..." } }
            result = data.get("result")
            if result and result.get("isAuthorized"):
                return result.get("xmlAuthorized")
            return None
        except Exception as e:
            print(f"Error consultando SRI para clave {access_key}: {e}")
            return None

    def _parse_sri_xml(self, xml_str: str) -> Optional[dict]:
        """Parsea el XML del SRI y extrae los datos del comprobante e items"""
        try:
            if not xml_str:
                return None
                
            # Limpiar posible encoding
            if isinstance(xml_str, str):
                parser = etree.XMLParser(recover=True, encoding='utf-8')
                root = etree.fromstring(xml_str.encode('utf-8'), parser=parser)
            else:
                root = etree.fromstring(xml_str)

            # Namespaces map (a veces lxml los maneja, a veces no, mejor usar local-name() en xpath si es complejo)
            # Pero la estructura es simple.
            
            # Info Tributaria
            info_tri = root.find("infoTributaria")
            if info_tri is None:
                return None
                
            ruc_emisor = info_tri.findtext("ruc")
            razon_social = info_tri.findtext("razonSocial")
            dir_establecimiento = info_tri.findtext("dirEstablecimiento")
            estab = info_tri.findtext("estab")
            pto_emi = info_tri.findtext("ptoEmi")
            secuencial = info_tri.findtext("secuencial")
            clave_acceso = info_tri.findtext("claveAcceso")
            
            serie = f"{estab}-{pto_emi}-{secuencial}"
            
            # Info Factura
            info_fact = root.find("infoFactura")
            if info_fact is None:
                # Podria ser nota de credito/debito, etc. Por ahora soportamos factura
                return None
                
            fecha_emision_str = info_fact.findtext("fechaEmision")
            # Convertir dd/mm/yyyy a fecha
            try:
                issue_date = datetime.strptime(fecha_emision_str, "%d/%m/%Y").date()
            except:
                issue_date = date.today()
                
            ident_comprador = info_fact.findtext("identificacionComprador")
            total_sin_imp = float(info_fact.findtext("totalSinImpuestos") or 0)
            total_importe = float(info_fact.findtext("importeTotal") or 0)
            
            # Impuestos totales
            iva_total = 0.0
            total_con_imp = info_fact.find("totalConImpuestos")
            if total_con_imp is not None:
                for imp in total_con_imp.findall("totalImpuesto"):
                    # codigo 2 es IVA
                    if imp.findtext("codigo") == "2":
                        valor = float(imp.findtext("valor") or 0)
                        iva_total += valor

            # Detalles
            items = []
            detalles = root.find("detalles")
            if detalles is not None:
                for det in detalles.findall("detalle"):
                    codigo = det.findtext("codigoPrincipal") or det.findtext("codigoAuxiliar") or "N/A"
                    desc = det.findtext("descripcion") or "Item sin nombre"
                    cant = float(det.findtext("cantidad") or 0)
                    precio_u = float(det.findtext("precioUnitario") or 0)
                    desc_val = float(det.findtext("descuento") or 0)
                    precio_total = float(det.findtext("precioTotalSinImpuesto") or 0)
                    
                    # Impuesto del item
                    impuestos_det = det.find("impuestos")
                    tax_rate = 0.0
                    tax_val = 0.0
                    if impuestos_det is not None:
                        for imp in impuestos_det.findall("impuesto"):
                            if imp.findtext("codigo") == "2":
                                tarif_str = imp.findtext("tarifa") # 15.00
                                if tarif_str:
                                    tax_rate = float(tarif_str)
                                tax_val = float(imp.findtext("valor") or 0)
                    
                    items.append({
                        "main_code": codigo,
                        "description": desc,
                        "quantity": cant,
                        "unit_price": precio_u,
                        "discount": desc_val,
                        "price_without_tax": precio_total,
                        "tax_rate_percentage": tax_rate,
                        "tax": tax_val
                    })

            return {
                "voucher_type": "FACTURA", # Por defecto, podria validarse
                "voucher_series": serie,
                "issue_date": issue_date,
                "authorization_number": clave_acceso, # Usamos la clave como aut
                "authorization_date": datetime.now(), # Fecha de la consulta
                "issuer_ruc": ruc_emisor,
                "issuer_business_name": razon_social,
                "establishment_address": dir_establecimiento,
                "receiver_identification": ident_comprador,
                "value_without_taxes": total_sin_imp,
                "tax": iva_total,
                "total_amount": total_importe,
                "items": items
            }
        except Exception as e:
            print(f"Error parseando XML: {e}")
            return None

    async def fetch_voucher_from_sri(
        self, access_key: str, company_id: int, point_emission_id: Optional[int] = None
    ) -> Optional[dict]:
        """Obtener datos de comprobante desde SRI usando clave de acceso"""
        async with httpx.AsyncClient() as http_client:
            try:
                # Obtener API key
                api_key = await self._generate_x_api_key(http_client)
                
                # Consultar xml
                xml_auth = await self._fetch_sri_authorization(access_key, http_client, api_key)
                
                if xml_auth:
                    parsed_data = self._parse_sri_xml(xml_auth)
                    
                    if parsed_data:
                        # Verificar proveedor
                        supplier_id = await self._check_supplier_exists(parsed_data["issuer_ruc"], company_id)
                        parsed_data["supplier_exists"] = supplier_id is not None
                        parsed_data["supplier_id"] = supplier_id
                        
                        # Auto-registrar en base de datos (antes de convertir a string)
                        saved_voucher = await self.save_imported_voucher(
                            parsed_data, company_id, point_emission_id
                        )
                        
                        # Retornar datos incluyendo el ID generado
                        parsed_data["id"] = saved_voucher.id
                        parsed_data["status"] = saved_voucher.status

                        # Formatear fechas a ISO string para respuesta JSON
                        if isinstance(parsed_data.get("issue_date"), (date, datetime)):
                            parsed_data["issue_date"] = parsed_data["issue_date"].isoformat()
                        if isinstance(parsed_data.get("authorization_date"), (date, datetime)):
                            parsed_data["authorization_date"] = parsed_data["authorization_date"].isoformat()
                            
                        return parsed_data
            except Exception as e:
                print(f"Error fetching voucher from SRI: {e}")
                raise ValueError(f"Error consultando SRI: {e}")
                
        return None

    async def import_txt_file(
        self, file_content: str, company_id: int, point_emission_id: Optional[int] = None
    ) -> List[dict]:
        """Importar archivo TXT, consultar SRI y retornar datos completos"""
        # Manejar diferentes formatos de línea (Windows \r\n, Unix \n)
        lines = file_content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
        vouchers = []
        errors = []
        
        async with httpx.AsyncClient() as http_client:
            try:
                # Obtener API key una sola vez
                api_key = await self._generate_x_api_key(http_client)
            except Exception as e:
                raise ValueError(f"Error conectando con servicio de firma: {e}")

            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line:
                    continue
                
                # Ignorar encabezado
                if line_num == 1 and ('RUC_EMISOR' in line.upper() or 'RAZON_SOCIAL' in line.upper()):
                    continue
                
                try:
                    parts = line.split('\t') if '\t' in line else line.split('|')
                    # Limpiar partes vacías
                    while parts and not parts[-1].strip():
                        parts.pop()
                    
                    if len(parts) < 5: # Necesitamos al menos hasta la clave de acceso (índice 4)
                         # Solo loguear si no cumple minimo, pero TXT original pedia 11
                         # Si el usuario quiere seguir aceptando el TXT pero enriqueciendolo, 
                         # debemos obtener la clave de acceso.
                         # Formato: 0:RUC, 1:RAZON, 2:TIPO, 3:SERIE, 4:CLAVE_ACCESO
                         pass

                    if len(parts) > 4:
                        access_key = parts[4].strip()
                        
                        # Consultar xml
                        xml_auth = await self._fetch_sri_authorization(access_key, http_client, api_key)
                        
                        parsed_data = None
                        if xml_auth:
                            parsed_data = self._parse_sri_xml(xml_auth)
                        
                        if parsed_data:
                            # Verificar proveedor
                            supplier_id = await self._check_supplier_exists(parsed_data["issuer_ruc"], company_id)
                            parsed_data["supplier_exists"] = supplier_id is not None
                            parsed_data["supplier_id"] = supplier_id
                            
                            # Mantener algun dato del TXT si falta en XML?
                            # El XML es la fuente de verdad.
                            # Formatear issue_date a ISO string para JSON response (esto se hace despues de guardar tambien)
                            
                            # Guardar en BD
                            saved_voucher = await self.save_imported_voucher(
                                parsed_data, company_id, point_emission_id
                            )
                            parsed_data["id"] = saved_voucher.id
                            parsed_data["status"] = saved_voucher.status
                            
                            if isinstance(parsed_data.get("issue_date"), (date, datetime)):
                                parsed_data["issue_date"] = parsed_data["issue_date"].isoformat()
                            if isinstance(parsed_data.get("authorization_date"), (date, datetime)):
                                parsed_data["authorization_date"] = parsed_data["authorization_date"].isoformat()
                                
                            vouchers.append(parsed_data)
                            continue

                    # Fallback: Si no se pudo obtener XML o falló el API, usar el parsing original del TXT?
                    # El usuario dijo: "quiero que ejecutes esta api... vas a coger dentro de xmlAuthorized, par darme la repuesta en el formato que te pedi"
                    # Asumo que SIEMPRE debemos intentar enriquecer. Si falla, ¿mantenemos el TXT? 
                    # Voy a mantener la logica original como fallback o base, pero sobreescribiendo si hay XML.
                    
                    # Logica original de TXT parsing
                    if len(parts) < 11:
                        errors.append(f"Línea {line_num}: Insuficientes campos para fallback TXT y no API response")
                        continue

                    issuer_ruc = parts[0].strip()
                    issuer_business_name = parts[1].strip()
                    voucher_type = parts[2].strip()
                    voucher_series = parts[3].strip()
                    authorization_number = parts[4].strip()
                    authorization_date_str = parts[5].strip()
                    issue_date_str = parts[6].strip()
                    receiver_identification = parts[7].strip()
                    
                    # ... (Parsing numerico original)
                    def parse_decimal(value: str) -> Decimal:
                        value = value.strip()
                        if not value: return Decimal('0')
                        if value.startswith('.'): value = '0' + value
                        if value.endswith('.'): value = value + '0'
                        return Decimal(value)
                    
                    try:
                        value_without_taxes = parse_decimal(parts[8])
                        tax = parse_decimal(parts[9])
                        total_amount = parse_decimal(parts[10])
                    except:
                        value_without_taxes = 0
                        tax = 0
                        total_amount = 0

                    modified_document_number = parts[11].strip() if len(parts) > 11 and parts[11].strip() else None

                    # Fechas
                    auth_date = datetime.now() # Fallback simple
                    try:
                        auth_date = datetime.strptime(authorization_date_str.strip(), "%d/%m/%Y %H:%M:%S")
                    except:
                        pass
                        
                    iss_date = date.today()
                    try:
                         iss_date = datetime.strptime(issue_date_str.strip(), "%d/%m/%Y").date()
                    except:
                        pass

                    supplier_id = await self._check_supplier_exists(issuer_ruc, company_id)

                    voucher_data = {
                        "voucher_type": voucher_type,
                        "voucher_series": voucher_series,
                        "issue_date": iss_date.isoformat(),
                        "authorization_number": authorization_number,
                        "authorization_date": auth_date.isoformat(),
                        "issuer_ruc": issuer_ruc,
                        "issuer_business_name": issuer_business_name,
                        "receiver_identification": receiver_identification,
                        "value_without_taxes": float(value_without_taxes),
                        "tax": float(tax),
                        "total_amount": float(total_amount),
                        "modified_document_number": modified_document_number,
                        "supplier_exists": supplier_id is not None,
                        "supplier_id": supplier_id,
                        "items": [] # TXT no tiene items
                    }
                    
                    # Guardar tambien los de fallback TXT
                    try:
                         # Ajustar fechas de string a date/datetime para guardar
                         voucher_data_to_save = voucher_data.copy()
                         voucher_data_to_save["issue_date"] = iss_date
                         voucher_data_to_save["authorization_date"] = auth_date
                         
                         saved_voucher = await self.save_imported_voucher(
                             voucher_data_to_save, company_id, point_emission_id
                         )
                         voucher_data["id"] = saved_voucher.id
                         voucher_data["status"] = saved_voucher.status
                    except Exception as e:
                         # Si falla guardar este, lo agregamos igual a la lista pero sin ID? o error?
                         # Mejor loguear y continuar
                         print(f"Error saving fallback voucher: {e}")

                    vouchers.append(voucher_data)

                except Exception as e:
                    errors.append(f"Línea {line_num}: Error: {e}")
                    continue
        
        if errors and not vouchers:
            raise ValueError(f"Errores en importación: {'; '.join(errors[:5])}")

        return vouchers
    
    async def register_suppliers_from_vouchers(
        self, company_id: int
    ) -> dict:
        """Registrar proveedores automáticamente desde los vouchers"""
        supplier_service = SupplierService(self.db)
        registered = 0
        failed = 0
        updated_vouchers = 0
        details = []

        # 1. Buscar vouchers pendientes (sin supplier_id O con estado PENDING)
        result = await self.db.execute(
            select(ReceivedVoucher).where(
                ReceivedVoucher.company_id == company_id,
                or_(
                    ReceivedVoucher.supplier_id == None,
                    ReceivedVoucher.status == ReceivedVoucherStatus.PENDING
                )
            )
        )
        vouchers = result.scalars().all()
        
        if not vouchers:
            return {
                "registered": 0,
                "failed": 0,
                "updated_vouchers": 0,
                "message": "No hay vouchers pendientes de procesar"
            }

        # 2. Agrupar por RUC
        suppliers_map = {}
        for v in vouchers:
            # Si ya tiene supplier_id y solo falta actualizar estado
            if v.supplier_id:
                v.status = ReceivedVoucherStatus.PROCESSED
                updated_vouchers += 1
                continue

            if v.issuer_ruc not in suppliers_map:
                suppliers_map[v.issuer_ruc] = {
                    "business_name": v.issuer_business_name,
                    "point_emission_id": v.point_emission_id,
                    "vouchers": []
                }
            suppliers_map[v.issuer_ruc]["vouchers"].append(v)
        
        # 3. Procesar proveedores faltantes
        for ruc, data in suppliers_map.items():
            try:
                supplier_id = None
                existing = await supplier_service.get_supplier_by_identification(ruc, company_id)
                if existing:
                    supplier_id = existing.id
                    # Si ya existe pero no tiene point_emission_id, actualizarlo
                    if not existing.point_emission_id and data["point_emission_id"]:
                        from app.schemas.supplier import SupplierUpdate
                        await supplier_service.update_supplier(
                            supplier_id, 
                            SupplierUpdate(point_emission_id=data["point_emission_id"]), 
                            company_id
                        )
                else:
                    from app.schemas.supplier import SupplierCreate
                    supplier_data = SupplierCreate(
                        company_id=company_id,
                        point_emission_id=data["point_emission_id"],
                        identification=ruc,
                        client_type=ClientType.PERSONA_JURIDICA,
                        full_name=data["business_name"],
                        business_name=data["business_name"],
                        address="Dirección por actualizar",
                        is_active=True
                    )
                    supplier = await supplier_service.create_supplier(supplier_data, company_id, point_emission_id=data["point_emission_id"])
                    supplier_id = supplier.id
                    registered += 1
                
                if supplier_id:
                    for v in data["vouchers"]:
                        v.supplier_id = supplier_id
                        v.status = ReceivedVoucherStatus.PROCESSED
                        updated_vouchers += 1
                    
                    details.append({
                        "ruc": ruc,
                        "success": True,
                        "supplier_id": supplier_id,
                        "vouchers_updated": len(data["vouchers"])
                    })

            except Exception as e:
                failed += 1
                details.append({
                    "ruc": ruc,
                    "success": False,
                    "error": str(e)
                })
        
        await self.db.commit()
        
        return {
            "registered": registered,
            "failed": failed,
            "updated_vouchers": updated_vouchers,
            "details": details
        }
    
    async def save_imported_voucher(
        self, data: dict, company_id: int, point_emission_id: Optional[int] = None
    ) -> ReceivedVoucher:
        """
        Guarda o actualiza un comprobante importado.
        Si tiene supplier_id, se guarda como PROCESSED.
        """
        auth_number = data.get("authorization_number")
        if not auth_number:
            raise ValueError("No authorization number provided")

        existing = await self.get_received_voucher_by_authorization_number(auth_number, company_id)
        
        if existing:
            if existing.status not in [ReceivedVoucherStatus.PENDING, ReceivedVoucherStatus.PROCESSED]:
                # Si está en otro estado (ej. REGISTERED), no lo tocamos
                return existing
            
            # Helper methods
            def get_val_date(key, default):
                val = data.get(key, default)
                if isinstance(val, str):
                    try:
                        return datetime.fromisoformat(val).date() if 'T' not in val else datetime.fromisoformat(val)
                    except:
                        pass
                return val

            def get_val_datetime(key, default):
                val = data.get(key, default)
                if isinstance(val, str):
                    try:
                        return datetime.fromisoformat(val)
                    except:
                        pass
                return val

            existing.voucher_type = data.get("voucher_type", existing.voucher_type)
            existing.voucher_series = data.get("voucher_series", existing.voucher_series)
            existing.issue_date = get_val_date("issue_date", existing.issue_date)
            # authorization_number es unique
            existing.authorization_date = get_val_datetime("authorization_date", existing.authorization_date)
            existing.issuer_ruc = data.get("issuer_ruc", existing.issuer_ruc)
            existing.issuer_business_name = data.get("issuer_business_name", existing.issuer_business_name)
            existing.establishment_address = data.get("establishment_address", existing.establishment_address)
            existing.receiver_identification = data.get("receiver_identification", existing.receiver_identification)
            existing.value_without_taxes = data.get("value_without_taxes", 0)
            existing.tax = data.get("tax", 0)
            existing.total_amount = data.get("total_amount", 0)
            existing.supplier_id = data.get("supplier_id", existing.supplier_id)
            if point_emission_id:
                existing.point_emission_id = point_emission_id
            existing.updated_at = func.now()
            
            # Actualizar estado si tiene supplier_id
            if existing.supplier_id:
                existing.status = ReceivedVoucherStatus.PROCESSED
            
            # Reemplazar items
            await self.db.execute(
                delete(ReceivedVoucherItem).where(ReceivedVoucherItem.received_voucher_id == existing.id)
            )
            voucher = existing

        else:
            def get_val_date(key):
                val = data.get(key)
                if isinstance(val, str):
                    try:
                         return datetime.strptime(val[:10], "%Y-%m-%d").date()
                    except:
                        pass
                return val or date.today()
            
            def get_val_datetime(key):
                val = data.get(key)
                if isinstance(val, str):
                    try:
                        return datetime.fromisoformat(val)
                    except:
                        pass
                return val or datetime.now()

            supplier_id = data.get("supplier_id")
            initial_status = ReceivedVoucherStatus.PROCESSED if supplier_id else ReceivedVoucherStatus.PENDING

            # Crear nuevo
            voucher = ReceivedVoucher(
                company_id=company_id,
                point_emission_id=point_emission_id,
                voucher_type=data.get("voucher_type", "FACTURA"),
                voucher_series=data.get("voucher_series", ""),
                issue_date=get_val_date("issue_date"),
                authorization_number=auth_number,
                authorization_date=get_val_datetime("authorization_date"),
                status=initial_status,
                issuer_ruc=data.get("issuer_ruc", ""),
                issuer_business_name=data.get("issuer_business_name", ""),
                establishment_address=data.get("establishment_address"),
                receiver_identification=data.get("receiver_identification", ""),
                value_without_taxes=data.get("value_without_taxes", 0),
                tax=data.get("tax", 0),
                total_amount=data.get("total_amount", 0),
                supplier_id=supplier_id
            )
            self.db.add(voucher)
            await self.db.flush()
            
        # Insertar items
        items_data = data.get("items", [])
        for item_d in items_data:
            new_item = ReceivedVoucherItem(
                received_voucher_id=voucher.id,
                main_code=item_d.get("main_code"),
                description=item_d.get("description", "Item sin descripcion"),
                quantity=item_d.get("quantity", 0),
                unit_price=item_d.get("unit_price", 0),
                discount=item_d.get("discount", 0),
                price_without_tax=item_d.get("price_without_tax", 0),
                tax_rate_percentage=item_d.get("tax_rate_percentage", 0),
                tax=item_d.get("tax", 0)
            )
            self.db.add(new_item)
            
        await self.db.commit()
        await self.db.refresh(voucher)
        
        return voucher

    async def homologate_items(
        self, voucher_id: int, items_data: List[HomologateItem], company_id: int
    ) -> bool:
        """Homologar items de comprobante con productos internos"""
        voucher = await self.get_received_voucher_by_id(voucher_id, company_id)
        if not voucher:
            raise NotFoundException("Comprobante no encontrado")

        for item_data in items_data:
            # Buscar el item especifico
            query = select(ReceivedVoucherItem).where(
                ReceivedVoucherItem.id == item_data.item_id,
                ReceivedVoucherItem.received_voucher_id == voucher_id
            )
            result = await self.db.execute(query)
            item = result.scalar_one_or_none()
            
            if item:
                item.product_id = item_data.product_id
                self.db.add(item)
        
        # Actualizar estado a HOMOLOGATED si no está ya registrado
        if voucher.status != ReceivedVoucherStatus.REGISTERED:
            voucher.status = ReceivedVoucherStatus.HOMOLOGATED
            self.db.add(voucher)
        
        await self.db.commit()
        return True

    async def process_vouchers_to_purchases(
        self, voucher_ids: List[int], company_id: int, user_id: int
    ) -> dict:
        """
        Procesar lista de vouchers para convertirlos en compras (Draft).
        """
        processed_count = 0
        errors = []

        for voucher_id in voucher_ids:
            try:
                voucher = await self.get_received_voucher_by_id(voucher_id, company_id)
                if not voucher:
                    errors.append(f"Voucher {voucher_id}: No encontrado")
                    continue
                
                if voucher.status == ReceivedVoucherStatus.REGISTERED:
                    errors.append(f"Voucher {voucher.voucher_series}: Ya se encuentra registrado")
                    continue

                if not voucher.supplier_id:
                    errors.append(f"Voucher {voucher.voucher_series}: No tiene proveedor asignado")
                    continue

                # Crear Purchase
                # Mapear campos
                new_purchase = Purchase(
                    company_id=company_id,
                    point_emission_id=voucher.point_emission_id, # Usar el del voucher si existe
                    invoice_number=voucher.voucher_series,
                    supplier_id=voucher.supplier_id,
                    created_by_user_id=user_id,
                    establishment_id=voucher.point_emission_id or 1, # Fallback ID 1
                    authorization_number=voucher.authorization_number,
                    issue_date=voucher.issue_date,
                    due_date=voucher.issue_date, # Default due date same as issue
                    status=PurchaseStatus.DRAFT,
                    notes=f"Generado desde Voucher ID {voucher.id}",
                    
                    # Totales (Se podria mejorar inferencia de subtotales 15/5/0)
                    # Por ahora asumimos todo a 0 o 15 segun la tasa?
                    # Mejor logica: iterar items y sumar
                    subtotal_0=0,
                    subtotal_5=0,
                    subtotal_15=0,
                    subtotal_objeto=0,
                    subtotal_exento=0,
                    iva_amount_5=0,
                    iva_amount_15=0,
                    ice_amount="0",
                    irbpnr_amount=0,
                    discount_amount=0,
                    total_amount=voucher.total_amount
                )
                
                self.db.add(new_purchase)
                await self.db.flush() # para obtener ID
                
                # Items
                sub_0 = Decimal(0)
                sub_5 = Decimal(0)
                sub_15 = Decimal(0)
                iva_5 = Decimal(0)
                iva_15 = Decimal(0)
                
                for v_item in voucher.items:
                    # Mapear item
                    p_item = PurchaseItem(
                        purchase_id=new_purchase.id,
                        product_id=v_item.product_id, # Si fue homologado
                        description=v_item.description,
                        quantity=v_item.quantity,
                        unit_price=v_item.unit_price,
                        discount_percentage=0, # No tenemos % en voucher, solo valor
                        subtotal=v_item.price_without_tax,
                        iva_amount=v_item.tax,
                        total_amount=v_item.price_without_tax + v_item.tax
                    )
                    self.db.add(p_item)
                    
                    # Acumular subtotales segun tasa
                    # tax_rate_percentage: 0, 5, 15
                    rate = float(v_item.tax_rate_percentage)
                    if rate == 15:
                        sub_15 += v_item.price_without_tax
                        iva_15 += v_item.tax
                    elif rate == 5:
                        sub_5 += v_item.price_without_tax
                        iva_5 += v_item.tax
                    else:
                        sub_0 += v_item.price_without_tax
                
                # Actualizar cabecera con sumas calculadas
                new_purchase.subtotal_0 = sub_0
                new_purchase.subtotal_5 = sub_5
                new_purchase.subtotal_15 = sub_15
                new_purchase.iva_amount_5 = iva_5
                new_purchase.iva_amount_15 = iva_15
                new_purchase.discount_amount = 0 # simplificado
                
                # Actualizar estado del voucher
                voucher.status = ReceivedVoucherStatus.REGISTERED
                self.db.add(voucher)
                
                processed_count += 1

            except Exception as e:
                errors.append(f"Voucher {voucher_id}: Error {str(e)}")
                continue

        await self.db.commit()
        
        return {
            "processed_count": processed_count,
            "errors": errors
        }

    


