from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.exceptions import NotFoundException, ConflictException
from app.models.company_config import CompanyConfig
from app.schemas.company_config import CompanyConfigCreate, CompanyConfigUpdate


class CompanyConfigService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_company_config(self) -> Optional[CompanyConfig]:
        """Obtener configuración de empresa"""
        result = await self.db.execute(
            select(CompanyConfig).where(CompanyConfig.is_active == True)
        )
        return result.scalar_one_or_none()
    
    async def create_company_config(self, config_data: CompanyConfigCreate) -> CompanyConfig:
        """Crear configuración de empresa"""
        # Verificar si ya existe una configuración activa
        existing_config = await self.get_company_config()
        if existing_config:
            raise ConflictException("Ya existe una configuración de empresa activa")
        
        # Crear configuración
        config = CompanyConfig(**config_data.dict())
        
        self.db.add(config)
        await self.db.commit()
        await self.db.refresh(config)
        
        return config
    
    async def update_company_config(self, config_data: CompanyConfigUpdate) -> CompanyConfig:
        """Actualizar configuración de empresa"""
        config = await self.get_company_config()
        if not config:
            raise NotFoundException("No se encontró configuración de empresa")
        
        # Actualizar campos
        update_data = config_data.dict(exclude_unset=True)
        if update_data:
            await self.db.execute(
                update(CompanyConfig)
                .where(CompanyConfig.id == config.id)
                .values(**update_data)
            )
            await self.db.commit()
            await self.db.refresh(config)
        
        return config
    
    async def get_next_invoice_sequence(self) -> int:
        """Obtener siguiente número de secuencia para facturas"""
        config = await self.get_company_config()
        if not config:
            raise NotFoundException("No se encontró configuración de empresa")
        
        # Incrementar secuencia
        next_sequence = config.invoice_sequence + 1
        
        await self.db.execute(
            update(CompanyConfig)
            .where(CompanyConfig.id == config.id)
            .values(invoice_sequence=next_sequence)
        )
        await self.db.commit()
        
        return next_sequence
