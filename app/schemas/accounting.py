from typing import List, Optional
from datetime import date, datetime
from pydantic import BaseModel, Field, condecimal, validator, root_validator

from app.schemas.common import BaseSchema, IDMixin, TimestampMixin


class AccountBase(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=255)
    type: str = Field(..., pattern="^(ASSET|LIABILITY|EQUITY|INCOME|EXPENSE)$")
    code_sri: Optional[str] = Field(None, max_length=50)
    parent_id: Optional[int] = None
    is_active: bool = True


class AccountCreate(AccountBase):
    pass


class AccountUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=50)
    name: Optional[str] = Field(None, max_length=255)
    type: Optional[str] = Field(None, pattern="^(ASSET|LIABILITY|EQUITY|INCOME|EXPENSE)$")
    code_sri: Optional[str] = Field(None, max_length=50)
    parent_id: Optional[int] = None
    is_active: Optional[bool] = None


class AccountResponse(AccountBase, IDMixin, TimestampMixin):
    children: List["AccountResponse"] = []


class JournalLineBase(BaseModel):
    account_id: int
    description: Optional[str] = None
    debit: condecimal(max_digits=14, decimal_places=2) = Field(0)
    credit: condecimal(max_digits=14, decimal_places=2) = Field(0)

    @validator("debit", "credit")
    def non_negative(cls, v):
        if v is None:
            return v
        if v < 0:
            raise ValueError("Los valores de débito/crédito no pueden ser negativos")
        return v


class JournalLineCreate(JournalLineBase):
    pass


class JournalLineResponse(JournalLineBase, IDMixin):
    account_code: Optional[str] = None
    account_name: Optional[str] = None

    @root_validator(pre=True)
    def extract_account_details(cls, values):
        # En modo ORM (from_attributes=True), 'values' puede ser el objeto ORM directamente 
        # si se usa Pydantic v2, o un GetterDict en v1.
        # Sin embargo, root_validator(pre=True) recibe los valores crudos antes de validación.
        # Si venimos de from_orm(obj), 'values' es el GetterDict wrapper del objeto.
        
        # Validar si tenemos acceso al atributo 'account'
        account = getattr(values, "account", None)
        if account:
            # Pydantic v2 o objeto directo
            # Nota: Si es GetterDict, getattr funciona.
            # Modificamos el dict de valores (o retornamos uno nuevo si values no es dict mutable)
            # Como values en pre-validator no es necesariamente un dict,
            # intentamos extraer y retornar un dict.
            
            # En Pydantic v1 GetterDict, podemos convertir a dict pero es costoso.
            # Mejor estrategia: si es objeto ORM, extraemos.
            
            # Si values NO es dict (es decir, objeto ORM), lo convertimos a dict básico + extras
            # Pero espera, si retornamos un dict, perdemos el objeto original para otros campos?
            # En pre=True, lo que retornamos es lo que se usa para validar.
            
            # Solución simple: Pydantic v1 `orm_mode` debería mapear automáticamente si los nombres coinciden, 
            # pero aquí es anidado.
            
            # Vamos a asumir que `values` es un objeto tipo GetterDict o el objeto ORM.
            pass
            
        return values

    @validator("account_code", pre=True, always=True, check_fields=False)
    def get_account_code(cls, v, values):
        # Hack para Pydantic v1/v2 compatibilidad simple sin root_validator complejo:
        # Si el valor está vacío, intentamos buscarlo en el objeto original si es accesible?
        # Lamentablemente field validator no tiene acceso fácil al root en v1.
        return v

    # Revert to standard root_validator logic for mapping:
    @root_validator(pre=True)
    def flatten_account_info(cls, values):
        # Esto sirve para cuando se pasa un dict
        if isinstance(values, dict):
            return values
        
        # Esto sirve para cuando se pasa un objeto ORM (from_orm)
        # Extraemos los datos necesarios y retornamos un dict con todo
        # Nota: Esto puede ser costoso si hay muchos campos, pero es seguro.
        try:
            account = getattr(values, 'account', None)
            code = getattr(account, 'code', None) if account else None
            name = getattr(account, 'name', None) if account else None
            
            # Construimos un dict con los datos del objeto
            return {
                "id": getattr(values, "id", None),
                "account_id": getattr(values, "account_id", None),
                "description": getattr(values, "description", None),
                "debit": getattr(values, "debit", 0),
                "credit": getattr(values, "credit", 0),
                "account_code": code,
                "account_name": name,
            }
        except Exception:
            return values


