import asyncio
import json
import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal
from app.models.client import Client
from app.models.common import TaxType
from app.models.company import Company
from app.models.establishment import Establishment
from app.models.invoice import Invoice, InvoiceItem, InvoiceStatus
from app.models.payment_form import PaymentForm


# SIGN_SERVICE_BASE_URL = os.getenv("INVOICE_SIGN_SERVICE_URL", "https://sri.injoe.dev/sri").rstrip("/")
SIGN_SERVICE_BASE_URL = os.getenv("INVOICE_SIGN_SERVICE_URL", "http://0.0.0.0:8000/sri").rstrip("/")
SIGN_API_KEY_SECRET = os.getenv("INVOICE_SIGN_SECRET_KEY", "admin123")


def _fmt_money(value: Any) -> str:
    try:
        d = Decimal(str(value or 0))
    except Exception:
        d = Decimal("0")
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) 


def _pick_primary(items: Optional[list], idx: Optional[int]) -> Optional[Any]:
    if not items:
        return None
    if isinstance(idx, int) and 0 <= idx < len(items):
        return items[idx]
    return items[0]


def _identification_type(ident: str) -> str:
    ident = (ident or "").strip()
    if len(ident) == 10:
        return "05"  # Cédula
    if len(ident) == 13:
        return "04"  # RUC
    return "06"      # Pasaporte / otros


def _estab_code(establishment: Optional[Establishment], fallback_estab_id: int) -> str:
    raw = None
    if establishment is not None:
        raw = getattr(establishment, "code", None) or getattr(establishment, "id", None)
    raw = raw if raw is not None else fallback_estab_id
    s = str(raw)
    return s.zfill(3) if s.isdigit() else s


def _pto_emision(establishment: Optional[Establishment]) -> str:
    raw = getattr(establishment, "point_emission", None) if establishment is not None else None
    s = str(raw) if raw is not None else "001"
    return s.zfill(3) if s.isdigit() else s


def _seq_from_invoice_number(invoice_number: str) -> str:
    digits = "".join(ch for ch in str(invoice_number or "") if ch.isdigit())
    seq = digits[-9:] if digits else ""
    return (seq or "1").zfill(9)


def _tax_mapping(tax_type: Optional[TaxType]) -> Tuple[str, str, str]:
    """
    Retorna (taxTypeCode, percentageCode, rate) para el body esperado.
    - taxTypeCode: "2" para IVA
    - percentageCode: SRI (0=0%, 4=15%, 5=5%, 6=no objeto, 7=exento, 8=8%)
    """
    tt = tax_type or TaxType.ZERO
    if tt in (TaxType.ZERO, TaxType.TWO):
        return "2", "0", "0"
    if tt == TaxType.FIFTEEN:
        return "2", "4", "15"
    if tt == TaxType.FIVE:
        return "2", "5", "5"
    if tt == TaxType.EIGHT:
        return "2", "8", "8"
    if tt == TaxType.NO_OBJECT:
        return "2", "6", "0"
    if tt == TaxType.EXEMPT:
        return "2", "7", "0"
    # Default seguro
    return "2", "0", "0"


