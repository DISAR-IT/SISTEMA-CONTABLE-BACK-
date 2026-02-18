from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func

from sqlalchemy.orm import selectinload
from app.core.exceptions import NotFoundException, ConflictException
from app.models.supplier import Supplier, SupplierGroup
from app.models.retention import RetentionType
from app.schemas.supplier import (
    SupplierCreate,
    SupplierUpdate,
    SupplierSearch,
    SupplierGroupCreate,
    SupplierGroupUpdate,
)
from app.schemas.common import PaginationParams


# ---------------------------------------------------------------------------
# Supplier Group Service
# ---------------------------------------------------------------------------


class SupplierGroupService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_with_accounts(
        self, group_id: int, company_id: int
    ) -> Optional[SupplierGroup]:
        result = await self.db.execute(
            select(SupplierGroup)
            .options(
                selectinload(SupplierGroup.account),
                selectinload(SupplierGroup.advance_account),
                selectinload(SupplierGroup.discount_account),
            )
            .where(SupplierGroup.id == group_id, SupplierGroup.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_group_by_id(
        self, group_id: int, company_id: int
    ) -> Optional[SupplierGroup]:
        return await self._get_with_accounts(group_id, company_id)

    async def get_group_by_code(
        self, code: str, company_id: int
    ) -> Optional[SupplierGroup]:
        result = await self.db.execute(
            select(SupplierGroup).where(
                SupplierGroup.code == code,
                SupplierGroup.company_id == company_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_groups(
        self,
        company_id: int,
        pagination: PaginationParams,
        is_active: Optional[bool] = None,
        point_emission_id: Optional[int] = None,
    ) -> tuple[List[SupplierGroup], int]:
        query = (
            select(SupplierGroup)
            .options(
                selectinload(SupplierGroup.account),
                selectinload(SupplierGroup.advance_account),
                selectinload(SupplierGroup.discount_account),
            )
            .where(SupplierGroup.company_id == company_id)
        )
        if is_active is not None:
            query = query.where(SupplierGroup.is_active == is_active)
        if point_emission_id is not None:
            query = query.where(SupplierGroup.point_emission_id == point_emission_id)

        count_query = select(func.count()).select_from(query.subquery())
        total = int((await self.db.execute(count_query)).scalar() or 0)

        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )
        result = await self.db.execute(query)
        return result.scalars().all(), total

    async def create_group(
        self,
        data: SupplierGroupCreate,
        company_id: int,
        point_emission_id: Optional[int] = None,
    ) -> SupplierGroup:
        existing = await self.get_group_by_code(data.code, company_id)
        if existing:
            raise ConflictException(
                "A supplier group with this code already exists in the company"
            )

        group = SupplierGroup(
            company_id=company_id,
            point_emission_id=point_emission_id,
            **data.model_dump(),
        )
        self.db.add(group)
        await self.db.commit()
        return await self._get_with_accounts(group.id, company_id)

    async def update_group(
        self, group_id: int, data: SupplierGroupUpdate, company_id: int
    ) -> SupplierGroup:
        group = await self.get_group_by_id(group_id, company_id)
        if not group:
            raise NotFoundException("Supplier group not found")

        update_data = data.model_dump(exclude_unset=True)

        # Check code uniqueness if changing
        if "code" in update_data and update_data["code"] != group.code:
            existing = await self.get_group_by_code(update_data["code"], company_id)
            if existing:
                raise ConflictException(
                    "A supplier group with this code already exists in the company"
                )

        if update_data:
            await self.db.execute(
                update(SupplierGroup)
                .where(
                    SupplierGroup.id == group_id, SupplierGroup.company_id == company_id
                )
                .values(**update_data)
            )
            await self.db.commit()

        return await self._get_with_accounts(group_id, company_id)

    async def delete_group(self, group_id: int, company_id: int) -> bool:
        group = await self.get_group_by_id(group_id, company_id)
        if not group:
            raise NotFoundException("Supplier group not found")

        # Prevent deletion if suppliers are assigned
        result = await self.db.execute(
            select(func.count()).where(Supplier.group_id == group_id)
        )
        count = result.scalar() or 0
        if count > 0:
            raise ConflictException(
                f"Cannot delete group: {count} supplier(s) are still assigned to it"
            )

        await self.db.execute(
            delete(SupplierGroup).where(
                SupplierGroup.id == group_id, SupplierGroup.company_id == company_id
            )
        )
        await self.db.commit()
        return True


# ---------------------------------------------------------------------------
# Supplier Service
# ---------------------------------------------------------------------------


class SupplierService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _supplier_options(self):
        """Eager-load options for Supplier queries."""
        return [
            selectinload(Supplier.retention_types),
            selectinload(Supplier.group).options(
                selectinload(SupplierGroup.account),
                selectinload(SupplierGroup.advance_account),
                selectinload(SupplierGroup.discount_account),
            ),
        ]

    async def get_supplier_by_id(
        self, supplier_id: int, company_id: int
    ) -> Optional[Supplier]:
        result = await self.db.execute(
            select(Supplier)
            .options(*self._supplier_options())
            .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
        )
        return result.scalar_one_or_none()

    async def get_supplier_by_identification(
        self, identification: str, company_id: int
    ) -> Optional[Supplier]:
        result = await self.db.execute(
            select(Supplier).where(
                Supplier.identification == identification,
                Supplier.company_id == company_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_suppliers(
        self,
        company_id: int,
        pagination: PaginationParams,
        search_params: Optional[SupplierSearch] = None,
        point_emission_id: Optional[int] = None,
    ) -> tuple[List[Supplier], int]:
        query = (
            select(Supplier)
            .options(*self._supplier_options())
            .where(Supplier.company_id == company_id)
        )

        if point_emission_id:
            query = query.where(Supplier.point_emission_id == point_emission_id)

        if search_params:
            if search_params.search:
                search_term = f"%{search_params.search}%"
                query = query.where(
                    (Supplier.full_name.ilike(search_term))
                    | (Supplier.business_name.ilike(search_term))
                    | (Supplier.identification.ilike(search_term))
                )
            if search_params.client_type:
                query = query.where(Supplier.client_type == search_params.client_type)
            if search_params.is_taxpayer is not None:
                query = query.where(Supplier.is_taxpayer == search_params.is_taxpayer)
            if search_params.is_active is not None:
                query = query.where(Supplier.is_active == search_params.is_active)
            if search_params.group_id is not None:
                query = query.where(Supplier.group_id == search_params.group_id)

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )
        result = await self.db.execute(query)
        suppliers = result.scalars().all()
        return suppliers, total

    async def create_supplier(
        self,
        data: SupplierCreate,
        company_id: int,
        point_emission_id: Optional[int] = None,
    ) -> Supplier:
        existing = await self.get_supplier_by_identification(
            data.identification, company_id
        )
        if existing:
            raise ConflictException(
                "La identificación ya está registrada en esta empresa"
            )
        data_dict = data.dict()
        retention_type_ids = data_dict.pop("retention_type_ids", None)

        data_dict["company_id"] = company_id
        if point_emission_id is not None:
            data_dict["point_emission_id"] = point_emission_id
        supplier = Supplier(**data_dict)

        if retention_type_ids:
            stmt = select(RetentionType).where(
                RetentionType.id.in_(retention_type_ids),
                RetentionType.company_id == company_id,
            )
            result = await self.db.execute(stmt)
            retention_types = result.scalars().all()
            supplier.retention_types = retention_types

        self.db.add(supplier)
        await self.db.commit()
        return await self.get_supplier_by_id(supplier.id, company_id)

    async def update_supplier(
        self, supplier_id: int, data: SupplierUpdate, company_id: int
    ) -> Supplier:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")

        if data.identification and data.identification != supplier.identification:
            existing = await self.get_supplier_by_identification(
                data.identification, company_id
            )
            if existing:
                raise ConflictException(
                    "La identificación ya está registrada en esta empresa"
                )

        update_data = data.dict(exclude_unset=True)
        retention_type_ids = update_data.pop("retention_type_ids", None)

        if "company_id" in update_data:
            del update_data["company_id"]

        if update_data:
            await self.db.execute(
                update(Supplier)
                .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
                .values(**update_data)
            )

        if retention_type_ids is not None:
            stmt = select(RetentionType).where(
                RetentionType.id.in_(retention_type_ids),
                RetentionType.company_id == company_id,
            )
            result = await self.db.execute(stmt)
            retention_types = result.scalars().all()
            supplier.retention_types = retention_types
            self.db.add(supplier)

        await self.db.commit()
        return await self.get_supplier_by_id(supplier.id, company_id)

    async def delete_supplier(self, supplier_id: int, company_id: int) -> bool:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        await self.db.execute(
            delete(Supplier).where(
                Supplier.id == supplier_id, Supplier.company_id == company_id
            )
        )
        await self.db.commit()
        return True

    async def deactivate_supplier(self, supplier_id: int, company_id: int) -> Supplier:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        await self.db.execute(
            update(Supplier)
            .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(supplier)
        return supplier

    async def activate_supplier(self, supplier_id: int, company_id: int) -> Supplier:
        supplier = await self.get_supplier_by_id(supplier_id, company_id)
        if not supplier:
            raise NotFoundException("Proveedor no encontrado")
        await self.db.execute(
            update(Supplier)
            .where(Supplier.id == supplier_id, Supplier.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(supplier)
        return supplier
