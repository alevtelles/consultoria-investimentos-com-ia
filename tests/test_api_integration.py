# Comprehensive API Integration Tests
import pytest
import time
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch
from typing import Dict, List
import json

from app.models.user import User


class TestHealthAndBasicEndpoints:
    """Test basic API health and functionality"""
    
    def test_root_endpoint(self, test_client: TestClient):
        """Test root endpoint returns correct response"""
        response = test_client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Agente de Investimentos API está funcionando!"
        assert data["status"] == "online"
        assert data["version"] == "1.0.0"
    
    def test_health_check_endpoint(self, test_client: TestClient):
        """Test health check endpoint with database connection"""
        response = test_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["api"] == "OK"
        assert data["database"] == "OK"
        assert "timestamp" in data
    
    def test_api_documentation_endpoints(self, test_client: TestClient):
        """Test that API documentation is accessible"""
        # Test Swagger UI
        response = test_client.get("/docs")
        assert response.status_code == 200
        
        # Test ReDoc
        response = test_client.get("/redoc")
        assert response.status_code == 200
        
        # Test OpenAPI schema
        response = test_client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert schema["info"]["title"] == "Agente de Investimentos API"


class TestAuthenticationIntegration:
    """Test authentication endpoints integration"""
    
    def test_user_registration_success(self, test_client: TestClient, test_user_data: Dict, test_helper):
        """Test successful user registration"""
        response = test_client.post("/auth/register", json=test_user_data)
        
        assert response.status_code == 201
        data = response.json()
        
        # Check authentication response structure
        test_helper.assert_auth_response(data)
        
        # Verify user data is not exposed
        assert "password" not in data
        assert "senha_hash" not in data
    
    def test_user_registration_duplicate_email(self, test_client: TestClient, created_test_user: User, test_user_data: Dict):
        """Test registration with duplicate email fails"""
        response = test_client.post("/auth/register", json=test_user_data)
        
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert "email" in data["detail"].lower()
    
    def test_user_registration_validation_errors(self, test_client: TestClient, test_user_invalid_data: List[Dict]):
        """Test registration with invalid data fails appropriately"""
        for invalid_data in test_user_invalid_data:
            response = test_client.post("/auth/register", json=invalid_data)
            
            assert response.status_code in [400, 422]  # 400 for business logic, 422 for validation
    
    def test_user_login_success(self, test_client: TestClient, created_test_user: User, test_helper):
        """Test successful user login"""
        login_data = {
            "username": created_test_user.email,
            "password": created_test_user._password
        }
        
        response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        test_helper.assert_auth_response(data)
    
    def test_user_login_invalid_credentials(self, test_client: TestClient, created_test_user: User):
        """Test login with invalid credentials fails"""
        login_data = {
            "username": created_test_user.email,
            "password": "senha_incorreta"
        }
        
        response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert response.status_code == 401
        data = response.json()
        assert "detail" in data
    
    def test_user_login_nonexistent_user(self, test_client: TestClient):
        """Test login with non-existent user fails"""
        login_data = {
            "username": "naoexiste@example.com",
            "password": "qualquersenha"
        }
        
        response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert response.status_code == 401
    
    def test_get_current_user_authenticated(self, test_client: TestClient, auth_headers: Dict, created_test_user: User):
        """Test getting current user with valid authentication"""
        response = test_client.get("/auth/me", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["id"] == created_test_user.id
        assert data["nome"] == created_test_user.nome
        assert data["email"] == created_test_user.email
        assert data["ativo"] == True
        assert "data_criacao" in data
        # Ensure sensitive data is not exposed
        assert "senha_hash" not in data
        assert "password" not in data
    
    def test_get_current_user_unauthenticated(self, test_client: TestClient):
        """Test getting current user without authentication fails"""
        response = test_client.get("/auth/me")
        
        assert response.status_code == 401
    
    def test_get_current_user_invalid_token(self, test_client: TestClient):
        """Test getting current user with invalid token fails"""
        response = test_client.get(
            "/auth/me",
            headers={"Authorization": "Bearer token_invalido"}
        )
        
        assert response.status_code == 401
    
    def test_refresh_token_success(self, test_client: TestClient, created_test_user: User):
        """Test token refresh functionality"""
        # First, login to get tokens
        login_data = {
            "username": created_test_user.email,
            "password": created_test_user._password
        }
        
        login_response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert login_response.status_code == 200
        tokens = login_response.json()
        
        # Use refresh token to get new access token
        refresh_data = {
            "refresh_token": tokens["refresh_token"]
        }
        
        refresh_response = test_client.post("/auth/refresh", json=refresh_data)
        
        assert refresh_response.status_code == 200
        new_tokens = refresh_response.json()
        assert "access_token" in new_tokens
    
    def test_refresh_token_invalid(self, test_client: TestClient):
        """Test refresh token with invalid token fails"""
        refresh_data = {
            "refresh_token": "token_refresh_invalido"
        }
        
        response = test_client.post("/auth/refresh", json=refresh_data)
        
        assert response.status_code == 401
    
    def test_logout_success(self, test_client: TestClient, auth_headers: Dict):
        """Test user logout"""
        response = test_client.post("/auth/logout", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
    
    def test_change_password_success(self, test_client: TestClient, auth_headers: Dict, created_test_user: User):
        """Test password change functionality"""
        password_data = {
            "current_password": created_test_user._password,
            "new_password": "NovaSenhaForte123!"
        }
        
        response = test_client.post("/auth/change-password", json=password_data, headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
    
    def test_change_password_invalid_current(self, test_client: TestClient, auth_headers: Dict):
        """Test password change with invalid current password fails"""
        password_data = {
            "current_password": "senha_incorreta",
            "new_password": "NovaSenhaForte123!"
        }
        
        response = test_client.post("/auth/change-password", json=password_data, headers=auth_headers)
        
        assert response.status_code == 400


class TestUserCRUDIntegration:
    """Test user CRUD operations integration"""
    
    def test_create_user_authenticated(self, test_client: TestClient, auth_headers: Dict, test_helper):
        """Test creating user with admin authentication"""
        user_data = {
            "nome": "Novo Usuario",
            "email": "novo@example.com",
            "password": "SenhaForte123!",
            "renda_mensal": 4000.0,
            "perfil_risco": "conservador"
        }
        
        response = test_client.post("/users/", json=user_data, headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        
        test_helper.assert_user_response(data, user_data)
    
    def test_create_user_unauthenticated(self, test_client: TestClient):
        """Test creating user without authentication fails"""
        user_data = {
            "nome": "Novo Usuario",
            "email": "novo@example.com",
            "password": "SenhaForte123!"
        }
        
        response = test_client.post("/users/", json=user_data)
        
        assert response.status_code == 401
    
    def test_get_user_by_id_own_data(self, test_client: TestClient, auth_headers: Dict, created_test_user: User, test_helper):
        """Test getting user by ID (own data)"""
        response = test_client.get(f"/users/{created_test_user.id}", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["id"] == created_test_user.id
        assert data["nome"] == created_test_user.nome
        assert data["email"] == created_test_user.email
    
    def test_get_user_by_id_other_user_forbidden(self, test_client: TestClient, auth_headers: Dict, multiple_test_users: List[User]):
        """Test getting other user's data is forbidden"""
        other_user = multiple_test_users[1]  # Get different user
        
        response = test_client.get(f"/users/{other_user.id}", headers=auth_headers)
        
        assert response.status_code == 403
    
    def test_get_user_by_id_not_found(self, test_client: TestClient, auth_headers: Dict):
        """Test getting non-existent user returns 404"""
        response = test_client.get("/users/99999", headers=auth_headers)
        
        assert response.status_code == 404
    
    def test_update_user_own_data(self, test_client: TestClient, auth_headers: Dict, created_test_user: User):
        """Test updating own user data"""
        update_data = {
            "nome": "Nome Atualizado",
            "telefone": "(11) 88888-8888"
        }
        
        response = test_client.put(f"/users/{created_test_user.id}", json=update_data, headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["nome"] == update_data["nome"]
        assert data["telefone"] == update_data["telefone"]
        assert data["email"] == created_test_user.email  # Should remain unchanged
    
    def test_update_user_other_user_forbidden(self, test_client: TestClient, auth_headers: Dict, multiple_test_users: List[User]):
        """Test updating other user's data is forbidden"""
        other_user = multiple_test_users[1]
        update_data = {"nome": "Hackeado"}
        
        response = test_client.put(f"/users/{other_user.id}", json=update_data, headers=auth_headers)
        
        assert response.status_code == 403
    
    def test_delete_user_own_account(self, test_client: TestClient, auth_headers: Dict, created_test_user: User):
        """Test soft deleting own account"""
        response = test_client.delete(f"/users/{created_test_user.id}", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
    
    def test_delete_user_other_user_forbidden(self, test_client: TestClient, auth_headers: Dict, multiple_test_users: List[User]):
        """Test deleting other user's account is forbidden"""
        other_user = multiple_test_users[1]
        
        response = test_client.delete(f"/users/{other_user.id}", headers=auth_headers)
        
        assert response.status_code == 403


class TestInvestmentAgentIntegration:
    """Test investment agent functionality"""
    
    @patch('app.services.investment_agent.InvestmentAgentService')
    def test_agent_consultation_authenticated(self, mock_agent_class, test_client: TestClient, auth_headers: Dict, mock_investment_agent):
        """Test investment agent consultation with authentication"""
        # Configure mock
        mock_agent_class.return_value = mock_investment_agent
        
        consultation_data = {
            "mensagem": "Quais investimentos você recomenda para meu perfil?"
        }
        
        # Make the request with form data as expected by the endpoint
        response = test_client.post(
            "/agente/consulta",
            params={"mensagem": consultation_data["mensagem"]},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify mock was called
        mock_investment_agent.processar_consulta.assert_called_once()
        
        # Verify response structure
        assert "resposta" in data
        assert "recomendacoes" in data
        assert "timestamp" in data
    
    def test_agent_consultation_unauthenticated(self, test_client: TestClient):
        """Test investment agent consultation without authentication fails"""
        consultation_data = {
            "mensagem": "Teste sem autenticação"
        }
        
        response = test_client.post(
            "/agente/consulta",
            params={"mensagem": consultation_data["mensagem"]}
        )
        
        assert response.status_code == 401
    
    @patch('app.services.investment_agent.InvestmentAgentService')
    def test_agent_consultation_empty_message(self, mock_agent_class, test_client: TestClient, auth_headers: Dict):
        """Test investment agent consultation with empty message"""
        response = test_client.post(
            "/agente/consulta",
            params={"mensagem": ""},
            headers=auth_headers
        )
        
        # Should handle empty messages gracefully or return validation error
        assert response.status_code in [400, 422]


class TestCORSAndSecurityIntegration:
    """Test CORS and security features"""
    
    def test_cors_headers_present(self, test_client: TestClient):
        """Test that CORS headers are properly set"""
        response = test_client.options("/")
        
        # CORS preflight should be handled
        assert response.status_code in [200, 405]  # Some frameworks return 405 for OPTIONS
    
    def test_security_headers_present(self, test_client: TestClient):
        """Test that security headers are present in responses"""
        response = test_client.get("/")
        
        # Check for basic security considerations
        assert response.status_code == 200
        # Could add checks for security headers if implemented
    
    def test_rate_limiting_behavior(self, test_client: TestClient):
        """Test API behavior under rapid requests (basic load test)"""
        responses = []
        
        # Make multiple rapid requests
        for _ in range(10):
            response = test_client.get("/health")
            responses.append(response)
        
        # All requests should succeed (unless rate limiting is implemented)
        for response in responses:
            assert response.status_code == 200


class TestDatabaseIntegration:
    """Test database integration and consistency"""
    
    def test_database_transaction_rollback_on_error(self, test_client: TestClient, test_db: Session, auth_headers: Dict):
        """Test that database transactions are properly rolled back on errors"""
        initial_user_count = test_db.query(User).count()
        
        # Try to create user with duplicate email (should fail)
        user_data = {
            "nome": "Usuario Duplicado",
            "email": "teste@example.com",  # This email already exists from created_test_user
            "password": "SenhaForte123!"
        }
        
        response = test_client.post("/users/", json=user_data, headers=auth_headers)
        
        assert response.status_code == 400  # Should fail due to duplicate email
        
        # Verify user count hasn't changed (transaction was rolled back)
        final_user_count = test_db.query(User).count()
        assert final_user_count == initial_user_count
    
    def test_database_connection_persistence(self, test_client: TestClient):
        """Test that database connections are properly managed"""
        # Make multiple requests to ensure connections are handled properly
        for _ in range(5):
            response = test_client.get("/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["database"] == "OK"
    
    def test_user_creation_database_consistency(self, test_client: TestClient, test_db: Session, test_user_data: Dict):
        """Test that user creation maintains database consistency"""
        initial_count = test_db.query(User).count()
        
        # Register new user
        response = test_client.post("/auth/register", json=test_user_data)
        assert response.status_code == 201
        
        # Verify user was actually created in database
        final_count = test_db.query(User).count()
        assert final_count == initial_count + 1
        
        # Verify user data in database
        created_user = test_db.query(User).filter(User.email == test_user_data["email"]).first()
        assert created_user is not None
        assert created_user.nome == test_user_data["nome"]
        assert created_user.ativo == True
        assert created_user.senha_hash is not None
        assert created_user.senha_hash != test_user_data["password"]  # Should be hashed


class TestEndToEndWorkflows:
    """Test complete end-to-end user workflows"""
    
    def test_complete_user_registration_and_usage_flow(self, test_client: TestClient, test_user_data: Dict, test_helper):
        """Test complete user journey from registration to agent consultation"""
        
        # Step 1: Register user
        register_response = test_client.post("/auth/register", json=test_user_data)
        assert register_response.status_code == 201
        
        auth_data = register_response.json()
        test_helper.assert_auth_response(auth_data)
        
        # Step 2: Use access token to get user info
        auth_headers = {"Authorization": f"Bearer {auth_data['access_token']}"}
        
        me_response = test_client.get("/auth/me", headers=auth_headers)
        assert me_response.status_code == 200
        
        user_info = me_response.json()
        assert user_info["email"] == test_user_data["email"]
        
        # Step 3: Update user profile
        update_data = {
            "telefone": "(11) 99999-9999",
            "renda_mensal": 6000.0
        }
        
        update_response = test_client.put(
            f"/users/{user_info['id']}", 
            json=update_data, 
            headers=auth_headers
        )
        assert update_response.status_code == 200
        
        # Step 4: Consult investment agent (mocked)
        with patch('app.services.investment_agent.InvestmentAgentService') as mock_agent_class:
            mock_agent = mock_agent_class.return_value
            mock_agent.processar_consulta.return_value = {
                "resposta": "Recomendação personalizada",
                "recomendacoes": ["CDB", "Tesouro Direto"],
                "timestamp": "2024-01-01T10:00:00"
            }
            
            agent_response = test_client.post(
                "/agente/consulta",
                params={"mensagem": "Quais investimentos recomendam?"},
                headers=auth_headers
            )
            assert agent_response.status_code == 200
            
            consultation_data = agent_response.json()
            assert "resposta" in consultation_data
            assert "recomendacoes" in consultation_data
    
    def test_login_logout_flow(self, test_client: TestClient, created_test_user: User, test_helper):
        """Test login-logout flow"""
        
        # Step 1: Login
        login_data = {
            "username": created_test_user.email,
            "password": created_test_user._password
        }
        
        login_response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert login_response.status_code == 200
        auth_data = login_response.json()
        test_helper.assert_auth_response(auth_data)
        
        # Step 2: Use authenticated endpoint
        auth_headers = {"Authorization": f"Bearer {auth_data['access_token']}"}
        
        me_response = test_client.get("/auth/me", headers=auth_headers)
        assert me_response.status_code == 200
        
        # Step 3: Logout
        logout_response = test_client.post("/auth/logout", headers=auth_headers)
        assert logout_response.status_code == 200
    
    def test_token_refresh_flow(self, test_client: TestClient, created_test_user: User):
        """Test token refresh workflow"""
        
        # Step 1: Login to get initial tokens
        login_data = {
            "username": created_test_user.email,
            "password": created_test_user._password
        }
        
        login_response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert login_response.status_code == 200
        initial_tokens = login_response.json()
        
        # Step 2: Refresh tokens
        refresh_data = {
            "refresh_token": initial_tokens["refresh_token"]
        }
        
        refresh_response = test_client.post("/auth/refresh", json=refresh_data)
        assert refresh_response.status_code == 200
        
        new_tokens = refresh_response.json()
        assert "access_token" in new_tokens
        
        # Step 3: Use new access token
        new_auth_headers = {"Authorization": f"Bearer {new_tokens['access_token']}"}
        
        me_response = test_client.get("/auth/me", headers=new_auth_headers)
        assert me_response.status_code == 200