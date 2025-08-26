# Endpoints de autenticação
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.database import get_database_session
from ...models.auth_schemas import (
    UserLogin, 
    UserRegister, 
    TokenResponse,
    RefreshTokenRequest,
    ChangePasswordRequest,
    UserAuthResponse
)
from ...services.auth_service import AuthService
from ...api.deps.auth import get_current_active_user
from ...models.user import User

# Criar router para endpoints de autenticação
router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_database_session)
) -> TokenResponse:
    """
    Registrar novo usuário no sistema
    
    - **nome**: Nome completo (mínimo 2 caracteres)
    - **email**: Email válido e único
    - **password**: Senha forte (mín. 6 chars, maiúscula, minúscula, número)
    - **telefone**: Telefone opcional
    
    Retorna tokens de acesso e refresh para login automático
    """
    auth_service = AuthService(db)
    
    # Registrar usuário
    user = auth_service.register_user(user_data)
    
    # Fazer login automático após registro
    login_data = UserLogin(email=user.email, password=user_data.password)
    token_data = auth_service.login_user(login_data)
    
    return TokenResponse(**token_data)


@router.post("/login", response_model=TokenResponse)
async def login_user(
    login_data: UserLogin,
    db: Session = Depends(get_database_session)
) -> TokenResponse:
    """
    Fazer login no sistema
    
    - **email**: Email cadastrado
    - **password**: Senha do usuário
    
    Retorna tokens de acesso e refresh
    """
    auth_service = AuthService(db)
    token_data = auth_service.login_user(login_data)
    
    return TokenResponse(**token_data)


@router.post("/refresh", response_model=dict)
async def refresh_access_token(
    refresh_data: RefreshTokenRequest,
    db: Session = Depends(get_database_session)
) -> dict:
    """
    Renovar access token usando refresh token
    
    - **refresh_token**: Token de refresh válido
    
    Retorna novo access token
    """
    auth_service = AuthService(db)
    return auth_service.refresh_access_token(refresh_data.refresh_token)


@router.get("/me", response_model=UserAuthResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
) -> UserAuthResponse:
    """
    Obter informações do usuário atual
    
    Requer autenticação válida
    """
    return UserAuthResponse(
        id=current_user.id,
        nome=current_user.nome,
        email=current_user.email,
        telefone=current_user.telefone,
        ativo=current_user.ativo,
        data_criacao=current_user.data_criacao
    )


@router.post("/change-password")
async def change_password(
    password_data: ChangePasswordRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_database_session)
) -> dict:
    """
    Alterar senha do usuário atual
    
    - **current_password**: Senha atual
    - **new_password**: Nova senha forte
    
    Requer autenticação válida
    """
    auth_service = AuthService(db)
    
    success = auth_service.change_password(
        user_id=current_user.id,
        current_password=password_data.current_password,
        new_password=password_data.new_password
    )
    
    if success:
        return {"message": "Senha alterada com sucesso"}
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao alterar senha"
        )


@router.post("/logout")
async def logout_user(
    current_user: User = Depends(get_current_active_user)
) -> dict:
    """
    Logout do usuário
    
    Por enquanto apenas confirma que o token é válido
    Em implementação futura, poderia invalidar tokens
    """
    # TODO: Implementar blacklist de tokens para logout real
    # Por enquanto apenas validamos que o usuário está autenticado
    
    return {
        "message": f"Logout realizado com sucesso para {current_user.nome}",
        "detail": "Token ainda válido até expiração natural"
    }