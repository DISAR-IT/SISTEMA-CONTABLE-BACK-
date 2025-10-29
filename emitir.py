import datetime
from lxml import etree
from signxml import XMLSigner, methods
from zeep import Client
from cryptography.hazmat.primitives.serialization import pkcs12, Encoding, PrivateFormat, NoEncryption
import random

# ===============================================================
# FUNCIONES AUXILIARES PARA CLAVE DE ACCESO
# ===============================================================
def modulo11(digitos):
    """Calcula el dígito verificador según módulo 11 del SRI"""
    pesos = [2,3,4,5,6,7]
    total = 0
    reversed_digits = list(map(int, reversed(digitos)))
    for i, num in enumerate(reversed_digits):
        peso = pesos[i % len(pesos)]
        total += num * peso
    resto = total % 11
    if resto == 0:
        return '0'
    elif resto == 1:
        return '1'
    else:
        return str(11 - resto)

def generar_clave_acceso(factura):
    # Fecha en formato DDMMYYYY
    fecha = factura["issue_date"].replace("-", "")
    fecha = datetime.datetime.strptime(factura["issue_date"], "%d/%m/%Y").strftime("%d%m%Y")

    tipo_comprobante = "01"  # Factura
    ruc = factura["client"]["identification"].zfill(13)
    ambiente = "1"  # 1=Pruebas, 2=Producción
    estab = str(factura.get("establishment_id", 1)).zfill(3)
    pto_emision = "001"
    serie = estab + pto_emision
    secuencial = str(factura.get("invoice_number","1"))[-9:].zfill(9)
    tipo_emision = "1"
    codigo_numerico = str(random.randint(10000000, 99999999))

    base = fecha + tipo_comprobante + ruc + ambiente + serie + secuencial + tipo_emision + codigo_numerico
    dv = modulo11(base)
    clave_acceso = base + dv
    return clave_acceso

# ===============================================================
# 1️⃣ CREAR XML DE FACTURA SEGÚN ESTRUCTURA SRI
# ===============================================================
def generar_xml_factura(data):
    factura = etree.Element("factura", id="comprobante", version="1.1.0")

    # Generar clave de acceso automáticamente
    clave_acceso = generar_clave_acceso(data)

    # === infoTributaria ===
    infoTributaria = etree.SubElement(factura, "infoTributaria")
    etree.SubElement(infoTributaria, "ambiente").text = "2"
    etree.SubElement(infoTributaria, "tipoEmision").text = "1"
    etree.SubElement(infoTributaria, "razonSocial").text = "TATES ASIMBAYA JOEL GABRIEL"
    etree.SubElement(infoTributaria, "nombreComercial").text = "TATES ASIMBAYA JOEL GABRIEL"
    etree.SubElement(infoTributaria, "ruc").text = "1722879176001"
    etree.SubElement(infoTributaria, "claveAcceso").text = clave_acceso
    etree.SubElement(infoTributaria, "codDoc").text = "01"
    etree.SubElement(infoTributaria, "estab").text = "001"
    etree.SubElement(infoTributaria, "ptoEmi").text = "001"
    etree.SubElement(infoTributaria, "secuencial").text = "000000014"
    etree.SubElement(infoTributaria, "dirMatriz").text = "Calle: BALZAR Numero: S16-25 Interseccion: LUIS URDANETA"

    # === infoFactura ===
    infoFactura = etree.SubElement(factura, "infoFactura")
    etree.SubElement(infoFactura, "fechaEmision").text = data["issue_date"]
    etree.SubElement(infoFactura, "dirEstablecimiento").text = "Guayaquil"
    etree.SubElement(infoFactura, "obligadoContabilidad").text = "SI"
    etree.SubElement(infoFactura, "tipoIdentificacionComprador").text = "04"
    etree.SubElement(infoFactura, "razonSocialComprador").text = data["client"]["full_name"]
    etree.SubElement(infoFactura, "identificacionComprador").text = data["client"]["identification"]
    etree.SubElement(infoFactura, "totalSinImpuestos").text = data["subtotal_0"]
    etree.SubElement(infoFactura, "totalDescuento").text = data["discount_amount"]

    totalConImpuestos = etree.SubElement(infoFactura, "totalConImpuestos")
    totalImpuesto = etree.SubElement(totalConImpuestos, "totalImpuesto")
    etree.SubElement(totalImpuesto, "codigo").text = "2"
    etree.SubElement(totalImpuesto, "codigoPorcentaje").text = "0"
    etree.SubElement(totalImpuesto, "baseImponible").text = "{:.2f}".format(float(data["subtotal_0"]))
    etree.SubElement(totalImpuesto, "valor").text = "0.00"

    etree.SubElement(infoFactura, "propina").text = "0.00"
    etree.SubElement(infoFactura, "importeTotal").text = "{:.2f}".format(float(data["total_amount"]))
    etree.SubElement(infoFactura, "moneda").text = "DOLAR"

    detalles = etree.SubElement(factura, "detalles")
    for item in data["items"]:
        det = etree.SubElement(detalles, "detalle")
        etree.SubElement(det, "descripcion").text = item["description"]
        etree.SubElement(det, "cantidad").text = "{:.2f}".format(float(item["quantity"]))
        etree.SubElement(det, "precioUnitario").text = "{:.2f}".format(float(item["unit_price"]))
        descuento = float(item["unit_price"]) * float(item["discount_percentage"]) / 100
        etree.SubElement(det, "descuento").text = "{:.2f}".format(round(descuento, 2))
        etree.SubElement(det, "precioTotalSinImpuesto").text = "{:.2f}".format(float(item["subtotal"]))

        impuestos = etree.SubElement(det, "impuestos")
        impuesto = etree.SubElement(impuestos, "impuesto")
        etree.SubElement(impuesto, "codigo").text = "2"
        etree.SubElement(impuesto, "codigoPorcentaje").text = "0"
        etree.SubElement(impuesto, "tarifa").text = "0"
        etree.SubElement(impuesto, "baseImponible").text = "{:.2f}".format(float(item["subtotal"]))
        etree.SubElement(impuesto, "valor").text = "0.00"

    tree = etree.ElementTree(factura)
    tree.write("factura.xml", pretty_print=True, encoding="UTF-8", xml_declaration=True)
    return "factura.xml", clave_acceso

