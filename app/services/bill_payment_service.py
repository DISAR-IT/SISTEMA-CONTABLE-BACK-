from typing import Optional, List, Tuple
from decimal import Decimal
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select, update, delete, func

from app.core.exceptions import NotFoundException, ConflictException
from app.models import (
    BillPayment, BillPaymentItem, BillPaymentMethod,
    Supplier, AccountPayable, AccountsPayableStatus,
    PaymentForm
)
from app.models.treasury import BankAccount
from app.schemas.bill_payment import (
    BillPaymentCreate, BillPaymentUpdate
)


class BillPaymentService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, payment_id: int, company_id: int) -> Optional[BillPayment]:
        """Obtener pago por ID con todas sus relaciones"""
        res = await self.db.execute(
            select(BillPayment)
            .options(
                selectinload(BillPayment.supplier),
                selectinload(BillPayment.items).selectinload(BillPaymentItem.payable).selectinload(AccountPayable.purchase),
                selectinload(BillPayment.methods).selectinload(BillPaymentMethod.payment_form),
                selectinload(BillPayment.methods).selectinload(BillPaymentMethod.bank_account),
            )
            .where(BillPayment.id == payment_id, BillPayment.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def list(
        self,
        company_id: int,
        supplier_id: Optional[int] = None,
        page: int = 1,
        size: int = 10,
        emission_point_id: Optional[int] = None
    ) -> Tuple[List[BillPayment], int]:
        """Listar pagos con paginación y todas las relaciones necesarias"""
        
        q = (
            select(BillPayment)
            .options(
                selectinload(BillPayment.supplier),
                selectinload(BillPayment.items).selectinload(BillPaymentItem.payable).selectinload(AccountPayable.purchase),
                selectinload(BillPayment.methods).selectinload(BillPaymentMethod.payment_form),
                selectinload(BillPayment.methods).selectinload(BillPaymentMethod.bank_account),
            )
            .where(BillPayment.company_id == company_id)
            .order_by(BillPayment.date.desc(), BillPayment.id.desc())
        )
        if supplier_id:
            q = q.where(BillPayment.supplier_id == supplier_id)
        
        if emission_point_id:
            q = q.where(BillPayment.point_emission_id == emission_point_id)
        
        count_q = select(func.count()).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = q.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total

    async def create(self, company_id: int, data: BillPaymentCreate, emission_point_id: Optional[int] = None) -> BillPayment:
        """Crear un nuevo pago a proveedor con validaciones"""
        # Validar proveedor
        supplier = await self.db.scalar(
            select(Supplier).where(Supplier.id == data.supplier_id, Supplier.company_id == company_id)
        )
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")

        # Calcular totales
        items_total = sum(Decimal(str(item.amount)) for item in data.items)
        methods_total = sum(Decimal(str(method.amount)) for method in data.methods)

        # Determinar total_amount: usar el proporcionado o calcularlo desde items
        if data.total_amount is not None:
            total_amount = Decimal(str(data.total_amount))
            # Validar que coincida con la suma de items
            if items_total != total_amount:
                raise ConflictException(
                    f"La suma de los items ({items_total}) debe ser igual al total_amount ({total_amount})"
                )
        else:
            # Calcular automáticamente desde items
            total_amount = items_total

        # Validar que la suma de methods sea igual al total_amount
        if methods_total != total_amount:
            raise ConflictException(
                f"La suma de los métodos de pago ({methods_total}) debe ser igual al total_amount ({total_amount})"
            )

        # Validar items (CxP)
        payable_ids = [item.accounts_payable_id for item in data.items]
        payables = await self.db.execute(
            select(AccountPayable)
            .where(
                AccountPayable.id.in_(payable_ids),
                AccountPayable.company_id == company_id,
                AccountPayable.supplier_id == data.supplier_id
            )
        )
        payables_list = payables.scalars().all()
        
        if len(payables_list) != len(payable_ids):
            found_ids = {r.id for r in payables_list}
            missing = set(payable_ids) - found_ids
            raise NotFoundException(f"Cuentas por pagar no encontradas o no pertenecen al proveedor: {sorted(missing)}")

        # Validar montos de items no excedan el balance disponible
        for item in data.items:
            payable = next(r for r in payables_list if r.id == item.accounts_payable_id)
            item_amount = Decimal(str(item.amount))
            if item_amount > payable.balance:
                raise ConflictException(
                    f"El monto del item ({item_amount}) excede el balance disponible ({payable.balance}) "
                    f"para la CxP #{payable.id}"
                )

        # Validar métodos de pago
        if data.methods:
            payment_form_ids = [m.payment_form_id for m in data.methods if m.payment_form_id]
            if payment_form_ids:
                payment_forms = await self.db.execute(
                    select(PaymentForm)
                    .where(
                        PaymentForm.id.in_(payment_form_ids),
                        PaymentForm.company_id == company_id,
                        PaymentForm.is_active == True
                    )
                )
                payment_forms_list = payment_forms.scalars().all()
                found_form_ids = {pf.id for pf in payment_forms_list}
                missing_forms = set(payment_form_ids) - found_form_ids
                if missing_forms:
                    raise NotFoundException(f"Formas de pago no encontradas o inactivas: {sorted(missing_forms)}")

            # Validar cuentas bancarias de la empresa (treasury)
            bank_account_ids = [m.bank_account_id for m in data.methods if m.bank_account_id]
            if bank_account_ids:
                bank_accounts = await self.db.execute(
                    select(BankAccount)
                    .where(
                        BankAccount.id.in_(bank_account_ids),
                        BankAccount.company_id == company_id
                    )
                )
                bank_accounts_list = bank_accounts.scalars().all()
                found_account_ids = {ba.id for ba in bank_accounts_list}
                missing_accounts = set(bank_account_ids) - found_account_ids
                if missing_accounts:
                    raise NotFoundException(
                        f"Cuentas bancarias de la empresa no encontradas: {sorted(missing_accounts)}"
                    )

        # Crear pago
        payment = BillPayment(
            company_id=company_id,
            supplier_id=data.supplier_id,
            date=data.date,
            description=data.description,
            total_amount=total_amount,
            point_emission_id=emission_point_id
        )
        self.db.add(payment)
        await self.db.flush()  # Para obtener el ID del pago

        # Crear items
        for item_data in data.items:
            item = BillPaymentItem(
                bill_payment_id=payment.id,
                accounts_payable_id=item_data.accounts_payable_id,
                amount=item_data.amount
            )
            self.db.add(item)

            # Actualizar balance y status de la CxP
            payable = next(r for r in payables_list if r.id == item_data.accounts_payable_id)
            item_amount = Decimal(str(item_data.amount))
            new_balance = payable.balance - item_amount
            
            # Determinar nuevo status basado en el balance restante
            if new_balance <= 0:
                new_status = AccountsPayableStatus.PAID
                new_balance = Decimal('0')
            elif new_balance > 0 and new_balance < payable.total_amount:
                new_status = AccountsPayableStatus.PARTIAL
            else:
                new_status = AccountsPayableStatus.PENDING

            # Actualizar la cuenta por pagar
            await self.db.execute(
                update(AccountPayable)
                .where(AccountPayable.id == payable.id)
                .values(balance=new_balance, status=new_status)
            )

        # Crear métodos de pago
        for method_data in data.methods:
            method = BillPaymentMethod(
                bill_payment_id=payment.id,
                amount=method_data.amount,
                payment_form_id=method_data.payment_form_id,
                bank_account_id=method_data.bank_account_id
            )
            self.db.add(method)

        await self.db.commit()
        await self.db.refresh(payment)
        
        # Recargar con relaciones
        return await self.get_by_id(payment.id, company_id)

    async def update(
        self,
        payment_id: int,
        company_id: int,
        data: BillPaymentUpdate
    ) -> BillPayment:
        """Actualizar pago (solo descripción y formas de pago)"""
        payment = await self.get_by_id(payment_id, company_id)
        if not payment:
            raise NotFoundException("Pago no encontrado")

        if data.description is not None:
             payment.description = data.description
             await self.db.execute(
                update(BillPayment)
                .where(BillPayment.id == payment_id)
                .values(description=data.description)
             )

        if data.methods is not None:
            # Calcular total de nuevos métodos
            methods_total = sum(Decimal(str(method.amount)) for method in data.methods)
            
            # Validar que coincida con el total del pago
            if methods_total != payment.total_amount:
                raise ConflictException(
                    f"La suma de los métodos de pago ({methods_total}) debe ser igual al total del pago ({payment.total_amount})"
                )

            # Validar métodos de pago (existencia)
            payment_form_ids = [m.payment_form_id for m in data.methods if m.payment_form_id]
            if payment_form_ids:
                payment_forms = await self.db.execute(
                    select(PaymentForm)
                    .where(
                        PaymentForm.id.in_(payment_form_ids),
                        PaymentForm.company_id == company_id,
                        PaymentForm.is_active == True
                    )
                )
                found_form_ids = {pf.id for pf in payment_forms.scalars().all()}
                missing_forms = set(payment_form_ids) - found_form_ids
                if missing_forms:
                    raise NotFoundException(f"Formas de pago no encontradas o inactivas: {sorted(missing_forms)}")

            # Validar cuentas bancarias
            bank_account_ids = [m.bank_account_id for m in data.methods if m.bank_account_id]
            if bank_account_ids:
                bank_accounts = await self.db.execute(
                    select(BankAccount)
                    .where(
                        BankAccount.id.in_(bank_account_ids),
                        BankAccount.company_id == company_id
                    )
                )
                found_account_ids = {ba.id for ba in bank_accounts.scalars().all()}
                missing_accounts = set(bank_account_ids) - found_account_ids
                if missing_accounts:
                    raise NotFoundException(
                        f"Cuentas bancarias de la empresa no encontradas: {sorted(missing_accounts)}"
                    )

            # Eliminar métodos anteriores
            await self.db.execute(
                delete(BillPaymentMethod)
                .where(BillPaymentMethod.bill_payment_id == payment_id)
            )

            # Crear nuevos métodos
            for method_data in data.methods:
                method = BillPaymentMethod(
                    bill_payment_id=payment.id,
                    amount=method_data.amount,
                    payment_form_id=method_data.payment_form_id,
                    bank_account_id=method_data.bank_account_id
                )
                self.db.add(method)
            
            await self.db.commit()
            await self.db.refresh(payment)
        
        return await self.get_by_id(payment_id, company_id)

    async def delete(self, payment_id: int, company_id: int) -> bool:
        """Eliminar pago y revertir cambios en CxP"""
        payment = await self.get_by_id(payment_id, company_id)
        if not payment:
            raise NotFoundException("Pago no encontrado")

        # Revertir cambios en las CxP (restaurar balance)
        for item in payment.items:
            payable = await self.db.scalar(
                select(AccountPayable).where(AccountPayable.id == item.accounts_payable_id)
            )
            if payable:
                # Restaurar balance
                new_balance = payable.balance + item.amount
                
                # Recalcular status
                if new_balance >= payable.total_amount:
                    new_status = AccountsPayableStatus.PENDING
                elif new_balance > 0:
                    new_status = AccountsPayableStatus.PARTIAL
                else:
                    new_status = AccountsPayableStatus.PAID

                await self.db.execute(
                    update(AccountPayable)
                    .where(AccountPayable.id == payable.id)
                    .values(balance=new_balance, status=new_status)
                )

        # Eliminar pago (cascade eliminará items y methods)
        await self.db.delete(payment)
        await self.db.commit()
        return True
