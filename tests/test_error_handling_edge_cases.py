# Error Handling and Edge Cases Tests
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch, Mock
import json
from datetime import datetime, timedelta
from typing import Dict, List
import string
import random


class TestInputValidationErrors:
    """Test input validation and malformed data handling"""
    
    def test_malformed_json_requests(self, test_client: TestClient):
        """Test handling of malformed JSON requests"""
        malformed_payloads = [
            '{"invalid": json}',  # Invalid JSON syntax
            '{"missing_quote: "value"}',  # Missing quote
            '{key: "value"}',  # Unquoted key
            '{"trailing_comma": "value",}',  # Trailing comma
            '',  # Empty payload
            'not json at all',  # Not JSON
        ]
        
        for payload in malformed_payloads:
            response = test_client.post(
                "/auth/register",
                data=payload,
                headers={"Content-Type": "application/json"}
            )
            
            # Should return 422 (Unprocessable Entity) or 400 (Bad Request)
            assert response.status_code in [400, 422]
    
    def test_missing_required_fields(self, test_client: TestClient):
        """Test handling of missing required fields"""
        incomplete_payloads = [
            {},  # Empty object
            {"nome": "Test"},  # Missing email and password
            {"email": "test@test.com"},  # Missing nome and password
            {"password": "test123"},  # Missing nome and email
            {"nome": "Test", "email": "test@test.com"},  # Missing password
        ]
        
        for payload in incomplete_payloads:
            response = test_client.post("/auth/register", json=payload)
            
            assert response.status_code == 422  # Unprocessable Entity
            error_data = response.json()
            assert "detail" in error_data
    
    def test_invalid_field_types(self, test_client: TestClient):
        """Test handling of invalid field types"""
        invalid_payloads = [
            {
                "nome": 123,  # Should be string
                "email": "test@test.com",
                "password": "SenhaForte123!"
            },
            {
                "nome": "Test User",
                "email": 456,  # Should be string
                "password": "SenhaForte123!"
            },
            {
                "nome": "Test User",
                "email": "test@test.com",
                "password": 789,  # Should be string
                "renda_mensal": "not_a_number"  # Should be float
            },
            {
                "nome": "Test User",
                "email": "test@test.com",
                "password": "SenhaForte123!",
                "perfil_risco": 123  # Should be string
            }
        ]
        
        for payload in invalid_payloads:
            response = test_client.post("/auth/register", json=payload)
            
            assert response.status_code == 422
    
    def test_invalid_email_formats(self, test_client: TestClient):
        """Test handling of invalid email formats"""
        invalid_emails = [
            "invalid-email",
            "@domain.com",
            "user@",
            "user@domain",
            "user.domain.com",
            "",
            " ",
            "user@domain..com",
            "user@@domain.com",
        ]
        
        for email in invalid_emails:
            user_data = {
                "nome": "Test User",
                "email": email,
                "password": "SenhaForte123!"
            }
            
            response = test_client.post("/auth/register", json=user_data)
            
            # Should be rejected due to email validation
            assert response.status_code in [400, 422]
    
    def test_weak_password_validation(self, test_client: TestClient):
        """Test weak password validation"""
        weak_passwords = [
            "123",  # Too short
            "password",  # Common password
            "12345678",  # Only numbers
            "abcdefgh",  # Only lowercase
            "ABCDEFGH",  # Only uppercase
            "",  # Empty password
            " ",  # Only space
        ]
        
        for password in weak_passwords:
            user_data = {
                "nome": "Test User",
                "email": f"test_{password[:3] or 'empty'}@test.com",
                "password": password
            }
            
            response = test_client.post("/auth/register", json=user_data)
            
            # Should be rejected due to password validation
            assert response.status_code in [400, 422]
    
    def test_invalid_perfil_risco_values(self, test_client: TestClient):
        """Test invalid perfil_risco values"""
        invalid_profiles = [
            "invalido",
            "alto",
            "baixo",
            "medio",
            "",
            123,
            None
        ]
        
        for i, profile in enumerate(invalid_profiles):
            user_data = {
                "nome": "Test User",
                "email": f"profile_test_{i}@test.com",
                "password": "SenhaForte123!",
                "perfil_risco": profile
            }
            
            response = test_client.post("/auth/register", json=user_data)
            
            # Should be rejected due to profile validation
            assert response.status_code in [400, 422]
    
    def test_extremely_long_input_values(self, test_client: TestClient):
        """Test handling of extremely long input values"""
        long_string = "a" * 10000  # 10,000 characters
        
        user_data = {
            "nome": long_string,
            "email": f"{long_string}@test.com",
            "password": long_string
        }
        
        response = test_client.post("/auth/register", json=user_data)
        
        # Should handle gracefully (either reject or truncate)
        assert response.status_code in [400, 422, 413]  # 413 = Payload Too Large
    
    def test_special_characters_in_inputs(self, test_client: TestClient):
        """Test handling of special characters in inputs"""
        special_chars_data = {
            "nome": "Test User ñáéíóú çñ 漢字",
            "email": "special+chars@test-domain.co.uk",
            "password": "Password123!@#$%^&*()"
        }
        
        response = test_client.post("/auth/register", json=special_chars_data)
        
        # Should handle Unicode and special characters properly
        assert response.status_code == 201
    
    def test_sql_injection_attempts(self, test_client: TestClient):
        """Test SQL injection prevention"""
        sql_injection_payloads = [
            "'; DROP TABLE users; --",
            "' OR '1'='1",
            "'; INSERT INTO users VALUES (999, 'hacked'); --",
            "' UNION SELECT * FROM users --",
        ]
        
        for payload in sql_injection_payloads:
            user_data = {
                "nome": payload,
                "email": f"sql_{hash(payload) % 1000}@test.com",
                "password": payload
            }
            
            response = test_client.post("/auth/register", json=user_data)
            
            # Should either reject or safely handle the input
            assert response.status_code in [201, 400, 422]
            
            # More importantly, the application should still be functional
            health_response = test_client.get("/health")
            assert health_response.status_code == 200


