# Unit tests for JWT service
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.services.jwt_service import JWTService
from app.core.security import create_access_token, create_refresh_token


class TestJWTService:
    """Test JWT service functionality"""
    
    def test_create_user_tokens(self):
        """Test creating user tokens"""
        # Arrange
        user_id = 123
        user_email = "test@example.com"
        
        # Act
        tokens = JWTService.create_user_tokens(user_id, user_email)
        
        # Assert
        assert "access_token" in tokens
        assert "refresh_token" in tokens
        assert "token_type" in tokens
        assert tokens["token_type"] == "bearer"
        
        # Verify token contents
        access_payload = JWTService.verify_access_token(tokens["access_token"])
        refresh_payload = JWTService.verify_refresh_token(tokens["refresh_token"])
        
        assert access_payload["sub"] == str(user_id)
        assert access_payload["email"] == user_email
        assert refresh_payload["sub"] == str(user_id)
    
    def test_create_access_token_only_default_expiry(self):
        """Test creating access token only with default expiry"""
        # Arrange
        user_id = 456
        user_email = "user@example.com"
        
        # Act
        token = JWTService.create_access_token_only(user_id, user_email)
        
        # Assert
        assert isinstance(token, str)
        payload = JWTService.verify_access_token(token)
        assert payload["sub"] == str(user_id)
        assert payload["email"] == user_email
        assert payload["type"] == "access"
    
    def test_create_access_token_only_custom_expiry(self):
        """Test creating access token with custom expiry"""
        # Arrange
        user_id = 789
        user_email = "custom@example.com"
        custom_expiry = timedelta(hours=6)
        
        # Act
        token = JWTService.create_access_token_only(user_id, user_email, custom_expiry)
        
        # Assert
        payload = JWTService.verify_access_token(token)
        
        # Verify expiry is approximately 6 hours from now
        exp_timestamp = payload["exp"]
        exp_time = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        expected_exp_time = datetime.now(timezone.utc) + custom_expiry
        
        # Allow 5 second tolerance
        time_diff = abs((exp_time - expected_exp_time).total_seconds())
        assert time_diff < 5
    
    def test_verify_access_token_success(self):
        """Test successful access token verification"""
        # Arrange
        user_id = 111
        user_email = "verify@example.com"
        token = JWTService.create_access_token_only(user_id, user_email)
        
        # Act
        payload = JWTService.verify_access_token(token)
        
        # Assert
        assert payload["sub"] == str(user_id)
        assert payload["email"] == user_email
        assert payload["type"] == "access"
    
    def test_verify_refresh_token_success(self):
        """Test successful refresh token verification"""
        # Arrange
        user_id = 222
        user_email = "refresh@example.com"
        tokens = JWTService.create_user_tokens(user_id, user_email)
        
        # Act
        payload = JWTService.verify_refresh_token(tokens["refresh_token"])
        
        # Assert
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "refresh"
    
    def test_verify_invalid_access_token(self):
        """Test verifying invalid access token"""
        # Arrange
        invalid_token = "invalid.token.here"
        
        # Act & Assert
        with pytest.raises(Exception):
            JWTService.verify_access_token(invalid_token)
    
    def test_verify_invalid_refresh_token(self):
        """Test verifying invalid refresh token"""
        # Arrange
        invalid_token = "invalid.refresh.token"
        
        # Act & Assert
        with pytest.raises(Exception):
            JWTService.verify_refresh_token(invalid_token)
    
    def test_extract_user_id_from_token(self):
        """Test extracting user ID from token payload"""
        # Arrange
        user_id = 333
        user_email = "extract@example.com"
        token = JWTService.create_access_token_only(user_id, user_email)
        payload = JWTService.verify_access_token(token)
        
        # Act
        extracted_id = JWTService.extract_user_id_from_token(payload)
        
        # Assert
        assert extracted_id == user_id
        assert isinstance(extracted_id, int)
    
    def test_extract_user_email_from_token(self):
        """Test extracting user email from token payload"""
        # Arrange
        user_id = 444
        user_email = "email@example.com"
        token = JWTService.create_access_token_only(user_id, user_email)
        payload = JWTService.verify_access_token(token)
        
        # Act
        extracted_email = JWTService.extract_user_email_from_token(payload)
        
        # Assert
        assert extracted_email == user_email
    
    def test_extract_user_id_from_token_missing_sub(self):
        """Test extracting user ID when sub claim is missing"""
        # Arrange
        payload = {"email": "test@example.com", "type": "access"}
        
        # Act & Assert
        with pytest.raises(ValueError):
            JWTService.extract_user_id_from_token(payload)
    
    def test_extract_user_email_from_token_missing_email(self):
        """Test extracting email when email claim is missing"""
        # Arrange
        payload = {"sub": "123", "type": "access"}
        
        # Act
        extracted_email = JWTService.extract_user_email_from_token(payload)
        
        # Assert
        assert extracted_email is None
    
    def test_is_token_expired_false(self):
        """Test token expiration check for valid token"""
        # Arrange
        user_id = 555
        user_email = "notexpired@example.com"
        token = JWTService.create_access_token_only(user_id, user_email)
        payload = JWTService.verify_access_token(token)
        
        # Act
        is_expired = JWTService.is_token_expired(payload)
        
        # Assert
        assert is_expired is False
    
    def test_is_token_expired_true(self):
        """Test token expiration check for expired token"""
        # Arrange
        past_time = datetime.now(timezone.utc) - timedelta(hours=1)
        payload = {
            "sub": "123",
            "email": "expired@example.com",
            "exp": int(past_time.timestamp()),
            "type": "access"
        }
        
        # Act
        is_expired = JWTService.is_token_expired(payload)
        
        # Assert
        assert is_expired is True
    
    def test_is_token_expired_missing_exp(self):
        """Test token expiration check when exp claim is missing"""
        # Arrange
        payload = {"sub": "123", "email": "noexp@example.com", "type": "access"}
        
        # Act
        is_expired = JWTService.is_token_expired(payload)
        
        # Assert
        assert is_expired is True
    
    def test_static_methods_are_callable(self):
        """Test that all methods are properly static"""
        # This test ensures that all methods can be called without instance
        
        # Test create_user_tokens
        tokens = JWTService.create_user_tokens(1, "static@test.com")
        assert "access_token" in tokens
        
        # Test create_access_token_only
        token = JWTService.create_access_token_only(2, "static2@test.com")
        assert isinstance(token, str)
        
        # Test verification methods
        payload = JWTService.verify_access_token(token)
        assert payload["sub"] == "2"
        
        # Test extraction methods
        user_id = JWTService.extract_user_id_from_token(payload)
        user_email = JWTService.extract_user_email_from_token(payload)
        is_expired = JWTService.is_token_expired(payload)
        
        assert user_id == 2
        assert user_email == "static2@test.com"
        assert is_expired is False


