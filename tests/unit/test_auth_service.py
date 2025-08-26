# Unit tests for authentication service
import pytest
from unittest.mock import Mock, patch
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.services.auth_service import AuthService
from app.models.user import User
from app.models.auth_schemas import UserLogin, UserRegister
from app.core.security import get_password_hash, verify_password


class TestAuthService:
    """Test authentication service functionality"""
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session"""
        return Mock(spec=Session)
    
    @pytest.fixture
    def auth_service(self, mock_db_session):
        """Create AuthService instance with mocked database"""
        return AuthService(mock_db_session)
    
    @pytest.fixture
    def sample_user(self):
        """Sample user for testing"""
        user = User(
            id=1,
            nome="Test User",
            email="test@example.com",
            senha_hash=get_password_hash("password123"),
            telefone="(11) 99999-9999",
            ativo=True
        )
        return user


class TestAuthenticateUser:
    """Test user authentication method"""
    
    def test_authenticate_user_success(self, auth_service, mock_db_session, sample_user):
        """Test successful user authentication"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        
        # Act
        result = auth_service.authenticate_user("test@example.com", "password123")
        
        # Assert
        assert result == sample_user
        mock_db_session.query.assert_called_once_with(User)
    
    def test_authenticate_user_not_found(self, auth_service, mock_db_session):
        """Test authentication with user not found"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        # Act
        result = auth_service.authenticate_user("nonexistent@example.com", "password123")
        
        # Assert
        assert result is None
    
    def test_authenticate_user_inactive(self, auth_service, mock_db_session, sample_user):
        """Test authentication with inactive user"""
        # Arrange
        sample_user.ativo = False
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        # Act
        result = auth_service.authenticate_user("test@example.com", "password123")
        
        # Assert
        assert result is None
    
    def test_authenticate_user_wrong_password(self, auth_service, mock_db_session, sample_user):
        """Test authentication with wrong password"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        
        # Act
        result = auth_service.authenticate_user("test@example.com", "wrongpassword")
        
        # Assert
        assert result is None


class TestRegisterUser:
    """Test user registration method"""
    
    def test_register_user_success(self, auth_service, mock_db_session):
        """Test successful user registration"""
        # Arrange
        user_data = UserRegister(
            nome="New User",
            email="newuser@example.com",
            password="SecurePass123!",
            telefone="(11) 88888-8888"
        )
        
        # Mock user doesn't exist
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        # Mock successful user creation
        created_user = User(
            id=1,
            nome=user_data.nome,
            email=user_data.email,
            telefone=user_data.telefone,
            ativo=True
        )
        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock(side_effect=lambda user: setattr(user, 'id', 1))
        
        # Act
        with patch('app.services.auth_service.get_password_hash') as mock_hash:
            mock_hash.return_value = "hashed_password"
            result = auth_service.register_user(user_data)
        
        # Assert
        assert result.nome == user_data.nome
        assert result.email == user_data.email
        assert result.telefone == user_data.telefone
        assert result.ativo is True
        mock_db_session.add.assert_called_once()
        mock_db_session.commit.assert_called_once()
    
    def test_register_user_email_exists(self, auth_service, mock_db_session, sample_user):
        """Test registration with existing email"""
        # Arrange
        user_data = UserRegister(
            nome="Another User",
            email="test@example.com",  # Same as sample_user
            password="NewPassword123!",
            telefone="(11) 77777-7777"
        )
        
        # Mock existing user found
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            auth_service.register_user(user_data)
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        assert "Email já está em uso" in str(exc_info.value.detail)
    
    def test_register_user_database_error(self, auth_service, mock_db_session):
        """Test registration with database error"""
        # Arrange
        user_data = UserRegister(
            nome="Error User",
            email="error@example.com",
            password="ErrorPass123!",
            telefone="(11) 66666-6666"
        )
        
        # Mock no existing user
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        # Mock database error
        mock_db_session.add = Mock()
        mock_db_session.commit = Mock(side_effect=Exception("Database error"))
        mock_db_session.rollback = Mock()
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            auth_service.register_user(user_data)
        
        assert exc_info.value.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        mock_db_session.rollback.assert_called_once()


class TestLoginUser:
    """Test user login method"""
    
    def test_login_user_success(self, auth_service, mock_db_session, sample_user):
        """Test successful user login"""
        # Arrange
        login_data = UserLogin(email="test@example.com", password="password123")
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        
        # Act
        with patch('app.services.auth_service.create_token_pair') as mock_create_tokens:
            mock_create_tokens.return_value = {
                "access_token": "mock_access_token",
                "refresh_token": "mock_refresh_token",
                "token_type": "bearer"
            }
            result = auth_service.login_user(login_data)
        
        # Assert
        assert "access_token" in result
        assert "refresh_token" in result
        assert "token_type" in result
        assert "expires_in" in result
        assert "user" in result
        assert result["user"].id == sample_user.id
        assert result["user"].email == sample_user.email
        mock_create_tokens.assert_called_once_with(sample_user.id, sample_user.email)
    
    def test_login_user_invalid_credentials(self, auth_service, mock_db_session):
        """Test login with invalid credentials"""
        # Arrange
        login_data = UserLogin(email="test@example.com", password="wrongpassword")
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            auth_service.login_user(login_data)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Email ou senha incorretos" in str(exc_info.value.detail)


