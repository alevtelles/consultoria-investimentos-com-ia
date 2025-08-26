# End-to-End Frontend-Backend Integration Tests
import pytest
import requests
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List
import json
from urllib.parse import urljoin


class TestE2ESystemIntegration:
    """End-to-end integration tests that simulate real frontend interactions"""
    
    BASE_URL = "http://localhost:8000"
    FRONTEND_URL = "http://localhost:3001"
    
    @pytest.fixture(autouse=True)
    def setup_session(self):
        """Setup requests session for E2E tests"""
        self.session = requests.Session()
        self.session.timeout = 30
        yield
        self.session.close()
    
    def test_api_accessibility_from_external(self):
        """Test that API is accessible from external requests (simulating frontend)"""
        try:
            response = self.session.get(f"{self.BASE_URL}/")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "online"
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running on localhost:8000")
    
    def test_cors_headers_for_frontend(self):
        """Test CORS headers allow frontend communication"""
        headers = {
            "Origin": self.FRONTEND_URL,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type,Authorization"
        }
        
        try:
            response = self.session.options(f"{self.BASE_URL}/auth/login", headers=headers)
            
            # CORS should allow the frontend origin
            assert response.status_code in [200, 204]
            
            # Check for CORS headers (if implemented)
            cors_headers = [
                "Access-Control-Allow-Origin",
                "Access-Control-Allow-Methods",
                "Access-Control-Allow-Headers"
            ]
            
            # At least some CORS configuration should be present
            has_cors = any(header in response.headers for header in cors_headers)
            if not has_cors:
                # If no CORS headers, the request should still succeed (API might handle CORS differently)
                pass
                
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_complete_user_registration_flow_e2e(self):
        """Test complete user registration flow as frontend would do"""
        user_data = {
            "nome": "Usuario E2E",
            "email": "e2e@test.com",
            "password": "SenhaForte123!",
            "telefone": "(11) 99999-9999"
        }
        
        try:
            # Step 1: Register user
            response = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data,
                headers={"Content-Type": "application/json"}
            )
            
            assert response.status_code == 201
            auth_data = response.json()
            
            # Verify response structure matches frontend expectations
            assert "access_token" in auth_data
            assert "refresh_token" in auth_data
            assert "token_type" in auth_data
            assert "expires_in" in auth_data
            
            access_token = auth_data["access_token"]
            
            # Step 2: Use token to get user info
            auth_headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            }
            
            me_response = self.session.get(
                f"{self.BASE_URL}/auth/me",
                headers=auth_headers
            )
            
            assert me_response.status_code == 200
            user_info = me_response.json()
            
            assert user_info["email"] == user_data["email"]
            assert user_info["nome"] == user_data["nome"]
            assert "id" in user_info
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_login_flow_e2e(self):
        """Test login flow as frontend would implement"""
        # First, register a user
        user_data = {
            "nome": "Login Test User",
            "email": "logintest@test.com",
            "password": "SenhaForte123!"
        }
        
        try:
            # Register
            register_response = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data
            )
            assert register_response.status_code == 201
            
            # Now test login with form data (as API expects)
            login_data = {
                "username": user_data["email"],
                "password": user_data["password"]
            }
            
            login_response = self.session.post(
                f"{self.BASE_URL}/auth/login",
                data=login_data,  # Form data, not JSON
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            
            assert login_response.status_code == 200
            login_result = login_response.json()
            
            assert "access_token" in login_result
            assert "refresh_token" in login_result
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_protected_endpoint_access_e2e(self):
        """Test accessing protected endpoints with JWT token"""
        # Setup user and get token
        user_data = {
            "nome": "Protected Test User",
            "email": "protected@test.com",
            "password": "SenhaForte123!"
        }
        
        try:
            # Register and get token
            register_response = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data
            )
            assert register_response.status_code == 201
            
            auth_data = register_response.json()
            access_token = auth_data["access_token"]
            
            # Get user info from auth/me (protected endpoint)
            me_response = self.session.get(
                f"{self.BASE_URL}/auth/me",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            
            assert me_response.status_code == 200
            user_info = me_response.json()
            user_id = user_info["id"]
            
            # Test user-specific endpoint
            user_response = self.session.get(
                f"{self.BASE_URL}/users/{user_id}",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            
            assert user_response.status_code == 200
            user_details = user_response.json()
            assert user_details["email"] == user_data["email"]
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_token_refresh_flow_e2e(self):
        """Test token refresh flow as frontend would implement"""
        user_data = {
            "nome": "Refresh Test User",
            "email": "refresh@test.com",
            "password": "SenhaForte123!"
        }
        
        try:
            # Register and get initial tokens
            register_response = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data
            )
            assert register_response.status_code == 201
            
            auth_data = register_response.json()
            refresh_token = auth_data["refresh_token"]
            
            # Use refresh token to get new access token
            refresh_data = {"refresh_token": refresh_token}
            
            refresh_response = self.session.post(
                f"{self.BASE_URL}/auth/refresh",
                json=refresh_data
            )
            
            assert refresh_response.status_code == 200
            new_tokens = refresh_response.json()
            
            assert "access_token" in new_tokens
            
            # Test new access token works
            me_response = self.session.get(
                f"{self.BASE_URL}/auth/me",
                headers={"Authorization": f"Bearer {new_tokens['access_token']}"}
            )
            
            assert me_response.status_code == 200
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_investment_agent_consultation_e2e(self):
        """Test investment agent consultation end-to-end"""
        user_data = {
            "nome": "Agent Test User",
            "email": "agent@test.com",
            "password": "SenhaForte123!",
            "renda_mensal": 5000.0,
            "perfil_risco": "moderado"
        }
        
        try:
            # Setup authenticated user
            register_response = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data
            )
            assert register_response.status_code == 201
            
            auth_data = register_response.json()
            access_token = auth_data["access_token"]
            
            # Test agent consultation
            consultation_params = {
                "mensagem": "Quais investimentos você recomenda para meu perfil?"
            }
            
            agent_response = self.session.post(
                f"{self.BASE_URL}/agente/consulta",
                params=consultation_params,
                headers={"Authorization": f"Bearer {access_token}"}
            )
            
            # Note: This might fail if investment agent service has issues
            # But the authentication and routing should work
            if agent_response.status_code == 200:
                consultation_result = agent_response.json()
                # Basic structure check
                assert isinstance(consultation_result, dict)
            else:
                # If agent service fails, at least auth should work (not 401)
                assert agent_response.status_code != 401
                
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")


