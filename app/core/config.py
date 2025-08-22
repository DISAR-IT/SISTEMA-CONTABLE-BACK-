from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Configuración de la base de datos
    DATABASE_URL: str = "sqlite:///./contbill.db"
    
    # Configuración de JWT
    SECRET_KEY: str = "your-super-secret-key-change-this-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Configuración del servidor
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8002
    
    # Configuración de la aplicación
    APP_NAME: str = "ContBill API"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = "Sistema de facturación y contabilidad"
    API_V1_STR: str = "/api/v1"
    
    # Configuración de email (opcional)
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: Optional[int] = None
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    
    # Configuración de archivos
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE: int = 10485760  # 10MB

    # Firebase Admin SDK
    FIREBASE_BUCKET_NAME: Optional[str] = None
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    SECRET_CERT_KEY: Optional[str] = None
    
    class Config:
        env_file = ".env"


settings = Settings()
