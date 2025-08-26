# Unit tests for security functions
import pytest
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from jose import jwt

from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    verify_token,
    create_token_pair
)
from app.core.config import get_settings

settings = get_settings()


class TestPasswordHashing:
    """Test password hashing and verification functionality"""
    
    def test_password_hash_and_verify_success(self):
        """Test successful password hashing and verification"""
        # Arrange
        plain_password = "SecurePassword123!"
        
        # Act
        hashed_password = get_password_hash(plain_password)
        is_valid = verify_password(plain_password, hashed_password)
        
        # Assert
        assert isinstance(hashed_password, str)
        assert hashed_password != plain_password  # Hash should be different from plain text
        assert len(hashed_password) > 50  # Bcrypt hash should be long
        assert is_valid is True
    
    def test_password_verification_failure(self):
        """Test password verification with wrong password"""
        # Arrange
        correct_password = "SecurePassword123!"
        wrong_password = "WrongPassword456!"
        hashed_password = get_password_hash(correct_password)
        
        # Act
        is_valid = verify_password(wrong_password, hashed_password)
        
        # Assert
        assert is_valid is False
    
    def test_password_hash_consistency(self):
        """Test that same password produces different hashes (salt effect)"""
        # Arrange
        password = "TestPassword123!"
        
        # Act
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        # Assert
        assert hash1 != hash2  # Different hashes due to salt
        assert verify_password(password, hash1) is True
        assert verify_password(password, hash2) is True
    
    def test_empty_password_hash(self):
        """Test hashing empty password"""
        # Arrange
        empty_password = ""
        
        # Act
        hashed = get_password_hash(empty_password)
        is_valid = verify_password(empty_password, hashed)
        
        # Assert
        assert is_valid is True
    
    def test_special_characters_password(self):
        """Test password with special characters"""
        # Arrange
        special_password = "P@$$w0rd!#$%^&*()_+-={}[]|\\:;\"'<>,.?/"
        
        # Act
        hashed = get_password_hash(special_password)
        is_valid = verify_password(special_password, hashed)
        
        # Assert
        assert is_valid is True


class TestJWTTokenCreation:
    """Test JWT token creation functionality"""
    
    def test_create_access_token_default_expiry(self):
        """Test creating access token with default expiry"""
        # Arrange
        token_data = {"sub": "123", "email": "test@example.com"}
        
        # Act
        token = create_access_token(token_data)
        
        # Assert
        assert isinstance(token, str)
        assert len(token) > 100  # JWT tokens are typically long
        
        # Verify token structure
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        assert payload["sub"] == "123"
        assert payload["email"] == "test@example.com"
        assert payload["type"] == "access"
        assert "exp" in payload
    
    def test_create_access_token_custom_expiry(self):
        """Test creating access token with custom expiry"""
        # Arrange
        token_data = {"sub": "123", "email": "test@example.com"}
        custom_expiry = timedelta(hours=2)
        
        # Act
        token = create_access_token(token_data, expires_delta=custom_expiry)
        
        # Assert
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        
        # Verify expiry is approximately 2 hours from now
        exp_timestamp = payload["exp"]
        exp_time = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        expected_exp_time = datetime.now(timezone.utc) + custom_expiry
        
        # Allow 5 second tolerance
        time_diff = abs((exp_time - expected_exp_time).total_seconds())
        assert time_diff < 5
    
    def test_create_refresh_token(self):
        """Test creating refresh token"""
        # Arrange
        token_data = {"sub": "123"}
        
        # Act
        token = create_refresh_token(token_data)
        
        # Assert
        assert isinstance(token, str)
        
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        assert payload["sub"] == "123"
        assert payload["type"] == "refresh"
        assert "exp" in payload
        
        # Verify expiry is approximately settings.refresh_token_expire_days from now
        exp_timestamp = payload["exp"]
        exp_time = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        expected_exp_time = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
        
        # Allow 5 second tolerance
        time_diff = abs((exp_time - expected_exp_time).total_seconds())
        assert time_diff < 5
    
    def test_create_token_pair(self):
        """Test creating token pair (access + refresh)"""
        # Arrange
        user_id = 456
        user_email = "user@example.com"
        
        # Act
        token_pair = create_token_pair(user_id, user_email)
        
        # Assert
        assert "access_token" in token_pair
        assert "refresh_token" in token_pair
        assert "token_type" in token_pair
        assert token_pair["token_type"] == "bearer"
        
        # Verify access token
        access_payload = jwt.decode(token_pair["access_token"], settings.secret_key, algorithms=[settings.algorithm])
        assert access_payload["sub"] == str(user_id)
        assert access_payload["email"] == user_email
        assert access_payload["type"] == "access"
        
        # Verify refresh token
        refresh_payload = jwt.decode(token_pair["refresh_token"], settings.secret_key, algorithms=[settings.algorithm])
        assert refresh_payload["sub"] == str(user_id)
        assert refresh_payload["type"] == "refresh"


