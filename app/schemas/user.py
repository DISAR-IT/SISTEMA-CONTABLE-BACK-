from pydantic import BaseModel, EmailStr, Field, validator, model_validator
from typing import Optional, List
from datetime import datetime
from app.models.user import UserRole
from app.schemas.common import BaseSchema, TimestampMixin, IDMixin
from app.schemas.rbac import RoleLite


class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=100)
    role: UserRole = UserRole.USUARIO


class UserCreate(UserBase):
    pass


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class UserPasswordUpdate(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=100)
    
    @validator('new_password')
    def validate_new_password(cls, v):
        if len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v


class UserLogin(BaseModel):
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    password: str
    
    @model_validator(mode='after')
    def validate_identifier(self):
        """Al menos uno de email o username debe estar presente"""
        if not self.email and not self.username:
            raise ValueError('Debe proporcionar email o nombre de usuario')
        return self


class UserResponse(UserBase, IDMixin, TimestampMixin, BaseSchema):
    company_id: int
    is_active: bool
    is_verified: bool
    last_login: Optional[datetime] = None


class UserToken(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenData(BaseModel):
    user_id: Optional[int] = None
    company_id: Optional[int] = None
    email: Optional[str] = None
    role: Optional[UserRole] = None


class EmissionPointLite(BaseModel):
    id: int
    code: str
    name: str


class CompanyLite(BaseModel):
    id: int
    name: str
    emission_points: List[EmissionPointLite]


class UserSummary(BaseModel):
    id: int
    email: EmailStr
    username: str
    full_name: str
    company_id: int
    is_active: bool
    is_verified: bool


class UserSummary(BaseModel):
    id: int
    email: EmailStr
    username: str
    full_name: str
    company_id: int
    is_active: bool
    is_verified: bool


class UserPermissionsResponse(BaseModel):
    role: UserRole
    rbac_roles: List[RoleLite] = []
    rbac_permission_codes: List[str] = []


class LoginExtendedResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary
    companies: List[CompanyLite]
