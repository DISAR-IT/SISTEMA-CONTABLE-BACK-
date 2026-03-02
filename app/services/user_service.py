from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException, ConflictException
from app.core.security import get_password_hash, verify_password
from app.services.email_service import EmailService
import asyncio
import logging
import secrets
import string
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserUpdate, UserPasswordUpdate
from app.schemas.common import PaginationParams

logger = logging.getLogger(__name__)


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_by_id(
        self, user_id: int, company_id: Optional[int] = None
    ) -> Optional[User]:
        """Obtener usuario por ID, opcionalmente filtrando por empresa"""
        query = select(User).where(User.id == user_id)
        if company_id is not None:
            query = query.where(User.company_id == company_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_user_by_email(
        self, email: str, company_id: Optional[int] = None
    ) -> Optional[User]:
        """Obtener usuario por email"""
        query = select(User).where(User.email == email)
        if company_id is not None:
            query = query.where(User.company_id == company_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_user_by_username(
        self, username: str, company_id: Optional[int] = None
    ) -> Optional[User]:
        """Obtener usuario por username"""
        query = select(User).where(User.username == username)
        if company_id is not None:
            query = query.where(User.company_id == company_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_users(
        self,
        pagination: PaginationParams,
        company_id: Optional[int] = None,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None,
    ) -> tuple[List[User], int]:
        """Obtener lista de usuarios con paginación"""
        query = select(User)

        # Aplicar filtros
        if company_id is not None:
            query = query.where(User.company_id == company_id)
        if role:
            query = query.where(User.role == role)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        if pagination.search:
            search_term = f"%{pagination.search}%"
            query = query.where(
                (User.email.ilike(search_term))
                | (User.username.ilike(search_term))
                | (User.full_name.ilike(search_term))
            )

        # Contar total
        count_query = select(User.id).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = len(total_result.fetchall())

        # Aplicar paginación
        query = query.offset((pagination.page - 1) * pagination.size).limit(
            pagination.size
        )

        result = await self.db.execute(query)
        users = result.scalars().all()

        return users, total

    async def create_user(self, user_data: UserCreate, company_id: int) -> User:
        """Crear nuevo usuario perteneciente a una empresa"""
        # Verificar email único dentro de la empresa
        existing_email = await self.get_user_by_email(user_data.email, company_id)
        if existing_email:
            raise ConflictException("El email ya está registrado en esta empresa")

        # Verificar username único dentro de la empresa
        existing_username = await self.get_user_by_username(
            user_data.username, company_id
        )
        if existing_username:
            raise ConflictException(
                "El nombre de usuario ya está en uso en esta empresa"
            )

        # Generar contraseña aleatoria numérica de 6 dígitos
        alphabet = string.digits
        random_password = "".join(secrets.choice(alphabet) for _ in range(6))
        hashed_password = get_password_hash(random_password)
        user = User(
            company_id=company_id,
            email=user_data.email,
            username=user_data.username,
            full_name=user_data.full_name,
            hashed_password=hashed_password,
            role=user_data.role,
        )

        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)

        # Enviar email con credenciales (si SMTP está configurado en .env)
        try:
            email_service = EmailService()
            if not email_service.is_configured():
                logger.info(
                    "SMTP no configurado; no se envió correo de credenciales al usuario %s",
                    user.email,
                )
            else:
                # No bloquear la creación del usuario por el envío de correo
                task = asyncio.create_task(
                    email_service.send_user_credentials_email(
                        to_email=user.email,
                        username=user.username,
                        password=random_password,
                        full_name=user.full_name,
                    )
                )

                def _log_task_result(t: asyncio.Task) -> None:
                    try:
                        ok = t.result()
                        logger.info(
                            "Resultado envío credenciales a %s: %s", user.email, ok
                        )
                    except Exception:
                        logger.exception(
                            "Excepción enviando credenciales a %s", user.email
                        )

                task.add_done_callback(_log_task_result)
        except Exception:
            # No bloqueamos la creación del usuario si el correo falla
            logger.exception(
                "Falló el envío de correo de credenciales para el usuario %s",
                user.email,
            )

        return user

    async def update_user(
        self, user_id: int, user_data: UserUpdate, company_id: int
    ) -> User:
        """Actualizar usuario de una empresa"""
        user = await self.get_user_by_id(user_id, company_id)
        if not user:
            raise NotFoundException("Usuario no encontrado")

        # Verificar email único dentro de la empresa si se está actualizando
        if user_data.email and user_data.email != user.email:
            existing_email = await self.get_user_by_email(user_data.email, company_id)
            if existing_email:
                raise ConflictException("El email ya está registrado en esta empresa")

        # Verificar username único dentro de la empresa si se está actualizando
        if user_data.username and user_data.username != user.username:
            existing_username = await self.get_user_by_username(
                user_data.username, company_id
            )
            if existing_username:
                raise ConflictException(
                    "El nombre de usuario ya está en uso en esta empresa"
                )

        # Actualizar campos (no permitir cambiar company_id)
        update_data = user_data.dict(exclude_unset=True)
        if "company_id" in update_data:
            del update_data["company_id"]
        if update_data:
            await self.db.execute(
                update(User)
                .where(User.id == user_id, User.company_id == company_id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(user)

        return user

    async def update_password(
        self, user_id: int, password_data: UserPasswordUpdate
    ) -> bool:
        """Actualizar contraseña de usuario"""
        user = await self.get_user_by_id(user_id)
        if not user:
            raise NotFoundException("Usuario no encontrado")

        # Verificar contraseña actual
        if not verify_password(password_data.current_password, user.hashed_password):
            raise ConflictException("Contraseña actual incorrecta")

        # Actualizar contraseña
        new_hashed_password = get_password_hash(password_data.new_password)
        await self.db.execute(
            update(User)
            .where(User.id == user_id)
            .values(hashed_password=new_hashed_password, is_verified=True)
        )
        await self.db.commit()

        return True

    async def delete_user(self, user_id: int, company_id: int) -> bool:
        """Eliminar usuario permanentemente dentro de la empresa"""
        user = await self.get_user_by_id(user_id, company_id)
        if not user:
            raise NotFoundException("Usuario no encontrado")

        # Eliminar usuario permanentemente
        await self.db.execute(
            delete(User).where(User.id == user_id, User.company_id == company_id)
        )
        await self.db.commit()

        return True

    async def deactivate_user(self, user_id: int, company_id: int) -> User:
        """Desactivar usuario dentro de la empresa"""
        user = await self.get_user_by_id(user_id, company_id)
        if not user:
            raise NotFoundException("Usuario no encontrado")

        await self.db.execute(
            update(User)
            .where(User.id == user_id, User.company_id == company_id)
            .values(is_active=False)
        )
        await self.db.commit()
        await self.db.refresh(user)

        return user

    async def activate_user(self, user_id: int, company_id: int) -> User:
        """Activar usuario dentro de la empresa"""
        user = await self.get_user_by_id(user_id, company_id)
        if not user:
            raise NotFoundException("Usuario no encontrado")

        await self.db.execute(
            update(User)
            .where(User.id == user_id, User.company_id == company_id)
            .values(is_active=True)
        )
        await self.db.commit()
        await self.db.refresh(user)

        return user
