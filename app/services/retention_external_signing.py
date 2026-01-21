import asyncio
import json
import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal
from app.models.company import Company
from app.models.establishment import Establishment
from app.models.retention import Retention, RetentionItem, RetentionStatus, RetentionType
from app.models.supplier import Supplier
from app.models.purchase import Purchase

SIGN_SERVICE_BASE_URL = os.getenv("INVOICE_SIGN_SERVICE_URL", "https://autocare.injoe.dev/sri").rstrip("/")
SIGN_API_KEY_SECRET = os.getenv("INVOICE_SIGN_SECRET_KEY", "admin123")


def _fmt_money(value: Any) -> str:
    try:
        d = Decimal(str(value or 0))
    except Exception:
        d = Decimal("0")
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _fmt_percentage(value: Any) -> str:
    """
    Format percentage to string, preserving decimals if present (up to 2),
    but removing them if it's an integer.
    E.g. 2.75 -> "2.75", 20.0 -> "20"
    """
    try:
        d = Decimal(str(value or 0))
        # normalize() removes trailing zeros, e.g. 20.00 -> 20
        return format(d.normalize(), 'f')
    except Exception:
        return "0"


def _identification_type_sri(ident: str) -> str:
    ident = (ident or "").strip()
    if len(ident) == 10:
        return "05"  # Cédula
    if len(ident) == 13:
        return "04"  # RUC
    return "06"      # Pasaporte / otros


def _tax_code_mapping(rt_type: str) -> str:
    """
    1 en caso de que retentcion type sea IR 
    2 en caso de que el type sea IVA 
    3 en caso de que sea ISD
    """
    t = (rt_type or "").upper()
    if "VAT" in t or "IVA" in t:
        return "2"
    if "IR" in t or "RENTA" in t:
        return "1"
    if "ISD" in t:
        return "3"
    return "1"  # Default to Renta if unknown


def _build_retention_payload(
    retention: Retention,
    company: Company,
    establishment: Optional[Establishment],
    environment: str = "2",
) -> Dict[str, Any]:
    issue_date_str = retention.issue_date.strftime("%d/%m/%Y")
    day = retention.issue_date.strftime("%d")
    month = retention.issue_date.strftime("%m")
    year = retention.issue_date.strftime("%Y")

    # Sequential logic from no_authorization (001-001-000000001)
    parts = (retention.no_authorization or "001-001-000000001").split('-')
    estab = parts[0] if len(parts) >= 1 else "001"
    pto = parts[1] if len(parts) >= 2 else "001"
    seq = parts[2] if len(parts) >= 3 else "000000001"

    supplier: Supplier = retention.supplier
    
    taxes = []
    for item in (retention.items or []):
        rt: RetentionType = item.retention_type
        # Mapping: 1=IR, 2=VAT/IVA, 3=ISD
        tax_code = _tax_code_mapping(rt.type)
        
        # Doc sustento info
        purchase: Optional[Purchase] = retention.purchase
        doc_sustento = "01" # Default Factura
        num_sustento = "001001000000001"
        fecha_sustento = issue_date_str
        
        if purchase and purchase.invoice_number:
            num_sustento = purchase.invoice_number.replace("-", "")
            if purchase.issue_date:
                fecha_sustento = purchase.issue_date.strftime("%d/%m/%Y")

        taxes.append({
            "codigo": tax_code,
            "codigoRetencion": rt.sri_code,
            "baseImponible": _fmt_money(item.tax_base),
            "porcentajeRetener": _fmt_percentage(item.percentage),
            "valorRetenido": _fmt_money(item.retained_value),
            "codDocSustento": doc_sustento,
            "numDocSustento": num_sustento,
            "fechaEmisionDocSustento": fecha_sustento
        })

    payload = {
        "retention": {
            "documentInfo": {
                "accessKey": "",
                "businessName": company.name,
                "commercialName": company.name,
                "businessAddress": company.address,
                "emissionDate": issue_date_str,
                "dayEmission": day,
                "monthEmission": month,
                "yearEmission": year,
                "codDoc": "07",
                "rucBusiness": company.ruc,
                "environment": environment,
                "typeEmission": "1",
                "establishment": estab,
                "establishmentAddress": establishment.address if establishment else company.address,
                "emissionPoint": pto,
                "sequential": seq,
                "obligatedAccounting": "SI" # Default logic or company field if exists
            },
            "retentionInfo": {
                "fechaEmision": issue_date_str,
                "dirEstablecimiento": establishment.address if establishment else company.address,
                "contribuyenteEspecial": "",
                "obligadoContabilidad": "SI",
                "tipoIdentificacionSujetoRetenido": _identification_type_sri(supplier.identification),
                "razonSocialSujetoRetenido": supplier.full_name,
                "identificacionSujetoRetenido": supplier.identification,
                "periodoFiscal": f"{month}/{year}"  # Formato MM/YYYY (MM con cero a la izquierda)
            },
            "taxes": taxes,
            "additionalInfo": []
        },
        "empresa_id": int(company.sri_id)
    }
    return payload