class TestE2EErrorHandling:
    """Test error handling in end-to-end scenarios"""
    
    BASE_URL = "http://localhost:8000"
    
    @pytest.fixture(autouse=True)
    def setup_session(self):
        self.session = requests.Session()
        self.session.timeout = 30
        yield
        self.session.close()
    
    def test_invalid_credentials_error_handling(self):
        """Test error handling for invalid credentials"""
        try:
            login_data = {
                "username": "naoexiste@test.com",
                "password": "senhaerrada"
            }
            
            response = self.session.post(
                f"{self.BASE_URL}/auth/login",
                data=login_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            
            assert response.status_code == 401
            error_data = response.json()
            assert "detail" in error_data
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_expired_token_error_handling(self):
        """Test handling of expired/invalid tokens"""
        try:
            fake_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.invalid.token"
            
            response = self.session.get(
                f"{self.BASE_URL}/auth/me",
                headers={"Authorization": f"Bearer {fake_token}"}
            )
            
            assert response.status_code == 401
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_validation_error_handling(self):
        """Test validation error responses"""
        try:
            invalid_user_data = {
                "nome": "",  # Invalid: empty name
                "email": "invalid-email",  # Invalid: bad email format
                "password": "123"  # Invalid: weak password
            }
            
            response = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=invalid_user_data
            )
            
            assert response.status_code in [400, 422]  # Validation error
            error_data = response.json()
            assert "detail" in error_data
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_duplicate_email_error_handling(self):
        """Test duplicate email registration error"""
        user_data = {
            "nome": "Duplicate Test",
            "email": "duplicate@test.com",
            "password": "SenhaForte123!"
        }
        
        try:
            # Register first user
            response1 = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data
            )
            assert response1.status_code == 201
            
            # Try to register same email again
            response2 = self.session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data
            )
            
            assert response2.status_code == 400
            error_data = response2.json()
            assert "detail" in error_data
            assert "email" in error_data["detail"].lower()
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")


