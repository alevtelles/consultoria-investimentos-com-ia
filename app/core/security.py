# Utilitários de segurança - Hash de senhas e JWT
from datetime import datetime, timedelta, timezone
from typing import Optional, Union, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status
from .config import get_settings

settings = get_settings()

# Contexto para hash de senhas usando bcrypt
pwd_context = CryptContext(
    schemes=settings.pwd_context_schemes,
    deprecated=settings.pwd_context_deprecated
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifica se a senha em texto plano corresponde ao hash
    
    Args:
        plain_password: Senha em texto plano
        hashed_password: Hash da senha armazenada no banco
        
    Returns:
        bool: True se as senhas correspondem, False caso contrário
    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    Gera hash da senha usando bcrypt
    
    Args:
        password: Senha em texto plano
        
    Returns:
        str: Hash da senha para armazenar no banco
    """
    return pwd_context.hash(password)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Cria token JWT de acesso
    
    Args:
        data: Dados para incluir no token (user_id, email, etc.)
        expires_delta: Tempo de expiração customizado
        
    Returns:
        str: Token JWT codificado
    """
    to_encode = data.copy()
    
    # Definir tempo de expiração
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    
    to_encode.update({
        "exp": expire,
        "type": "access"
    })
    
    # Codificar token
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
    return encoded_jwt


def create_refresh_token(data: Dict[str, Any]) -> str:
    """
    Cria token JWT de refresh (vida mais longa)
    
    Args:
        data: Dados para incluir no token (user_id principalmente)
        
    Returns:
        str: Token JWT de refresh codificado
    """
    to_encode = data.copy()
    
    expire = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    to_encode.update({
        "exp": expire,
        "type": "refresh"
    })
    
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
    return encoded_jwt


def verify_token(token: str, token_type: str = "access") -> Dict[str, Any]:
    """
    Verifica e decodifica token JWT
    
    Args:
        token: Token JWT para verificar
        token_type: Tipo esperado do token ("access" ou "refresh")
        
    Returns:
        Dict: Payload do token decodificado
        
    Raises:
        HTTPException: Se o token é inválido ou expirado
    """
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        
        # Verificar se o token é do tipo correto
        if payload.get("type") != token_type:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token type mismatch. Expected {token_type}",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return payload
        
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e


def create_token_pair(user_id: int, user_email: str) -> Dict[str, str]:
    """
    Cria par de tokens (access e refresh) para um usuário
    
    Args:
        user_id: ID do usuário
        user_email: Email do usuário
        
    Returns:
        Dict com access_token e refresh_token
    """
    token_data = {
        "sub": str(user_id),  # "subject" - padrão JWT para identificar usuário
        "email": user_email
    }
    
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data={"sub": str(user_id)})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }