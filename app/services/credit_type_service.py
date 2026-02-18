from typing import List, Optional
from io import BytesIO

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func
from sqlalchemy.orm import selectinload
from openpyxl import load_workbook

from app.core.exceptions import NotFoundException, ConflictException
from app.models.credit_type import CreditType
from app.schemas.credit_type import CreditTypeCreate, CreditTypeUpdate
from app.schemas.common import PaginationParams


class CreditTypeService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(
        self, credit_type_id: int, company_id: int
    ) -> Optional[CreditType]:
        res = await self.db.execute(
            select(CreditType)
            .options(
                selectinload(CreditType.sell_account),
                selectinload(CreditType.buy_account),
            )
            .where(CreditType.id == credit_type_id, CreditType.company_id == company_id)
        )
        return res.scalar_one_or_none()

    async def list(
        self,
        company_id: int,
        pagination: PaginationParams,
        search: Optional[str] = None,
        estado: Optional[str] = None,
        aplica_compra: Optional[bool] = None,
        aplica_venta: Optional[bool] = None,
        point_emission_id: Optional[int] = None,
    ) -> tuple[List[CreditType], int]:
        query = (
            select(CreditType)
            .options(
                selectinload(CreditType.sell_account),
                selectinload(CreditType.buy_account),
            )
            .where(CreditType.company_id == company_id)
        )
        if point_emission_id:
            query = query.where(CreditType.point_emission_id == point_emission_id)
        if search:
            like = f"%{search}%"
            query = query.where(CreditType.name.ilike(like))
        if estado:
            query = query.where(CreditType.estado == estado)
        if aplica_compra is not None:
            query = query.where(CreditType.aplica_compra == aplica_compra)
        if aplica_venta is not None:
            query = query.where(CreditType.aplica_venta == aplica_venta)
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_query)).scalar_one()
        query = query.order_by(CreditType.orden.asc(), CreditType.name.asc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )
        items = (await self.db.execute(query)).scalars().all()
        return items, total

    async def create(
        self,
        data: CreditTypeCreate,
        company_id: int,
        point_emission_id: Optional[int] = None,
    ) -> CreditType:
        # Unicidad por company + name
        exists = await self.db.execute(
            select(CreditType).where(
                CreditType.company_id == company_id, CreditType.name == data.name
            )
        )
        if exists.scalar_one_or_none():
            raise ConflictException("El nombre ya está registrado en esta empresa")
        obj = CreditType(
            company_id=company_id,
            point_emission_id=point_emission_id,
            name=data.name,
            cuotas=data.cuotas,
            aplica_compra=data.aplica_compra,
            aplica_venta=data.aplica_venta,
            estado=data.estado.value if hasattr(data.estado, "value") else data.estado,
            orden=data.orden,
            sell_account_id=data.sell_account_id,
            buy_account_id=data.buy_account_id,
        )
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def update(
        self, credit_type_id: int, company_id: int, data: CreditTypeUpdate
    ) -> CreditType:
        obj = await self.get_by_id(credit_type_id, company_id)
        if not obj:
            raise NotFoundException("Tipo de crédito no encontrado")
        update_data = data.model_dump(exclude_unset=True)
        if "name" in update_data and update_data["name"] != obj.name:
            exists = await self.db.execute(
                select(CreditType).where(
                    CreditType.company_id == company_id,
                    CreditType.name == update_data["name"],
                )
            )
            if exists.scalar_one_or_none():
                raise ConflictException("El nombre ya está registrado en esta empresa")
        if "estado" in update_data and hasattr(update_data["estado"], "value"):
            update_data["estado"] = update_data["estado"].value
        if update_data:
            await self.db.execute(
                update(CreditType)
                .where(
                    CreditType.id == credit_type_id, CreditType.company_id == company_id
                )
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(obj)
        return obj

    async def delete(self, credit_type_id: int, company_id: int) -> bool:
        obj = await self.get_by_id(credit_type_id, company_id)
        if not obj:
            raise NotFoundException("Tipo de crédito no encontrado")
        await self.db.execute(
            delete(CreditType).where(
                CreditType.id == credit_type_id, CreditType.company_id == company_id
            )
        )
        await self.db.commit()
        return True

    async def import_from_excel(self, company_id: int, file_bytes: bytes) -> int:
        """Importar tipos de crédito desde Excel (.xlsx)
        Columnas aceptadas:
        - name / nombre (requerido)
        - cuotas (opcional) -> entero
        - aplica_compra (opcional) -> true|false|1|0|si|sí
        - aplica_venta (opcional) -> true|false|1|0|si|sí
        - estado (opcional) -> activo|inactivo
        - orden (opcional) -> entero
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
        i_cuotas = idx("cuotas")
        i_aplica_compra = idx("aplica_compra", "compra")
        i_aplica_venta = idx("aplica_venta", "venta")
        i_estado = idx("estado")
        i_orden = idx("orden")
        if i_name is None:
            raise ConflictException("El Excel debe contener la columna name/nombre")

        def parse_bool(val) -> bool:
            if val is None:
                return False
            raw = str(val).strip().lower()
            return raw in {"true", "1", "yes", "si", "sí"}

        def parse_int(val, default: int = 0) -> int:
            try:
                if val is None or str(val).strip() == "":
                    return default
                return int(float(val))
            except Exception:
                return default

        count = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            name = str(row[i_name]).strip() if row[i_name] is not None else ""
            if not name:
                continue
            cuotas_val = parse_int(row[i_cuotas]) if i_cuotas is not None else 0
            aplica_compra_val = (
                parse_bool(row[i_aplica_compra])
                if i_aplica_compra is not None
                else False
            )
            aplica_venta_val = (
                parse_bool(row[i_aplica_venta]) if i_aplica_venta is not None else True
            )
            estado_val = "activo"
            if i_estado is not None and row[i_estado] is not None:
                raw = str(row[i_estado]).strip().lower()
                estado_val = (
                    "inactivo"
                    if raw in {"inactivo", "inactive", "false", "0", "no"}
                    else "activo"
                )
            orden_val = parse_int(row[i_orden]) if i_orden is not None else 0

            # upsert por (company_id, name)
            existing = await self.db.execute(
                select(CreditType).where(
                    CreditType.company_id == company_id, CreditType.name == name
                )
            )
            target = existing.scalar_one_or_none()
            if target:
                target.cuotas = cuotas_val
                target.aplica_compra = aplica_compra_val
                target.aplica_venta = aplica_venta_val
                target.estado = estado_val
                target.orden = orden_val
            else:
                obj = CreditType(
                    company_id=company_id,
                    name=name,
                    cuotas=cuotas_val,
                    aplica_compra=aplica_compra_val,
                    aplica_venta=aplica_venta_val,
                    estado=estado_val,
                    orden=orden_val,
                )
                self.db.add(obj)
            count += 1
        await self.db.commit()
        return count
