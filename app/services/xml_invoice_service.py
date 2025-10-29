from typing import Tuple
from decimal import Decimal

from lxml import etree
from signxml import XMLSigner, methods
from cryptography.hazmat.primitives.serialization import pkcs12, Encoding, PrivateFormat, NoEncryption


def _modulo11(digits: str) -> str:
    weights = [2, 3, 4, 5, 6, 7]
    total = 0
    reversed_digits = list(map(int, reversed(digits)))
    for i, num in enumerate(reversed_digits):
        weight = weights[i % len(weights)]
        total += num * weight
    remainder = total % 11
    if remainder == 0:
        return '0'
    elif remainder == 1:
        return '1'
    else:
        return str(11 - remainder)


def _fmt2(value) -> str:
    return "{:.2f}".format(float(value))


def generar_clave_acceso_from_invoice_dict(factura: dict) -> str:
    import datetime, random
    fecha = datetime.datetime.strptime(factura["issue_date"], "%d/%m/%Y").strftime("%d%m%Y")
    tipo_comprobante = "01"
    ruc = factura["client"]["identification"].zfill(13)
    ambiente = "1"
    estab = str(factura.get("establishment_id", 1)).zfill(3)
    pto_emision = "001"
    serie = estab + pto_emision
    secuencial = str(factura.get("invoice_number", "1"))[-9:].zfill(9)
    tipo_emision = "1"
    codigo_numerico = str(random.randint(10000000, 99999999))
    base = fecha + tipo_comprobante + ruc + ambiente + serie + secuencial + tipo_emision + codigo_numerico
    dv = _modulo11(base)
    return base + dv


def generar_xml_factura_desde_dict(data: dict, clave_acceso: str) -> bytes:
    factura = etree.Element("factura", id="comprobante", version="1.1.0")

    infoTributaria = etree.SubElement(factura, "infoTributaria")
    etree.SubElement(infoTributaria, "ambiente").text = "2"
    etree.SubElement(infoTributaria, "tipoEmision").text = "1"
    # Valores de ejemplo; en una integración real usar datos de la compañía emisora
    etree.SubElement(infoTributaria, "razonSocial").text = data.get("issuer_name", "EMISOR")
    etree.SubElement(infoTributaria, "nombreComercial").text = data.get("issuer_name", "EMISOR")
    etree.SubElement(infoTributaria, "ruc").text = data.get("issuer_ruc", "9999999999999")
    etree.SubElement(infoTributaria, "claveAcceso").text = clave_acceso
    etree.SubElement(infoTributaria, "codDoc").text = "01"
    etree.SubElement(infoTributaria, "estab").text = str(data.get("establishment_id", 1)).zfill(3)
    etree.SubElement(infoTributaria, "ptoEmi").text = "001"
    etree.SubElement(infoTributaria, "secuencial").text = str(data.get("invoice_number", "1"))[-9:].zfill(9)
    etree.SubElement(infoTributaria, "dirMatriz").text = data.get("issuer_address", "")

    infoFactura = etree.SubElement(factura, "infoFactura")
    etree.SubElement(infoFactura, "fechaEmision").text = data["issue_date"]
    etree.SubElement(infoFactura, "dirEstablecimiento").text = data.get("establishment_address", "")
    etree.SubElement(infoFactura, "obligadoContabilidad").text = "SI"
    etree.SubElement(infoFactura, "tipoIdentificacionComprador").text = "04"
    etree.SubElement(infoFactura, "razonSocialComprador").text = data["client"]["full_name"]
    etree.SubElement(infoFactura, "identificacionComprador").text = data["client"]["identification"]
    etree.SubElement(infoFactura, "totalSinImpuestos").text = str(data["subtotal_0"])  # ya string
    etree.SubElement(infoFactura, "totalDescuento").text = str(data["discount_amount"])  # ya string

    totalConImpuestos = etree.SubElement(infoFactura, "totalConImpuestos")
    totalImpuesto = etree.SubElement(totalConImpuestos, "totalImpuesto")
    etree.SubElement(totalImpuesto, "codigo").text = "2"
    etree.SubElement(totalImpuesto, "codigoPorcentaje").text = "0"
    etree.SubElement(totalImpuesto, "baseImponible").text = _fmt2(Decimal(str(data["subtotal_0"])))
    etree.SubElement(totalImpuesto, "valor").text = "0.00"

    etree.SubElement(infoFactura, "propina").text = "0.00"
    etree.SubElement(infoFactura, "importeTotal").text = _fmt2(Decimal(str(data["total_amount"])))
    etree.SubElement(infoFactura, "moneda").text = "DOLAR"

    detalles = etree.SubElement(factura, "detalles")
    for item in data["items"]:
        det = etree.SubElement(detalles, "detalle")
        etree.SubElement(det, "descripcion").text = item["description"]
        etree.SubElement(det, "cantidad").text = _fmt2(Decimal(str(item["quantity"])))
        etree.SubElement(det, "precioUnitario").text = _fmt2(Decimal(str(item["unit_price"])))
        descuento = Decimal(str(item["unit_price"])) * Decimal(str(item.get("discount_percentage", 0))) / Decimal("100")
        etree.SubElement(det, "descuento").text = _fmt2(descuento)
        etree.SubElement(det, "precioTotalSinImpuesto").text = _fmt2(Decimal(str(item["subtotal"])))

        impuestos = etree.SubElement(det, "impuestos")
        impuesto = etree.SubElement(impuestos, "impuesto")
        etree.SubElement(impuesto, "codigo").text = "2"
        etree.SubElement(impuesto, "codigoPorcentaje").text = "0"
        etree.SubElement(impuesto, "tarifa").text = "0"
        etree.SubElement(impuesto, "baseImponible").text = _fmt2(Decimal(str(item["subtotal"])))
        etree.SubElement(impuesto, "valor").text = "0.00"

    tree = etree.ElementTree(factura)
    return etree.tostring(tree, pretty_print=True, encoding="UTF-8", xml_declaration=True)


def firmar_xml_bytes(xml_bytes: bytes, cert_bytes: bytes, cert_password: str) -> bytes:
    key_obj, cert_obj, _ = pkcs12.load_key_and_certificates(cert_bytes, cert_password.encode())
    key = key_obj.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    cert = cert_obj.public_bytes(Encoding.PEM)

    xml = etree.fromstring(xml_bytes)
    signer = XMLSigner(method=methods.enveloped, signature_algorithm="rsa-sha1", digest_algorithm="sha1")
    signed_root = signer.sign(xml, key=key, cert=cert)
    return etree.tostring(signed_root.getroottree(), encoding="UTF-8", xml_declaration=True)