def _log_payload_to_file(payload: Dict[str, Any], prefix: str):
    """
    Guarda el payload JSON en un archivo para depuración.
    """
    try:
        log_dir = "debug_payloads"
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{log_dir}/{prefix}_{timestamp}.json"
        
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
        print(f"[DEBUG] Payload guardado en: {filename}")
    except Exception as e:
        print(f"[WARN] No se pudo guardar el payload de depuración: {e}")


async def _generate_x_api_key(client: httpx.AsyncClient) -> str:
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


async def sign_retention_in_background(retention_id: int, company_id: int, environment: str = "2") -> None:
    """
    Firma/autoriza una retención usando el microservicio externo.
    """
    async with AsyncSessionLocal() as db:
        try:
            # Releer retención completa
            q = (
                select(Retention)
                .options(
                    selectinload(Retention.items).selectinload(RetentionItem.retention_type),
                    selectinload(Retention.supplier),
                    selectinload(Retention.purchase),
                    selectinload(Retention.point_emission),
                )
                .where(Retention.id == retention_id, Retention.company_id == company_id)
            )
            retention = (await db.execute(q)).scalar_one_or_none()
            if not retention:
                return

            if retention.xml_content and retention.access_code:
                return

            company = (await db.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
            if not company:
                return

            payload = _build_retention_payload(retention, company, retention.point_emission, environment=environment)

            # Guardar payload para revisión
            #_log_payload_to_file(payload, f"ret_{retention_id}")

            async with httpx.AsyncClient() as http:
                api_key = await _generate_x_api_key(http)
                
                # Implementación de reintento si el identificador es 70
                max_retries = 2
                for attempt in range(max_retries):
                    resp = await http.post(
                        f"{SIGN_SERVICE_BASE_URL}/retention/sign",
                        headers={"x-api-key": api_key},
                        json=payload,
                        timeout=60,
                    )
                    resp.raise_for_status()
                    data = resp.json() or {}

                    sri_messages = data.get("sriMessages")
                    has_error_70 = False
                    if isinstance(sri_messages, list):
                        for msg in sri_messages:
                            if str(msg.get("identificador")) == "70":
                                has_error_70 = True
                                break
                    
                    # Si recibimos el error 70 y es el primer intento, reintentamos
                    if has_error_70 and attempt == 0:
                        print(f"[INFO] Error 70 detectado en retención {retention_id}. Reintentando ({attempt + 1}/{max_retries})...")
                        await asyncio.sleep(5) # Pequeña espera antes de reintentar
                        continue
                    
                    # Si no es error 70 o ya reintentamos, salimos del loop
                    break

            result = data.get("result")
            root_access_key = data.get("accessKey")
            error_type = data.get("errorType")
            sri_status = data.get("sriStatus")
            sri_messages = data.get("sriMessages")

            result_obj = result or {}
            access_key = result_obj.get("accessKey") or root_access_key
            xml_signed = result_obj.get("xmlFileSigned")
            is_authorized = bool(result_obj.get("isAuthorized"))

            upd: Dict[str, Any] = {}
            if access_key:
                upd["access_code"] = str(access_key)
            if xml_signed:
                upd["xml_content"] = str(xml_signed)
            
            if is_authorized:
                upd["status"] = RetentionStatus.AUTHORIZED
                upd["authorized_date"] = datetime.now()
            else:
                if result is None and (error_type or sri_status):
                    upd["status"] = RetentionStatus.REJECTED
                    if sri_messages:
                        upd["sri_message"] = json.dumps(sri_messages, ensure_ascii=False)

            if upd:
                await db.execute(
                    update(Retention)
                    .where(Retention.id == retention_id, Retention.company_id == company_id)
                    .values(**upd)
                )
                await db.commit()

        except Exception as e:
            try:
                await db.rollback()
            except Exception:
                pass
            print(f"[WARN] Error firmando retención {retention_id} (company {company_id}): {e}")


def spawn_sign_retention_task(retention_id: int, company_id: int, environment: str = "2") -> None:
    """
    Helper para disparar la firma de retención en segundo plano.
    """
    try:
        asyncio.create_task(sign_retention_in_background(retention_id=retention_id, company_id=company_id, environment=environment))
    except Exception as e:
        print(f"[WARN] No se pudo lanzar tarea de firma para retención {retention_id}: {e}")
