# Configuração do banco de dados usando SQLAlchemy
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import os
from dotenv import load_dotenv

# Carregar variáveis de ambiente do arquivo .env
load_dotenv()

# Obter configurações do banco de dados das variáveis de ambiente
DATABASE_URL = os.getenv("DATABASE_URL")
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", 5))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", 10))
DB_POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", 30))
DB_POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", 3600))
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# Criar engine do SQLAlchemy com pool de conexões otimizado
engine = create_engine(
    DATABASE_URL,
    echo=DEBUG,  # Log das queries SQL apenas em desenvolvimento
    pool_pre_ping=True,  # Verificar conexões antes de usar
    pool_recycle=DB_POOL_RECYCLE,  # Reconectar após X segundos
    pool_size=DB_POOL_SIZE,  # Número base de conexões no pool
    max_overflow=DB_MAX_OVERFLOW,  # Conexões extras permitidas
    pool_timeout=DB_POOL_TIMEOUT,  # Timeout para obter conexão
    # Configurações específicas do PostgreSQL
    connect_args={
        "options": "-c timezone=UTC",  # Usar UTC por padrão
    }
)

# Criar session factory
# autocommit=False: transações manuais (mais controle)
# autoflush=False: não enviar automaticamente para DB
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class para todos os modelos
Base = declarative_base()


def get_database_session():
    """
    Dependency para obter sessão do banco de dados
    Usado pelo FastAPI para injeção de dependência
    """
    db = SessionLocal()
    try:
        yield db  # Fornece a sessão
    except Exception as e:
        db.rollback()  # Desfaz mudanças em caso de erro
        raise e
    finally:
        db.close()  # Sempre fecha a conexão


def create_tables():
    """
    Criar todas as tabelas definidas nos modelos
    Usado principalmente para desenvolvimento/testes
    """
    Base.metadata.create_all(bind=engine)
