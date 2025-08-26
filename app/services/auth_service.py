# Serviço de autenticação - lógica de negócio
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from typing import Optional, Dict, Any

from ..models.user import User
from ..models.auth_schemas import UserLogin, UserRegister, UserAuthResponse
from ..core.security import (
    verify_password, 
    get_password_hash, 
    create_token_pair,
    verify_token
)


class AuthService:
    """
    Serviço responsável por toda lógica de autenticação
    Separa a lógica de negócio dos endpoints
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """
        Autentica usuário por email e senha
        
        Args:
            email: Email do usuário
            password: Senha em texto plano
            
        Returns:
            User: Objeto usuário se autenticação bem-sucedida, None caso contrário
        """
        user = self.db.query(User).filter(
            User.email == email,
            User.ativo == True
        ).first()
        
        if not user:
            return None
        
        if not verify_password(password, user.senha_hash):
            return None
            
        return user
    
    def register_user(self, user_data: UserRegister) -> User:
        """
        Registra novo usuário no sistema
        
        Args:
            user_data: Dados do usuário para registro
            
        Returns:
            User: Usuário criado
            
        Raises:
            HTTPException: Se email já existe ou erro na criação
        """
        # Verificar se email já existe
        existing_user = self.db.query(User).filter(User.email == user_data.email).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email já está em uso"
            )
        
        try:
            # Criar hash da senha
            senha_hash = get_password_hash(user_data.password)
            
            # Criar usuário
            db_user = User(
                nome=user_data.nome,
                email=user_data.email,
                senha_hash=senha_hash,
                telefone=user_data.telefone,
                ativo=True
            )
            
            self.db.add(db_user)
            self.db.commit()
            self.db.refresh(db_user)
            
            return db_user
            
        except Exception as e:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro interno ao criar usuário"
            ) from e
    
    def login_user(self, login_data: UserLogin) -> Dict[str, Any]:
        """
        Realiza login do usuário
        
        Args:
            login_data: Dados de login (email e senha)
            
        Returns:
            Dict: Tokens e dados do usuário
            
        Raises:
            HTTPException: Se credenciais inválidas
        """
        user = self.authenticate_user(login_data.email, login_data.password)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email ou senha incorretos"
            )
        
        # Criar tokens
        tokens = create_token_pair(user.id, user.email)
        
        # Preparar resposta
        user_response = UserAuthResponse(
            id=user.id,
            nome=user.nome,
            email=user.email,
            telefone=user.telefone,
            ativo=user.ativo,
            data_criacao=user.data_criacao
        )
        
        return {
            "access_token": tokens["access_token"],
            "refresh_token": tokens["refresh_token"],
            "token_type": tokens["token_type"],
            "expires_in": 30 * 60,  # 30 minutos em segundos
            "user": user_response
        }
    
    def refresh_access_token(self, refresh_token: str) -> Dict[str, str]:
        """
        Gera novo access token usando refresh token
        
        Args:
            refresh_token: Token de refresh válido
            
        Returns:
            Dict: Novo access token
            
        Raises:
            HTTPException: Se refresh token inválido
        """
        # Verificar refresh token
        payload = verify_token(refresh_token, token_type="refresh")
        user_id = int(payload.get("sub"))
        
        # Verificar se usuário ainda existe e está ativo
        user = self.db.query(User).filter(
            User.id == user_id,
            User.ativo == True
        ).first()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Usuário não encontrado ou inativo"
            )
        
        # Criar novo access token
        from ..core.security import create_access_token
        new_access_token = create_access_token(
            data={"sub": str(user.id), "email": user.email}
        )
        
        return {
            "access_token": new_access_token,
            "token_type": "bearer"
        }
    
    def get_user_by_id(self, user_id: int) -> Optional[User]:
        """
        Obtém usuário por ID
        
        Args:
            user_id: ID do usuário
            
        Returns:
            User: Usuário encontrado ou None
        """
        return self.db.query(User).filter(
            User.id == user_id,
            User.ativo == True
        ).first()
    
    def change_password(self, user_id: int, current_password: str, new_password: str) -> bool:
        """
        Altera senha do usuário
        
        Args:
            user_id: ID do usuário
            current_password: Senha atual
            new_password: Nova senha
            
        Returns:
            bool: True se senha alterada com sucesso
            
        Raises:
            HTTPException: Se usuário não encontrado ou senha atual incorreta
        """
        user = self.get_user_by_id(user_id)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuário não encontrado"
            )
        
        # Verificar senha atual
        if not verify_password(current_password, user.senha_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Senha atual incorreta"
            )
        
        try:
            # Atualizar senha
            user.senha_hash = get_password_hash(new_password)
            self.db.commit()
            return True
            
        except Exception as e:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao alterar senha"
            ) from e