class TestAuthenticationErrorHandling:
    """Test authentication error scenarios"""
    
    def test_login_with_nonexistent_user(self, test_client: TestClient):
        """Test login with non-existent user"""
        login_data = {
            "username": "nonexistent@test.com",
            "password": "anypassword"
        }
        
        response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert response.status_code == 401
        error_data = response.json()
        assert "detail" in error_data
    
    def test_login_with_inactive_user(self, test_client: TestClient, test_db: Session, created_test_user):
        """Test login with inactive/deactivated user"""
        # Deactivate the user
        created_test_user.ativo = False
        test_db.commit()
        
        login_data = {
            "username": created_test_user.email,
            "password": created_test_user._password
        }
        
        response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert response.status_code == 401
    
    def test_access_protected_endpoint_without_token(self, test_client: TestClient):
        """Test accessing protected endpoint without authentication token"""
        protected_endpoints = [
            "/auth/me",
            "/users/1",
            "/agente/consulta?mensagem=test"
        ]
        
        for endpoint in protected_endpoints:
            if "consulta" in endpoint:
                response = test_client.post(endpoint)
            else:
                response = test_client.get(endpoint)
            
            assert response.status_code == 401
    
    def test_access_with_malformed_token(self, test_client: TestClient):
        """Test access with malformed JWT token"""
        malformed_tokens = [
            "Bearer invalid.token.here",
            "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.invalid",
            "Bearer not.a.jwt",
            "InvalidTokenFormat",
            "Bearer ",
            ""
        ]
        
        for token in malformed_tokens:
            headers = {"Authorization": token} if token else {}
            
            response = test_client.get("/auth/me", headers=headers)
            
            assert response.status_code == 401
    
    def test_access_with_expired_token(self, test_client: TestClient):
        """Test access with expired token"""
        # This would require creating an expired token or mocking time
        # For now, we'll test with a structurally valid but signed incorrectly token
        
        fake_expired_token = (
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ."
            "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
        )
        
        response = test_client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {fake_expired_token}"}
        )
        
        assert response.status_code == 401
    
    def test_token_refresh_with_invalid_refresh_token(self, test_client: TestClient):
        """Test token refresh with invalid refresh token"""
        invalid_refresh_data = {
            "refresh_token": "invalid_refresh_token"
        }
        
        response = test_client.post("/auth/refresh", json=invalid_refresh_data)
        
        assert response.status_code == 401
    
    def test_access_other_user_data(self, test_client: TestClient, auth_headers: Dict, multiple_test_users):
        """Test accessing another user's data (authorization)"""
        # Try to access another user's data
        other_user = multiple_test_users[0]  # Different from authenticated user
        
        response = test_client.get(f"/users/{other_user.id}", headers=auth_headers)
        
        assert response.status_code == 403  # Forbidden