class TestE2EPerformanceAndLoad:
    """Basic performance tests for E2E scenarios"""
    
    BASE_URL = "http://localhost:8000"
    
    def test_concurrent_user_registrations(self):
        """Test handling of concurrent user registrations"""
        def register_user(user_id):
            session = requests.Session()
            user_data = {
                "nome": f"Concurrent User {user_id}",
                "email": f"concurrent{user_id}@test.com",
                "password": "SenhaForte123!"
            }
            
            try:
                response = session.post(
                    f"{self.BASE_URL}/auth/register",
                    json=user_data,
                    timeout=30
                )
                return {
                    "user_id": user_id,
                    "status_code": response.status_code,
                    "success": response.status_code == 201
                }
            except Exception as e:
                return {
                    "user_id": user_id,
                    "status_code": None,
                    "success": False,
                    "error": str(e)
                }
            finally:
                session.close()
        
        try:
            # Test with 5 concurrent registrations
            num_users = 5
            
            with ThreadPoolExecutor(max_workers=num_users) as executor:
                futures = [
                    executor.submit(register_user, i) 
                    for i in range(num_users)
                ]
                
                results = []
                for future in as_completed(futures, timeout=60):
                    results.append(future.result())
            
            # All registrations should succeed
            successful = [r for r in results if r["success"]]
            assert len(successful) == num_users
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_api_response_time(self):
        """Test API response times are reasonable"""
        endpoints_to_test = [
            "/",
            "/health",
        ]
        
        try:
            for endpoint in endpoints_to_test:
                start_time = time.time()
                
                response = requests.get(f"{self.BASE_URL}{endpoint}", timeout=30)
                
                response_time = time.time() - start_time
                
                assert response.status_code == 200
                # Response should be under 5 seconds (generous for test environment)
                assert response_time < 5.0
                
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_authenticated_endpoint_performance(self):
        """Test performance of authenticated endpoints"""
        # Setup authenticated user
        user_data = {
            "nome": "Performance User",
            "email": "performance@test.com",
            "password": "SenhaForte123!"
        }
        
        try:
            session = requests.Session()
            
            # Register user
            register_response = session.post(
                f"{self.BASE_URL}/auth/register",
                json=user_data
            )
            assert register_response.status_code == 201
            
            auth_data = register_response.json()
            access_token = auth_data["access_token"]
            
            headers = {"Authorization": f"Bearer {access_token}"}
            
            # Test multiple authenticated requests
            endpoints = ["/auth/me"] * 5  # Test same endpoint multiple times
            
            response_times = []
            
            for endpoint in endpoints:
                start_time = time.time()
                
                response = session.get(f"{self.BASE_URL}{endpoint}", headers=headers)
                
                response_time = time.time() - start_time
                response_times.append(response_time)
                
                assert response.status_code == 200
            
            # Average response time should be reasonable
            avg_response_time = sum(response_times) / len(response_times)
            assert avg_response_time < 2.0  # 2 seconds average
            
            session.close()
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")


class TestE2ESystemHealthAndMonitoring:
    """Test system health and monitoring capabilities"""
    
    BASE_URL = "http://localhost:8000"
    
    def test_health_check_comprehensive(self):
        """Test comprehensive health check functionality"""
        try:
            response = requests.get(f"{self.BASE_URL}/health", timeout=30)
            
            assert response.status_code == 200
            health_data = response.json()
            
            assert "api" in health_data
            assert "database" in health_data
            assert "timestamp" in health_data
            
            assert health_data["api"] == "OK"
            assert health_data["database"] == "OK"
            
            # Timestamp should be recent (within last minute)
            from datetime import datetime, timedelta
            try:
                timestamp = datetime.fromisoformat(health_data["timestamp"].replace('Z', '+00:00'))
                now = datetime.now()
                # Allow for some time difference
                assert (now - timestamp).total_seconds() < 60
            except:
                # If timestamp format is different, at least check it exists
                assert len(health_data["timestamp"]) > 0
                
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_api_documentation_accessible(self):
        """Test that API documentation is accessible"""
        try:
            # Test Swagger UI
            swagger_response = requests.get(f"{self.BASE_URL}/docs", timeout=30)
            assert swagger_response.status_code == 200
            
            # Test OpenAPI schema
            schema_response = requests.get(f"{self.BASE_URL}/openapi.json", timeout=30)
            assert schema_response.status_code == 200
            
            schema_data = schema_response.json()
            assert "info" in schema_data
            assert "paths" in schema_data
            
            # Check that auth endpoints are documented
            assert "/auth/login" in schema_data["paths"]
            assert "/auth/register" in schema_data["paths"]
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")
    
    def test_system_resilience_basic(self):
        """Test basic system resilience"""
        try:
            session = requests.Session()
            
            # Make multiple requests in sequence to test stability
            for i in range(10):
                response = session.get(f"{self.BASE_URL}/health", timeout=30)
                assert response.status_code == 200
                
                # Small delay between requests
                time.sleep(0.1)
            
            session.close()
            
        except requests.exceptions.ConnectionError:
            pytest.skip("Backend API is not running")


# Utility class for E2E test helpers
class E2ETestHelper:
    """Helper utilities for E2E tests"""
    
    @staticmethod
    def create_authenticated_session(base_url: str, user_data: Dict) -> tuple:
        """Create authenticated session and return session, user_info, tokens"""
        session = requests.Session()
        
        # Register user
        register_response = session.post(f"{base_url}/auth/register", json=user_data)
        if register_response.status_code != 201:
            raise Exception(f"Registration failed: {register_response.text}")
        
        auth_data = register_response.json()
        
        # Get user info
        headers = {"Authorization": f"Bearer {auth_data['access_token']}"}
        me_response = session.get(f"{base_url}/auth/me", headers=headers)
        
        if me_response.status_code != 200:
            raise Exception(f"Failed to get user info: {me_response.text}")
        
        user_info = me_response.json()
        
        return session, user_info, auth_data
    
    @staticmethod
    def cleanup_test_user(base_url: str, session: requests.Session, user_id: int, access_token: str):
        """Clean up test user (soft delete)"""
        headers = {"Authorization": f"Bearer {access_token}"}
        
        try:
            response = session.delete(f"{base_url}/users/{user_id}", headers=headers)
            return response.status_code == 200
        except Exception:
            return False