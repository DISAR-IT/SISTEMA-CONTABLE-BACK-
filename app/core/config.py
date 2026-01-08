from pydantic import Field, AliasChoices
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
    )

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
    APP_URL: Optional[str] = Field(default=None, validation_alias=AliasChoices("APP_URL", "app_url"))
    
    # Configuración de email (opcional)
    # Soporta SMTP_* y también variables estilo Mailtrap/fastapi-mail: email_host/email_port/email_host_user/email_host_password
    SMTP_HOST: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("SMTP_HOST", "EMAIL_HOST", "email_host"),
    )
    SMTP_PORT: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("SMTP_PORT", "EMAIL_PORT", "email_port"),
    )
    SMTP_USER: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("SMTP_USER", "EMAIL_HOST_USER", "email_host_user"),
    )
    SMTP_PASSWORD: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("SMTP_PASSWORD", "EMAIL_HOST_PASSWORD", "email_host_password"),
    )
    SMTP_FROM: Optional[str] = None
    SMTP_FROM_NAME: Optional[str] = None
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 30
    
    # Configuración de archivos
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE: int = 10485760  # 10MB

    # Firebase Admin SDK
    FIREBASE_BUCKET_NAME: Optional[str] = None
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    SECRET_CERT_KEY: Optional[str] = None
    
settings = Settings()
