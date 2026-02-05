from fpdf import FPDF
from typing import Any, Optional
from datetime import datetime
from decimal import Decimal
import os
import io
import barcode
from barcode.writer import ImageWriter

class PDFService:
    def _generate_barcode(self, access_code: str) -> io.BytesIO:
        """Genera un código de barras CODE128 y devuelve un buffer de bytes."""
        if not access_code:
            return None
        try:
            CODE128 = barcode.get_barcode_class('code128')
            # Configuramos el escritor para que no ponga texto (lo ponemos nosotros manualmente)
            options = {
                'module_width': 0.2,
                'module_height': 7.0,
                'quiet_zone': 1.0,
                'font_size': 1,
                'text_distance': 1.0,
                'write_text': False
            }
            bar = CODE128(access_code, writer=ImageWriter())
            buffer = io.BytesIO()
            bar.write(buffer, options=options)
            buffer.seek(0)
            return buffer
        except Exception as e:
            print(f"[WARN] Error generando código de barras: {e}")
            return None

    def _fmt(self, value: Any) -> str:
        try:
            return "{:.2f}".format(float(value or 0))
        except:
            return "0.00"

    def generate_invoice_pdf(self, invoice: Any, company: Any) -> bytes:
        pdf = FPDF(orientation='P', unit='mm', format='A4')
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        
        # Fuentes estándar
        pdf.set_font("Helvetica", "", 8)
        
        # === SECCION SUPERIOR: EMPRESA Y FACTURA ===
        # Guardamos la posición inicial
        y0 = pdf.get_y()
        
        # --- Columna Izquierda: Empresa ---
        pdf.set_xy(10, y0)
        pdf.rect(10, y0, 95, 55) # Contenedor izquierdo
        
        # Logo
        logo_path = getattr(company, 'logo_path', None)
        logo_y_offset = 5
        if logo_path and os.path.exists(logo_path):
            try:
                # Intentamos poner el logo ocupando un espacio razonable (max 40mm de alto)
                pdf.image(logo_path, x=12, y=y0 + 5, h=25)
                logo_y_offset = 32 # Bajamos el texto si hay logo
            except Exception as e:
                print(f"[WARN] No se pudo cargar el logo en el PDF: {e}")
        
        pdf.set_xy(12, y0 + logo_y_offset)
        # Nombre de Empresa
        pdf.set_font("Helvetica", "B", 10)
        pdf.multi_cell(90, 4, company.name.upper())
        
        pdf.set_font("Helvetica", "", 7)
        pdf.set_x(12)
        pdf.multi_cell(90, 3, f"Direccion Matriz: {company.address or 'N/A'}")
        pdf.set_x(12)
        pdf.multi_cell(90, 3, f"Direccion Sucursal: {getattr(invoice, 'establishment_address', company.address) or 'N/A'}")
        
        pdf.ln(2)
        pdf.set_x(12)
        pdf.cell(90, 4, "Obligado a llevar Contabilidad: NO", ln=True)

        # --- Columna Derecha: Factura/SRI ---
        pdf.set_xy(105, y0)
        pdf.rect(105, y0, 95, 55) # Contenedor derecho
        
        pdf.set_xy(107, y0 + 3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(91, 5, "FACTURA", ln=True, align='C')
        
        pdf.set_font("Helvetica", "", 8)
        pdf.set_x(107)
        pdf.cell(30, 4, "R.U.C.:")
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(0, 4, company.ruc, ln=True)
        
        pdf.set_font("Helvetica", "", 8)
        pdf.set_x(107)
        pdf.cell(30, 4, "No.:")
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(0, 4, invoice.invoice_number if hasattr(invoice, 'invoice_number') else "001-001-000000001", ln=True)
        
        pdf.set_font("Helvetica", "", 8)
        pdf.set_x(107)
        pdf.cell(0, 4, "NUMERO DE AUTORIZACION:", ln=True)
        pdf.set_font("Helvetica", "B", 7)
        pdf.set_x(107)
        access_key = getattr(invoice, 'access_code', '') or getattr(invoice, 'no_authorization', '')
        # Ajustar clave de acceso y asegurar que el cursor baje
        pdf.multi_cell(91, 3, access_key)
        
        pdf.ln(1) # Pequeño espacio extra
        pdf.set_font("Helvetica", "", 8)
        pdf.set_x(107)
        pdf.cell(0, 4, "FECHA Y HORA DE AUTORIZACION:", ln=True)
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_x(107)
        auth_date = getattr(invoice, 'authorization_date', datetime.now())
        auth_date_str = auth_date.strftime("%d/%m/%Y %H:%M:%S") if hasattr(auth_date, 'strftime') else str(auth_date)
        pdf.cell(0, 4, auth_date_str, ln=True)
        
        pdf.ln(1)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_x(107)
        pdf.cell(30, 4, "AMBIENTE:")
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(0, 4, "PRODUCCION", ln=True)
        
        pdf.set_font("Helvetica", "", 8)
        pdf.set_x(107)
        pdf.cell(30, 4, "EMISION:")
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(0, 4, "NORMAL", ln=True)
        
        # Barcode
        barcode_buf = self._generate_barcode(access_key or "0000000000000000000000000000000000000000000000000")
        if barcode_buf:
            pdf.image(barcode_buf, x=110, y=y0 + 40, w=85, h=10)
            pdf.set_xy(107, y0 + 51)
            pdf.set_font("Courier", "", 6)
            pdf.cell(91, 3, access_key, align='C', ln=True)
            
        pdf.set_y(y0 + 58)
        
        # === SECCION CLIENTE ===
        pdf.rect(10, pdf.get_y(), 190, 22)
        curr_y = pdf.get_y() + 2
        
        client = getattr(invoice, 'client', None)
        client_name = getattr(client, "display_name", None) or getattr(client, "full_name", "") or "CONSUMIDOR FINAL"
        client_ident = getattr(client, "identification", "") or "9999999999999"
        
        pdf.set_xy(12, curr_y)
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(45, 4, "Razon Social / Nombres y Apellidos:")
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(0, 4, client_name.upper(), ln=True)
        
        pdf.set_x(12)
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(45, 4, "Identificacion:")
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(70, 4, client_ident)
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(20, 4, "Fecha:")
        pdf.set_font("Helvetica", "", 7)
        issue_date = invoice.issue_date.strftime("%d/%m/%Y") if hasattr(invoice.issue_date, "strftime") else str(invoice.issue_date)
        pdf.cell(0, 4, issue_date, ln=True)
        
        pdf.set_x(12)
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(45, 4, "Placa / Matricula:")
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(70, 4, "") # Opcional
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(20, 4, "Guia:")
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(0, 4, "", ln=True)
        
        pdf.set_x(12)
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(45, 4, "Direccion:")
        pdf.set_font("Helvetica", "", 7)
        client_address = getattr(client, "address", "N/A") or "N/A"
        pdf.cell(0, 4, client_address, ln=True)

        pdf.ln(5)

        # === TABLA DE ITEMS ===
        # Columnas: Cod. Principal (15), Cod. Aux (15), Cant (12), Desc (60), Detalle (20), Unit (18), Subsidio (12), Sin Subsidio (12), Desc (12), Total (14) = 190
        col_widths = [15, 12, 10, 63, 20, 18, 12, 12, 12, 16]
        headers = ["Cod. Principal", "Cod. Aux", "Cant", "Descripcion", "Det. Adic.", "P. Unitario", "Subs.", "Sin Sub.", "Desc", "P. Total"]
        
        pdf.set_font("Helvetica", "B", 6)
        pdf.set_fill_color(240, 240, 240)
        for i, h in enumerate(headers):
            pdf.cell(col_widths[i], 5, h, border=1, fill=True, align='C')
        pdf.ln()

        pdf.set_font("Helvetica", "", 6)
        for it in (invoice.items or []):
            start_y = pdf.get_y()
            
            # Calculamos altura necesaria para la descripción
            desc = (it.description or "").upper()
            
            # Usamos cell para las celdas simples y multi_cell para la descripción
            pdf.cell(col_widths[0], 5, str(getattr(it, 'product_id', '') or '001'), border=1, align='C')
            pdf.cell(col_widths[1], 5, "", border=1) # Aux
            pdf.cell(col_widths[2], 5, self._fmt(it.quantity).split('.')[0] if it.quantity % 1 == 0 else self._fmt(it.quantity), border=1, align='C')
            
            # Descripción con multi_cell para wrap
            x_desc = pdf.get_x()
            pdf.multi_cell(col_widths[3], 5, desc, border=1)
            h_row = pdf.get_y() - start_y
            
            # Regresar para completar la fila
            pdf.set_xy(x_desc + col_widths[3], start_y)
            pdf.cell(col_widths[4], h_row, "", border=1) # Det Adic
            pdf.cell(col_widths[5], h_row, self._fmt(it.unit_price), border=1, align='R')
            pdf.cell(col_widths[6], h_row, "0.00", border=1, align='R') # Subs
            pdf.cell(col_widths[7], h_row, "0.00", border=1, align='R') # Sin Subs
            pdf.cell(col_widths[8], h_row, self._fmt(getattr(it, 'discount_amount', 0)), border=1, align='R')
            pdf.cell(col_widths[9], h_row, self._fmt(it.total_amount), border=1, align='R', ln=True)

        pdf.ln(5)

        # === SECCION INFERIOR: PAGO Y TOTALES ===
        y_bottom = pdf.get_y()
        
        # --- Formas de Pago ---
        pdf.set_xy(10, y_bottom)
        pdf.rect(10, y_bottom, 80, 40)
        pdf.set_xy(12, y_bottom + 2)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(0, 4, "Forma de Pago", ln=True)
        pdf.ln(2)
        
        pf = getattr(invoice, 'payment_form', None)
        pf_name = getattr(pf, 'name', 'OTROS CON UTILIZACION DEL SISTEMA FINANCIERO')
        pf_code = getattr(pf, 'code', '20')
        
        pdf.set_font("Helvetica", "", 7)
        pdf.set_x(12)
        pdf.cell(50, 4, pf_name[:40])
        pdf.set_font("Helvetica", "B", 7)
        pdf.cell(15, 4, f"$ {self._fmt(invoice.total_amount)}", align='R', ln=True)

        # --- Resumen de Totales ---
        pdf.set_xy(100, y_bottom)
        pdf.rect(100, y_bottom, 100, 60)
        pdf.set_xy(102, y_bottom + 2)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(96, 4, "Resumen de Totales e Impuestos", ln=True)
        pdf.ln(1)
        
        pdf.set_font("Helvetica", "", 7)
        
        def add_total(label, value, is_bold=False):
            pdf.set_x(102)
            pdf.set_font("Helvetica", "B" if is_bold else "", 7)
            pdf.cell(60, 4, label)
            pdf.cell(32, 4, f"$ {self._fmt(value)}", align='R', ln=True)

        add_total("SUBTOTAL 15%:", getattr(invoice, "subtotal_15", 0))
        add_total("SUBTOTAL 5%:", getattr(invoice, "subtotal_5", 0))
        add_total("SUBTOTAL 0%:", getattr(invoice, "subtotal_0", 0))
        add_total("SUBTOTAL No Objeto de IVA:", getattr(invoice, "subtotal_objeto", 0))
        add_total("SUBTOTAL Exento de IVA:", getattr(invoice, "subtotal_exento", 0))
        subtotal_sin_imp = (
            float(getattr(invoice, "subtotal_15", 0) or 0) +
            float(getattr(invoice, "subtotal_5", 0) or 0) +
            float(getattr(invoice, "subtotal_0", 0) or 0) +
            float(getattr(invoice, "subtotal_objeto", 0) or 0) +
            float(getattr(invoice, "subtotal_exento", 0) or 0)
        )
        add_total("SUBTOTAL SIN IMPUESTOS:", subtotal_sin_imp)
        add_total("TOTAL DESCUENTO:", getattr(invoice, "discount_amount", 0))
        add_total("ICE:", getattr(invoice, "ice_amount", 0))
        add_total("IVA 15%:", getattr(invoice, "iva_amount_15", 0))
        add_total("IVA 5%:", getattr(invoice, "iva_amount_5", 0))
        add_total("IRBPNR:", getattr(invoice, "irbpnr_amount", 0))
        pdf.ln(1)
        pdf.line(102, pdf.get_y(), 198, pdf.get_y())
        pdf.ln(1)
        add_total("VALOR TOTAL:", invoice.total_amount, is_bold=True)
        
        # === SECCION INFORMACION ADICIONAL ===
        pdf.ln(3)
        y_info = pdf.get_y()
        
        # Verificar si hay terms_conditions
        terms = getattr(invoice, 'terms_conditions', None) or ""
        
        if terms and terms.strip():
            # Dibujar el cuadro de información adicional
            pdf.set_xy(10, y_info)
            
            # Calcular altura necesaria basada en el texto
            pdf.set_font("Helvetica", "", 7)
            # Estimamos la altura del multi_cell
            temp_y = pdf.get_y()
            pdf.multi_cell(186, 4, terms.strip())
            text_height = pdf.get_y() - temp_y
            box_height = max(text_height + 8, 15)  # Mínimo 15mm
            
            # Regresar y dibujar el rectángulo con la altura calculada
            pdf.set_xy(10, y_info)
            pdf.rect(10, y_info, 190, box_height)
            
            # Título
            pdf.set_xy(12, y_info + 2)
            pdf.set_font("Helvetica", "B", 8)
            pdf.cell(0, 4, "Informacion Adicional", ln=True)
            pdf.ln(1)
            
            # Contenido
            pdf.set_x(12)
            pdf.set_font("Helvetica", "", 7)
            pdf.multi_cell(186, 4, terms.strip())
        
        return pdf.output()
