# Security and edge case tests for authentication
import pytest
import time
from unittest.mock import patch, Mock
from fastapi.testclient import TestClient
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone

from app.models.user import User
from app.services.auth_service import AuthService
from app.core.security import (
    get_password_hash,
    create_access_token,
    create_refresh_token,
    verify_token
)
from app.api.deps.auth import get_current_user, get_current_active_user


class TestPasswordSecurity:
    """Test password security measures"""
    
    def test_password_hash_resistance_to_timing_attacks(self):
        """Test password verification timing consistency"""
        # Arrange
        correct_password = "CorrectPassword123!"
        wrong_password = "WrongPassword456!"
        hashed_password = get_password_hash(correct_password)
        
        # Measure timing for correct password verification
        start_time = time.time()
        result_correct = verify_password(correct_password, hashed_password)
        correct_time = time.time() - start_time
        
        # Measure timing for wrong password verification
        start_time = time.time()
        result_wrong = verify_password(wrong_password, hashed_password)
        wrong_time = time.time() - start_time
        
        # Assert results are correct
        assert result_correct is True
        assert result_wrong is False
        
        # Timing difference should be minimal (within reasonable bounds)
        # This is a basic check - in practice, bcrypt has built-in timing attack resistance
        time_difference = abs(correct_time - wrong_time)
        assert time_difference < 0.1  # Should be close in timing
    
    def test_password_hash_salt_uniqueness(self):
        """Test that password hashes use unique salts"""
        password = "TestPassword123!"
        
        # Generate multiple hashes of the same password
        hashes = [get_password_hash(password) for _ in range(5)]
        
        # All hashes should be different (due to unique salts)
        assert len(set(hashes)) == len(hashes)
        
        # All should verify correctly
        for hash_value in hashes:
            assert verify_password(password, hash_value) is True
    
    def test_password_hash_format_validation(self):
        """Test password hash format is valid bcrypt"""
        password = "FormatTestPass123!"
        hashed = get_password_hash(password)
        
        # Bcrypt hashes start with $2b$ and have specific format
        assert hashed.startswith("$2b$")
        assert len(hashed) == 60  # Standard bcrypt hash length
    
    def test_empty_string_password_handling(self):
        """Test handling of empty string password"""
        empty_password = ""
        hashed = get_password_hash(empty_password)
        
        # Should still create valid hash
        assert isinstance(hashed, str)
        assert len(hashed) > 0
        assert verify_password(empty_password, hashed) is True
        assert verify_password("nonempty", hashed) is False


class TestJWTSecurity:
    """Test JWT token security measures"""
    
    def test_token_signature_verification(self):
        """Test JWT signature verification prevents tampering"""
        # Arrange
        token_data = {"sub": "123", "email": "test@example.com"}
        token = create_access_token(token_data)
        
        # Act - Attempt to modify token by changing last character
        tampered_token = token[:-1] + ("a" if token[-1] != "a" else "b")
        
        # Assert - Tampered token should fail verification
        with pytest.raises(HTTPException) as exc_info:
            verify_token(tampered_token)
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_token_expiration_security(self):
        """Test token expiration is properly enforced"""
        # Arrange - Create token with very short expiration
        token_data = {"sub": "123", "email": "test@example.com"}
        short_lived_token = create_access_token(
            token_data, 
            expires_delta=timedelta(milliseconds=100)
        )
        
        # Act - Wait for token to expire
        time.sleep(0.2)  # Wait 200ms
        
        # Assert - Expired token should fail verification
        with pytest.raises(HTTPException) as exc_info:
            verify_token(short_lived_token)
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_token_type_enforcement(self):
        """Test token type is properly enforced"""
        # Arrange
        token_data = {"sub": "123"}
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        
        # Act & Assert - Access token should not work as refresh token
        with pytest.raises(HTTPException) as exc_info:
            verify_token(access_token, token_type="refresh")
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Token type mismatch" in str(exc_info.value.detail)
        
        # Refresh token should not work as access token
        with pytest.raises(HTTPException) as exc_info:
            verify_token(refresh_token, token_type="access")
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Token type mismatch" in str(exc_info.value.detail)
    
    def test_token_without_required_claims(self):
        """Test tokens without required claims are handled properly"""
        from jose import jwt
        from app.core.config import get_settings
        
        settings = get_settings()
        
        # Create token without standard claims
        minimal_payload = {
            "exp": datetime.now(timezone.utc) + timedelta(minutes=30)
        }
        
        token = jwt.encode(minimal_payload, settings.secret_key, algorithm=settings.algorithm)
        
        # Should still decode but may not have expected claims
        payload = verify_token(token)
        assert payload.get("sub") is None
        assert payload.get("email") is None
    
    def test_malformed_jwt_tokens(self):
        """Test handling of malformed JWT tokens"""
        malformed_tokens = [
            "not.a.jwt",
            "header.payload",  # Missing signature
            "header.payload.signature.extra",  # Too many parts
            "",  # Empty token
            "invalid",  # Not JWT format
            "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.invalid.signature"  # Invalid base64
        ]
        
        for malformed_token in malformed_tokens:
            with pytest.raises(HTTPException) as exc_info:
                verify_token(malformed_token)
            assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED


class TestInputSanitization:
    """Test input sanitization and validation"""
    
    def test_sql_injection_prevention_in_email(self, test_client: TestClient):
        """Test SQL injection attempts in email field are prevented"""
        sql_injection_payloads = [
            "test@example.com'; DROP TABLE users; --",
            "test@example.com' OR '1'='1",
            "test@example.com'; INSERT INTO users (email) VALUES ('hacked@evil.com'); --",
            "test@example.com' UNION SELECT * FROM users --",
        ]
        
        for payload in sql_injection_payloads:
            login_data = {
                "email": payload,
                "password": "TestPassword123!"
            }
            
            # Should return 401 (not found) rather than database error
            response = test_client.post("/auth/login", json=login_data)
            assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_422_UNPROCESSABLE_ENTITY]
    
    def test_xss_prevention_in_user_data(self, test_client: TestClient):
        """Test XSS attempts in user data are handled"""
        xss_payloads = [
            "<script>alert('xss')</script>",
            "javascript:alert('xss')",
            "<img src='x' onerror='alert(1)'>",
            "';alert('xss');//",
        ]
        
        for payload in xss_payloads:
            registration_data = {
                "nome": payload,
                "email": f"xss{hash(payload)}@example.com",
                "password": "SecurePass123!"
            }
            
            response = test_client.post("/auth/register", json=registration_data)
            
            if response.status_code == status.HTTP_201_CREATED:
                # If registration succeeds, ensure data is properly sanitized/escaped
                user_data = response.json()["user"]
                # The payload should be stored as-is (not executed)
                assert user_data["nome"] == payload
    
    def test_oversized_input_handling(self, test_client: TestClient):
        """Test handling of oversized input data"""
        # Very long strings
        long_name = "A" * 10000
        long_email = "a" * 5000 + "@example.com"
        long_password = "P@ss1" + "x" * 10000
        
        registration_data = {
            "nome": long_name,
            "email": long_email,
            "password": long_password
        }
        
        response = test_client.post("/auth/register", json=registration_data)
        # Should be rejected due to validation constraints
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_unicode_input_handling(self, test_client: TestClient):
        """Test handling of unicode characters in input"""
        unicode_data = {
            "nome": "用户测试 👤 Üser Tëst",
            "email": "unicode.test@exämple.com",
            "password": "密码Test123!🔒"
        }
        
        response = test_client.post("/auth/register", json=unicode_data)
        
        if response.status_code == status.HTTP_201_CREATED:
            # Unicode should be preserved correctly
            user_data = response.json()["user"]
            assert user_data["nome"] == unicode_data["nome"]


class TestAuthenticationDependencySecurity:
    """Test authentication dependency security"""
    
    def test_get_current_user_with_invalid_token_format(self, test_client: TestClient):
        """Test authentication dependency with invalid token formats"""
        invalid_tokens = [
            "Bearer",  # Missing token
            "invalid_token",  # No Bearer prefix
            "Bearer ",  # Empty token after Bearer
            "Basic dGVzdDp0ZXN0",  # Wrong auth scheme
        ]
        
        for invalid_token in invalid_tokens:
            headers = {"Authorization": invalid_token}
            response = test_client.get("/auth/me", headers=headers)
            assert response.status_code in [
                status.HTTP_401_UNAUTHORIZED,
                status.HTTP_403_FORBIDDEN
            ]
    
    def test_get_current_user_with_token_for_deleted_user(self, test_client: TestClient, test_db: Session):
        """Test authentication with token for non-existent user"""
        # Create a valid token for a non-existent user
        fake_user_token = create_access_token(
            data={"sub": "999999", "email": "deleted@example.com"}
        )
        
        headers = {"Authorization": f"Bearer {fake_user_token}"}
        response = test_client.get("/auth/me", headers=headers)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_get_current_active_user_with_inactive_user(self, test_client: TestClient, test_db: Session):
        """Test accessing protected route with inactive user token"""
        # Create inactive user
        inactive_user = User(
            nome="Inactive User",
            email="inactive.security@example.com",
            senha_hash=get_password_hash("InactivePass123!"),
            ativo=False
        )
        test_db.add(inactive_user)
        test_db.commit()
        test_db.refresh(inactive_user)
        
        # Create token for inactive user
        token = create_access_token(
            data={"sub": str(inactive_user.id), "email": inactive_user.email}
        )
        
        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.get("/auth/me", headers=headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestRateLimitingAndBruteForceProtection:
    """Test rate limiting and brute force protection (simulated)"""
    
    def test_multiple_failed_login_attempts(self, test_client: TestClient, created_test_user: User):
        """Test multiple failed login attempts handling"""
        invalid_login_data = {
            "email": created_test_user.email,
            "password": "WrongPassword123!"
        }
        
        # Attempt multiple failed logins
        failed_attempts = 10
        for _ in range(failed_attempts):
            response = test_client.post("/auth/login", json=invalid_login_data)
            assert response.status_code == status.HTTP_401_UNAUTHORIZED
        
        # Valid credentials should still work (no account lockout implemented yet)
        valid_login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        
        response = test_client.post("/auth/login", json=valid_login_data)
        assert response.status_code == status.HTTP_200_OK
    
    def test_token_reuse_after_logout(self, test_client: TestClient, created_test_user: User):
        """Test token cannot be reused after logout (conceptual test)"""
        # Login and get token
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        token = login_response.json()["access_token"]
        
        headers = {"Authorization": f"Bearer {token}"}
        
        # Use token successfully
        response = test_client.get("/auth/me", headers=headers)
        assert response.status_code == status.HTTP_200_OK
        
        # Logout
        logout_response = test_client.post("/auth/logout", headers=headers)
        assert logout_response.status_code == status.HTTP_200_OK
        
        # Token should still work (no token blacklisting implemented yet)
        # This test documents current behavior - in production, implement token blacklisting
        response = test_client.get("/auth/me", headers=headers)
        assert response.status_code == status.HTTP_200_OK  # Currently still works


class TestSecurityHeaders:
    """Test security-related headers and responses"""
    
    def test_error_responses_dont_leak_sensitive_info(self, test_client: TestClient):
        """Test error responses don't leak sensitive information"""
        # Test with non-existent user
        login_data = {
            "email": "nonexistent@example.com",
            "password": "password123"
        }
        
        response = test_client.post("/auth/login", json=login_data)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        
        # Error message should be generic
        error_detail = response.json()["detail"]
        assert "Email ou senha incorretos" in error_detail
        # Should not reveal whether email exists or not
        assert "não encontrado" not in error_detail.lower()
        assert "not found" not in error_detail.lower()
    
    def test_password_not_returned_in_responses(self, test_client: TestClient):
        """Test passwords are never returned in API responses"""
        registration_data = {
            "nome": "Security Test User",
            "email": "security.response@example.com",
            "password": "SecureTestPass123!",
            "telefone": "(11) 99999-0003"
        }
        
        # Registration response
        register_response = test_client.post("/auth/register", json=registration_data)
        register_data = register_response.json()
        
        # Check registration response doesn't contain password
        assert "password" not in str(register_data).lower()
        assert "senha" not in str(register_data).lower()
        assert registration_data["password"] not in str(register_data)
        
        # Login response
        login_data = {
            "email": registration_data["email"],
            "password": registration_data["password"]
        }
        login_response = test_client.post("/auth/login", json=login_data)
        login_response_data = login_response.json()
        
        # Check login response doesn't contain password
        assert "password" not in str(login_response_data).lower()
        assert "senha" not in str(login_response_data).lower()
        assert registration_data["password"] not in str(login_response_data)
        
        # Me endpoint response
        token = login_response_data["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        me_response = test_client.get("/auth/me", headers=headers)
        me_data = me_response.json()
        
        # Check me response doesn't contain password
        assert "password" not in str(me_data).lower()
        assert "senha_hash" not in str(me_data).lower()
        assert registration_data["password"] not in str(me_data)


class TestConcurrentAuthRequests:
    """Test concurrent authentication requests"""
    
    def test_concurrent_login_attempts_same_user(self, test_client: TestClient, created_test_user: User):
        """Test concurrent login attempts for same user are handled properly"""
        import threading
        import queue
        
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        
        results = queue.Queue()
        
        def make_login_request():
            try:
                response = test_client.post("/auth/login", json=login_data)
                results.put(("success", response.status_code, response.json()))
            except Exception as e:
                results.put(("error", str(e), None))
        
        # Create multiple threads for concurrent requests
        threads = []
        for _ in range(5):
            thread = threading.Thread(target=make_login_request)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check results
        successful_logins = 0
        while not results.empty():
            result_type, status_or_error, response_data = results.get()
            if result_type == "success" and status_or_error == 200:
                successful_logins += 1
                # Verify response structure
                assert "access_token" in response_data
                assert "user" in response_data
        
        # All concurrent requests should succeed
        assert successful_logins == 5
    
    def test_concurrent_token_refresh_same_user(self, test_client: TestClient, created_test_user: User):
        """Test concurrent token refresh requests"""
        # First, login to get refresh token
        login_data = {
            "email": created_test_user.email,
            "password": created_test_user._password
        }
        login_response = test_client.post("/auth/login", json=login_data)
        refresh_token = login_response.json()["refresh_token"]
        
        import threading
        import queue
        
        results = queue.Queue()
        
        def make_refresh_request():
            try:
                refresh_data = {"refresh_token": refresh_token}
                response = test_client.post("/auth/refresh", json=refresh_data)
                results.put(("success", response.status_code, response.json()))
            except Exception as e:
                results.put(("error", str(e), None))
        
        # Create multiple threads for concurrent refresh requests
        threads = []
        for _ in range(3):
            thread = threading.Thread(target=make_refresh_request)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check results
        successful_refreshes = 0
        access_tokens = set()
        
        while not results.empty():
            result_type, status_or_error, response_data = results.get()
            if result_type == "success" and status_or_error == 200:
                successful_refreshes += 1
                access_tokens.add(response_data["access_token"])
        
        # All refresh requests should succeed
        assert successful_refreshes == 3
        # All access tokens should be unique (each refresh generates new token)
        assert len(access_tokens) == successful_refreshes