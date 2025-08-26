# Configuração do Alembic para migrações automáticas
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
import os
import sys
from dotenv import load_dotenv

# Adicionar o diretório pai ao Python path para importar nossos modelos
sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

# Importar nossos modelos para que o Alembic os reconheça
from app.core.database import Base
from app.models.user import User  # Importante: importar todos os modelos

# Carregar variáveis de ambiente
load_dotenv()

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Usar nossa Base do SQLAlchemy com os metadados dos modelos
target_metadata = Base.metadata


# Função para obter URL do banco das variáveis de ambiente
def get_url():
    return os.getenv(
        "DATABASE_URL",
        "postgresql://agente_user:agente_password@localhost:5433/agente_investimentos",
    )


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.
    Gera SQL scripts sem conectar ao banco.
    Útil para revisar mudanças antes de aplicar.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,  # Detectar mudanças de tipo de coluna
        compare_server_default=True,  # Detectar mudanças em valores padrão
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.
    Conecta ao banco e aplica as migrações diretamente.
    Usado em produção e desenvolvimento.
    """
    # Sobrescrever URL do banco com variável de ambiente
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = get_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,  # Importante para detectar mudanças de tipos
            compare_server_default=True,
            render_as_batch=True,  # Necessário para algumas alterações
        )

        with context.begin_transaction():
            context.run_migrations()


# Determinar modo de execução
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
