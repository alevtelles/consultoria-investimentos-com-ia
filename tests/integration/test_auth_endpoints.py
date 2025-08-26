# Integration tests for authentication endpoints
import pytest
import json
from fastapi.testclient import TestClient
from fastapi import status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from app.models.user import User
from app.core.security import get_password_hash, create_access_token, create_refresh_token
from tests.conftest import TestHelper


class TestAuthEndpointsIntegration:
    """Integration tests for authentication endpoints"""


class TestUserRegistration:
    """Test user registration endpoint /auth/register"""
    
    def test_register_user_success(self, test_client: TestClient, test_helper: TestHelper):
        """Test successful user registration"""
        # Arrange
        registration_data = {
            "nome": "Test User Registration",
            "email": "registration@example.com",
            "password": "SecurePass123!",
            "telefone": "(11) 99999-0001"
        }
        
        # Act
        response = test_client.post("/auth/register", json=registration_data)
        
        # Assert
        assert response.status_code == status.HTTP_201_CREATED
        response_data = response.json()
        
        test_helper.assert_auth_response(response_data)
        assert "user" in response_data
        
        user_data = response_data["user"]
        assert user_data["nome"] == registration_data["nome"]
        assert user_data["email"] == registration_data["email"]
        assert user_data["telefone"] == registration_data["telefone"]
        assert user_data["ativo"] is True
        assert "senha_hash" not in user_data
        assert "password" not in user_data
    
    def test_register_user_duplicate_email(self, test_client: TestClient, created_test_user: User):
        """Test registration with duplicate email"""
        # Arrange
        registration_data = {
            "nome": "Duplicate User",
            "email": created_test_user.email,  # Same email as existing user
            "password": "AnotherPass123!",
            "telefone": "(11) 99999-0002"
        }
        
        # Act
        response = test_client.post("/auth/register", json=registration_data)
        
        # Assert
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        response_data = response.json()
        assert "Email já está em uso" in response_data["detail"]
    
    def test_register_user_invalid_data(self, test_client: TestClient):
        """Test registration with various invalid data"""
        invalid_data_sets = [
            # Missing required fields
            {"nome": "", "email": "test@test.com", "password": "Pass123!"},
            {"nome": "Test", "email": "", "password": "Pass123!"},
            {"nome": "Test", "email": "test@test.com", "password": ""},
            
            # Invalid email format
            {"nome": "Test User", "email": "invalid-email", "password": "SecurePass123!"},
            {"nome": "Test User", "email": "@invalid.com", "password": "SecurePass123!"},
            {"nome": "Test User", "email": "test@", "password": "SecurePass123!"},
            
            # Weak password
            {"nome": "Test User", "email": "test@weak.com", "password": "123"},
            {"nome": "Test User", "email": "test@weak2.com", "password": "pass"},
            {"nome": "Test User", "email": "test@weak3.com", "password": "PASSWORD"},
        ]
        
        for invalid_data in invalid_data_sets:
            # Act
            response = test_client.post("/auth/register", json=invalid_data)
            
            # Assert
            assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_register_user_minimal_valid_data(self, test_client: TestClient, test_helper: TestHelper):
        """Test registration with minimal valid data"""
        # Arrange
        registration_data = {
            "nome": "Min User",
            "email": "minimal@example.com",
            "password": "MinPass123!"
        }
        
        # Act
        response = test_client.post("/auth/register", json=registration_data)
        
        # Assert
        assert response.status_code == status.HTTP_201_CREATED
        response_data = response.json()
        test_helper.assert_auth_response(response_data)
        
        user_data = response_data["user"]
        assert user_data["telefone"] is None