# ===============================================================
# 2️⃣ FIRMAR XML CON CERTIFICADO DIGITAL XADES_BES
# ===============================================================
def firmar_xml(xml_path, cert_path, cert_password):
    xml = etree.parse(xml_path)
    p12_bytes = open(cert_path, "rb").read()
    key_obj, cert_obj, _ = pkcs12.load_key_and_certificates(p12_bytes, cert_password.encode())
    key = key_obj.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    cert = cert_obj.public_bytes(Encoding.PEM)

    signer = XMLSigner(
        method=methods.enveloped,
        signature_algorithm="rsa-sha1",
        digest_algorithm="sha1"
    )
    signed_root = signer.sign(xml, key=key, cert=cert)

    output_path = "factura_firmada.xml"
    signed_root.getroottree().write(output_path, encoding="utf-8", xml_declaration=True)
    return output_path

# ===============================================================
# 3️⃣ ENVIAR XML AL SRI
# ===============================================================
def enviar_comprobante(xml_path):
    wsdl = "https://cel.sri.gob.ec/comprobantes-electronicos-ws/RecepcionComprobantesOffline?wsdl"
    client = Client(wsdl)
    xml_data = open(xml_path, "rb").read()
    response = client.service.validarComprobante(xml_data)
    print("Respuesta Recepción SRI:")
    print(response)
    return response

# ===============================================================
# 4️⃣ CONSULTAR AUTORIZACIÓN
# ===============================================================
def consultar_autorizacion(clave_acceso):
    wsdl = "https://cel.sri.gob.ec/comprobantes-electronicos-ws/AutorizacionComprobantesOffline?wsdl"
    client = Client(wsdl)
    response = client.service.autorizacionComprobante(claveAccesoComprobante=clave_acceso)
    print("Respuesta Autorización SRI:")
    print(response)
    return response

# ===============================================================
# 5️⃣ FLUJO PRINCIPAL
# ===============================================================
if __name__ == "__main__":
    factura_data = {
        "issue_date": "2025-10-28",
        "discount_amount": "0.00",
        "subtotal_0": "89.99",
        "total_amount": "89.99",
        "invoice_number": "14",
        "establishment_id": 1,
        "client": {
            "identification": "1722879176001",
            "full_name": "TATES ASIMBAYA JOEL GABRIEL",
            "email": "joel.tates@gmail.com",
        },
        "items": [
            {
                "description": "Licencia Office 365",
                "quantity": "1.00",
                "unit_price": "99.99",
                "discount_percentage": "10.00",
                "subtotal": "89.99",
                "iva_amount": "0.00",
                "total_amount": "89.99"
            }
        ]
    }

    # Convertir a DD/MM/YYYY
    factura_data["issue_date"] = datetime.datetime.strptime(factura_data["issue_date"], "%Y-%m-%d").strftime("%d/%m/%Y")


    xml, clave = generar_xml_factura(factura_data)
    firmado = firmar_xml(xml, "certificado.p12", "0987814188Jv&")

    respuesta = enviar_comprobante(firmado)
    if hasattr(respuesta, "estado") and respuesta.estado == "RECIBIDA":
        consultar_autorizacion(clave)
 