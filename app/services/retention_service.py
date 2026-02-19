from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, or_
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.retention import (
    Retention,
    RetentionType,
    RetentionItem,
    RetentionStatus,
)
from app.models.establishment import Establishment
from app.models.supplier import Supplier
from app.models.purchase import Purchase
from app.models.payment_form import PaymentForm
from app.schemas.retention import (
    RetentionTypeCreate,
    RetentionTypeUpdate,
    RetentionCreate,
    RetentionUpdate,
    RetentionSearch,
    RetentionStatusUpdate,
)
from app.schemas.common import PaginationParams
from app.services.retention_external_signing import spawn_sign_retention_task


class RetentionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _zfill3_if_numeric(self, value: Optional[str]) -> str:
        s = str(value or "")
        return s.zfill(3) if s.isdigit() else (s or "001")

    # RetentionType CRUD
    async def get_retention_types(self, company_id: int) -> List[RetentionType]:
        result = await self.db.execute(
            select(RetentionType)
            .options(selectinload(RetentionType.account))
            .where(RetentionType.company_id == company_id)
        )
        return result.scalars().all()

    async def create_retention_type(
        self, data: RetentionTypeCreate, company_id: int
    ) -> RetentionType:
        retention_type = RetentionType(**data.model_dump(), company_id=company_id)
        self.db.add(retention_type)
        await self.db.commit()
        # Reload with account relationship
        result = await self.db.execute(
            select(RetentionType)
            .options(selectinload(RetentionType.account))
            .where(RetentionType.id == retention_type.id)
        )
        return result.scalar_one()

    async def update_retention_type(
        self, rt_id: int, data: RetentionTypeUpdate, company_id: int
    ) -> RetentionType:
        result = await self.db.execute(
            select(RetentionType)
            .options(selectinload(RetentionType.account))
            .where(RetentionType.id == rt_id, RetentionType.company_id == company_id)
        )
        rt = result.scalar_one_or_none()
        if not rt:
            raise NotFoundException("Tipo de retención no encontrado")

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(rt, key, value)

        await self.db.commit()
        # Reload with account relationship
        result = await self.db.execute(
            select(RetentionType)
            .options(selectinload(RetentionType.account))
            .where(RetentionType.id == rt_id)
        )
        return result.scalar_one()

    async def delete_retention_type(self, rt_id: int, company_id: int):
        query = delete(RetentionType).where(
            RetentionType.id == rt_id, RetentionType.company_id == company_id
        )
        await self.db.execute(query)
        await self.db.commit()

    # Retention CRUD
    async def get_retentions(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[RetentionSearch] = None,
    ) -> Tuple[List[Retention], int]:
        query = (
            select(Retention)
            .options(
                selectinload(Retention.items).selectinload(
                    RetentionItem.retention_type
                ),
                selectinload(Retention.supplier).selectinload(Supplier.retention_types),
                selectinload(Retention.purchase),
            )
            .where(Retention.company_id == company_id)
        )

        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    or_(
                        Retention.no_authorization.ilike(search_term),
                        Retention.access_code.ilike(search_term),
                    )
                )
            if search_params.supplier_id:
                query = query.where(Retention.supplier_id == search_params.supplier_id)
            if search_params.status:
                query = query.where(Retention.status == search_params.status)
            if search_params.start_date:
                query = query.where(Retention.issue_date >= search_params.start_date)
            if search_params.end_date:
                query = query.where(Retention.issue_date <= search_params.end_date)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = int(total_result.scalar() or 0)

        # Pagination
        query = query.order_by(Retention.created_at.desc())
        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )

        result = await self.db.execute(query)
        retentions = result.scalars().all()
        return retentions, total

    async def get_retention_by_id(
        self, retention_id: int, company_id: int
    ) -> Optional[Retention]:
        result = await self.db.execute(
            select(Retention)
            .options(
                selectinload(Retention.items).selectinload(
                    RetentionItem.retention_type
                ),
                selectinload(Retention.supplier).selectinload(Supplier.retention_types),
                selectinload(Retention.company),
                selectinload(Retention.point_emission),
                selectinload(Retention.purchase),
            )
            .where(Retention.id == retention_id, Retention.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_retentions_by_purchase(
        self, purchase_id: int, company_id: int
    ) -> List[Retention]:
        """Obtener todas las retenciones asociadas a una compra específica."""
        result = await self.db.execute(
            select(Retention)
            .options(
                selectinload(Retention.items).selectinload(
                    RetentionItem.retention_type
                ),
                selectinload(Retention.supplier).selectinload(Supplier.retention_types),
                selectinload(Retention.company),
                selectinload(Retention.point_emission),
                selectinload(Retention.purchase),
            )
            .where(
                Retention.purchase_id == purchase_id, Retention.company_id == company_id
            )
            .order_by(Retention.created_at.desc())
        )
        return result.scalars().all()

    async def create_retention(
        self, data: RetentionCreate, company_id: int, user_id: int
    ) -> Retention:
        # Validate supplier
        supplier = (
            await self.db.execute(
                select(Supplier).where(
                    Supplier.id == data.supplier_id, Supplier.company_id == company_id
                )
            )
        ).scalar_one_or_none()
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")

        # Validate point_emission if provided
        if data.point_emission_id is not None and data.point_emission_id != 0:
            point_emission = (
                await self.db.execute(
                    select(Establishment).where(
                        Establishment.id == data.point_emission_id,
                        Establishment.company_id == company_id,
                    )
                )
            ).scalar_one_or_none()
            if not point_emission:
                raise NotFoundException("Punto de emisión no encontrado")

        # Validate payment_form if provided
        if data.payment_form_id is not None and data.payment_form_id != 0:
            payment_form = (
                await self.db.execute(
                    select(PaymentForm).where(
                        PaymentForm.id == data.payment_form_id,
                        PaymentForm.company_id == company_id,
                    )
                )
            ).scalar_one_or_none()
            if not payment_form:
                raise NotFoundException(
                    f"Forma de pago con ID {data.payment_form_id} no encontrada"
                )

        # Validate purchase if provided
        if data.purchase_id is not None and data.purchase_id != 0:
            purchase = (
                await self.db.execute(
                    select(Purchase).where(
                        Purchase.id == data.purchase_id,
                        Purchase.company_id == company_id,
                    )
                )
            ).scalar_one_or_none()
            if not purchase:
                raise NotFoundException("Compra no encontrada")

        # Create retention record
        retention_dict = data.model_dump(exclude={"items"})

        # Convert 0 to None for optional FKs (sent by frontend as "not selected")
        for key in ["point_emission_id", "payment_form_id", "purchase_id"]:
            if retention_dict.get(key) == 0:
                retention_dict[key] = None
        retention_dict["company_id"] = company_id
        retention_dict["created_by"] = user_id
        retention_dict["status"] = RetentionStatus.DRAFT

        # Generar número de autorización si no viene (logica similar a factura)
        # Por ahora dejamos el campo vacío o usamos una lógica base
        if not retention_dict.get("no_authorization"):
            retention_dict["no_authorization"] = await self._generate_retention_number(
                company_id, data.point_emission_id
            )

        retention = Retention(**retention_dict)
        self.db.add(retention)
        await self.db.flush()

        # Create items
        for item_data in data.items:
            item = RetentionItem(retention_id=retention.id, **item_data.model_dump())
            self.db.add(item)

        await self.db.commit()
        await self.db.refresh(retention)
        return await self.get_retention_by_id(retention.id, company_id)

    async def update_retention(
        self, retention_id: int, data: RetentionUpdate, company_id: int
    ) -> Retention:
        retention = await self.get_retention_by_id(retention_id, company_id)
        if not retention:
            raise NotFoundException("Retención no encontrada")

        if retention.status == RetentionStatus.AUTHORIZED:
            raise ConflictException("No se puede editar una retención autorizada")

        # Update main fields
        update_data = data.model_dump(exclude_unset=True, exclude={"items"})

        # Convert 0 to None for optional FKs
        for key in ["point_emission_id", "payment_form_id", "purchase_id"]:
            if key in update_data and update_data[key] == 0:
                update_data[key] = None

        for key, value in update_data.items():
            setattr(retention, key, value)

        # Handle Items (Replace Strategy)
        if data.items is not None:
            # Delete existing items
            await self.db.execute(
                delete(RetentionItem).where(RetentionItem.retention_id == retention.id)
            )

            # Create new items
            for item_data in data.items:
                item = RetentionItem(
                    retention_id=retention.id, **item_data.model_dump()
                )
                self.db.add(item)

        await self.db.commit()
        await self.db.refresh(retention)
        return await self.get_retention_by_id(retention.id, company_id)

    async def update_retention_status(
        self, retention_id: int, status_data: RetentionStatusUpdate, company_id: int
    ) -> Retention:
        retention = await self.get_retention_by_id(retention_id, company_id)
        if not retention:
            raise NotFoundException("Retención no encontrada")

        previous_status = retention.status

        # Transición DRAFT -> SENT
        if (
            status_data.status == RetentionStatus.SENT
            and previous_status == RetentionStatus.DRAFT
        ):
            # Seteamos el ambiente (default production = 2)
            ambient = str(getattr(status_data, "ambient", "2"))

            # Disparar tarea de firma en segundo plano
            spawn_sign_retention_task(
                retention_id=retention.id, company_id=company_id, environment=ambient
            )
            retention.status = RetentionStatus.SENT

        elif status_data.status != previous_status:
            retention.status = status_data.status

        await self.db.commit()
        await self.db.refresh(retention)
        return retention

    async def delete_retention(self, retention_id: int, company_id: int):
        retention = await self.get_retention_by_id(retention_id, company_id)
        if not retention:
            raise NotFoundException("Retención no encontrada")

        if retention.status == RetentionStatus.AUTHORIZED:
            raise ConflictException("No se puede eliminar una retención autorizada")

        # Decrementar secuencial en establishment si es la última retención
        if retention.point_emission_id:
            est = (
                await self.db.execute(
                    select(Establishment)
                    .where(
                        Establishment.id == retention.point_emission_id,
                        Establishment.company_id == company_id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()

            if est:
                try:
                    # Extraer los últimos 9 dígitos del no_authorization
                    ret_num = str(retention.no_authorization or "")
                    parts = ret_num.split("-")
                    if len(parts) >= 3:
                        seq_str = parts[-1]
                        if seq_str.isdigit():
                            doc_seq = int(seq_str)
                            current_est_seq = int(getattr(est, "retention_seq", 0) or 0)

                            if doc_seq == current_est_seq and current_est_seq > 0:
                                est.retention_seq = current_est_seq - 1
                                self.db.add(est)
                except Exception as e:
                    print(
                        f"[WARN] No se pudo decrementar secuencial de retención en establishment: {e}"
                    )

        # Cascade delete is handled by SQLAlchemy relationship cascade="all, delete-orphan"
        await self.db.delete(retention)
        await self.db.commit()
        return True

    async def _generate_retention_number(
        self, company_id: int, point_emission_id: Optional[int]
    ) -> str:
        """Generar un número de retención secuencial similar a facturas."""
        if not point_emission_id:
            return "001-001-000000001"

        # Bloquear fila de establishment para evitar colisiones de secuencial en concurrencia
        est = (
            await self.db.execute(
                select(Establishment)
                .where(
                    Establishment.id == point_emission_id,
                    Establishment.company_id == company_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()

        if not est:
            return "001-001-000000001"

        estab_code = self._zfill3_if_numeric(getattr(est, "code", None))
        pto_emision = self._zfill3_if_numeric(getattr(est, "point_emission", None))

        # Tomar secuencial entero sin ceros; incrementar y persistir
        current_seq = int(getattr(est, "retention_seq", 0) or 0)
        next_seq_int = current_seq + 1

        # Asegurar unicidad
        while True:
            seq9 = str(next_seq_int).zfill(9)
            candidate = f"{estab_code}-{pto_emision}-{seq9}"
            exists = (
                await self.db.execute(
                    select(Retention.id).where(
                        Retention.company_id == company_id,
                        Retention.point_emission_id == point_emission_id,
                        Retention.no_authorization == candidate,
                    )
                )
            ).scalar_one_or_none()
            if not exists:
                break
            next_seq_int += 1

        est.retention_seq = next_seq_int
        self.db.add(est)
        return f"{estab_code}-{pto_emision}-{str(next_seq_int).zfill(9)}"

    async def _spawn_background_retention_task(
        self, retention_id: int, company_id: int, ambient: int
    ):
        """Redundant with spawn_sign_retention_task, keeping for internal service consistency if needed."""
        spawn_sign_retention_task(
            retention_id=retention_id, company_id=company_id, environment=str(ambient)
        )