def _build_sign_payload(
    invoice: Invoice,
    company: Company,
    establishment: Optional[Establishment],
    environment: str = "2",
) -> Dict[str, Any]:
    # Usar fecha actual para la emisión del documento
    from datetime import datetime
    current_date = datetime.now()
    issue_date_str = current_date.strftime("%d/%m/%Y")
    day = current_date.strftime("%d")
    month = current_date.strftime("%m")
    year = current_date.strftime("%Y")

    estab = _estab_code(establishment, invoice.establishment_id)
    pto = _pto_emision(establishment)
    # Usar el secuencial ya asignado a la factura (derivado del invoice_number)
    seq = _seq_from_invoice_number(invoice.invoice_number)

    # CompanyConfig fue removido del sistema: por defecto NO obligado a contabilidad
    obligated = "NO"

    client: Client = invoice.client  # ya viene cargado por query
    customer_name = getattr(client, "display_name", None) or getattr(client, "full_name", "") or ""

    customer_email = (
        _pick_primary(getattr(client, "emails", None) or [], getattr(client, "primary_email_index", None))
        or getattr(client, "email", None)
        or ""
    )
    customer_address = (
        _pick_primary(getattr(client, "addresses", None) or [], getattr(client, "primary_address_index", None))
        or getattr(client, "address", None)
        or getattr(client, "tax_address", None)
        or ""
    )

    # Totales
    subtotal_15 = Decimal(str(getattr(invoice, "subtotal_15", 0) or 0))
    subtotal_5 = Decimal(str(getattr(invoice, "subtotal_5", 0) or 0))
    subtotal_0 = Decimal(str(getattr(invoice, "subtotal_0", 0) or 0))
    subtotal_obj = Decimal(str(getattr(invoice, "subtotal_objeto", 0) or 0))
    subtotal_ex = Decimal(str(getattr(invoice, "subtotal_exento", 0) or 0))
    total_without_taxes = subtotal_15 + subtotal_5 + subtotal_0 + subtotal_obj + subtotal_ex

    discount_total = Decimal(str(getattr(invoice, "discount_amount", 0) or 0))
    total_amount = Decimal(str(getattr(invoice, "total_amount", 0) or 0))

    # Forma de pago (SRI)
    pm_code = "01"
    pf = getattr(invoice, "payment_form", None)
    if pf is not None:
        sri = getattr(pf, "payment_form_sri", None)
        pm_code = getattr(sri, "code", None) or getattr(pf, "code", None) or pm_code

    details: List[Dict[str, Any]] = []
    for it in (invoice.items or []):
        prod = getattr(it, "product", None)
        serv = getattr(it, "service", None)
        code = getattr(prod, "code", None) or getattr(serv, "code", None) or "ITEM"
        name = getattr(prod, "name", None) or getattr(serv, "name", None) or it.description

        tax_type = getattr(prod, "tax_type", None) or getattr(serv, "tax_type", None) or TaxType.ZERO
        tax_type_code, pct_code, rate = _tax_mapping(tax_type)

        qty = Decimal(str(getattr(it, "quantity", 0) or 0))
        unit_price = Decimal(str(getattr(it, "unit_price", 0) or 0))
        disc_pct = Decimal(str(getattr(it, "discount_percentage", 0) or 0))
        disc_amount = (unit_price * qty * disc_pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        details.append(
            {
                "productCode": str(code),
                "productName": str(name),
                "description": str(getattr(it, "description", "") or ""),
                "quantity": float(qty) if qty % 1 != 0 else int(qty),
                "price": _fmt_money(unit_price),
                "discount": _fmt_money(disc_amount),
                "subTotal": _fmt_money(getattr(it, "subtotal", 0)),
                "taxTypeCode": tax_type_code,
                "percentageCode": pct_code,
                "rate": str(rate),
                "taxableBaseTax": _fmt_money(getattr(it, "subtotal", 0)),
                "taxValue": _fmt_money(getattr(it, "iva_amount", 0)),
            }
        )

    totals_with_tax: List[Dict[str, Any]] = []
    if subtotal_0 > 0:
        totals_with_tax.append(
            {"taxCode": "2", "percentageCode": "0", "taxableBase": _fmt_money(subtotal_0), "taxValue": "0.00"}
        )
    if subtotal_5 > 0:
        totals_with_tax.append(
            {
                "taxCode": "2",
                "percentageCode": "5",
                "taxableBase": _fmt_money(subtotal_5),
                "taxValue": _fmt_money(getattr(invoice, "iva_amount_5", 0)),
            }
        )
    if subtotal_15 > 0:
        totals_with_tax.append(
            {
                "taxCode": "2",
                "percentageCode": "4",
                "taxableBase": _fmt_money(subtotal_15),
                "taxValue": _fmt_money(getattr(invoice, "iva_amount_15", 0)),
            }
        )
    if subtotal_obj > 0:
        totals_with_tax.append(
            {"taxCode": "2", "percentageCode": "6", "taxableBase": _fmt_money(subtotal_obj), "taxValue": "0.00"}
        )
    if subtotal_ex > 0:
        totals_with_tax.append(
            {"taxCode": "2", "percentageCode": "7", "taxableBase": _fmt_money(subtotal_ex), "taxValue": "0.00"}
        )

    payload = {
        "invoice": {
            "documentInfo": {
                "accessKey": "",
                "businessName": company.name,
                "commercialName": company.name,
                "businessAddress": company.address,
                "emissionDate": issue_date_str,
                "dayEmission": day,
                "monthEmission": month,
                "yearEmission": year,
                "codDoc": "01",
                "rucBusiness": company.ruc,
                "rucBusiness": company.ruc,
                "environment": environment,
                "typeEmission": "1",
                "typeEmission": "1",
                "establishment": estab,
                "establishmentAddress": (getattr(establishment, "address", None) or company.address),
                "emissionPoint": pto,
                "sequential": seq,
                "obligatedAccounting": obligated,
            },
            "customer": {
                "identificationType": _identification_type(getattr(client, "identification", "")),
                "customerName": customer_name,
                "customerDni": getattr(client, "identification", ""),
                "customerAddress": customer_address,
            },
            "payment": {
                "totalWithoutTaxes": _fmt_money(total_without_taxes),
                "totalDiscount": _fmt_money(discount_total),
                "gratuity": "0.00",
                "totalAmount": _fmt_money(total_amount),
                "currency": getattr(company, "currency", None) or "USD",
                "paymentMethodCode": str(pm_code),
                "paymentTerm": "0",
                "paymentTimeUnit": "dias",
                "totalPayment": _fmt_money(total_amount),
            },
            "details": details,
            "totalsWithTax": totals_with_tax,
            "additionalInfo": (
                ([{"name": "Email", "value": customer_email}] if customer_email else []) +
                ([{"name": "Extras", "value": invoice.terms_conditions}] if invoice.terms_conditions else [])
            ),
        },
        "empresa_id": int(company.sri_id),
    }
    return payload


def _log_payload_to_file(payload: Dict[str, Any], prefix: str):
    """
    Guarda el payload JSON en un archivo para depuración.
    """
    try:
        from datetime import datetime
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


async def sign_invoice_in_background(invoice_id: int, company_id: int, environment: str = "2") -> None:
    """
    Firma/autoriza una factura usando el microservicio externo.
    - Obtiene x-api-key vía /api-key/generate
    - Envía /invoice/sign
    - Persiste Invoice.access_code y Invoice.xml_content
    - Si viene isAuthorized=True → setea status=authorized
    """
    async with AsyncSessionLocal() as db:
        try:
            # Releer factura completa con relaciones necesarias
            q = (
                select(Invoice)
                .options(
                    selectinload(Invoice.client),
                    selectinload(Invoice.items).selectinload(InvoiceItem.product),
                    selectinload(Invoice.items).selectinload(InvoiceItem.service),
                    selectinload(Invoice.payment_form).selectinload(PaymentForm.payment_form_sri),
                )
                .where(Invoice.id == invoice_id, Invoice.company_id == company_id)
            )
            invoice = (await db.execute(q)).scalar_one_or_none()
            if not invoice:
                return

            # Si ya tenemos XML firmado y access_code, no repetir
            if getattr(invoice, "xml_content", None) and getattr(invoice, "access_code", None):
                return

            company = (await db.execute(select(Company).where(Company.id == company_id))).scalar_one_or_none()
            if not company:
                return

            establishment = (
                (await db.execute(select(Establishment).where(Establishment.id == invoice.establishment_id, Establishment.company_id == company_id)))
                .scalar_one_or_none()
            )

            payload = _build_sign_payload(invoice, company, establishment, environment=environment)

            # Guardar payload para revisión
            #_log_payload_to_file(payload, f"inv_{invoice_id}")

            async with httpx.AsyncClient() as http:
                api_key = await _generate_x_api_key(http)
                resp = await http.post(
                    f"{SIGN_SERVICE_BASE_URL}/invoice/sign",
                    headers={"x-api-key": api_key},
                    json=payload,
                    timeout=60,
                )
                resp.raise_for_status()
                data = resp.json() or {}

            result = data.get("result")
            # Algunos errores vienen con result=null, y accessKey / sriStatus en el root
            root_access_key = data.get("accessKey")
            error_type = data.get("errorType")
            sri_status = data.get("sriStatus")
            sri_messages = data.get("sriMessages")

            result_obj = result or {}
            access_key = result_obj.get("accessKey") or root_access_key
            xml_signed = result_obj.get("xmlFileSigned")
            is_authorized = bool(result_obj.get("isAuthorized"))

            # Persistir lo que venga
            upd: Dict[str, Any] = {}
            if access_key:
                upd["access_code"] = str(access_key)
            if xml_signed:
                upd["xml_content"] = str(xml_signed)
            if is_authorized:
                upd["status"] = InvoiceStatus.AUTHORIZED
                # Actualizar issue_date con la fecha actual cuando se autoriza
                from datetime import date
                upd["issue_date"] = date.today()
            else:
                # Si el microservicio devuelve errores de recepción/autorización, marcar como rechazada
                # Ejemplo: result=null, errorType=reception_error, sriStatus=DEVUELTA
                if result is None and (error_type or sri_status):
                    upd["status"] = InvoiceStatus.REJECTED
                    # Actualizar issue_date con la fecha actual cuando se rechaza
                    from datetime import date
                    upd["issue_date"] = date.today()
                    if sri_messages is not None:
                        # Guardar lista de mensajes del SRI tal cual (JSON)
                        try:
                            upd["reason_error"] = json.dumps(sri_messages, ensure_ascii=False)
                        except Exception:
                            upd["reason_error"] = str(sri_messages)

            if upd:
                await db.execute(
                    update(Invoice)
                    .where(Invoice.id == invoice_id, Invoice.company_id == company_id)
                    .values(**upd)
                )
                await db.commit()
                
                # Enviar correo al cliente si se autorizó correctamente
                if is_authorized and xml_signed:
                    try:
                        customer_email = (
                            _pick_primary(getattr(invoice.client, "emails", None) or [], getattr(invoice.client, "primary_email_index", None))
                            or getattr(invoice.client, "email", None)
                        )
                        if customer_email:
                            from app.services.email_service import EmailService
                            from app.services.pdf_service import PDFService
                            
                            email_service = EmailService()
                            pdf_service = PDFService()
                            
                            # Generar PDF RIDE
                            pdf_content = None
                            try:
                                pdf_content = pdf_service.generate_invoice_pdf(invoice, company)
                            except Exception as pdf_err:
                                print(f"[WARN] Error generando PDF para factura {invoice_id}: {pdf_err}")

                            # Recargamos invoice/company para asegurar datos frescos si fuera necesario, 
                            # pero ya tenemos los objetos en memoria.
                            # Ojo: pasar access_code y xml actualizados
                            invoice.access_code = str(access_key)
                            # Enviamos de forma no bloqueante (fire and forget dentro de la task background)
                            await email_service.send_invoice_email(
                                to_email=customer_email,
                                invoice=invoice,
                                company=company,
                                xml_content=str(xml_signed),
                                pdf_content=pdf_content
                            )
                    except Exception as email_err:
                        print(f"[WARN] Error enviando email de factura {invoice_id}: {email_err}")

        except Exception as e:
            # No romper la app por fallos del servicio externo
            try:
                await db.rollback()
            except Exception:
                pass
            print(f"[WARN] Error firmando factura {invoice_id} (company {company_id}): {e}")


def spawn_sign_invoice_task(invoice_id: int, company_id: int, environment: str = "2") -> None:
    """
    Helper para disparar la firma en segundo plano desde un request.
    """
    try:
        asyncio.create_task(sign_invoice_in_background(invoice_id=invoice_id, company_id=company_id, environment=environment))
    except Exception as e:
        print(f"[WARN] No se pudo lanzar tarea de firma para factura {invoice_id}: {e}")

