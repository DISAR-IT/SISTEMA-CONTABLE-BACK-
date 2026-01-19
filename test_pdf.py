import os
import sys
from datetime import date
from decimal import Decimal

# Add current directory to path to import app
sys.path.append(os.getcwd())

from app.services.pdf_service import PDFService

class MockObject:
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)

def test_generate_pdf():
    # 1. Mock Company Data
    company = MockObject(
        name="INJOE AUTOCARE S.A.S.",
        ruc="1793181234001",
        address="Av. Amazonas N32-15 y La Granja, Quito, Ecuador",
        currency="USD",
        logo_path="https://firebasestorage.googleapis.com/v0/b/injoe-autocare.firebasestorage.app/o/companies%2F3%2Flogo_1768532073324_WhatsApp%20Image%202026-01-12%20at%2014.55.02.jpeg?alt=media&token=2d187a14-c1b3-47d2-b0c3-6a2355a42994" # Placeholder for testing
    )

    # 2. Mock Items
    item1 = MockObject(
        description="CAMBIO DE ACEITE SINTETICO 5W30",
        quantity=Decimal("1.00"),
        unit_price=Decimal("45.50"),
        total_amount=Decimal("45.50")
    )
    item2 = MockObject(
        description="FILTRO DE ACEITE ORIGINAL",
        quantity=Decimal("1.00"),
        unit_price=Decimal("12.00"),
        total_amount=Decimal("12.00")
    )

    # 3. Mock Client
    client = MockObject(
        display_name="JUAN PEREZ",
        identification="1722334455"
    )

    # 4. Mock Invoice
    invoice = MockObject(
        invoice_number="001-001-000000123",
        access_code="1601202601179318123400120010010000001231234567819",
        issue_date=date.today(),
        client=client,
        items=[item1, item2],
        subtotal_15=Decimal("57.50"),
        iva_amount_15=Decimal("8.63"),
        total_amount=Decimal("66.13"),
        discount_amount=Decimal("0.00")
    )

    # 5. Generate PDF
    print("Generando PDF de prueba...")
    service = PDFService()
    try:
        pdf_bytes = service.generate_invoice_pdf(invoice, company)
        
        output_file = "test_invoice.pdf"
        with open(output_file, "wb") as f:
            f.write(pdf_bytes)
        
        print(f"¡Éxito! PDF generado en: {os.path.abspath(output_file)}")
    except Exception as e:
        print(f"Error generando PDF: {e}")

if __name__ == "__main__":
    test_generate_pdf()
