# Configurações de segurança e JWT
from pydantic_settings import BaseSettings, SettingsConfigDict
import os
from typing import List


class Settings(BaseSettings):
    """
    Configurações da aplicação usando Pydantic Settings
    Carrega automaticamente de variáveis de ambiente e arquivo .env
    """
    
    # Configurações da aplicação
    app_name: str = "Agente de Investimentos API"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # Configurações do banco de dados
    database_url: str = os.getenv("DATABASE_URL", "")
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_pool_recycle: int = 3600
    
    # Configurações de JWT
    secret_key: str = os.getenv("SECRET_KEY", "")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    
    # Configurações de CORS
    allowed_origins: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    
    # Configurações de hash de senha
    pwd_context_schemes: List[str] = ["bcrypt"]
    pwd_context_deprecated: str = "auto"
    
    # OpenAI API Key (para o agente IA)
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="forbid"  # Explicitly forbid extra fields for better validation
    )


# Instância global das configurações
settings = Settings()


def get_settings() -> Settings:
    """
    Dependency para obter configurações
    Permite mockar em testes facilmente
    """
    return settings