import enum


class TaxType(str, enum.Enum):
    """Tipos de impuestos disponibles"""
    ZERO = "0"        
    TWO = "2"            # 0%
    FIVE = "5"                    # 5%
    EIGHT = "8"                   # 8%
    NO_OBJECT = "no_objeto"       # No objeto
    EXEMPT = "exento_iva"         # Exento IVA
    FIFTEEN = "15"                # 15%


class PaymentMethod(str, enum.Enum):
    CASH = "cash"
    TRANSFER = "transfer"
    CARD = "card"
    CHECK = "check"
