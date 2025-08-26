# Test configuration and fixtures
import pytest
import asyncio
from typing import Generator, AsyncGenerator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from fastapi.testclient import TestClient
from unittest.mock import Mock
import os
import tempfile
from datetime import datetime

# Import application components
from main import app
from app.core.database import get_database_session, Base
from app.models.user import User
from app.core.security import get_password_hash


# Test database configuration
@pytest.fixture(scope="session")
def test_engine():
    """Create test database engine using SQLite in memory"""
    # Use SQLite for testing (faster and isolated)
    test_database_url = "sqlite:///./test.db"
    
    engine = create_engine(
        test_database_url,
        connect_args={"check_same_thread": False}
    )
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    yield engine
    
    # Cleanup
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test.db"):
        os.remove("./test.db")


@pytest.fixture(scope="function")
def test_db(test_engine) -> Generator[Session, None, None]:
    """Create test database session for each test"""
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine
    )
    
    db = TestingSessionLocal()
    
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture(scope="function")
def test_client(test_db) -> TestClient:
    """Create test client with overridden database dependency"""
    
    def override_get_db():
        try:
            yield test_db
        finally:
            pass
    
    app.dependency_overrides[get_database_session] = override_get_db
    
    client = TestClient(app)
    
    yield client
    
    # Clear overrides
    app.dependency_overrides.clear()


@pytest.fixture
def test_user_data():
    """Sample user data for testing"""
    return {
        "nome": "Usuario Teste",
        "email": "teste@example.com",
        "password": "SenhaForte123!",
        "telefone": "(11) 99999-9999",
        "renda_mensal": 5000.0,
        "perfil_risco": "moderado"
    }


@pytest.fixture
def test_user_invalid_data():
    """Invalid user data for negative testing"""
    return [
        # Missing required fields
        {"nome": "", "email": "test@test.com", "password": "123"},
        # Invalid email
        {"nome": "Test User", "email": "invalid-email", "password": "SenhaForte123!"},
        # Weak password
        {"nome": "Test User", "email": "test@test.com", "password": "123"},
        # Invalid perfil_risco
        {"nome": "Test User", "email": "test@test.com", "password": "SenhaForte123!", "perfil_risco": "invalido"}
    ]


@pytest.fixture
def created_test_user(test_db: Session, test_user_data: dict) -> User:
    """Create a test user in the database"""
    user_data = test_user_data.copy()
    password = user_data.pop("password")
    user_data["senha_hash"] = get_password_hash(password)
    
    user = User(**user_data)
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    
    # Add password back to user object for testing
    user._password = password
    
    return user


@pytest.fixture
def auth_headers(test_client: TestClient, created_test_user: User) -> dict:
    """Get authentication headers for a test user"""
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
    token_data = response.json()
    
    return {
        "Authorization": f"Bearer {token_data['access_token']}"
    }


@pytest.fixture
def multiple_test_users(test_db: Session) -> list[User]:
    """Create multiple test users for testing"""
    users = []
    
    for i in range(3):
        user_data = {
            "nome": f"Usuario Teste {i+1}",
            "email": f"teste{i+1}@example.com",
            "senha_hash": get_password_hash(f"SenhaForte123!{i+1}"),
            "telefone": f"(11) 9999{i}-999{i}",
            "renda_mensal": 3000.0 + (i * 1000),
            "perfil_risco": ["conservador", "moderado", "arrojado"][i]
        }
        
        user = User(**user_data)
        test_db.add(user)
        users.append(user)
    
    test_db.commit()
    
    for user in users:
        test_db.refresh(user)
    
    return users


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Utility functions for tests
class TestHelper:
    @staticmethod
    def assert_user_response(user_data: dict, expected_data: dict):
        """Helper to assert user response data"""
        assert user_data["nome"] == expected_data["nome"]
        assert user_data["email"] == expected_data["email"]
        assert "senha_hash" not in user_data  # Password should not be in response
        assert "password" not in user_data
        assert "id" in user_data
        assert "data_criacao" in user_data
        assert "ativo" in user_data
    
    @staticmethod
    def assert_auth_response(auth_data: dict):
        """Helper to assert authentication response"""
        assert "access_token" in auth_data
        assert "refresh_token" in auth_data
        assert "token_type" in auth_data
        assert "expires_in" in auth_data
        assert auth_data["token_type"] == "bearer"
        assert auth_data["expires_in"] > 0
    
    @staticmethod
    def assert_error_response(response_data: dict, expected_status: int, expected_detail: str = None):
        """Helper to assert error responses"""
        assert "detail" in response_data
        if expected_detail:
            assert expected_detail in response_data["detail"]


@pytest.fixture
def test_helper():
    """Provide test helper utility"""
    return TestHelper


# Performance testing fixtures
@pytest.fixture
def performance_test_config():
    """Configuration for performance tests"""
    return {
        "concurrent_users": 10,
        "requests_per_user": 5,
        "timeout_seconds": 30,
        "acceptable_response_time": 1.0  # seconds
    }


# Mock services for testing
@pytest.fixture
def mock_investment_agent():
    """Mock investment agent service"""
    mock_agent = Mock()
    mock_agent.processar_consulta.return_value = {
        "resposta": "Esta é uma resposta simulada do agente de investimentos",
        "recomendacoes": ["Tesouro Direto", "CDB", "LCI/LCA"],
        "timestamp": datetime.now().isoformat()
    }
    return mock_agent


# Database testing utilities
class DatabaseTestHelper:
    @staticmethod
    def count_users(db: Session) -> int:
        """Count users in database"""
        return db.query(User).count()
    
    @staticmethod
    def get_user_by_email(db: Session, email: str) -> User:
        """Get user by email"""
        return db.query(User).filter(User.email == email).first()
    
    @staticmethod
    def cleanup_test_users(db: Session):
        """Clean up test users from database"""
        db.query(User).delete()
        db.commit()


@pytest.fixture
def db_helper():
    """Provide database helper utility"""
    return DatabaseTestHelper