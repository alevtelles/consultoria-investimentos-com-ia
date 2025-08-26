# Aplicação principal FastAPI
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
import uvicorn
import os
from datetime import datetime
from dotenv import load_dotenv

# Importações locais
from app.core.database import get_database_session, create_tables
from app.models.user import User
from app.models.schemas import UserCreate, UserResponse, UserUpdate
from app.services.investment_agent import InvestmentAgentService
from app.api.endpoints.auth import router as auth_router
from app.api.deps.auth import get_current_active_user
from app.core.security import get_password_hash

# Carregar variáveis de ambiente
load_dotenv()

# Criar instância da aplicação FastAPI
app = FastAPI(
    title="Agente de Investimentos API",
    description="API para agente inteligente de recomendações de investimento",
    version="1.0.0",
    docs_url="/docs",  # Swagger UI em /docs
    redoc_url="/redoc",  # ReDoc em /redoc
)

# Configurar CORS (Cross-Origin Resource Sharing)
# Permite que o frontend acesse a API de domínios diferentes
environment = os.getenv("ENVIRONMENT", "development")
allowed_origins_str = os.getenv("ALLOWED_ORIGINS", "")

if environment == "development" or not allowed_origins_str:
    # Para desenvolvimento, permitir origens específicas comuns
    allowed_origins = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000", 
        "http://127.0.0.1:3001"
    ]
else:
    allowed_origins = allowed_origins_str.split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Incluir routers de autenticação
app.include_router(auth_router)


# Criar tabelas no banco (se não existirem)
@app.on_event("startup")
async def startup_event():
    """Executado quando a aplicação inicia"""
    print("🚀 Iniciando Agente de Investimentos API...")
    create_tables()
    print("✅ Tabelas do banco de dados verificadas/criadas")


# Endpoint raiz - verificação de saúde da API
@app.get("/", tags=["Health Check"])
async def root():
    """Endpoint para verificar se a API está funcionando"""
    return {
        "message": "Agente de Investimentos API está funcionando!",
        "status": "online",
        "version": "1.0.0",
    }


# Endpoint para verificar saúde do banco de dados
@app.get("/health", tags=["Health Check"])
async def health_check(db: Session = Depends(get_database_session)):
    """Verifica se a API e o banco estão funcionando"""
    try:
        # Testar conexão com banco
        db.execute(text("SELECT 1"))
        return {
            "api": "OK", 
            "database": "OK", 
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro no banco de dados: {str(e)}")


# CRUD Endpoints para Usuários


@app.post("/users/", response_model=UserResponse, tags=["Usuários"])
async def criar_usuario(
    user_data: UserCreate, 
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_database_session)
):
    """
    Criar novo usuário no sistema (ADMIN ONLY - Requer autenticação)
    
    NOTA: Para registro de usuários normais, use /auth/register

    - **nome**: Nome completo do usuário
    - **email**: Email único e válido
    - **password**: Senha do usuário
    - **renda_mensal**: Renda mensal em R$
    - **perfil_risco**: conservador, moderado ou arrojado
    """
    try:
        # Verificar se email já existe
        existing_user = db.query(User).filter(User.email == user_data.email).first()
        if existing_user:
            raise HTTPException(status_code=400, detail="Email já cadastrado")

        # Criar hash da senha
        senha_hash = get_password_hash(user_data.password)
        
        # Criar dados do usuário sem a senha
        user_dict = user_data.model_dump()
        user_dict.pop('password')  # Remove senha do dict
        user_dict['senha_hash'] = senha_hash  # Adiciona hash
        
        # Criar novo usuário
        db_user = User(**user_dict)
        db.add(db_user)
        db.commit()
        db.refresh(db_user)  # Atualiza com dados do banco (ID, timestamps)

        print(f"✅ Usuário criado por {current_user.nome}: {db_user.nome} ({db_user.email})")
        return db_user

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao criar usuário: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro interno do servidor")


@app.get("/users/{user_id}", response_model=UserResponse, tags=["Usuários"])
async def obter_usuario(
    user_id: int, 
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_database_session)
):
    """Obter usuário específico por ID (Requer autenticação)"""
    # Usuários só podem ver seus próprios dados ou se for admin (implementar depois)
    if current_user.id != user_id:
        raise HTTPException(
            status_code=403, 
            detail="Acesso negado: você só pode ver seus próprios dados"
        )
    
    user = db.query(User).filter(User.id == user_id, User.ativo == True).first()

    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    return user


@app.put("/users/{user_id}", response_model=UserResponse, tags=["Usuários"])
async def atualizar_usuario(
    user_id: int, 
    user_data: UserUpdate, 
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_database_session)
):
    """Atualizar dados de usuário existente (Requer autenticação)"""
    # Usuários só podem atualizar seus próprios dados
    if current_user.id != user_id:
        raise HTTPException(
            status_code=403, 
            detail="Acesso negado: você só pode atualizar seus próprios dados"
        )
    
    user = db.query(User).filter(User.id == user_id, User.ativo == True).first()

    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    try:
        # Atualizar apenas campos fornecidos
        update_data = user_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(user, field, value)

        db.commit()
        db.refresh(user)

        print(f"✅ Usuário atualizado por {current_user.nome}: {user.nome}")
        return user

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao atualizar usuário: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro interno do servidor")


@app.delete("/users/{user_id}", tags=["Usuários"])
async def deletar_usuario(
    user_id: int, 
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_database_session)
):
    """Deletar usuário (soft delete - marca como inativo) - Requer autenticação"""
    # Usuários só podem desativar suas próprias contas
    if current_user.id != user_id:
        raise HTTPException(
            status_code=403, 
            detail="Acesso negado: você só pode desativar sua própria conta"
        )
    
    user = db.query(User).filter(User.id == user_id, User.ativo == True).first()

    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    # Soft delete - não remove do banco, apenas marca como inativo
    user.ativo = False
    db.commit()

    print(f"✅ Usuário auto-desativado: {user.nome}")
    return {"message": "Sua conta foi desativada com sucesso"}


# Endpoint principal do Agente IA
@app.post("/agente/consulta", tags=["Agente IA"])
async def consultar_agente(
    mensagem: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_database_session)
):
    """
    Consultar o agente IA sobre investimentos (Requer autenticação)

    O agente analisará o perfil do usuário atual e fornecerá recomendações personalizadas
    """
    try:
        # Inicializar serviço do agente IA
        agent_service = InvestmentAgentService()

        # Processar consulta com o usuário atual
        resposta = await agent_service.processar_consulta(current_user, mensagem)

        return resposta

    except Exception as e:
        print(f"❌ Erro no agente IA para {current_user.nome}: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro no processamento da consulta")


# Executar aplicação se chamado diretamente
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # Recarrega automaticamente em mudanças (desenvolvimento)
        log_level="info",
    )