class TestJWTTokenVerification:
    """Test JWT token verification functionality"""
    
    def test_verify_valid_access_token(self):
        """Test verifying valid access token"""
        # Arrange
        token_data = {"sub": "123", "email": "test@example.com"}
        token = create_access_token(token_data)
        
        # Act
        payload = verify_token(token, token_type="access")
        
        # Assert
        assert payload["sub"] == "123"
        assert payload["email"] == "test@example.com"
        assert payload["type"] == "access"
    
    def test_verify_valid_refresh_token(self):
        """Test verifying valid refresh token"""
        # Arrange
        token_data = {"sub": "123"}
        token = create_refresh_token(token_data)
        
        # Act
        payload = verify_token(token, token_type="refresh")
        
        # Assert
        assert payload["sub"] == "123"
        assert payload["type"] == "refresh"
    
    def test_verify_token_type_mismatch(self):
        """Test token type mismatch error"""
        # Arrange
        token_data = {"sub": "123"}
        access_token = create_access_token(token_data)
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            verify_token(access_token, token_type="refresh")
        
        assert exc_info.value.status_code == 401
        assert "Token type mismatch" in str(exc_info.value.detail)
    
    def test_verify_invalid_token_format(self):
        """Test verifying invalid token format"""
        # Arrange
        invalid_token = "invalid.token.format"
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            verify_token(invalid_token)
        
        assert exc_info.value.status_code == 401
        assert "Could not validate credentials" in str(exc_info.value.detail)
    
    def test_verify_token_with_wrong_secret(self):
        """Test verifying token with wrong secret key"""
        # Arrange
        token_data = {"sub": "123", "email": "test@example.com"}
        # Create token with different secret
        wrong_secret = "wrong_secret_key"
        token = jwt.encode(token_data, wrong_secret, algorithm=settings.algorithm)
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            verify_token(token)
        
        assert exc_info.value.status_code == 401
    
    def test_verify_expired_token(self):
        """Test verifying expired token"""
        # Arrange
        token_data = {"sub": "123", "email": "test@example.com"}
        # Create token that expires immediately
        expired_token = create_access_token(token_data, expires_delta=timedelta(seconds=-1))
        
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            verify_token(expired_token)
        
        assert exc_info.value.status_code == 401
    
    def test_verify_empty_token(self):
        """Test verifying empty token"""
        # Act & Assert
        with pytest.raises(HTTPException) as exc_info:
            verify_token("")
        
        assert exc_info.value.status_code == 401
    
    def test_verify_none_token(self):
        """Test verifying None token"""
        # Act & Assert
        with pytest.raises(HTTPException):
            verify_token(None)


class TestEdgeCases:
    """Test edge cases and error conditions"""
    
    def test_very_long_password(self):
        """Test hashing very long password"""
        # Arrange
        long_password = "a" * 1000
        
        # Act
        hashed = get_password_hash(long_password)
        is_valid = verify_password(long_password, hashed)
        
        # Assert
        assert is_valid is True
    
    def test_unicode_password(self):
        """Test password with unicode characters"""
        # Arrange
        unicode_password = "密码Test123!🔒"
        
        # Act
        hashed = get_password_hash(unicode_password)
        is_valid = verify_password(unicode_password, hashed)
        
        # Assert
        assert is_valid is True
    
    def test_token_with_extra_claims(self):
        """Test token with additional custom claims"""
        # Arrange
        token_data = {
            "sub": "123",
            "email": "test@example.com",
            "custom_field": "custom_value",
            "role": "admin"
        }
        
        # Act
        token = create_access_token(token_data)
        payload = verify_token(token)
        
        # Assert
        assert payload["custom_field"] == "custom_value"
        assert payload["role"] == "admin"
    
    def test_token_without_required_claims(self):
        """Test creating token without required claims"""
        # Arrange
        minimal_data = {}
        
        # Act
        token = create_access_token(minimal_data)
        payload = verify_token(token)
        
        # Assert
        assert payload["type"] == "access"
        assert "exp" in payload
        # Should not have sub or email
        assert payload.get("sub") is None
        assert payload.get("email") is None