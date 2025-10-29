from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    require_admin,
    get_company_context,
    get_rbac_service,
)
from app.models.user import User
from app.schemas.common import DataResponse, ListResponse
from app.schemas.rbac import (
    PermissionResponse,
    RoleCreate,
    RoleUpdate,
    RoleResponse,
    AssignPermissionsRequest,
    AssignRolesToUserRequest,
)
from app.services.rbac_service import RBACService


router = APIRouter()


@router.get("/permissions", response_model=ListResponse[PermissionResponse])
async def list_permissions(
    tag: Optional[str] = Query(None),
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    perms = await rbac.list_permissions(tag=tag)
    return ListResponse(data=[PermissionResponse.from_orm(p) for p in perms], total=len(perms), page=1, size=len(perms), pages=1)


@router.post("/permissions/sync", response_model=DataResponse[int])
async def sync_permissions_from_routes(
    request: Request,
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    """Escanea las rutas registradas y crea/actualiza permisos por cada ruta protegida."""
    created_or_updated = 0
    for route in request.app.routes:
        # Solo rutas de FastAPI/Starlette con métodos y path
        methods: List[str] = getattr(route, "methods", []) or []
        path: Optional[str] = getattr(route, "path", None)
        name: Optional[str] = getattr(route, "name", None)
        tags: List[str] = []
        if hasattr(route, "endpoint"):
            tags = getattr(getattr(route.endpoint, "__dict__", {}), "openapi_tags", []) or []
        if not path or not methods:
            continue
        # Evitar rutas públicas obvias
        if path.startswith("/api/v1/auth") or path in ("/", "/health"):
            continue
        tag = tags[0] if tags else None
        for method in methods:
            if method in {"HEAD", "OPTIONS"}:
                continue
            code = ":".join(filter(None, [tag or "api", method.upper(), path]))
            name_str = f"{(tag or 'api').capitalize()} {method.upper()} {path}"
            await rbac.upsert_permission(
                code=code,
                name=name_str,
                description=name or name_str,
                tag=tag,
                method=method,
                path=path,
                is_system=True,
            )
            created_or_updated += 1
    return DataResponse(data=created_or_updated, message="Permisos sincronizados")


@router.get("/roles", response_model=ListResponse[RoleResponse])
async def list_roles(
    company_id: int = Depends(get_company_context),
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    roles = await rbac.list_roles(company_id=company_id)
    return ListResponse(data=[RoleResponse.from_orm(r) for r in roles], total=len(roles), page=1, size=len(roles), pages=1)


@router.post("/roles", response_model=DataResponse[RoleResponse])
async def create_role(
    payload: RoleCreate,
    company_id: int = Depends(get_company_context),
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    try:
        role = await rbac.create_role(
            company_id=payload.company_id if payload.company_id is not None else company_id,
            code=payload.code,
            name=payload.name,
            description=payload.description,
            is_system=payload.is_system,
        )
        return DataResponse(data=RoleResponse.from_orm(role), message="Rol creado")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.put("/roles/{role_id}", response_model=DataResponse[RoleResponse])
async def update_role(
    role_id: int,
    payload: RoleUpdate,
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    try:
        role = await rbac.update_role(role_id, name=payload.name, description=payload.description)
        return DataResponse(data=RoleResponse.from_orm(role), message="Rol actualizado")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/roles/{role_id}", response_model=DataResponse[None])
async def delete_role(
    role_id: int,
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    try:
        await rbac.delete_role(role_id)
        return DataResponse(data=None, message="Rol eliminado")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/roles/{role_id}/permissions", response_model=DataResponse[RoleResponse])
async def assign_permissions(
    role_id: int,
    payload: AssignPermissionsRequest,
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    try:
        role = await rbac.assign_permissions_to_role(role_id=role_id, permission_codes=payload.permission_codes)
        return DataResponse(data=RoleResponse.from_orm(role), message="Permisos asignados al rol")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/roles/{role_id}/permissions", response_model=ListResponse[PermissionResponse])
async def list_role_permissions(
    role_id: int,
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    perms = await rbac.list_permissions_by_role(role_id=role_id)
    total = len(perms)
    return ListResponse(
        data=[PermissionResponse.from_orm(p) for p in perms],
        total=total,
        page=1,
        size=total,
        pages=1,
        message="Permisos del rol obtenidos",
    )

@router.post("/users/{user_id}/roles", response_model=DataResponse[None])
async def assign_roles_to_user(
    user_id: int,
    payload: AssignRolesToUserRequest,
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    try:
        await rbac.assign_roles_to_user(user_id=user_id, role_ids=payload.role_ids)
        return DataResponse(data=None, message="Roles asignados al usuario")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/users/{user_id}/roles", response_model=ListResponse[RoleResponse])
async def list_user_roles(
    user_id: int,
    rbac: RBACService = Depends(get_rbac_service),
    _: User = Depends(require_admin),
):
    roles = await rbac.list_roles_by_user(user_id=user_id)
    total = len(roles)
    return ListResponse(
        data=[RoleResponse.from_orm(r) for r in roles],
        total=total,
        page=1,
        size=total,
        pages=1,
        message="Roles del usuario obtenidos",
    )

