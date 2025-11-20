from typing import List, Optional, Tuple
import uuid
from io import BytesIO

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload
from openpyxl import load_workbook

from app.core.exceptions import NotFoundException, ConflictException
from app.models.bank import BankInterbank, Bank
from app.schemas.bank_interbank import BankInterbankCreate, BankInterbankUpdate
from app.schemas.common import PaginationParams


class BankInterbankService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, rel_id: str) -> Optional[BankInterbank]:
        res = await self.db.execute(
            select(BankInterbank)
            .options(selectinload(BankInterbank.bank), selectinload(BankInterbank.interbank))
            .where(BankInterbank.id == rel_id)
        )
        return res.scalar_one_or_none()

    async def get_by_pair(self, bank_id: str, interbank_id: str) -> Optional[BankInterbank]:
        res = await self.db.execute(
            select(BankInterbank).where(BankInterbank.bank_id == bank_id, BankInterbank.interbank_id == interbank_id)
        )
        return res.scalar_one_or_none()

    async def list(self, pagination: PaginationParams, bank_id: Optional[str] = None) -> tuple[List[BankInterbank], int]:
        query = select(BankInterbank).options(
            selectinload(BankInterbank.bank), selectinload(BankInterbank.interbank)
        )
        if bank_id:
            query = query.where(BankInterbank.bank_id == bank_id)
        count_query = select(BankInterbank.id).select_from(query.subquery())
        total = len((await self.db.execute(count_query)).fetchall())
        query = query.offset((pagination.page - 1) * pagination.size).limit(pagination.size)
        items = (await self.db.execute(query)).scalars().all()
        return items, total

    async def list_banks_with_interbank(self) -> List[Bank]:
        """Return distinct banks that have at least one interbank relation (as origin bank)."""
        query = (
            select(Bank)
            .join(BankInterbank, BankInterbank.bank_id == Bank.id)
            .group_by(Bank.id)
        )
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_bank_id_by_interbank(self, interbank_id: str) -> Optional[str]:
        """Dado un interbank_id, devuelve el bank_id correspondiente (si existe)."""
        res = await self.db.execute(
            select(BankInterbank.bank_id).where(BankInterbank.interbank_id == interbank_id)
        )
        row = res.first()
        return row[0] if row else None

    async def create(self, data: BankInterbankCreate) -> BankInterbank:
        existing = await self.get_by_pair(data.bank_id, data.interbank_id)
        if existing:
            raise ConflictException("Interbank relation already exists")
        rel = BankInterbank(
            id=data.id or str(uuid.uuid4()),
            bank_id=data.bank_id,
            interbank_id=data.interbank_id,
            bce_code=data.bce_code,
            relation_type=data.relation_type,
            is_active=data.is_active,
        )
        self.db.add(rel)
        await self.db.commit()
        # Re-fetch with relationships eagerly loaded to avoid async lazy loads in response
        return await self.get_by_id(rel.id)

    async def update(self, rel_id: str, data: BankInterbankUpdate) -> BankInterbank:
        rel = await self.get_by_id(rel_id)
        if not rel:
            raise NotFoundException("Interbank relation not found")
        for field, value in data.dict(exclude_unset=True).items():
            setattr(rel, field, value)
        await self.db.commit()
        # Re-fetch with relationships eagerly loaded
        return await self.get_by_id(rel.id)

    async def delete(self, rel_id: str) -> None:
        rel = await self.get_by_id(rel_id)
        if not rel:
            raise NotFoundException("Interbank relation not found")
        await self.db.delete(rel)
        await self.db.commit()

    async def import_from_excel(self, file_bytes: bytes) -> int:
        """Import interbank relations from Excel.
        Columns: id (optional), bank_id, interbank_id, bce_code, relation_type (optional), is_active/estado (optional)."""
        wb = load_workbook(filename=BytesIO(file_bytes))
        ws = wb.active
        headers = [str((cell.value or "")).strip().lower() for cell in next(ws.iter_rows(min_row=1, max_row=1, values_only=False))]
        def idx(*keys: str) -> Optional[int]:
            for k in keys:
                if k in headers:
                    return headers.index(k)
            return None
        i_id = idx("id")
        i_bank = idx("bank_id")
        i_inter = idx("interbank_id", "interbancario_id")
        i_bce = idx("bce_code", "codigo_bce", "código_bce")
        i_type = idx("relation_type", "tipo_relacion")
        i_active = idx("is_active", "estado", "activo")
        if i_bank is None or i_inter is None or i_bce is None:
            raise ConflictException("Excel must include bank_id, interbank_id and bce_code")
        count = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            bank_id = str(row[i_bank]).strip() if row[i_bank] is not None else ""
            interbank_id = str(row[i_inter]).strip() if row[i_inter] is not None else ""
            bce_code = str(row[i_bce]).strip() if row[i_bce] is not None else ""
            if not bank_id or not interbank_id or not bce_code:
                continue
            rel_id = str(row[i_id]).strip() if (i_id is not None and row[i_id] is not None) else ""
            relation_type = str(row[i_type]).strip() if (i_type is not None and row[i_type] is not None) else None
            is_active = True
            if i_active is not None and row[i_active] is not None:
                raw = str(row[i_active]).strip().lower()
                is_active = raw in {"true", "1", "yes", "activo", "active", "si", "sí"}
            target: Optional[BankInterbank] = None
            if rel_id:
                target = await self.get_by_id(rel_id)
            if target:
                target.bank_id = bank_id
                target.interbank_id = interbank_id
                target.bce_code = bce_code
                target.relation_type = relation_type
                target.is_active = is_active
            else:
                rel = BankInterbank(
                    id=rel_id or str(uuid.uuid4()),
                    bank_id=bank_id,
                    interbank_id=interbank_id,
                    bce_code=bce_code,
                    relation_type=relation_type,
                    is_active=is_active,
                )
                self.db.add(rel)
            count += 1
        await self.db.commit()
        return count


