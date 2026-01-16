import asyncio
import json
import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from datetime import datetime

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal
from app.models.company import Company
from app.models.establishment import Establishment
from app.models.credit_note import CreditNote, CreditNoteItem
from app.models.invoice import Invoice, InvoiceStatus
from app.models.sales_note import SalesNote
from app.models.client import Client

SIGN_SERVICE_BASE_URL = os.getenv("INVOICE_SIGN_SERVICE_URL", "https://autocare.injoe.dev/sri").rstrip("/")
SIGN_API_KEY_SECRET = os.getenv("INVOICE_SIGN_SECRET_KEY", "admin123")


def _fmt_money(value: Any) -> str:
    try:
        d = Decimal(str(value or 0))
    except Exception:
        d = Decimal("0")
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _identification_type_sri(ident: str) -> str:
    ident = (ident or "").strip()
    if len(ident) == 10:
        return "05"  # Cédula
    if len(ident) == 13:
        return "04"  # RUC
    return "06"      # Pasaporte / otros


def _build_credit_note_payload(
    credit_note: CreditNote,
    company: Company,
    establishment: Optional[Establishment],
    client: Client,
    modified_doc_info: Dict[str, str],
    environment: str = "1",
) -> Dict[str, Any]:
    issue_date_str = credit_note.issue_date.strftime("%d/%m/%Y")
    day = credit_note.issue_date.strftime("%d")
    month = credit_note.issue_date.strftime("%m")
    year = credit_note.issue_date.strftime("%Y")

    # Sequential logic from credit_note_number (001-001-000000001)
    parts = (credit_note.credit_note_number or "001-001-000000001").split('-')
    estab = parts[0] if len(parts) >= 1 else "001"
    pto = parts[1] if len(parts) >= 2 else "001"
    seq = parts[2] if len(parts) >= 3 else "000000001"

    # Build totalsWithTax array
    totals_with_tax = []
    
    # IVA 15%
    if credit_note.subtotal_15 and Decimal(str(credit_note.subtotal_15)) > 0:
        totals_with_tax.append({
            "taxCode": "2",
            "percentageCode": "4",
            "taxableBase": _fmt_money(credit_note.subtotal_15),
            "taxValue": _fmt_money(credit_note.iva_amount_15)
        })
    
    # IVA 5%
    if credit_note.subtotal_5 and Decimal(str(credit_note.subtotal_5)) > 0:
        totals_with_tax.append({
            "taxCode": "2",
            "percentageCode": "5",
            "taxableBase": _fmt_money(credit_note.subtotal_5),
            "taxValue": _fmt_money(credit_note.iva_amount_5)
        })
    
    # IVA 0%
    if credit_note.subtotal_0 and Decimal(str(credit_note.subtotal_0)) > 0:
        totals_with_tax.append({
            "taxCode": "2",
            "percentageCode": "0",
            "taxableBase": _fmt_money(credit_note.subtotal_0),
            "taxValue": "0.00"
        })

    # Build details array
    details = []
    for item in (credit_note.items or []):
        # Determine tax info for this item
        item_taxes = []
        
        # Calculate IVA percentage based on item amounts
        if item.iva_amount and Decimal(str(item.iva_amount)) > 0:
            subtotal_decimal = Decimal(str(item.subtotal))
            iva_decimal = Decimal(str(item.iva_amount))
            
            if subtotal_decimal > 0:
                rate_decimal = (iva_decimal / subtotal_decimal * 100).quantize(Decimal("0"))
                rate = str(int(rate_decimal))
                
                # Determine percentage code
                if rate == "15":
                    percentage_code = "4"
                elif rate == "5":
                    percentage_code = "5"
                else:
                    percentage_code = "0"
                    rate = "0"
                
                item_taxes.append({
                    "taxCode": "2",
                    "percentageCode": percentage_code,
                    "rate": rate,
                    "taxableBase": _fmt_money(item.subtotal),
                    "taxValue": _fmt_money(item.iva_amount)
                })
        else:
            # No IVA
            item_taxes.append({
                "taxCode": "2",
                "percentageCode": "0",
                "rate": "0",
                "taxableBase": _fmt_money(item.subtotal),
                "taxValue": "0.00"
            })

        detail = {
            "internalCode": str(getattr(item.product, "code", None) or getattr(item.service, "code", None) or "NA"),
            "additionalCode": "",
            "description": item.description or "",
            "quantity": str(item.quantity),
            "unitPrice": _fmt_money(item.subtotal),
            "discount": _fmt_money(Decimal(str(item.subtotal)) * Decimal(str(item.discount_percentage or 0)) / 100),
            "totalPriceWithoutTax": _fmt_money(item.subtotal),
            "additionalDetails": [],
            "taxes": item_taxes
        }
        details.append(detail)

    payload = {
        "credit_note": {
            "documentInfo": {
                "accessKey": "",
                "businessName": company.name,
                "commercialName": company.name,
                "businessAddress": company.address,
                "emissionDate": issue_date_str,
                "dayEmission": day,
                "monthEmission": month,
                "yearEmission": year,
                "codDoc": "04",
                "rucBusiness": company.ruc,
                "environment": environment,
                "typeEmission": "1",
                "establishment": estab,
                "establishmentAddress": establishment.address if establishment else company.address,
                "emissionPoint": pto,
                "sequential": seq,
                "obligatedAccounting": "SI"
            },
            "creditNoteInfo": {
                "emissionDate": issue_date_str,
                "establishmentAddress": establishment.address if establishment else company.address,
                "buyerIdentificationType": _identification_type_sri(client.identification),
                "buyerName": client.full_name or client.business_name or "",
                "buyerIdentification": client.identification or "",
                "specialTaxpayer": "",
                "obligatedAccounting": "SI",
                "rise": "",
                "modifiedDocCode": modified_doc_info.get("code", "01"),
                "modifiedDocNum": modified_doc_info.get("number", "001-001-000000001"),
                "modifiedDocEmissionDate": modified_doc_info.get("date", issue_date_str),
                "totalWithoutTax": _fmt_money(
                    Decimal(str(credit_note.subtotal_15 or 0)) + 
                    Decimal(str(credit_note.subtotal_5 or 0)) + 
                    Decimal(str(credit_note.subtotal_0 or 0)) + 
                    Decimal(str(credit_note.subtotal_objeto or 0)) + 
                    Decimal(str(credit_note.subtotal_exento or 0))
                ),
                "modificationValue": _fmt_money(credit_note.total_amount),
                "currency": "DOLAR",
                "totalsWithTax": totals_with_tax,
                "reason": credit_note.reason or "DEVOLUCIÓN"
            },
            "details": details,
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


async def sign_credit_note_in_background(credit_note_id: int, company_id: int, environment: str = "1") -> None:
    """
    Firma/autoriza una nota de crédito usando el microservicio externo.
    """
    print(f"[INFO] Iniciando firma de nota de crédito {credit_note_id} (company {company_id})")
    async with AsyncSessionLocal() as db:
        try:
            # Releer nota de crédito completa
            q = (
                select(CreditNote)
                .options(
                    selectinload(CreditNote.items).selectinload(CreditNoteItem.product),
                    selectinload(CreditNote.items).selectinload(CreditNoteItem.service),
                    selectinload(CreditNote.establishment),
                    selectinload(CreditNote.invoice).selectinload(Invoice.client),
                    selectinload(CreditNote.sales_note).selectinload(SalesNote.client),
                )
                .where(CreditNote.id == credit_note_id, CreditNote.company_id == company_id)
            )
            credit_note = (await db.execute(q)).scalar_one_or_none()
            if not credit_note:
                print(f"[WARN] Nota de crédito {credit_note_id} no encontrada")
                return

            # Skip if already has XML and access code
            if credit_note.xml_content and credit_note.access_code:
                print(f"[INFO] Nota de crédito {credit_note_id} ya tiene XML y access_code, omitiendo firma")
                return

            company = (await db.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
            if not company:
                print(f"[WARN] Empresa {company_id} no encontrada")
                return

            # Get client from invoice or sales note
            client = None
            if credit_note.invoice and credit_note.invoice.client:
                client = credit_note.invoice.client
            elif credit_note.sales_note and credit_note.sales_note.client:
                client = credit_note.sales_note.client
            
            if not client:
                print(f"[WARN] No se encontró cliente para nota de crédito {credit_note_id}")
                return

            # Get modified document info
            modified_doc_info = {}
            if credit_note.invoice:
                modified_doc_info = {
                    "code": "01",  # Factura
                    "number": credit_note.invoice.invoice_number,
                    "date": credit_note.invoice.issue_date.strftime("%d/%m/%Y")
                }
            elif credit_note.sales_note:
                modified_doc_info = {
                    "code": "03",  # Nota de venta
                    "number": credit_note.sales_note.sales_note_number,
                    "date": credit_note.sales_note.issue_date.strftime("%d/%m/%Y")
                }

            payload = _build_credit_note_payload(
                credit_note, 
                company, 
                credit_note.establishment, 
                client,
                modified_doc_info,
                environment=environment
            )
            
            # Guardar payload para revisión
            #_log_payload_to_file(payload, f"cn_{credit_note_id}")
            
            async with httpx.AsyncClient() as http:
                api_key = await _generate_x_api_key(http)
                resp = await http.post(
                    f"{SIGN_SERVICE_BASE_URL}/credit-note/sign",
                    headers={"x-api-key": api_key},
                    json=payload,
                    timeout=60,
                )
                resp.raise_for_status()
                data = resp.json() or {}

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
                upd["status"] = InvoiceStatus.AUTHORIZED
                print(f"[INFO] Nota de crédito {credit_note_id} AUTORIZADA")
            else:
                if result is None and (error_type or sri_status):
                    upd["status"] = InvoiceStatus.REJECTED
                    # Store error messages in sri_message field
                    if sri_messages:
                        upd["sri_message"] = json.dumps(sri_messages, ensure_ascii=False)
                print(f"[WARN] Nota de crédito {credit_note_id} RECHAZADA: {sri_messages}")

            if upd:
                await db.execute(
                    update(CreditNote)
                    .where(CreditNote.id == credit_note_id, CreditNote.company_id == company_id)
                    .values(**upd)
                )
                await db.commit()
                print(f"[INFO] Nota de crédito {credit_note_id} actualizada en BD")

        except Exception as e:
            try:
                await db.rollback()
            except Exception:
                pass
            print(f"[ERROR] Error firmando nota de crédito {credit_note_id} (company {company_id}): {e}")
            import traceback
            traceback.print_exc()


def spawn_sign_credit_note_task(credit_note_id: int, company_id: int, environment: str = "1") -> None:
    """
    Helper para disparar la firma de nota de crédito en segundo plano.
    """
    try:
        # Use ensure_future instead of create_task for better compatibility with FastAPI
        asyncio.ensure_future(sign_credit_note_in_background(credit_note_id=credit_note_id, company_id=company_id, environment=environment))
        print(f"[INFO] Tarea de firma de nota de crédito {credit_note_id} iniciada en segundo plano")
    except Exception as e:
        print(f"[WARN] No se pudo lanzar tarea de firma para nota de crédito {credit_note_id}: {e}")
