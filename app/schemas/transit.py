from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, condecimal, Field

# Esquemas para creación

class TransitProductCreate(BaseModel):
    product_id: int
    quantity: float = Field(gt=0, description="Cantidad del producto")

class TransitCreate(BaseModel):
    motivo: str
    invoice_number: Optional[str] = None
    products: List[TransitProductCreate]

class TransitProductResponse(BaseModel):
    product_id: int
    product_name: str
    quantity: float
    
    class Config:
        from_attributes = True

class TransitResponse(BaseModel):
    id: int
    created_at: datetime
    invoice_number: Optional[str]
    motivo: str
    status: str
    created_by_name: str
    total_products: float
    products: List[TransitProductResponse]

    class Config:
        from_attributes = True