class TestJWTServiceIntegration:
    """Test JWT service integration scenarios"""
    
    def test_full_token_lifecycle(self):
        """Test complete token lifecycle from creation to verification"""
        # Arrange
        user_id = 999
        user_email = "lifecycle@example.com"
        
        # Act - Create tokens
        tokens = JWTService.create_user_tokens(user_id, user_email)
        
        # Verify access token
        access_payload = JWTService.verify_access_token(tokens["access_token"])
        access_user_id = JWTService.extract_user_id_from_token(access_payload)
        access_user_email = JWTService.extract_user_email_from_token(access_payload)
        access_is_expired = JWTService.is_token_expired(access_payload)
        
        # Verify refresh token
        refresh_payload = JWTService.verify_refresh_token(tokens["refresh_token"])
        refresh_user_id = JWTService.extract_user_id_from_token(refresh_payload)
        refresh_is_expired = JWTService.is_token_expired(refresh_payload)
        
        # Assert
        assert access_user_id == user_id
        assert access_user_email == user_email
        assert access_is_expired is False
        
        assert refresh_user_id == user_id
        assert refresh_is_expired is False
    
    def test_token_type_isolation(self):
        """Test that access and refresh tokens are properly isolated"""
        # Arrange
        user_id = 888
        user_email = "isolation@example.com"
        tokens = JWTService.create_user_tokens(user_id, user_email)
        
        # Act & Assert - Access token should not work as refresh token
        with pytest.raises(Exception):
            JWTService.verify_refresh_token(tokens["access_token"])
        
        # Refresh token should not work as access token
        with pytest.raises(Exception):
            JWTService.verify_access_token(tokens["refresh_token"])
    
    def test_multiple_user_tokens_isolation(self):
        """Test that tokens for different users are properly isolated"""
        # Arrange
        user1_id, user1_email = 100, "user1@example.com"
        user2_id, user2_email = 200, "user2@example.com"
        
        # Act
        tokens1 = JWTService.create_user_tokens(user1_id, user1_email)
        tokens2 = JWTService.create_user_tokens(user2_id, user2_email)
        
        payload1 = JWTService.verify_access_token(tokens1["access_token"])
        payload2 = JWTService.verify_access_token(tokens2["access_token"])
        
        # Assert
        assert JWTService.extract_user_id_from_token(payload1) == user1_id
        assert JWTService.extract_user_email_from_token(payload1) == user1_email
        
        assert JWTService.extract_user_id_from_token(payload2) == user2_id
        assert JWTService.extract_user_email_from_token(payload2) == user2_email
        
        # Tokens should be different
        assert tokens1["access_token"] != tokens2["access_token"]
        assert tokens1["refresh_token"] != tokens2["refresh_token"]