class TestRefreshAccessToken:
    """Test refresh access token method"""
    
    def test_refresh_access_token_success(self, auth_service, mock_db_session, sample_user):
        """Test successful token refresh"""
        # Arrange
        refresh_token = "valid_refresh_token"
        mock_payload = {"sub": "1"}
        
        # Mock successful token verification and user lookup
        with patch('app.services.auth_service.verify_token') as mock_verify:
            mock_verify.return_value = mock_payload
            mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
            
            with patch('app.core.security.create_access_token') as mock_create_access:
                mock_create_access.return_value = "new_access_token"
                
                # Act
                result = auth_service.refresh_access_token(refresh_token)
        
        # Assert
        assert result["access_token"] == "new_access_token"
        assert result["token_type"] == "bearer"
        mock_verify.assert_called_once_with(refresh_token, token_type="refresh")
    
    def test_refresh_access_token_user_not_found(self, auth_service, mock_db_session):
        """Test token refresh with user not found"""
        # Arrange
        refresh_token = "valid_refresh_token"
        mock_payload = {"sub": "999"}
        
        # Mock token verification but user not found
        with patch('app.services.auth_service.verify_token') as mock_verify:
            mock_verify.return_value = mock_payload
            mock_db_session.query.return_value.filter.return_value.first.return_value = None
            
            # Act & Assert
            with pytest.raises(HTTPException) as exc_info:
                auth_service.refresh_access_token(refresh_token)
            
            assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
            assert "Usuário não encontrado ou inativo" in str(exc_info.value.detail)


class TestGetUserById:
    """Test get user by ID method"""
    
    def test_get_user_by_id_success(self, auth_service, mock_db_session, sample_user):
        """Test successful user retrieval by ID"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        
        # Act
        result = auth_service.get_user_by_id(1)
        
        # Assert
        assert result == sample_user
    
    def test_get_user_by_id_not_found(self, auth_service, mock_db_session):
        """Test user retrieval with ID not found"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        # Act
        result = auth_service.get_user_by_id(999)
        
        # Assert
        assert result is None


class TestChangePassword:
    """Test password change method"""
    
    def test_change_password_success(self, auth_service, mock_db_session, sample_user):
        """Test successful password change"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        mock_db_session.commit = Mock()
        
        # Act
        with patch('app.services.auth_service.get_password_hash') as mock_hash:
            mock_hash.return_value = "new_hashed_password"
            result = auth_service.change_password(1, "password123", "newpassword456")
        
        # Assert
        assert result is True
        assert sample_user.senha_hash == "new_hashed_password"
        mock_db_session.commit.assert_called_once()
    
    def test_change_password_user_not_found(self, auth_service, mock_db_session):
        """Test password change with user not found"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            auth_service.change_password(999, "oldpass", "newpass")
        
        assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND
        assert "Usuário não encontrado" in str(exc_info.value.detail)
    
    def test_change_password_current_password_incorrect(self, auth_service, mock_db_session, sample_user):
        """Test password change with incorrect current password"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            auth_service.change_password(1, "wrongcurrentpass", "newpass")
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        assert "Senha atual incorreta" in str(exc_info.value.detail)
    
    def test_change_password_database_error(self, auth_service, mock_db_session, sample_user):
        """Test password change with database error"""
        # Arrange
        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_user
        mock_db_session.commit = Mock(side_effect=Exception("Database error"))
        mock_db_session.rollback = Mock()
        
        # Act & Assert
        with patch('app.services.auth_service.get_password_hash'):
            with pytest.raises(HTTPException) as exc_info:
                auth_service.change_password(1, "password123", "newpassword456")
        
        assert exc_info.value.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        mock_db_session.rollback.assert_called_once()


class TestAuthServiceIntegration:
    """Test integration scenarios"""
    
    def test_full_user_registration_and_login_flow(self, auth_service, mock_db_session):
        """Test complete user registration followed by login"""
        # Arrange
        register_data = UserRegister(
            nome="Integration User",
            email="integration@example.com",
            password="IntegrationPass123!",
            telefone="(11) 55555-5555"
        )
        
        created_user = User(
            id=1,
            nome=register_data.nome,
            email=register_data.email,
            telefone=register_data.telefone,
            senha_hash=get_password_hash(register_data.password),
            ativo=True
        )
        
        # Mock registration flow
        mock_db_session.query.return_value.filter.return_value.first.return_value = None  # No existing user
        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock(side_effect=lambda user: setattr(user, 'id', 1))
        
        # Act - Register user
        with patch('app.services.auth_service.get_password_hash') as mock_hash:
            mock_hash.return_value = created_user.senha_hash
            registered_user = auth_service.register_user(register_data)
        
        # Setup for login
        mock_db_session.query.return_value.filter.return_value.first.return_value = created_user
        login_data = UserLogin(email=register_data.email, password=register_data.password)
        
        # Act - Login user
        with patch('app.services.auth_service.create_token_pair') as mock_create_tokens:
            mock_create_tokens.return_value = {
                "access_token": "test_access_token",
                "refresh_token": "test_refresh_token",
                "token_type": "bearer"
            }
            login_result = auth_service.login_user(login_data)
        
        # Assert
        assert registered_user.email == register_data.email
        assert "access_token" in login_result
        assert login_result["user"].email == register_data.email