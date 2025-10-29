import time
import datetime
from lxml import etree
from signxml import XMLSigner, methods
from zeep import Client
from cryptography.hazmat.primitives.serialization import pkcs12, Encoding, PrivateFormat, NoEncryption
from signxml import XMLSigner, methods
from lxml import etree


clave = "2010202501172287917600110010010000000141485213865"


def enviar_y_autorizar(clave_acceso, max_intentos=5, espera_seg=10):


    # Intentos de autorización
    wsdl_auto = "https://cel.sri.gob.ec/comprobantes-electronicos-ws/AutorizacionComprobantesOffline?wsdl"
    client_auto = Client(wsdl_auto)
    for intento in range(max_intentos):
        resp_auto = client_auto.service.autorizacionComprobante(claveAccesoComprobante=clave_acceso)
        if resp_auto.autorizaciones and resp_auto.autorizaciones.autorizacion:
            auth = resp_auto.autorizaciones.autorizacion[0]
            print("Comprobante AUTORIZADO")
            print("Número de autorización:", auth.numeroAutorizacion)
            print("Fecha autorización:", auth.fechaAutorizacion)
            return auth
        print(f"Intento {intento+1}/{max_intentos}: aún no autorizado. Esperando {espera_seg} seg...")
        time.sleep(espera_seg)
    raise Exception("No se obtuvo autorización después de varios intentos.")



if __name__ == "__main__":
    auth = enviar_y_autorizar(clave)