import app.api.v1.endpoints.invoices_ws
import app.api.v1.endpoints.retentions_ws
import app.api.v1.endpoints.credit_notes_ws
import app.api.v1.endpoints.supplier_credit_notes_ws
from fastapi import APIRouter, Depends
from app.api.deps import permission_guard

from app.api.v1.endpoints import (
    auth,
    users,
    clients,
    sellers,
    services,
    products,
    invoices,
    companies,
    establishments,
    credit_notes,
    debit_notes,
    suppliers,
    purchase_settlements,
    ice_items,
    accounting,
    treasury,
    payroll,
    fixed_assets,
    sales_notes,
    receivables,
    payables,
    rbac,
    warehouses,
    inventory,
    payment_forms,
    payment_form_sri,
    payment_receipts,
    banks,
    client_bank_accounts,
    bank_interbanks,
    categories,
    credit_types,
    autorizations,
    audit_logs,
    collections,
    bank_file_processor,
    price_types,
    received_vouchers,
    transits,
    referral_guides,
    product_suppliers,
    dashboard,
    purchases,
    product_cuts,
    retentions,
    bill_payments,
    supplier_credit_notes,
    downloadables,
)

api_router = APIRouter(dependencies=[Depends(permission_guard)])

# Incluir todos los routers de endpoints
api_router.include_router(auth.router, prefix="/auth", tags=["autenticación"])
api_router.include_router(companies.router, prefix="/companies", tags=["empresas"])
api_router.include_router(users.router, prefix="/users", tags=["usuarios"])
api_router.include_router(clients.router, prefix="/clients", tags=["clientes"])
api_router.include_router(sellers.router, prefix="/sellers", tags=["vendedores"])
api_router.include_router(services.router, prefix="/services", tags=["servicios"])
api_router.include_router(products.router, prefix="/products", tags=["productos"])
api_router.include_router(
    product_suppliers.router, prefix="/product-suppliers", tags=["product suppliers"]
)
api_router.include_router(invoices.router, prefix="/invoices", tags=["facturas"])
api_router.include_router(
    app.api.v1.endpoints.invoices_ws.router, prefix="/invoices", tags=["facturas-ws"]
)  # WS endpoint at /invoices/ws/{id}
api_router.include_router(suppliers.router, prefix="/suppliers", tags=["proveedores"])
api_router.include_router(purchases.router, prefix="/purchases", tags=["compras"])
api_router.include_router(
    purchase_settlements.router,
    prefix="/purchase_settlements",
    tags=["liquidaciones de compra"],
)
api_router.include_router(
    credit_notes.router, prefix="/credit_notes", tags=["notas de crédito"]
)
api_router.include_router(
    app.api.v1.endpoints.credit_notes_ws.router,
    prefix="/credit_notes",
    tags=["credit-notes-ws"],
)
api_router.include_router(
    debit_notes.router, prefix="/debit_notes", tags=["notas de débito"]
)
api_router.include_router(
    establishments.router, prefix="/establishments", tags=["establecimientos"]
)
api_router.include_router(ice_items.router, prefix="/ice_items", tags=["ice items"])
api_router.include_router(
    accounting.router, prefix="/accounting", tags=["contabilidad"]
)
api_router.include_router(
    treasury.router, prefix="/treasury", tags=["tesorería y bancos"]
)
api_router.include_router(payroll.router, prefix="/payroll", tags=["nómina"])
api_router.include_router(
    fixed_assets.router, prefix="/fixed_assets", tags=["activos fijos"]
)
api_router.include_router(
    sales_notes.router, prefix="/sales_notes", tags=["notas de venta"]
)
api_router.include_router(
    receivables.router, prefix="/receivables", tags=["cuentas por cobrar"]
)
api_router.include_router(
    payables.router, prefix="/payables", tags=["cuentas por pagar"]
)
api_router.include_router(rbac.router, prefix="/rbac", tags=["roles y permisos"])
api_router.include_router(warehouses.router, prefix="/warehouses", tags=["bodegas"])
api_router.include_router(inventory.router, prefix="/inventory", tags=["inventario"])
api_router.include_router(
    payment_forms.router, prefix="/payment_forms", tags=["formas de pago"]
)
api_router.include_router(
    payment_form_sri.router, prefix="/payment-form-sri", tags=["formas de pago SRI"]
)
api_router.include_router(
    payment_receipts.router, prefix="/payment_receipts", tags=["recibos de cobro"]
)
api_router.include_router(
    bill_payments.router, prefix="/bill-payments", tags=["pagos a proveedores"]
)
api_router.include_router(
    supplier_credit_notes.router,
    prefix="/supplier-credit-notes",
    tags=["notas de crédito proveedores"],
)
api_router.include_router(
    app.api.v1.endpoints.supplier_credit_notes_ws.router,
    prefix="/supplier-credit-notes",
    tags=["notas de crédito proveedores-ws"],
)
api_router.include_router(banks.router, prefix="/banks", tags=["bancos"])
api_router.include_router(
    client_bank_accounts.router,
    prefix="/client_bank_accounts",
    tags=["cuentas bancarias de clientes"],
)
api_router.include_router(
    bank_interbanks.router, prefix="/bank-interbanks", tags=["bancos interbancarios"]
)
api_router.include_router(categories.router, prefix="/categories", tags=["categorías"])
api_router.include_router(
    credit_types.router, prefix="/credit_types", tags=["tipos de crédito"]
)
api_router.include_router(
    autorizations.router, prefix="/autorizations", tags=["autorizaciones"]
)
api_router.include_router(
    collections.router, prefix="/collections", tags=["collections"]
)
api_router.include_router(
    audit_logs.router, prefix="/audit-logs", tags=["logs de auditoría"]
)
api_router.include_router(
    bank_file_processor.router,
    prefix="/bank-file-processor",
    tags=["procesador de archivos bancarios"],
)
api_router.include_router(
    price_types.router, prefix="/price-types", tags=["tipos de precios"]
)
api_router.include_router(
    received_vouchers.router,
    prefix="/received-vouchers",
    tags=["comprobantes recibidos"],
)
api_router.include_router(transits.router, prefix="/transits", tags=["tránsitos"])
api_router.include_router(
    referral_guides.router, prefix="/referral-guides", tags=["guías de remisión"]
)
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(
    product_cuts.router, prefix="/product_cuts", tags=["cortes de productos"]
)
api_router.include_router(retentions.router, prefix="/retentions", tags=["retenciones"])
api_router.include_router(
    app.api.v1.endpoints.retentions_ws.router,
    prefix="/retentions",
    tags=["retenciones-ws"],
)
api_router.include_router(
    downloadables.router, prefix="/downloadables", tags=["descargables"]
)

from app.routers import check_router

api_router.include_router(check_router.router, prefix="/checks", tags=["cheques"])
