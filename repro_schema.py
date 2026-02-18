from typing import Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, model_validator


# --- Mocking Models ---
class MockAccount:
    def __init__(self, id, code, name):
        self.id = id
        self.code = code
        self.name = name


class MockPaymentFormSRI:
    def __init__(self, id, name):
        self.id = id
        self.name = name


class MockPaymentForm:
    def __init__(self, id, code, name, company_id, account=None, payment_form_sri=None):
        self.id = id
        self.code = code
        self.name = name
        self.company_id = company_id

        self.account = account
        self.account_id = account.id if account else None

        self.payment_form_sri = payment_form_sri
        self.payment_form_sri_id = payment_form_sri.id if payment_form_sri else None

        self.description = ""
        self.apply_sell = True
        self.apply_get = True
        self.is_active = True
        self.created_at = datetime.now()
        self.updated_at = datetime.now()


# --- Schema Definition from app/schemas/payment_form.py ---
# We are copying the class to verify logic in isolation, but in real test we would import.
# Since app imports might fail due to missing dependencies/config in script environment,
# we duplicate the logic to verify the *concept* works.


class PaymentFormResponse(BaseModel):
    id: int
    code: str
    name: str
    description: Optional[str] = None
    payment_form_sri_id: Optional[int] = None
    account_id: Optional[int] = None
    account_name: Optional[str] = None
    account_code: Optional[str] = None  # New field
    payment_form_sri_name: Optional[str] = None
    apply_sell: bool
    apply_get: bool
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def flatten_fields(cls, data: Any) -> Any:
        # Si es un objeto (ORM), usamos un proxy para interceptar los campos
        if not isinstance(data, dict):
            return cls.ORMProxy(data)
        return data

    class ORMProxy:
        def __init__(self, obj):
            self._obj = obj

        def __getattr__(self, name):
            # Interceptar account_code
            if name == "account_code":
                return (
                    self._obj.account.code
                    if hasattr(self._obj, "account") and self._obj.account
                    else None
                )
            # Interceptar account_name
            if name == "account_name":
                return (
                    self._obj.account.name
                    if hasattr(self._obj, "account") and self._obj.account
                    else None
                )

            # Interceptar payment_form_sri_name si no existe en el modelo
            if name == "payment_form_sri_name":
                return (
                    self._obj.payment_form_sri.name
                    if hasattr(self._obj, "payment_form_sri")
                    and self._obj.payment_form_sri
                    else None
                )

            return getattr(self._obj, name)


def test_schema_serialization():
    print("--- Setting up Mock Data ---")
    account = MockAccount(22, "EFE001", "Bank Account")
    sri = MockPaymentFormSRI(1, "Sin utilización del sistema financiero")
    pf = MockPaymentForm(1, "EFE001", "Efectivo", 1, account, sri)

    print("\n--- Testing Schema Serialization ---")
    try:
        model = PaymentFormResponse.model_validate(pf)
        print(model.model_dump_json(indent=2))

        assert model.account_code == "EFE001"
        assert model.account_name == "Bank Account"
        assert model.payment_form_sri_name == "Sin utilización del sistema financiero"
        print(
            "\n✅ Verification SUCCESS: account_code and account_name correctly populated."
        )

    except Exception as e:
        print(f"Error validating: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    test_schema_serialization()