class JournalEntryBase(BaseModel):
    date: date
    description: Optional[str] = None
    reference_id: Optional[int] = None
    origin: str = Field("MANUAL", pattern="^(SALE|PURCHASE|RETENTION|PAYROLL|MANUAL)$")
    lines: List[JournalLineCreate]


class JournalEntryCreate(JournalEntryBase):
    pass


class JournalEntryUpdate(BaseModel):
    date: Optional[date] = None
    description: Optional[str] = None
    reference_id: Optional[int] = None
    origin: Optional[str] = Field(None, pattern="^(SALE|PURCHASE|RETENTION|PAYROLL|MANUAL)$")
    lines: Optional[List[JournalLineCreate]] = None


class JournalEntryResponse(JournalEntryBase, IDMixin, TimestampMixin):
    lines: List[JournalLineResponse]
    total_debit: condecimal(max_digits=14, decimal_places=2)
    total_credit: condecimal(max_digits=14, decimal_places=2)


class TaxBase(BaseModel):
    code: str
    name: str
    percentage: condecimal(max_digits=5, decimal_places=2)
    type: str = Field(..., pattern="^(IVA|ICE|IR)$")
    is_active: bool = True


class TaxCreate(TaxBase):
    pass


class TaxUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    percentage: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    type: Optional[str] = Field(None, pattern="^(IVA|ICE|IR)$")
    is_active: Optional[bool] = None


class TaxResponse(TaxBase, IDMixin, TimestampMixin):
    pass


class RetentionBase(BaseModel):
    type: str = Field(..., pattern="^(IVA|RENTA)$")
    base_amount: condecimal(max_digits=14, decimal_places=2)
    percentage: condecimal(max_digits=5, decimal_places=2)
    retained_amount: condecimal(max_digits=14, decimal_places=2)
    authorization_number: Optional[str] = None
    date: date
    journal_id: Optional[int] = None


class RetentionCreate(RetentionBase):
    pass


class RetentionUpdate(BaseModel):
    type: Optional[str] = Field(None, pattern="^(IVA|RENTA)$")
    base_amount: Optional[condecimal(max_digits=14, decimal_places=2)] = None
    percentage: Optional[condecimal(max_digits=5, decimal_places=2)] = None
    retained_amount: Optional[condecimal(max_digits=14, decimal_places=2)] = None
    authorization_number: Optional[str] = None
    date: Optional[date] = None
    journal_id: Optional[int] = None


class RetentionResponse(RetentionBase, IDMixin, TimestampMixin):
    pass


class ValidateEntryRequest(BaseModel):
    lines: List[JournalLineCreate]


class TrialBalanceRow(BaseModel):
    account_id: int
    account_code: str
    account_name: str
    debit: condecimal(max_digits=14, decimal_places=2)
    credit: condecimal(max_digits=14, decimal_places=2)


class TrialBalanceResponse(BaseModel):
    rows: List[TrialBalanceRow]
    total_debit: condecimal(max_digits=14, decimal_places=2)
    total_credit: condecimal(max_digits=14, decimal_places=2)


AccountResponse.model_rebuild()


class BalanceAccountLine(BaseModel):
    account_id: Optional[int] = None
    code: str
    name: str
    balance: condecimal(max_digits=14, decimal_places=2)
    children: List["BalanceAccountLine"] = []


class BalanceSheetSection(BaseModel):
    total: condecimal(max_digits=14, decimal_places=2)
    accounts: List[BalanceAccountLine] = []


class BalanceSheetResponse(BaseModel):
    assets: BalanceSheetSection
    liabilities: BalanceSheetSection
    equity: BalanceSheetSection
    total_assets: condecimal(max_digits=14, decimal_places=2)
    total_liabilities: condecimal(max_digits=14, decimal_places=2)
    total_equity: condecimal(max_digits=14, decimal_places=2)
    total_liabilities_equity: condecimal(max_digits=14, decimal_places=2)


class GeneralBalanceResponse(BaseModel):
    rows: List[BalanceAccountLine]
    total_assets: condecimal(max_digits=14, decimal_places=2)
    total_liabilities: condecimal(max_digits=14, decimal_places=2)
    total_equity: condecimal(max_digits=14, decimal_places=2)

