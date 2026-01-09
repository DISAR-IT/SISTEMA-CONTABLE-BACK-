from typing import List, Optional, Tuple
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.bank import BankInterbank, Bank, ClientBankAccount
from app.schemas.bank_interbank import BankInterbankCreate, BankInterbankUpdate
from app.schemas.common import PaginationParams


class BankInterbankService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, interbank_id: str) -> Optional[BankInterbank]:
        """Obtener bank interbank por ID con relación al banco"""
        res = await self.db.execute(
            select(BankInterbank)
            .options(selectinload(BankInterbank.bank))
            .where(BankInterbank.id == interbank_id)
        )
        return res.scalar_one_or_none()

    async def list_by_bank(
        self,
        bank_id: str,
        pagination: PaginationParams,
        only_active: Optional[bool] = None
    ) -> Tuple[List[BankInterbank], int]:
        """Listar bank interbanks filtrados por bank_id"""
        query = select(BankInterbank).options(selectinload(BankInterbank.bank)).where(
            BankInterbank.bank_id == bank_id
        )
        
        if only_active is not None:
            query = query.where(BankInterbank.is_active == only_active)
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Aplicar paginación
        query = query.order_by(BankInterbank.name).offset(
            (pagination.page - 1) * pagination.size
        ).limit(pagination.size)
        
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def list_all(
        self,
        pagination: PaginationParams,
        bank_id: Optional[str] = None,
        only_active: Optional[bool] = None,
        search: Optional[str] = None
    ) -> Tuple[List[BankInterbank], int]:
        """Listar todos los bank interbanks con filtros opcionales"""
        # Hacer join con Bank para poder buscar por nombre del banco
        query = select(BankInterbank).join(Bank, BankInterbank.bank_id == Bank.id).options(selectinload(BankInterbank.bank))
        
        if bank_id:
            query = query.where(BankInterbank.bank_id == bank_id)
        
        if only_active is not None:
            query = query.where(BankInterbank.is_active == only_active)
        
        if search:
            search_term = f"%{search}%"
            query = query.where(
                (BankInterbank.name.ilike(search_term)) |
                (BankInterbank.bce_code.ilike(search_term)) |
                (Bank.name.ilike(search_term))  # Buscar también por nombre del banco
            )
        
        # Contar total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()
        
        # Aplicar paginación
        query = query.order_by(BankInterbank.name).offset(
            (pagination.page - 1) * pagination.size
        ).limit(pagination.size)
        
        result = await self.db.execute(query)
        items = result.scalars().all()
        return items, total

    async def create(self, data: BankInterbankCreate) -> BankInterbank:
        """Crear nuevo bank interbank"""
        # Verificar que el banco existe
        bank = await self.db.execute(select(Bank).where(Bank.id == data.bank_id))
        bank = bank.scalar_one_or_none()
        if not bank:
            raise NotFoundException(f"Bank with id {data.bank_id} not found")
        
        # Verificar constraint único: bank_id + name
        existing = await self.db.execute(
            select(BankInterbank).where(
                BankInterbank.bank_id == data.bank_id,
                BankInterbank.name == data.name
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictException(
                f"Ya existe un bank interbank con el nombre '{data.name}' para este banco"
            )
        
        # Verificar que el bce_code no esté duplicado (opcional, pero buena práctica)
        existing_code = await self.db.execute(
            select(BankInterbank).where(BankInterbank.bce_code == data.bce_code)
        )
        if existing_code.scalar_one_or_none():
            raise ConflictException(
                f"Ya existe un bank interbank con el código BCE '{data.bce_code}'"
            )
        
        interbank = BankInterbank(
            id=data.id or str(uuid.uuid4()),
            bank_id=data.bank_id,
            name=data.name,
            bce_code=data.bce_code,
            is_active=data.is_active,
        )
        self.db.add(interbank)
        await self.db.commit()
        await self.db.refresh(interbank)
        
        # Recargar con relación al banco
        await self.db.refresh(interbank, ["bank"])
        
        return interbank

    async def update(
        self,
        interbank_id: str,
        data: BankInterbankUpdate
    ) -> BankInterbank:
        """Actualizar bank interbank (solo nombre, código y estado)"""
        interbank = await self.get_by_id(interbank_id)
        if not interbank:
            raise NotFoundException("Bank interbank not found")
        
        update_data = data.dict(exclude_unset=True)
        
        # Verificar constraint único si se cambia el nombre
        if "name" in update_data and update_data["name"] != interbank.name:
            existing = await self.db.execute(
                select(BankInterbank).where(
                    BankInterbank.bank_id == interbank.bank_id,
                    BankInterbank.name == update_data["name"],
                    BankInterbank.id != interbank_id
                )
            )
            if existing.scalar_one_or_none():
                raise ConflictException(
                    f"Ya existe un bank interbank con el nombre '{update_data['name']}' para este banco"
                )
        
        # Verificar que el bce_code no esté duplicado si se cambia
        if "bce_code" in update_data and update_data["bce_code"] != interbank.bce_code:
            existing_code = await self.db.execute(
                select(BankInterbank).where(
                    BankInterbank.bce_code == update_data["bce_code"],
                    BankInterbank.id != interbank_id
                )
            )
            if existing_code.scalar_one_or_none():
                raise ConflictException(
                    f"Ya existe un bank interbank con el código BCE '{update_data['bce_code']}'"
                )
        
        # Actualizar solo los campos permitidos: name, bce_code, is_active
        allowed_fields = ["name", "bce_code", "is_active"]
        for field, value in update_data.items():
            if field in allowed_fields:
                setattr(interbank, field, value)
        
        await self.db.commit()
        await self.db.refresh(interbank)
        
        # Recargar con relación al banco
        await self.db.refresh(interbank, ["bank"])
        
        return interbank

    async def delete(self, interbank_id: str) -> None:
        """Eliminar bank interbank.
        
        Verifica si hay client_bank_accounts relacionados antes de eliminar.
        Si hay cuentas relacionadas, lanza un error.
        """
        interbank = await self.get_by_id(interbank_id)
        if not interbank:
            raise NotFoundException("Bank interbank not found")
        
        # Verificar si hay cuentas bancarias de clientes relacionadas
        accounts_count = await self.db.execute(
            select(func.count(ClientBankAccount.id)).where(
                ClientBankAccount.bank_interbank_id == interbank_id
            )
        )
        count = accounts_count.scalar_one()
        
        if count > 0:
            raise ConflictException(
                f"No se puede eliminar el bank interbank porque tiene {count} "
                f"cuenta(s) bancaria(s) de cliente(s) asociada(s). "
                f"Primero debe eliminar o cambiar las cuentas relacionadas."
            )
        
        await self.db.delete(interbank)
        await self.db.commit()

