from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field
from app.schemas.common import BaseSchema


class PermissionBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=200)
    name: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(None, max_length=500)
    tag: Optional[str] = None
    method: Optional[str] = None
    path: Optional[str] = None
    is_system: bool = False


class PermissionResponse(PermissionBase, BaseSchema):
    id: int
    created_at: datetime


class RoleBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=100)
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = Field(None, max_length=500)
    is_system: bool = False


class RoleCreate(RoleBase):
    company_id: Optional[int] = None


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    description: Optional[str] = Field(None, max_length=500)


class RoleResponse(RoleBase, BaseSchema):
    id: int
    company_id: Optional[int]
    created_at: datetime


class AssignPermissionsRequest(BaseModel):
    permission_codes: List[str] = Field(..., min_items=1)


class AssignRolesToUserRequest(BaseModel):
    role_ids: List[int] = Field(..., min_items=1)


class RoleLite(BaseSchema):
    id: int
    code: str
    name: str
    company_id: Optional[int] = None
    is_system: bool = False

