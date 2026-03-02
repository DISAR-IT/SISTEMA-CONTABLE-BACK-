import asyncio
import logging
import smtplib
import socket
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional, Union, Dict, Any, List

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailService:
    """Servicio simple de envío de correos vía SMTP (configurable por .env)."""

    def __init__(self):
        self._settings = settings

    def is_configured(self) -> bool:
        return bool(
            self._settings.SMTP_HOST
            and self._settings.SMTP_PORT
            and self._settings.SMTP_USER
            and self._settings.SMTP_PASSWORD
        )

    def _resolve_from(self) -> tuple[str, Optional[str]]:
        from_email = self._settings.SMTP_FROM or self._settings.SMTP_USER or ""
        from_name = self._settings.SMTP_FROM_NAME
        return from_email, from_name

    def _send_sync(
        self,
        to_email: str,
        subject: str,
        body: Union[str, Dict[str, str]],
        attachments: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        host = self._settings.SMTP_HOST
        port = int(self._settings.SMTP_PORT or 0)
        user = self._settings.SMTP_USER
        password = self._settings.SMTP_PASSWORD
        timeout = int(self._settings.SMTP_TIMEOUT_SECONDS or 30)

        if not host or not port or not user or not password:
            raise RuntimeError("SMTP no configurado (faltan variables en .env)")

        from_email, from_name = self._resolve_from()

        msg = EmailMessage()
        msg["To"] = to_email
        msg["Subject"] = subject
        msg["From"] = formataddr((from_name, from_email)) if from_name else from_email

        # Si body viene como dict {text, html}, enviamos multipart/alternative.
        if isinstance(body, dict):
            text = body.get("text") or ""
            html = body.get("html") or ""
            msg.set_content(text)
            if html:
                msg.add_alternative(html, subtype="html")
        else:
            msg.set_content(body)

        # Adjuntos
        if attachments:
            for att in attachments:
                content = att.get("content")
                filename = att.get("filename")
                maintype = att.get("maintype", "application")
                subtype = att.get("subtype", "octet-stream")

                if isinstance(content, str):
                    content = content.encode("utf-8")

                msg.add_attachment(
                    content, maintype=maintype, subtype=subtype, filename=filename
                )

        use_ssl = bool(self._settings.SMTP_USE_SSL) or port == 465
        use_tls = bool(self._settings.SMTP_USE_TLS) and not use_ssl

        logger.info(
            "SMTP: preparando envío to=%s host=%s port=%s ssl=%s tls=%s timeout=%ss",
            to_email,
            host,
            port,
            use_ssl,
            use_tls,
            timeout,
        )

        # Preflight: detectar rápido problemas de red/DNS/puerto sin quedarnos colgados en SMTP
        try:
            sock = socket.create_connection((host, port), timeout=timeout)
            sock.close()
        except OSError as e:
            raise RuntimeError(f"No se pudo conectar a SMTP {host}:{port} ({e})") from e

        server: Optional[smtplib.SMTP] = None
        try:
            if use_ssl:
                server = smtplib.SMTP_SSL(host=host, port=port, timeout=timeout)
            else:
                server = smtplib.SMTP(host=host, port=port, timeout=timeout)
                server.ehlo()
                if use_tls:
                    logger.info("SMTP: iniciando STARTTLS")
                    server.starttls()
                    server.ehlo()

            logger.info("SMTP: autenticando usuario=%s", user)
            server.login(user, password)
            logger.info("SMTP: enviando mensaje")
            server.send_message(msg)
            logger.info("SMTP: enviado OK to=%s", to_email)
        finally:
            try:
                if server is not None:
                    server.quit()
            except Exception:
                # Evitar que fallos al cerrar la conexión oculten errores reales
                pass

    async def send_email(
        self,
        to_email: str,
        subject: str,
        body: Union[str, Dict[str, Any]],
        attachments: Optional[List[Dict[str, Any]]] = None,
    ) -> bool:
        """Envía un email. Devuelve True si se intentó enviar con configuración completa."""
        if not self.is_configured():
            return False

        # Timeout duro a nivel asyncio para evitar que la request quede colgada.
        # Nota: si el thread se queda bloqueado a nivel SO/DNS, el timeout corta la espera del caller.
        timeout = int(self._settings.SMTP_TIMEOUT_SECONDS or 30)
        try:
            await asyncio.wait_for(
                asyncio.to_thread(
                    self._send_sync, to_email, subject, body, attachments
                ),
                timeout=timeout,
            )
            return True
        except asyncio.TimeoutError:
            logger.warning(
                "Timeout enviando email a %s (timeout=%ss host=%s port=%s)",
                to_email,
                timeout,
                self._settings.SMTP_HOST,
                self._settings.SMTP_PORT,
            )
            return False

    async def send_user_credentials_email(
        self,
        to_email: str,
        username: str,
        password: str,
        full_name: Optional[str] = None,
    ) -> bool:
        subject = f"Tu acceso a {self._settings.APP_NAME}"
        greeting = f"Hola {full_name}," if full_name else "Hola,"
        app_name = self._settings.APP_NAME
        from_email, _from_name = self._resolve_from()
        app_url = (self._settings.APP_URL or "").strip()
        login_url = ""
        if app_url:
            login_url = (
                app_url
                if app_url.rstrip("/").endswith("/login")
                else f"{app_url.rstrip('/')}/login"
            )

        text_body = (
            f"{greeting}\n\n"
            f"Se ha creado tu usuario en {app_name}.\n\n"
            "Tus credenciales:\n"
            f"- Usuario: {username}\n"
            f"- Código de acceso: *** {password} ***\n\n"
            + (f"Inicia sesión aquí: {login_url}\n\n" if login_url else "")
            + "Por seguridad, cambia tu contraseña después de iniciar sesión.\n"
            + f"Si no solicitaste este acceso, responde a este correo: {from_email}\n"
        )

        login_block_html = ""
        if login_url:
            login_block_html = f"""
                <div style="margin-top:16px;">
                  <a href="{login_url}" style="display:inline-block;background:#111827;color:#ffffff;text-decoration:none;padding:12px 16px;border-radius:10px;font-size:14px;font-weight:700;">
                    Iniciar sesión
                  </a>
                  <div style="margin-top:8px;font-size:12px;line-height:18px;color:#6b7280;">
                    Si el botón no funciona, copia y pega este enlace en tu navegador:<br/>
                    <a href="{login_url}" style="color:#111827;text-decoration:underline;word-break:break-all;">{login_url}</a>
                  </div>
                </div>
            """

        # HTML con estilos inline (mejor compatibilidad en clientes de correo)
        display_name = full_name or "usuario"
        html_body = f"""\
<!doctype html>
<html lang="es">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{subject}</title>
  </head>
  <body style="margin:0;padding:0;background:#f6f7fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#111827;">
    <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="background:#f6f7fb;padding:24px 12px;">
      <tr>
        <td align="center">
          <table role="presentation" cellpadding="0" cellspacing="0" width="600" style="max-width:600px;width:100%;background:#ffffff;border-radius:16px;overflow:hidden;box-shadow:0 8px 24px rgba(17,24,39,0.08);">
            <tr>
              <td style="padding:20px 24px;background:linear-gradient(135deg,#111827,#1f2937);">
                <div style="font-size:14px;letter-spacing:0.08em;text-transform:uppercase;color:#9ca3af;">{app_name}</div>
                <div style="margin-top:6px;font-size:22px;font-weight:700;color:#ffffff;">Acceso a tu cuenta</div>
              </td>
            </tr>
            <tr>
              <td style="padding:24px;">
                <div style="font-size:16px;line-height:24px;color:#111827;">Hola <strong>{display_name}</strong>,</div>
                <div style="margin-top:8px;font-size:14px;line-height:22px;color:#374151;">
                  Se ha creado tu usuario. A continuación encontrarás tus credenciales.
                </div>

                <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="margin-top:16px;background:#f9fafb;border:1px solid #e5e7eb;border-radius:12px;">
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;">Usuario</div>
                      <div style="margin-top:4px;font-size:16px;font-weight:600;color:#111827;">{username}</div>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:0 16px;">
                      <div style="height:1px;background:#e5e7eb;"></div>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;">Contraseña temporal</div>
                      <div style="margin-top:8px;">
                        <span style="font-size:24px;font-weight:800;color:#2c7be5;background:#ebf5ff;padding:8px 16px;border-radius:8px;display:inline-block;letter-spacing:0.15em;border: 1px solid #bfdbfe;">{password}</span>
                      </div>
                      <div style="margin-top:12px;font-size:12px;line-height:18px;color:#6b7280;">
                        Recomendación: cambia tu contraseña después de iniciar sesión.
                      </div>
                    </td>
                  </tr>
                </table>

{login_block_html}

                <div style="margin-top:16px;font-size:12px;line-height:18px;color:#6b7280;">
                  Si no solicitaste este acceso, responde a este correo: <a href="mailto:{from_email}" style="color:#111827;text-decoration:underline;">{from_email}</a>
                </div>
              </td>
            </tr>
            <tr>
              <td style="padding:16px 24px;background:#f9fafb;border-top:1px solid #e5e7eb;">
                <div style="font-size:12px;color:#6b7280;">
                  Este mensaje fue generado automáticamente por {app_name}.
                </div>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
"""

        body_payload = {"text": text_body, "html": html_body}
        return await self.send_email(
            to_email=to_email, subject=subject, body=body_payload
        )

    async def send_invoice_email(
        self,
        to_email: str,
        invoice: Any,
        company: Any,
        xml_content: str,
        pdf_content: Optional[bytes] = None,
    ) -> bool:
        subject = f"Factura {invoice.invoice_number} - {company.name}"

        # Formatos
        issue_date_str = invoice.issue_date.strftime("%d/%m/%Y")
        total_str = f"{invoice.total_amount:.2f}"
        app_name = self._settings.APP_NAME or "Injoe Autocare"

        text_body = (
            f"Estimado cliente,\n\n"
            f"Se ha generado su FACTURA Nº {invoice.invoice_number}\n"
            f"Emisor: {company.name} ({company.ruc})\n"
            f"Fecha de Emisión: {issue_date_str}\n"
            f"Nº de Autorización: {invoice.access_code}\n\n"
            f"TOTAL: $ {total_str}\n\n"
            "Descargue sus documentos electrónicos de nuestra página web: https://aplicativo.getsoft.app/ConsultaComprobantes\n\n"
            "Adjuntamos el comprobante en formato XML y PDF. Por favor almacénelo de manera segura.\n\n"
            f"Atentamente,\n{company.name}"
        )

        html_body = f"""\
<!doctype html>
<html lang="es">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{subject}</title>
  </head>
  <body style="margin:0;padding:0;background:#f6f7fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#111827;">
    <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="background:#f6f7fb;padding:24px 12px;">
      <tr>
        <td align="center">
          <table role="presentation" cellpadding="0" cellspacing="0" width="600" style="max-width:600px;width:100%;background:#ffffff;border-radius:16px;overflow:hidden;box-shadow:0 8px 24px rgba(17,24,39,0.08);">
            <!-- Encabezado oscuro similar a credenciales -->
            <tr>
              <td style="padding:20px 24px;background:linear-gradient(135deg,#111827,#1f2937);">
                <div style="font-size:14px;letter-spacing:0.08em;text-transform:uppercase;color:#9ca3af;">{company.name}</div>
                <div style="margin-top:6px;font-size:22px;font-weight:700;color:#ffffff;">Nuevo Comprobante Electrónico</div>
              </td>
            </tr>
            <tr>
              <td style="padding:24px;">
                <div style="font-size:16px;line-height:24px;color:#111827;">
                  Hola, se ha generado la <strong>FACTURA Nº {invoice.invoice_number}</strong>.
                </div>
                <div style="margin-top:8px;font-size:14px;line-height:22px;color:#374151;">
                  A continuación los detalles de su documento tributario:
                </div>

                <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="margin-top:16px;background:#f9fafb;border:1px solid #e5e7eb;border-radius:12px;">
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;">Emisor</div>
                      <div style="margin-top:4px;font-size:16px;font-weight:600;color:#111827;">{company.name}</div>
                      <div style="font-size:13px;color:#4b5563;">RUC: {company.ruc}</div>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:0 16px;">
                      <div style="height:1px;background:#e5e7eb;"></div>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;">Fecha de Emisión</div>
                      <div style="margin-top:4px;font-size:16px;font-weight:600;color:#111827;">{issue_date_str}</div>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:0 16px;">
                      <div style="height:1px;background:#e5e7eb;"></div>
                    </td>
                  </tr>
                   <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;">No. Autorización</div>
                      <div style="margin-top:4px;font-size:13px;font-family:monospace;color:#111827;word-break:break-all;">{invoice.access_code}</div>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:0 16px;">
                      <div style="height:1px;background:#e5e7eb;"></div>
                    </td>
                  </tr>
                  <tr>
                    <td style="padding:14px 16px;">
                      <div style="font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.06em;">Total a Pagar</div>
                      <div style="margin-top:4px;font-size:24px;font-weight:700;color:#2c7be5;">$ {total_str}</div>
                    </td>
                  </tr>
                </table>

                <div style="margin-top:24px;text-align:center;">
                  <div style="font-size:14px;color:#374151;margin-bottom:8px;">Descargue sus documentos electrónicos aquí:</div>
                  <a href="https://injoe-autocare.vercel.app/consulta-facturas" style="display:inline-block;background:#2c7be5;color:#ffffff;text-decoration:none;padding:12px 20px;border-radius:8px;font-weight:600;font-size:14px;">
                    Consultar Comprobantes
                  </a>
                  <div style="margin-top:8px;font-size:12px;color:#6b7280;">
                     o visite: <a href="https://injoe-autocare.vercel.app/consulta-facturas" style="color:#2c7be5;text-decoration:underline;">https://aplicativo.getsoft.app/ConsultaComprobantes</a>
                  </div>
                </div>

                <div style="margin-top:24px;background:#fffbe6;border:1px solid #fde68a;border-radius:8px;padding:12px;">
                  <div style="font-size:13px;color:#92400e;line-height:20px;">
                    <strong>Importante:</strong> Adjuntamos el comprobante en formato XML y PDF. Por favor almacénelo de manera segura ya que tiene validez tributaria.
                  </div>
                </div>
              </td>
            </tr>
            <tr>
              <td style="padding:16px 24px;background:#f9fafb;border-top:1px solid #e5e7eb;">
                <div style="font-size:12px;color:#6b7280;">
                  Mensaje generado automáticamente por {app_name}.
                </div>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
"""

        attachments = [
            {
                "filename": (
                    f"{invoice.access_code}.xml"
                    if invoice.access_code
                    else "factura.xml"
                ),
                "content": xml_content,
                "maintype": "application",
                "subtype": "xml",
            }
        ]

        if pdf_content:
            attachments.append(
                {
                    "filename": (
                        f"{invoice.access_code}.pdf"
                        if invoice.access_code
                        else "factura.pdf"
                    ),
                    "content": pdf_content,
                    "maintype": "application",
                    "subtype": "pdf",
                }
            )

        body_payload = {"text": text_body, "html": html_body}
        return await self.send_email(
            to_email=to_email,
            subject=subject,
            body=body_payload,
            attachments=attachments,
        )