class TestDatabaseErrorHandling:
    """Test database error scenarios"""
    
    def test_duplicate_email_registration(self, test_client: TestClient, created_test_user):
        """Test registration with duplicate email"""
        duplicate_user_data = {
            "nome": "Duplicate User",
            "email": created_test_user.email,  # Same email as existing user
            "password": "SenhaForte123!"
        }
        
        response = test_client.post("/auth/register", json=duplicate_user_data)
        
        assert response.status_code == 400
        error_data = response.json()
        assert "detail" in error_data
        assert "email" in error_data["detail"].lower()
    
    @patch('app.core.database.get_database_session')
    def test_database_connection_error(self, mock_get_db, test_client: TestClient):
        """Test handling of database connection errors"""
        # Mock database session to raise an exception
        mock_get_db.side_effect = Exception("Database connection failed")
        
        response = test_client.get("/health")
        
        assert response.status_code == 500
    
    def test_user_not_found_scenarios(self, test_client: TestClient, auth_headers: Dict):
        """Test scenarios where user is not found"""
        # Try to access non-existent user
        response = test_client.get("/users/99999", headers=auth_headers)
        
        assert response.status_code in [403, 404]  # 403 if checking authorization first
    
    @patch('sqlalchemy.orm.Session.commit')
    def test_database_transaction_failure(self, mock_commit, test_client: TestClient):
        """Test handling of database transaction failures"""
        mock_commit.side_effect = Exception("Transaction failed")
        
        user_data = {
            "nome": "Transaction Test",
            "email": "transaction@test.com",
            "password": "SenhaForte123!"
        }
        
        response = test_client.post("/auth/register", json=user_data)
        
        assert response.status_code == 500


