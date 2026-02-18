from typing import List, Optional
from io import BytesIO

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
from openpyxl import load_workbook

from app.core.exceptions import NotFoundException, ConflictException
from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryUpdate, CategorySearch
from app.schemas.common import PaginationParams


class CategoryService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, category_id: int, company_id: int) -> Optional[Category]:
        res = await self.db.execute(
            select(Category)
            .options(selectinload(Category.account))
            .where(Category.id == category_id, Category.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def list(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[CategorySearch] = None,
        point_emission_id: Optional[int] = None,
    ) -> tuple[List[Category], int]:
        query = (
            select(Category)
            .options(selectinload(Category.account))
            .where(Category.company_id == company_id)
        )
        if point_emission_id:
            query = query.where(Category.point_emission_id == point_emission_id)

        if search_params:
            if search_params.search:
                like = f"%{search_params.search}%"
                query = query.where(Category.name.ilike(like))
            if search_params.estado:
                query = query.where(Category.estado == search_params.estado)
            if search_params.cash is not None:
                query = query.where(Category.cash == search_params.cash)

        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )
        items = (await self.db.execute(query)).scalars().all()
        return items, total

    async def create(
        self,
        data: CategoryCreate,
        company_id: int,
        point_emission_id: Optional[int] = None,
    ) -> Category:
        # Unicidad por company + name
        exists = await self.db.execute(
            select(Category).where(
                Category.company_id == company_id, Category.name == data.name
            )
        )
        if exists.scalar_one_or_none():
            raise ConflictException("El nombre ya está registrado en esta empresa")
        obj = Category(
            company_id=company_id,
            point_emission_id=point_emission_id,
            name=data.name,
            cash=data.cash,
            estado=data.estado.value if hasattr(data.estado, "value") else data.estado,
            account_id=data.account_id,
        )
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def update(
        self, category_id: int, company_id: int, data: CategoryUpdate
    ) -> Category:
        obj = await self.get_by_id(category_id, company_id)
        if not obj:
            raise NotFoundException("Categoría no encontrada")
        update_data = data.model_dump(exclude_unset=True)
        if "name" in update_data and update_data["name"] != obj.name:
            exists = await self.db.execute(
                select(Category).where(
                    Category.company_id == company_id,
                    Category.name == update_data["name"],
                )
            )
            if exists.scalar_one_or_none():
                raise ConflictException("El nombre ya está registrado en esta empresa")
        if "estado" in update_data and hasattr(update_data["estado"], "value"):
            update_data["estado"] = update_data["estado"].value
        if update_data:
            await self.db.execute(
                update(Category)
                .where(Category.id == category_id, Category.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(obj)
        return obj

    async def delete(self, category_id: int, company_id: int) -> bool:
        obj = await self.get_by_id(category_id, company_id)
        if not obj:
            raise NotFoundException("Categoría no encontrada")
        await self.db.execute(
            delete(Category).where(
                Category.id == category_id, Category.company_id == company_id
            )
        )
        await self.db.commit()
        return True

    async def import_from_excel(self, company_id: int, file_bytes: bytes) -> int:
        """Importar categorías desde Excel (.xlsx)
        Columnas aceptadas:
        - name / nombre (requerido)
        - cash / efectivo (opcional) -> true|false|1|0|si|sí
        - estado (opcional) -> activo|inactivo
        """
        wb = load_workbook(filename=BytesIO(file_bytes))
        ws = wb.active
        headers = [
            str((cell.value or "")).strip().lower()
            for cell in next(ws.iter_rows(min_row=1, max_row=1, values_only=False))
        ]

        def idx(*keys: str) -> Optional[int]:
            for k in keys:
                if k in headers:
                    return headers.index(k)
            return None

        i_name = idx("name", "nombre")
        i_cash = idx("cash", "efectivo")
        i_estado = idx("estado")
        if i_name is None:
            raise ConflictException("El Excel debe contener la columna name/nombre")

        count = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            name = str(row[i_name]).strip() if row[i_name] is not None else ""
            if not name:
                continue
            cash_val = False
            if i_cash is not None and row[i_cash] is not None:
                raw = str(row[i_cash]).strip().lower()
                cash_val = raw in {"true", "1", "yes", "si", "sí"}
            estado_val = "activo"
            if i_estado is not None and row[i_estado] is not None:
                raw = str(row[i_estado]).strip().lower()
                estado_val = (
                    "inactivo"
                    if raw in {"inactivo", "inactive", "false", "0", "no"}
                    else "activo"
                )

            # upsert por (company_id, name)
            existing = await self.db.execute(
                select(Category).where(
                    Category.company_id == company_id, Category.name == name
                )
            )
            target = existing.scalar_one_or_none()
            if target:
                target.cash = cash_val
                target.estado = estado_val
            else:
                obj = Category(
                    company_id=company_id,
                    name=name,
                    cash=cash_val,
                    estado=estado_val,
                )
                self.db.add(obj)
            count += 1
        await self.db.commit()
        return count
