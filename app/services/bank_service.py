from typing import List, Optional, Tuple
from io import BytesIO
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from openpyxl import load_workbook

from app.core.exceptions import NotFoundException, ConflictException
from app.models.bank import Bank
from app.schemas.bank import BankCreate, BankUpdate
from app.schemas.common import PaginationParams


class BankService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, bank_id: str) -> Optional[Bank]:
        res = await self.db.execute(select(Bank).where(Bank.id == bank_id))
        return res.scalar_one_or_none()

    async def list(
        self,
        pagination: PaginationParams,
        search: Optional[str] = None,
        only_active: Optional[bool] = None,
        type: Optional[str] = None,
        type_gestion: Optional[str] = None,
        operation: Optional[str] = None,
    ) -> tuple[List[Bank], int]:
        query = select(Bank)
        if search:
            like = f"%{search}%"
            query = query.where(Bank.name.ilike(like))
        if only_active is not None:
            query = query.where(Bank.is_active == only_active)
        if type:
            query = query.where(Bank.type == type)
        if type_gestion:
            query = query.where(Bank.type_gestion == type_gestion)
        if operation:
            query = query.where(Bank.operation == operation)
        count_query = select(Bank.id).select_from(query.subquery())
        total = len((await self.db.execute(count_query)).fetchall())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        items = (await self.db.execute(query)).scalars().all()
        return items, total

    async def create(self, data: BankCreate) -> Bank:
        bank_id = data.id or str(uuid.uuid4())
        bank = Bank(
            id=bank_id,
            name=data.name,
            type=data.type,
            type_gestion=data.type_gestion or None,
            operation=data.operation or None,
            is_active=data.is_active,
        )
        self.db.add(bank)
        await self.db.commit()
        await self.db.refresh(bank)
        return bank

    async def update(self, bank_id: str, data: BankUpdate) -> Bank:
        bank = await self.get_by_id(bank_id)
        if not bank:
            raise NotFoundException("Bank not found")
        for field, value in data.dict(exclude_unset=True).items():
            setattr(bank, field, value)
        await self.db.commit()
        await self.db.refresh(bank)
        return bank

    async def delete(self, bank_id: str) -> None:
        bank = await self.get_by_id(bank_id)
        if not bank:
            raise NotFoundException("Bank not found")
        await self.db.delete(bank)
        await self.db.commit()

    async def import_from_excel(self, file_bytes: bytes) -> int:
        """Import banks from an Excel .xlsx. Accepted columns:
        - id (optional; if present, upsert by id)
        - name / nombre
        - type / tipo  -> values: bank|cooperative|other or banco|cooperativa|otros
        - is_active / estado -> true|false or activo|inactivo
        Returns number of created/updated rows."""
        wb = load_workbook(filename=BytesIO(file_bytes))
        ws = wb.active
        headers = [str((cell.value or "")).strip().lower() for cell in next(ws.iter_rows(min_row=1, max_row=1, values_only=False))]
        # map headers
        def find_idx(*keys: str) -> Optional[int]:
            for key in keys:
                if key in headers:
                    return headers.index(key)
            return None
        idx_id = find_idx("id")
        idx_name = find_idx("name", "nombre")
        idx_type = find_idx("type", "tipo")
        idx_active = find_idx("is_active", "estado", "activo")
        if idx_name is None or idx_type is None:
            raise ConflictException("Excel must contain at least name and type columns")
        count = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            bank_id = str(row[idx_id]).strip() if (idx_id is not None and row[idx_id] is not None) else ""
            name = str(row[idx_name]).strip() if row[idx_name] is not None else ""
            raw_type = str(row[idx_type]).strip().lower() if row[idx_type] is not None else ""
            if not name or not raw_type:
                continue
            # use raw string type (normalized to lowercase)
            btype = raw_type
            # active
            is_active = True
            if idx_active is not None and row[idx_active] is not None:
                raw = str(row[idx_active]).strip().lower()
                is_active = raw in {"true", "1", "yes", "activo", "active", "si", "sí"}
            target: Optional[Bank] = None
            if bank_id:
                target = await self.get_by_id(bank_id)
            if target:
                target.name = name
                target.type = btype
                target.is_active = is_active
            else:
                bank = Bank(
                    id=bank_id or str(uuid.uuid4()),
                    name=name,
                    type=btype,
                    is_active=is_active,
                )
                self.db.add(bank)
            count += 1
        await self.db.commit()
        return count


