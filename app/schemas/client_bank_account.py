from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime

from app.models.bank import ClientBankAccountStatus


class ClientBankAccountBase(BaseModel):
    client_id: int
    bank_id: Optional[str] = Field(None, max_length=36)
    bank_interbank_id: Optional[str] = Field(None, max_length=36)
    account_type: str = Field(..., min_length=1, max_length=20, description="Tipo de cuenta (texto libre)")
    account_number: str = Field(..., min_length=1, max_length=30)
    is_interbank: bool = False
    registration_date: date
    status: Optional[ClientBankAccountStatus] = ClientBankAccountStatus.active
    observaciones: Optional[str] = Field(None, max_length=1000)


class ClientBankAccountCreate(ClientBankAccountBase):
    id: Optional[str] = Field(None, max_length=36)


class ClientBankAccountUpdate(BaseModel):
    bank_id: Optional[str] = Field(None, max_length=36)
    bank_interbank_id: Optional[str] = Field(None, max_length=36)
    account_type: Optional[str] = Field(None, min_length=1, max_length=20)
    account_number: Optional[str] = Field(None, min_length=1, max_length=30)
    is_interbank: Optional[bool] = None
    registration_date: Optional[date] = None
    status: Optional[ClientBankAccountStatus] = None
    observaciones: Optional[str] = Field(None, max_length=1000)


class ClientBankAccountResponse(ClientBankAccountBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Campos que se calculan desde las relaciones
    bank_name: str = ""
    interbank_name: str = ""
    interbank_bce_code: str = ""
    
    @classmethod
    def from_orm_with_relations(cls, obj):
        """Método helper para crear la respuesta con las relaciones cargadas"""
        # Calcular bank_name
        bank_name = ""
        if not obj.is_interbank and obj.bank:
            bank_name = obj.bank.name or ""
        
        # Calcular interbank_name y interbank_bce_code
        interbank_name = ""
        interbank_bce_code = ""
        if obj.is_interbank and obj.bank_interbank:
            interbank_name = obj.bank_interbank.name or ""
            interbank_bce_code = obj.bank_interbank.bce_code or ""
        
        # Crear el objeto con todos los datos incluyendo los campos calculados
        data_dict = cls.model_validate(obj).model_dump()
        data_dict["bank_name"] = bank_name
        data_dict["interbank_name"] = interbank_name
        data_dict["interbank_bce_code"] = interbank_bce_code
        
        return cls(**data_dict)

    class Config:
        from_attributes = True


