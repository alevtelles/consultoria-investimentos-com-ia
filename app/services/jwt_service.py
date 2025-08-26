# Serviço JWT - abstração para operações com tokens
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
from ..core.security import (
    create_access_token,
    create_refresh_token,
    verify_token,
    create_token_pair
)


class JWTService:
    """
    Serviço centralizado para operações com JWT
    Abstrai as operações de token para uso em serviços
    """
    
    @staticmethod
    def create_user_tokens(user_id: int, user_email: str) -> Dict[str, str]:
        """
        Cria par de tokens para um usuário
        
        Args:
            user_id: ID do usuário
            user_email: Email do usuário
            
        Returns:
            Dict com access_token e refresh_token
        """
        return create_token_pair(user_id, user_email)
    
    @staticmethod
    def create_access_token_only(
        user_id: int, 
        user_email: str, 
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """
        Cria apenas access token
        
        Args:
            user_id: ID do usuário
            user_email: Email do usuário
            expires_delta: Tempo de expiração customizado
            
        Returns:
            str: Access token
        """
        token_data = {
            "sub": str(user_id),
            "email": user_email
        }
        return create_access_token(data=token_data, expires_delta=expires_delta)
    
    @staticmethod
    def verify_access_token(token: str) -> Dict[str, Any]:
        """
        Verifica access token
        
        Args:
            token: Token a ser verificado
            
        Returns:
            Dict: Payload do token
        """
        return verify_token(token, token_type="access")
    
    @staticmethod
    def verify_refresh_token(token: str) -> Dict[str, Any]:
        """
        Verifica refresh token
        
        Args:
            token: Token a ser verificado
            
        Returns:
            Dict: Payload do token
        """
        return verify_token(token, token_type="refresh")
    
    @staticmethod
    def extract_user_id_from_token(token_payload: Dict[str, Any]) -> int:
        """
        Extrai user_id do payload do token
        
        Args:
            token_payload: Payload decodificado do token
            
        Returns:
            int: ID do usuário
        """
        return int(token_payload.get("sub"))
    
    @staticmethod
    def extract_user_email_from_token(token_payload: Dict[str, Any]) -> str:
        """
        Extrai email do payload do token
        
        Args:
            token_payload: Payload decodificado do token
            
        Returns:
            str: Email do usuário
        """
        return token_payload.get("email")
    
    @staticmethod
    def is_token_expired(token_payload: Dict[str, Any]) -> bool:
        """
        Verifica se token está expirado
        
        Args:
            token_payload: Payload decodificado do token
            
        Returns:
            bool: True se expirado
        """
        exp_timestamp = token_payload.get("exp")
        if not exp_timestamp:
            return True
        
        exp_datetime = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        return datetime.now(timezone.utc) > exp_datetime