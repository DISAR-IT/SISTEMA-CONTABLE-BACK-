from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, require_admin_or_contador, get_db, get_company_context, get_optional_establishment_context
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.schemas.received_voucher import (
    ReceivedVoucherCreate, ReceivedVoucherUpdate, ReceivedVoucherResponse,
    ReceivedVoucherSearch, ImportTxtResponse, ImportTxtVoucherData,
    RegisterSuppliersResponse, FetchVoucherRequest, HomologateVoucherRequest,
    ProcessVouchersRequest
)
from app.models.received_voucher import ReceivedVoucherStatus
from app.schemas.common import DataResponse, ListResponse, PaginationParams
from app.models.user import User
from app.services.received_voucher_service import ReceivedVoucherService

router = APIRouter()


def received_voucher_to_dict(voucher):
    """Convertir comprobante recibido a diccionario para la respuesta"""
    return {
        "id": voucher.id,
        "voucher_type": voucher.voucher_type,
        "voucher_series": voucher.voucher_series,
        "issue_date": voucher.issue_date,
        "status": voucher.status.value if hasattr(voucher.status, 'value') else voucher.status,
        "modified_doc": voucher.modified_doc,
        "internal_number": voucher.internal_number,
        "authorization_number": voucher.authorization_number,
        "emission_type": voucher.emission_type,
        "authorization_date": voucher.authorization_date,
        "purchase_type": voucher.purchase_type,
        "omission_code_product_service": voucher.omission_code_product_service,
        "issuer_ruc": voucher.issuer_ruc,
        "issuer_business_name": voucher.issuer_business_name,
        "establishment_address": voucher.establishment_address,
        "receiver_identification": voucher.receiver_identification,
        "value_without_taxes": float(voucher.value_without_taxes) if voucher.value_without_taxes else 0,
        "tax": float(voucher.tax) if voucher.tax else 0,
        "total_amount": float(voucher.total_amount) if voucher.total_amount else 0,
        "modified_document_number": voucher.modified_document_number,
        "supplier_exists": voucher.supplier_id is not None,
        "supplier_id": voucher.supplier_id,
        "items": [
            {
                "id": item.id,
                "main_code": item.main_code,
                "description": item.description,
                "quantity": float(item.quantity) if item.quantity else 0,
                "unit_price": float(item.unit_price) if item.unit_price else 0,
                "discount": float(item.discount) if item.discount else 0,
                "price_without_tax": float(item.price_without_tax) if item.price_without_tax else 0,
                "tax_rate_percentage": float(item.tax_rate_percentage) if item.tax_rate_percentage else 0,
                "tax": float(item.tax) if item.tax else 0,
                "created_at": item.created_at,
                "product_id": item.product_id
            }
            for item in (voucher.items or [])
        ],
        "created_at": voucher.created_at,
        "updated_at": voucher.updated_at,
    }


@router.get("/", response_model=ListResponse[ReceivedVoucherResponse])
async def get_received_vouchers(
    page: int = Query(1, ge=1, description="Número de página"),
    limit: int = Query(50, ge=1, le=100, description="Cantidad de registros por página"),
    search: Optional[str] = Query(None, description="Búsqueda por número de documento, RUC emisor, razón social o número de autorización"),
    status: Optional[ReceivedVoucherStatus] = Query(None, description="Filtro por estado"),
    date_from: Optional[str] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener lista de comprobantes recibidos con filtros opcionales"""
    from datetime import datetime
    
    pagination = PaginationParams(page=page, size=limit, search=search)
    
    # Parsear fechas si se proporcionan
    date_from_parsed = None
    date_to_parsed = None
    if date_from:
        try:
            date_from_parsed = datetime.strptime(date_from, "%Y-%m-%d").date()
        except:
            pass
    if date_to:
        try:
            date_to_parsed = datetime.strptime(date_to, "%Y-%m-%d").date()
        except:
            pass
    
    # Crear parámetros de búsqueda
    search_params = ReceivedVoucherSearch(
        search=search,
        status=status,
        date_from=date_from_parsed,
        date_to=date_to_parsed
    )
    
    voucher_service = ReceivedVoucherService(db)
    vouchers, total = await voucher_service.get_received_vouchers(company_id, pagination, search_params, point_emission_id=emission_point_id)
    
    pages = (total + limit - 1) // limit
    
    # Convertir comprobantes a respuesta
    voucher_responses = [
        ReceivedVoucherResponse.model_validate(received_voucher_to_dict(voucher))
        for voucher in vouchers
    ]
    
    return ListResponse(
        data=voucher_responses,
        total=total,
        page=page,
        size=limit,
        pages=pages,
        message="Comprobantes obtenidos exitosamente"
    )


@router.get("/{voucher_id}", response_model=DataResponse[ReceivedVoucherResponse])
async def get_received_voucher(
    voucher_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener comprobante recibido por ID"""
    voucher_service = ReceivedVoucherService(db)
    voucher = await voucher_service.get_received_voucher_by_id(voucher_id, company_id)
    
    if not voucher:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comprobante no encontrado"
        )
    
    return DataResponse(
        data=ReceivedVoucherResponse.model_validate(received_voucher_to_dict(voucher)),
        message="Comprobante obtenido exitosamente"
    )


def decode_file_content(content: bytes) -> str:
    """Intentar decodificar el contenido del archivo con diferentes codificaciones"""
    encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'windows-1252', 'cp1252']
    
    for encoding in encodings:
        try:
            return content.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    
    # Si ninguna codificación funciona, intentar con errors='ignore' o 'replace'
    try:
        return content.decode('utf-8', errors='replace')
    except Exception:
        return content.decode('latin-1', errors='replace')


@router.post("/import-txt", response_model=ImportTxtResponse)
async def import_txt_file(
    file: UploadFile = File(..., description="Archivo TXT con comprobantes"),
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Importar archivo TXT con formato específico del SRI"""
    if not file.filename.endswith('.txt'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo debe ser un TXT válido"
        )
    
    try:
        content = await file.read()
        file_content = decode_file_content(content)
        
        # Verificar que el archivo no esté vacío
        if not file_content or not file_content.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El archivo está vacío"
            )
        
        
        voucher_service = ReceivedVoucherService(db)
        vouchers_data = await voucher_service.import_txt_file(
            file_content, company_id, point_emission_id=emission_point_id
        )
        
        # Verificar que se hayan parseado comprobantes
        if not vouchers_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudo parsear ningún comprobante del archivo. Verifique que el formato sea correcto: RUC_EMISOR|RAZON_SOCIAL_EMISOR|TIPO_COMPROBANTE|SERIE_COMPROBANTE|CLAVE_ACCESO|FECHA_AUTORIZACION|FECHA_EMISION|IDENTIFICACION_RECEPTOR|VALOR_SIN_IMPUESTOS|IVA|IMPORTE_TOTAL|NUMERO_DOCUMENTO_MODIFICADO"
            )
        
        # Convertir a formato de respuesta
        vouchers_response = []
        for voucher_data in vouchers_data:
            try:
                vouchers_response.append(ImportTxtVoucherData(**voucher_data))
            except Exception as e:
                # Si hay error al validar un voucher, continuar con los demás
                print(f"Error validando voucher: {voucher_data.get('authorization_number', 'N/A')}, Error: {e}")
                continue
        
        return ImportTxtResponse(
            success=True,
            message=f"Archivo importado exitosamente. {len(vouchers_response)} comprobante(s) procesado(s)",
            data=vouchers_response
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al procesar el archivo: {str(e)}"
        )

@router.post("/fetch-from-sri", response_model=ImportTxtResponse)
async def fetch_voucher_from_sri(
    request: FetchVoucherRequest,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    emission_point_id: Optional[int] = Depends(get_optional_establishment_context),
    db: AsyncSession = Depends(get_db)
):
    """Obtener datos de UN comprobante desde SRI usando clave de acceso (emula importación TXT de 1 item)"""
    try:
        voucher_service = ReceivedVoucherService(db)
        voucher_data = await voucher_service.fetch_voucher_from_sri(
            request.access_key, company_id, point_emission_id=emission_point_id
        )
        
        if not voucher_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No se encontró o no se pudo autorizar el comprobante en SRI"
            )
        
        # Convertir a formato de respuesta igual al de importación TXT
        # El modelo de respuesta espera una lista
        try:
             voucher_response_item = ImportTxtVoucherData(**voucher_data)
        except Exception as e:
             raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Error validando datos del SRI: {str(e)}"
             )

        return ImportTxtResponse(
            success=True,
            message="Comprobante obtenido exitosamente",
            data=[voucher_response_item]
        )

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al procesar la solicitud: {str(e)}"
        )

@router.post("/register-suppliers", response_model=RegisterSuppliersResponse)
async def register_suppliers(
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Registrar proveedores automáticamente desde los comprobantes"""
    try:
        voucher_service = ReceivedVoucherService(db)
        result = await voucher_service.register_suppliers_from_vouchers(
            company_id
        )
        
        return RegisterSuppliersResponse(
            success=True,
            message="Proveedores registrados exitosamente",
            data=result
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al registrar proveedores: {str(e)}"
        )


@router.put("/{voucher_id}", response_model=DataResponse[ReceivedVoucherResponse])
async def update_received_voucher(
    voucher_id: int,
    voucher_data: ReceivedVoucherUpdate,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Actualizar comprobante recibido"""
    try:
        voucher_service = ReceivedVoucherService(db)
        voucher = await voucher_service.update_received_voucher(
            voucher_id, voucher_data, company_id
        )
        
        return DataResponse(
            data=ReceivedVoucherResponse.model_validate(received_voucher_to_dict(voucher)),
            message="Comprobante actualizado exitosamente"
        )
    except ConflictException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )





@router.delete("/{voucher_id}", response_model=DataResponse[None])
async def delete_received_voucher(
    voucher_id: int,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Eliminar comprobante recibido"""
    try:
        voucher_service = ReceivedVoucherService(db)
        await voucher_service.delete_received_voucher(voucher_id, company_id)
        
        return DataResponse(
            data=None,
            message="Comprobante eliminado exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.post("/{voucher_id}/homologate", response_model=DataResponse[None])
async def homologate_voucher(
    voucher_id: int,
    homologation_data: HomologateVoucherRequest,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Homologar items de comprobante con productos internos"""
    try:
        voucher_service = ReceivedVoucherService(db)
        await voucher_service.homologate_items(
            voucher_id, homologation_data.items, company_id
        )
        
        return DataResponse(
            data=None,
            message="Homologación realizada exitosamente"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al homologar items: {str(e)}"
        )


@router.post("/process-vouchers", response_model=DataResponse[dict])
async def process_vouchers(
    request: ProcessVouchersRequest,
    current_user: User = Depends(require_admin_or_contador),
    company_id: int = Depends(get_company_context),
    db: AsyncSession = Depends(get_db)
):
    """Procesar lista de vouchers para convertirlos en compras (Draft)"""
    try:
        voucher_service = ReceivedVoucherService(db)
        result = await voucher_service.process_vouchers_to_purchases(
            request.voucher_ids, company_id, current_user.id
        )
        
        return DataResponse(
            data=result,
            message=f"Procesamiento completado. {result['processed_count']} vouchers procesados."
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al procesar vouchers: {str(e)}"
        )