class TestServiceErrorHandling:
    """Test service layer error scenarios"""
    
    @patch('app.services.investment_agent.InvestmentAgentService.processar_consulta')
    def test_investment_agent_service_error(self, mock_consulta, test_client: TestClient, auth_headers: Dict):
        """Test investment agent service error handling"""
        mock_consulta.side_effect = Exception("Agent service unavailable")
        
        response = test_client.post(
            "/agente/consulta",
            params={"mensagem": "Test consultation"},
            headers=auth_headers
        )
        
        assert response.status_code == 500
    
    @patch('app.services.auth_service.AuthService.login_user')
    def test_auth_service_error(self, mock_login, test_client: TestClient):
        """Test authentication service error handling"""
        mock_login.side_effect = Exception("Auth service error")
        
        login_data = {
            "username": "test@test.com",
            "password": "password"
        }
        
        response = test_client.post(
            "/auth/login",
            data=login_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        assert response.status_code == 500
    
    @patch('app.core.security.get_password_hash')
    def test_password_hashing_error(self, mock_hash, test_client: TestClient):
        """Test password hashing error handling"""
        mock_hash.side_effect = Exception("Hashing failed")
        
        user_data = {
            "nome": "Hash Test",
            "email": "hash@test.com",
            "password": "SenhaForte123!"
        }
        
        response = test_client.post("/auth/register", json=user_data)
        
        assert response.status_code == 500


class TestRateLimitingAndDDOSProtection:
    """Test rate limiting and DDoS protection scenarios"""
    
    def test_rapid_sequential_requests(self, test_client: TestClient):
        """Test behavior under rapid sequential requests"""
        responses = []
        
        # Send 20 rapid requests
        for _ in range(20):
            response = test_client.get("/health")
            responses.append(response.status_code)
        
        # All or most requests should succeed (unless rate limiting is implemented)
        success_count = len([r for r in responses if r == 200])
        
        # At least 50% should succeed
        assert success_count >= 10
    
    def test_repeated_failed_login_attempts(self, test_client: TestClient):
        """Test handling of repeated failed login attempts"""
        failed_login_data = {
            "username": "attacker@test.com",
            "password": "wrong_password"
        }
        
        responses = []
        
        # Attempt multiple failed logins
        for _ in range(10):
            response = test_client.post(
                "/auth/login",
                data=failed_login_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            responses.append(response.status_code)
        
        # All should fail with 401, but service should remain stable
        assert all(r == 401 for r in responses)
        
        # API should still be responsive
        health_response = test_client.get("/health")
        assert health_response.status_code == 200


class TestEdgeCaseScenarios:
    """Test edge case scenarios"""
    
    def test_empty_request_body(self, test_client: TestClient):
        """Test handling of empty request body"""
        response = test_client.post("/auth/register", json=None)
        
        assert response.status_code in [400, 422]
    
    def test_null_values_in_required_fields(self, test_client: TestClient):
        """Test handling of null values in required fields"""
        null_data = {
            "nome": None,
            "email": None,
            "password": None
        }
        
        response = test_client.post("/auth/register", json=null_data)
        
        assert response.status_code == 422
    
    def test_unicode_and_emoji_in_user_data(self, test_client: TestClient):
        """Test handling of Unicode and emoji characters"""
        unicode_data = {
            "nome": "Test User 👤 こんにちは العربية",
            "email": "unicode@test.com",
            "password": "Password123!🔒"
        }
        
        response = test_client.post("/auth/register", json=unicode_data)
        
        # Should either accept or gracefully reject
        assert response.status_code in [201, 400, 422]
    
    def test_extremely_large_request_payload(self, test_client: TestClient):
        """Test handling of extremely large request payloads"""
        large_data = {
            "nome": "Large Data Test",
            "email": "large@test.com",
            "password": "SenhaForte123!",
            "extra_data": "x" * 100000  # 100KB of extra data
        }
        
        response = test_client.post("/auth/register", json=large_data)
        
        # Should either process or reject gracefully
        assert response.status_code in [201, 400, 413, 422]
    
    def test_concurrent_same_user_operations(self, test_client: TestClient, created_test_user):
        """Test concurrent operations on the same user"""
        import threading
        import time
        
        results = []
        
        def update_user():
            login_data = {
                "username": created_test_user.email,
                "password": created_test_user._password
            }
            
            # Login
            login_response = test_client.post(
                "/auth/login",
                data=login_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            
            if login_response.status_code != 200:
                results.append({"success": False, "step": "login"})
                return
            
            auth_data = login_response.json()
            headers = {"Authorization": f"Bearer {auth_data['access_token']}"}
            
            # Update user
            update_data = {
                "telefone": f"(11) {random.randint(10000, 99999)}-{random.randint(1000, 9999)}"
            }
            
            update_response = test_client.put(
                f"/users/{created_test_user.id}",
                json=update_data,
                headers=headers
            )
            
            results.append({
                "success": update_response.status_code == 200,
                "status_code": update_response.status_code,
                "step": "update"
            })
        
        # Start multiple concurrent update operations
        threads = []
        for _ in range(3):
            thread = threading.Thread(target=update_user)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # At least one operation should succeed
        successful_operations = [r for r in results if r["success"]]
        assert len(successful_operations) >= 1
    
    def test_boundary_value_testing(self, test_client: TestClient):
        """Test boundary values for numeric fields"""
        boundary_test_cases = [
            {
                "nome": "Boundary Test 1",
                "email": "boundary1@test.com",
                "password": "SenhaForte123!",
                "renda_mensal": 0.0  # Minimum boundary
            },
            {
                "nome": "Boundary Test 2",
                "email": "boundary2@test.com",
                "password": "SenhaForte123!",
                "renda_mensal": -1.0  # Negative value (should be invalid)
            },
            {
                "nome": "Boundary Test 3",
                "email": "boundary3@test.com",
                "password": "SenhaForte123!",
                "renda_mensal": 999999999.99  # Very large value
            }
        ]
        
        for i, test_case in enumerate(boundary_test_cases):
            response = test_client.post("/auth/register", json=test_case)
            
            if i == 1:  # Negative value case
                assert response.status_code in [400, 422]
            else:
                # Other cases should either succeed or have reasonable validation
                assert response.status_code in [201, 400, 422]
    
    def test_time_zone_and_timestamp_handling(self, test_client: TestClient):
        """Test timestamp and timezone handling"""
        user_data = {
            "nome": "Timestamp Test",
            "email": "timestamp@test.com",
            "password": "SenhaForte123!"
        }
        
        response = test_client.post("/auth/register", json=user_data)
        
        if response.status_code == 201:
            auth_data = response.json()
            headers = {"Authorization": f"Bearer {auth_data['access_token']}"}
            
            # Get user info
            me_response = test_client.get("/auth/me", headers=headers)
            assert me_response.status_code == 200
            
            user_info = me_response.json()
            
            # Check that timestamp is present and reasonable
            assert "data_criacao" in user_info
            
            # Should be a valid ISO format timestamp
            try:
                datetime.fromisoformat(user_info["data_criacao"].replace('Z', '+00:00'))
            except ValueError:
                pytest.fail("Invalid timestamp format in response")


class TestSecurityEdgeCases:
    """Test security-related edge cases"""
    
    def test_password_containing_user_info(self, test_client: TestClient):
        """Test passwords containing user information"""
        user_data = {
            "nome": "John Doe",
            "email": "john.doe@test.com",
            "password": "JohnDoe123!"  # Contains name
        }
        
        response = test_client.post("/auth/register", json=user_data)
        
        # Depending on password policy, this might be rejected
        assert response.status_code in [201, 400, 422]
    
    def test_case_sensitivity_in_emails(self, test_client: TestClient):
        """Test email case sensitivity handling"""
        # Register user with lowercase email
        user_data1 = {
            "nome": "Case Test 1",
            "email": "casetest@test.com",
            "password": "SenhaForte123!"
        }
        
        response1 = test_client.post("/auth/register", json=user_data1)
        assert response1.status_code == 201
        
        # Try to register with uppercase email (should be treated as same)
        user_data2 = {
            "nome": "Case Test 2",
            "email": "CASETEST@TEST.COM",
            "password": "SenhaForte123!"
        }
        
        response2 = test_client.post("/auth/register", json=user_data2)
        
        # Should reject due to duplicate email (case-insensitive)
        assert response2.status_code == 400
    
    def test_whitespace_in_critical_fields(self, test_client: TestClient):
        """Test handling of whitespace in critical fields"""
        whitespace_test_cases = [
            {
                "nome": "  Whitespace Test  ",  # Leading/trailing spaces
                "email": "  whitespace@test.com  ",
                "password": "SenhaForte123!"
            },
            {
                "nome": "Tab\tTest",  # Tab character
                "email": "tab@test.com",
                "password": "SenhaForte123!"
            },
            {
                "nome": "Newline\nTest",  # Newline character
                "email": "newline@test.com",
                "password": "SenhaForte123!"
            }
        ]
        
        for i, test_case in enumerate(whitespace_test_cases):
            response = test_client.post("/auth/register", json=test_case)
            
            # Should either clean up whitespace or reject
            assert response.status_code in [201, 400, 422]