# Dependências de autenticação para FastAPI
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional

from ...core.database import get_database_session
from ...core.security import verify_token
from ...models.user import User
from ...services.auth_service import AuthService

# Esquema de segurança para extrair token Bearer do header Authorization
security = HTTPBearer(auto_error=False)


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_database_session)
) -> Optional[User]:
    """
    Dependência para obter usuário atual (opcional)
    Não gera erro se token não fornecido
    
    Args:
        credentials: Credenciais do header Authorization
        db: Sessão do banco de dados
        
    Returns:
        User: Usuário atual ou None se não autenticado
    """
    if not credentials:
        return None
    
    try:
        # Verificar e decodificar token
        payload = verify_token(credentials.credentials, token_type="access")
        user_id = int(payload.get("sub"))
        
        # Buscar usuário no banco
        auth_service = AuthService(db)
        user = auth_service.get_user_by_id(user_id)
        
        return user
        
    except Exception:
        return None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_database_session)
) -> User:
    """
    Dependência para obter usuário atual (obrigatório)
    Gera erro 401 se token não fornecido ou inválido
    
    Args:
        credentials: Credenciais do header Authorization
        db: Sessão do banco de dados
        
    Returns:
        User: Usuário atual autenticado
        
    Raises:
        HTTPException: Se token não fornecido ou inválido
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de acesso não fornecido",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        # Verificar e decodificar token
        payload = verify_token(credentials.credentials, token_type="access")
        user_id = int(payload.get("sub"))
        
        # Buscar usuário no banco
        auth_service = AuthService(db)
        user = auth_service.get_user_by_id(user_id)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Usuário não encontrado ou inativo",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return user
        
    except HTTPException:
        # Re-raise HTTPException já formatada
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de acesso inválido",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Dependência para obter usuário atual ativo
    Verifica se usuário está ativo no sistema
    
    Args:
        current_user: Usuário obtido pela dependência get_current_user
        
    Returns:
        User: Usuário atual ativo
        
    Raises:
        HTTPException: Se usuário inativo
    """
    if not current_user.ativo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta de usuário inativa"
        )
    
    return current_user


def require_roles(*allowed_roles: str):
    """
    Factory para criar dependência de autorização por roles
    (Preparado para implementação futura de sistema de roles)
    
    Args:
        *allowed_roles: Roles permitidas para acessar o endpoint
        
    Returns:
        Dependência que verifica roles do usuário
    """
    async def role_checker(
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        # TODO: Implementar sistema de roles
        # Por enquanto, todos os usuários ativos têm acesso
        return current_user
    
    return role_checker