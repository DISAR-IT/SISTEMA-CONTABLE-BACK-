from typing import Optional, List, Tuple
from decimal import Decimal
from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select, update, delete, func

from app.core.exceptions import NotFoundException, ConflictException
from app.models import (
    PaymentReceipt, PaymentReceiptItem, PaymentReceiptMethod,
    Client, AccountReceivable, AccountsReceivableStatus,
    PaymentForm, ClientBankAccount
)
from app.models.treasury import BankAccount
from app.schemas.payment_receipt import (
    PaymentReceiptCreate, PaymentReceiptUpdate
)


class PaymentReceiptService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, receipt_id: int, company_id: int) -> Optional[PaymentReceipt]:
        """Obtener recibo por ID con todas sus relaciones"""
        res = await self.db.execute(
            select(PaymentReceipt)
            .options(
                selectinload(PaymentReceipt.client),
                selectinload(PaymentReceipt.items).selectinload(PaymentReceiptItem.receivable).selectinload(AccountReceivable.invoice),
                selectinload(PaymentReceipt.methods).selectinload(PaymentReceiptMethod.payment_form),
                selectinload(PaymentReceipt.methods).selectinload(PaymentReceiptMethod.bank_account),
            )
            .where(PaymentReceipt.id == receipt_id, PaymentReceipt.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def list(
        self,
        company_id: int,
        client_id: Optional[int] = None,
        page: int = 1,
        size: int = 10,
        emission_point_id: Optional[int] = None
    ) -> Tuple[List[PaymentReceipt], int]:
        """Listar recibos con paginación y todas las relaciones necesarias"""
        from app.models import Invoice, SalesNote
        
        q = (
            select(PaymentReceipt)
            .options(
                selectinload(PaymentReceipt.client),
                selectinload(PaymentReceipt.items).selectinload(PaymentReceiptItem.receivable).selectinload(AccountReceivable.invoice),
                selectinload(PaymentReceipt.items).selectinload(PaymentReceiptItem.receivable).selectinload(AccountReceivable.sales_note),
                selectinload(PaymentReceipt.methods).selectinload(PaymentReceiptMethod.payment_form),
                selectinload(PaymentReceipt.methods).selectinload(PaymentReceiptMethod.bank_account),
            )
            .where(PaymentReceipt.company_id == company_id)
            .order_by(PaymentReceipt.date.desc(), PaymentReceipt.id.desc())
        )
        if client_id:
            q = q.where(PaymentReceipt.client_id == client_id)
        
        if emission_point_id:
            q = q.where(PaymentReceipt.point_emission_id == emission_point_id)
        
        count_q = select(func.count()).select_from(q.subquery())
        total = (await self.db.execute(count_q)).scalar_one()
        q = q.offset((page - 1) * size).limit(size)
        res = await self.db.execute(q)
        return res.scalars().all(), total

    async def create(self, company_id: int, data: PaymentReceiptCreate, emission_point_id: Optional[int] = None) -> PaymentReceipt:
        """Crear un nuevo recibo de cobro con validaciones"""
        # Validar cliente
        client = await self.db.scalar(
            select(Client).where(Client.id == data.client_id, Client.company_id == company_id)
        )
        if not client:
            raise NotFoundException("Cliente no encontrado")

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

        # Validar items (CxC)
        receivable_ids = [item.accounts_receivable_id for item in data.items]
        receivables = await self.db.execute(
            select(AccountReceivable)
            .where(
                AccountReceivable.id.in_(receivable_ids),
                AccountReceivable.company_id == company_id,
                AccountReceivable.client_id == data.client_id
            )
        )
        receivables_list = receivables.scalars().all()
        
        if len(receivables_list) != len(receivable_ids):
            found_ids = {r.id for r in receivables_list}
            missing = set(receivable_ids) - found_ids
            raise NotFoundException(f"Cuentas por cobrar no encontradas o no pertenecen al cliente: {sorted(missing)}")

        # Validar montos de items no excedan el balance disponible
        for item in data.items:
            receivable = next(r for r in receivables_list if r.id == item.accounts_receivable_id)
            item_amount = Decimal(str(item.amount))
            if item_amount > receivable.balance:
                raise ConflictException(
                    f"El monto del item ({item_amount}) excede el balance disponible ({receivable.balance}) "
                    f"para la CxC #{receivable.id}"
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

        # Crear recibo
        receipt = PaymentReceipt(
            company_id=company_id,
            client_id=data.client_id,
            date=data.date,
            description=data.description,
            total_amount=total_amount,
            point_emission_id=emission_point_id
        )
        self.db.add(receipt)
        await self.db.flush()  # Para obtener el ID del recibo

        # Crear items
        for item_data in data.items:
            item = PaymentReceiptItem(
                receipt_id=receipt.id,
                accounts_receivable_id=item_data.accounts_receivable_id,
                amount=item_data.amount
            )
            self.db.add(item)

            # Actualizar balance y status de la CxC
            receivable = next(r for r in receivables_list if r.id == item_data.accounts_receivable_id)
            item_amount = Decimal(str(item_data.amount))
            new_balance = receivable.balance - item_amount
            
            # Determinar nuevo status basado en el balance restante
            # Si el balance llega a 0 o menos, la cuenta está completamente pagada
            if new_balance <= 0:
                new_status = AccountsReceivableStatus.PAID
                new_balance = Decimal('0')
            # Si el balance es menor al total_amount pero mayor a 0, está parcialmente pagada
            elif new_balance > 0 and new_balance < receivable.total_amount:
                new_status = AccountsReceivableStatus.PARTIAL
            # Si el balance es igual al total_amount, sigue pendiente (no debería pasar si se validó correctamente)
            else:
                new_status = AccountsReceivableStatus.PENDING

            # Actualizar la cuenta por cobrar con el nuevo balance y status
            await self.db.execute(
                update(AccountReceivable)
                .where(AccountReceivable.id == receivable.id)
                .values(balance=new_balance, status=new_status)
            )

        # Crear métodos de pago
        for method_data in data.methods:
            method = PaymentReceiptMethod(
                receipt_id=receipt.id,
                amount=method_data.amount,
                payment_form_id=method_data.payment_form_id,
                bank_account_id=method_data.bank_account_id
            )
            self.db.add(method)

        await self.db.commit()
        await self.db.refresh(receipt)
        
        # Recargar con relaciones
        return await self.get_by_id(receipt.id, company_id)

    async def update(
        self,
        receipt_id: int,
        company_id: int,
        data: PaymentReceiptUpdate
    ) -> PaymentReceipt:
        """Actualizar recibo (solo formas de pago)"""
        receipt = await self.get_by_id(receipt_id, company_id)
        if not receipt:
            raise NotFoundException("Recibo de cobro no encontrado")

        if data.description is not None:
             receipt.description = data.description
             await self.db.execute(
                update(PaymentReceipt)
                .where(PaymentReceipt.id == receipt_id)
                .values(description=data.description)
             )

        if data.methods is not None:
            # Calcular total de nuevos métodos
            methods_total = sum(Decimal(str(method.amount)) for method in data.methods)
            
            # Validar que coincida con el total del recibo
            if methods_total != receipt.total_amount:
                raise ConflictException(
                    f"La suma de los métodos de pago ({methods_total}) debe ser igual al total del recibo ({receipt.total_amount})"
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
                delete(PaymentReceiptMethod)
                .where(PaymentReceiptMethod.receipt_id == receipt_id)
            )

            # Crear nuevos métodos
            for method_data in data.methods:
                method = PaymentReceiptMethod(
                    receipt_id=receipt.id,
                    amount=method_data.amount,
                    payment_form_id=method_data.payment_form_id,
                    bank_account_id=method_data.bank_account_id
                )
                self.db.add(method)
            
            await self.db.commit()
            await self.db.refresh(receipt)
        
        return await self.get_by_id(receipt_id, company_id)

    async def delete(self, receipt_id: int, company_id: int) -> bool:
        """Eliminar recibo y revertir cambios en CxC"""
        receipt = await self.get_by_id(receipt_id, company_id)
        if not receipt:
            raise NotFoundException("Recibo de cobro no encontrado")

        # Revertir cambios en las CxC (restaurar balance)
        for item in receipt.items:
            receivable = await self.db.scalar(
                select(AccountReceivable).where(AccountReceivable.id == item.accounts_receivable_id)
            )
            if receivable:
                # Restaurar balance
                new_balance = receivable.balance + item.amount
                
                # Recalcular status
                if new_balance >= receivable.total_amount:
                    new_status = AccountsReceivableStatus.PENDING
                elif new_balance > 0:
                    new_status = AccountsReceivableStatus.PARTIAL
                else:
                    new_status = AccountsReceivableStatus.PAID

                await self.db.execute(
                    update(AccountReceivable)
                    .where(AccountReceivable.id == receivable.id)
                    .values(balance=new_balance, status=new_status)
                )

        # Eliminar recibo (cascade eliminará items y methods)
        await self.db.delete(receipt)
        await self.db.commit()
        return True

