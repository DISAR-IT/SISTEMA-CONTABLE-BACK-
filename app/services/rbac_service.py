from typing import List, Optional, Iterable
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.models.rbac import Permission, Role, RolePermission, UserRoleLink


class RBACService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Permissions
    async def get_permission_by_code(self, code: str) -> Optional[Permission]:
        res = await self.db.execute(select(Permission).where(Permission.code == code))
        return res.scalar_one_or_none()

    async def upsert_permission(
        self,
        *,
        code: str,
        name: str,
        description: Optional[str] = None,
        tag: Optional[str] = None,
        method: Optional[str] = None,
        path: Optional[str] = None,
        is_system: bool = False,
    ) -> Permission:
        perm = await self.get_permission_by_code(code)
        if perm is None:
            perm = Permission(
                code=code,
                name=name,
                description=description,
                tag=tag,
                method=method,
                path=path,
                is_system=is_system,
            )
            self.db.add(perm)
            await self.db.commit()
            await self.db.refresh(perm)
        else:
            # Actualización mínima si cambian metadatos
            changed = False
            if name and perm.name != name:
                perm.name = name
                changed = True
            if description is not None and perm.description != description:
                perm.description = description
                changed = True
            if tag is not None and perm.tag != tag:
                perm.tag = tag
                changed = True
            if method is not None and perm.method != method:
                perm.method = method
                changed = True
            if path is not None and perm.path != path:
                perm.path = path
                changed = True
            if is_system is not None and perm.is_system != is_system:
                perm.is_system = is_system
                changed = True
            if changed:
                await self.db.commit()
        return perm

    async def list_permissions(self, *, tag: Optional[str] = None) -> List[Permission]:
        stmt = select(Permission)
        if tag:
            stmt = stmt.where(Permission.tag == tag)
        res = await self.db.execute(stmt)
        return res.scalars().all()

    async def list_permissions_by_role(self, *, role_id: int) -> List[Permission]:
        stmt = (
            select(Permission)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id)
        )
        res = await self.db.execute(stmt)
        return res.scalars().all()

    # Roles
    async def get_role_by_id(self, role_id: int) -> Optional[Role]:
        res = await self.db.execute(select(Role).where(Role.id == role_id))
        return res.scalar_one_or_none()

    async def get_role_by_code(
        self, *, company_id: Optional[int], code: str
    ) -> Optional[Role]:
        stmt = select(Role).where(Role.code == code)
        if company_id is None:
            stmt = stmt.where(Role.company_id.is_(None))
        else:
            stmt = stmt.where(Role.company_id == company_id)
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def create_role(
        self,
        *,
        company_id: Optional[int],
        code: str,
        name: str,
        description: Optional[str] = None,
        is_system: bool = False,
    ) -> Role:
        exists = await self.get_role_by_code(company_id=company_id, code=code)
        if exists:
            raise ConflictException("El código de rol ya existe en la empresa")
        role = Role(
            company_id=company_id,
            code=code,
            name=name,
            description=description,
            is_system=is_system,
        )
        self.db.add(role)
        await self.db.commit()
        await self.db.refresh(role)
        return role

    async def update_role(
        self, role_id: int, *, name: Optional[str], description: Optional[str]
    ) -> Role:
        role = await self.get_role_by_id(role_id)
        if not role:
            raise NotFoundException("Rol no encontrado")
        changed = False
        if name is not None and name != role.name:
            role.name = name
            changed = True
        if description is not None and description != role.description:
            role.description = description
            changed = True
        if changed:
            await self.db.commit()
        return role

    async def delete_role(self, role_id: int) -> None:
        role = await self.get_role_by_id(role_id)
        if not role:
            return
        if role.is_system:
            raise ConflictException("No se puede eliminar un rol del sistema")
        await self.db.execute(delete(Role).where(Role.id == role_id))
        await self.db.commit()

    async def assign_permissions_to_role(
        self, *, role_id: int, permission_codes: Iterable[str]
    ) -> Role:
        role = await self.get_role_by_id(role_id)
        if not role:
            raise NotFoundException("Rol no encontrado")
        # Cargar existentes
        await self.db.refresh(role)
        existing = {
            rp.permission_id: rp
            for rp in (
                await self.db.execute(
                    select(RolePermission).where(RolePermission.role_id == role_id)
                )
            )
            .scalars()
            .all()
        }

        code_set = set(permission_codes)

        if code_set:
            new_perms = (
                (
                    await self.db.execute(
                        select(Permission).where(Permission.code.in_(code_set))
                    )
                )
                .scalars()
                .all()
            )
        else:
            new_perms = []

        found_codes = {p.code for p in new_perms}
        missing = code_set - found_codes
        if missing:
            raise NotFoundException(f"Permisos no encontrados: {', '.join(missing)}")

        new_perm_ids = {p.id for p in new_perms}

        # Eliminar los que ya no están
        for perm_id, rp in existing.items():
            if perm_id not in new_perm_ids:
                await self.db.delete(rp)

        # Añadir faltantes
        for perm_id in new_perm_ids:
            if perm_id not in existing:
                self.db.add(RolePermission(role_id=role_id, permission_id=perm_id))

        await self.db.commit()
        await self.db.refresh(role)
        return role

    async def list_roles(self, *, company_id: Optional[int]) -> List[Role]:
        stmt = select(Role)
        if company_id is None:
            stmt = stmt.where(Role.company_id.is_(None))
        else:
            stmt = stmt.where(Role.company_id == company_id)
        res = await self.db.execute(stmt)
        return res.scalars().all()

    async def assign_roles_to_user(
        self, *, user_id: int, role_ids: Iterable[int]
    ) -> None:
        # Obtener existentes
        existing = {
            link.role_id: link
            for link in (
                await self.db.execute(
                    select(UserRoleLink).where(UserRoleLink.user_id == user_id)
                )
            )
            .scalars()
            .all()
        }

        new_role_ids = set(role_ids)

        # Eliminar los que ya no están
        for rid, link in existing.items():
            if rid not in new_role_ids:
                await self.db.delete(link)

        # Añadir nuevos
        for rid in new_role_ids:
            if rid not in existing:
                self.db.add(UserRoleLink(user_id=user_id, role_id=rid))

        await self.db.commit()

    async def list_roles_by_user(self, *, user_id: int) -> List[Role]:
        stmt = (
            select(Role)
            .join(UserRoleLink, UserRoleLink.role_id == Role.id)
            .where(UserRoleLink.user_id == user_id)
        )
        res = await self.db.execute(stmt)
        return res.scalars().all()

    async def get_user_permission_codes(self, *, user_id: int) -> List[str]:
        # Obtener roles del usuario con permisos
        stmt = (
            select(RolePermission)
            .join(Role, RolePermission.role_id == Role.id)
            .join(UserRoleLink, UserRoleLink.role_id == Role.id)
            .where(UserRoleLink.user_id == user_id)
            .options(selectinload(RolePermission.permission))
        )
        res = await self.db.execute(stmt)
        role_perms = res.scalars().all()
        codes = [rp.permission.code for rp in role_perms if rp.permission]
        # Unicos y ordenados
        return sorted(list(set(codes)))

    async def user_has_permission(self, *, user_id: int, permission_code: str) -> bool:
        perm = await self.get_permission_by_code(permission_code)
        if not perm:
            return False
        stmt = (
            select(RolePermission)
            .join(UserRoleLink, RolePermission.role_id == UserRoleLink.role_id)
            .where(UserRoleLink.user_id == user_id)
            .where(RolePermission.permission_id == perm.id)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none() is not None