class TestUserLogin:
    """Test user login endpoint /auth/login"""
    
    def test_login_user_success(self, test_client: TestClient, created_test_user: User, test_helper: TestHelper):
        """Test successful user login"""
        # Arrange
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        
        # Act
        response = test_client.post("/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        
        test_helper.assert_auth_response(response_data)
        assert "user" in response_data
        
        user_data = response_data["user"]
        assert user_data["id"] == created_test_user.id
        assert user_data["email"] == created_test_user.email
        assert user_data["nome"] == created_test_user.nome
    
    def test_login_user_invalid_email(self, test_client: TestClient):
        """Test login with invalid email"""
        # Arrange
        login_data = {
            "email": "nonexistent@example.com",
            "password": "SomePassword123!"
        }
        
        # Act
        response = test_client.post("/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        response_data = response.json()
        assert "Email ou senha incorretos" in response_data["detail"]
    
    def test_login_user_invalid_password(self, test_client: TestClient, created_test_user: User):
        """Test login with invalid password"""
        # Arrange
        login_data = {
            "email": created_test_user.email,
            "password": "WrongPassword123!"
        }
        
        # Act
        response = test_client.post("/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        response_data = response.json()
        assert "Email ou senha incorretos" in response_data["detail"]
    
    def test_login_user_inactive_user(self, test_client: TestClient, test_db: Session):
        """Test login with inactive user"""
        # Arrange - Create inactive user
        inactive_user = User(
            nome="Inactive User",
            email="inactive@example.com",
            senha_hash=get_password_hash("InactivePass123!"),
            ativo=False
        )
        test_db.add(inactive_user)
        test_db.commit()
        
        login_data = {
            "email": inactive_user.email,
            "password": "InactivePass123!"
        }
        
        # Act
        response = test_client.post("/auth/login", json=login_data)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_login_user_missing_credentials(self, test_client: TestClient):
        """Test login with missing credentials"""
        invalid_data_sets = [
            {},
            {"email": "test@example.com"},
            {"password": "password123"},
            {"email": "", "password": "password123"},
            {"email": "test@example.com", "password": ""}
        ]
        
        for invalid_data in invalid_data_sets:
            # Act
            response = test_client.post("/auth/login", json=invalid_data)
            
            # Assert
            assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestTokenRefresh:
    """Test token refresh endpoint /auth/refresh"""
    
    def test_refresh_token_success(self, test_client: TestClient, created_test_user: User):
        """Test successful token refresh"""
        # Arrange - First login to get tokens
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        login_tokens = login_response.json()
        
        refresh_data = {
            "refresh_token": login_tokens["refresh_token"]
        }
        
        # Act
        response = test_client.post("/auth/refresh", json=refresh_data)
        
        # Assert
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        
        assert "access_token" in response_data
        assert "token_type" in response_data
        assert response_data["token_type"] == "bearer"
        
        # New access token should be different
        assert response_data["access_token"] != login_tokens["access_token"]
    
    def test_refresh_token_invalid_token(self, test_client: TestClient):
        """Test refresh with invalid token"""
        # Arrange
        refresh_data = {
            "refresh_token": "invalid.token.here"
        }
        
        # Act
        response = test_client.post("/auth/refresh", json=refresh_data)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_refresh_token_access_token_as_refresh(self, test_client: TestClient, created_test_user: User):
        """Test refresh using access token instead of refresh token"""
        # Arrange - Get access token
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        login_tokens = login_response.json()
        
        refresh_data = {
            "refresh_token": login_tokens["access_token"]  # Using access token instead
        }
        
        # Act
        response = test_client.post("/auth/refresh", json=refresh_data)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        response_data = response.json()
        assert "Token type mismatch" in response_data["detail"]
    
    def test_refresh_token_expired_token(self, test_client: TestClient, created_test_user: User):
        """Test refresh with expired token"""
        # Arrange - Create expired refresh token
        expired_refresh_token = create_refresh_token({
            "sub": str(created_test_user.id),
            "exp": datetime.utcnow() - timedelta(hours=1)  # Expired 1 hour ago
        })
        
        refresh_data = {
            "refresh_token": expired_refresh_token
        }
        
        # Act
        response = test_client.post("/auth/refresh", json=refresh_data)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestGetCurrentUser:
    """Test current user endpoint /auth/me"""
    
    def test_get_current_user_success(self, test_client: TestClient, created_test_user: User):
        """Test successful current user retrieval"""
        # Arrange - Get auth token
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        
        headers = {"Authorization": f"Bearer {token}"}
        
        # Act
        response = test_client.get("/auth/me", headers=headers)
        
        # Assert
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        
        assert response_data["id"] == created_test_user.id
        assert response_data["email"] == created_test_user.email
        assert response_data["nome"] == created_test_user.nome
        assert response_data["ativo"] is True
        assert "senha_hash" not in response_data
    
    def test_get_current_user_no_token(self, test_client: TestClient):
        """Test current user retrieval without token"""
        # Act
        response = test_client.get("/auth/me")
        
        # Assert
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_get_current_user_invalid_token(self, test_client: TestClient):
        """Test current user retrieval with invalid token"""
        # Arrange
        headers = {"Authorization": "Bearer invalid.token.here"}
        
        # Act
        response = test_client.get("/auth/me", headers=headers)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_get_current_user_expired_token(self, test_client: TestClient, created_test_user: User):
        """Test current user retrieval with expired token"""
        # Arrange - Create expired token
        expired_token = create_access_token(
            data={"sub": str(created_test_user.id), "email": created_test_user.email},
            expires_delta=timedelta(seconds=-1)
        )
        headers = {"Authorization": f"Bearer {expired_token}"}
        
        # Act
        response = test_client.get("/auth/me", headers=headers)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestChangePassword:
    """Test password change endpoint /auth/change-password"""
    
    def test_change_password_success(self, test_client: TestClient, created_test_user: User):
        """Test successful password change"""
        # Arrange - Get auth token
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        
        headers = {"Authorization": f"Bearer {token}"}
        password_data = {
            "current_password": created_test_user._password,
            "new_password": "NewSecurePass456!"
        }
        
        # Act
        response = test_client.post("/auth/change-password", json=password_data, headers=headers)
        
        # Assert
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert "Senha alterada com sucesso" in response_data["message"]
        
        # Verify old password no longer works
        old_login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        old_login_response = test_client.post("/auth/login", json=old_login_data)
        assert old_login_response.status_code == status.HTTP_401_UNAUTHORIZED
        
        # Verify new password works
        new_login_data = {
            "email": created_test_user.email,
            "password": "NewSecurePass456!"
        }
        new_login_response = test_client.post("/auth/login", json=new_login_data)
        assert new_login_response.status_code == status.HTTP_200_OK
    
    def test_change_password_wrong_current_password(self, test_client: TestClient, created_test_user: User):
        """Test password change with wrong current password"""
        # Arrange
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        
        headers = {"Authorization": f"Bearer {token}"}
        password_data = {
            "current_password": "WrongCurrentPassword123!",
            "new_password": "NewSecurePass456!"
        }
        
        # Act
        response = test_client.post("/auth/change-password", json=password_data, headers=headers)
        
        # Assert
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        response_data = response.json()
        assert "Senha atual incorreta" in response_data["detail"]
    
    def test_change_password_no_token(self, test_client: TestClient):
        """Test password change without authentication token"""
        # Arrange
        password_data = {
            "current_password": "CurrentPass123!",
            "new_password": "NewSecurePass456!"
        }
        
        # Act
        response = test_client.post("/auth/change-password", json=password_data)
        
        # Assert
        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestLogout:
    """Test logout endpoint /auth/logout"""
    
    def test_logout_success(self, test_client: TestClient, created_test_user: User):
        """Test successful logout"""
        # Arrange - Get auth token
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        
        headers = {"Authorization": f"Bearer {token}"}
        
        # Act
        response = test_client.post("/auth/logout", headers=headers)
        
        # Assert
        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert "Logout realizado com sucesso" in response_data["message"]
        assert created_test_user.nome in response_data["message"]
    
    def test_logout_no_token(self, test_client: TestClient):
        """Test logout without authentication token"""
        # Act
        response = test_client.post("/auth/logout")
        
        # Assert
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    def test_logout_invalid_token(self, test_client: TestClient):
        """Test logout with invalid token"""
        # Arrange
        headers = {"Authorization": "Bearer invalid.token.here"}
        
        # Act
        response = test_client.post("/auth/logout", headers=headers)
        
        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestAuthEndpointsFlowIntegration:
    """Test complete authentication flow scenarios"""
    
    def test_complete_auth_flow(self, test_client: TestClient, test_helper: TestHelper):
        """Test complete authentication flow: register -> login -> protected route -> change password -> logout"""
        # Step 1: Register new user
        registration_data = {
            "nome": "Flow Test User",
            "email": "flowtest@example.com",
            "password": "FlowTestPass123!",
            "telefone": "(11) 88888-8888"
        }
        
        register_response = test_client.post("/auth/register", json=registration_data)
        assert register_response.status_code == status.HTTP_201_CREATED
        register_data = register_response.json()
        test_helper.assert_auth_response(register_data)
        
        # Step 2: Use the automatic login from registration to access protected route
        token = register_data["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        me_response = test_client.get("/auth/me", headers=headers)
        assert me_response.status_code == status.HTTP_200_OK
        
        # Step 3: Change password
        password_change_data = {
            "current_password": registration_data["password"],
            "new_password": "NewFlowPass456!"
        }
        
        change_response = test_client.post("/auth/change-password", json=password_change_data, headers=headers)
        assert change_response.status_code == status.HTTP_200_OK
        
        # Step 4: Verify old password doesn't work
        old_login_data = {
            "email": registration_data["email"],
            "password": registration_data["password"]
        }
        old_login_response = test_client.post("/auth/login", json=old_login_data)
        assert old_login_response.status_code == status.HTTP_401_UNAUTHORIZED
        
        # Step 5: Login with new password
        new_login_data = {
            "email": registration_data["email"],
            "password": "NewFlowPass456!"
        }
        new_login_response = test_client.post("/auth/login", json=new_login_data)
        assert new_login_response.status_code == status.HTTP_200_OK
        
        new_token = new_login_response.json()["access_token"]
        new_headers = {"Authorization": f"Bearer {new_token}"}
        
        # Step 6: Logout
        logout_response = test_client.post("/auth/logout", headers=new_headers)
        assert logout_response.status_code == status.HTTP_200_OK
    
    def test_token_refresh_flow(self, test_client: TestClient, created_test_user: User):
        """Test token refresh flow"""
        # Step 1: Login to get initial tokens
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        assert login_response.status_code == status.HTTP_200_OK
        
        initial_tokens = login_response.json()
        initial_access_token = initial_tokens["access_token"]
        refresh_token = initial_tokens["refresh_token"]
        
        # Step 2: Use initial access token to access protected route
        headers = {"Authorization": f"Bearer {initial_access_token}"}
        me_response = test_client.get("/auth/me", headers=headers)
        assert me_response.status_code == status.HTTP_200_OK
        
        # Step 3: Refresh the access token
        refresh_data = {"refresh_token": refresh_token}
        refresh_response = test_client.post("/auth/refresh", json=refresh_data)
        assert refresh_response.status_code == status.HTTP_200_OK
        
        new_access_token = refresh_response.json()["access_token"]
        
        # Step 4: Use new access token
        new_headers = {"Authorization": f"Bearer {new_access_token}"}
        me_response2 = test_client.get("/auth/me", headers=new_headers)
        assert me_response2.status_code == status.HTTP_200_OK
        
        # Verify tokens are different
        assert new_access_token != initial_access_token
    
    def test_multiple_concurrent_users(self, test_client: TestClient, multiple_test_users: list):
        """Test multiple users can authenticate simultaneously"""
        tokens = []
        
        # Login all users
        for i, user in enumerate(multiple_test_users):
            login_data = {
                "email": user.email,
                "password": f"SenhaForte123!{i+1}"
            }
            login_response = test_client.post("/auth/login", json=login_data)
            assert login_response.status_code == status.HTTP_200_OK
            
            token = login_response.json()["access_token"]
            tokens.append(token)
        
        # Verify all users can access protected routes with their tokens
        for i, token in enumerate(tokens):
            headers = {"Authorization": f"Bearer {token}"}
            me_response = test_client.get("/auth/me", headers=headers)
            assert me_response.status_code == status.HTTP_200_OK
            
            user_data = me_response.json()
            assert user_data["email"] == multiple_test_users[i].email
        
        # Verify tokens are unique
        assert len(set(tokens)) == len(tokens)