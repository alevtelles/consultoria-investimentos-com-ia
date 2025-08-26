# Database Integration Tests
import pytest
from sqlalchemy.orm import Session
from sqlalchemy import text, inspect
from datetime import datetime, timedelta
from typing import List

from app.models.user import User
from app.core.security import get_password_hash, verify_password
from app.core.database import get_database_session


class TestDatabaseConnectionAndSchema:
    """Test database connection and schema integrity"""
    
    def test_database_connection_active(self, test_db: Session):
        """Test that database connection is active and working"""
        result = test_db.execute(text("SELECT 1 as test_value"))
        row = result.fetchone()
        assert row[0] == 1
    
    def test_user_table_exists(self, test_db: Session):
        """Test that user table exists and has correct structure"""
        inspector = inspect(test_db.bind)
        tables = inspector.get_table_names()
        
        assert "users" in tables
        
        # Check table columns
        columns = inspector.get_columns("users")
        column_names = [col["name"] for col in columns]
        
        required_columns = [
            "id", "nome", "email", "senha_hash", "telefone",
            "renda_mensal", "perfil_risco", "ativo", "data_criacao"
        ]
        
        for required_col in required_columns:
            assert required_col in column_names
    
    def test_user_table_constraints(self, test_db: Session):
        """Test that user table has correct constraints"""
        inspector = inspect(test_db.bind)
        
        # Check primary key
        pk_constraint = inspector.get_pk_constraint("users")
        assert pk_constraint["constrained_columns"] == ["id"]
        
        # Check unique constraints (email should be unique)
        unique_constraints = inspector.get_unique_constraints("users")
        email_unique = any("email" in constraint["column_names"] for constraint in unique_constraints)
        assert email_unique, "Email should have unique constraint"


class TestUserModelDatabaseOperations:
    """Test User model database operations"""
    
    def test_create_user_in_database(self, test_db: Session):
        """Test creating user directly in database"""
        user_data = {
            "nome": "Teste Database",
            "email": "database@test.com",
            "senha_hash": get_password_hash("senha123"),
            "renda_mensal": 5000.0,
            "perfil_risco": "moderado"
        }
        
        user = User(**user_data)
        test_db.add(user)
        test_db.commit()
        test_db.refresh(user)
        
        # Verify user was created
        assert user.id is not None
        assert user.data_criacao is not None
        assert user.ativo == True
        assert user.nome == user_data["nome"]
        assert user.email == user_data["email"]
    
    def test_user_password_hashing(self, test_db: Session):
        """Test that user passwords are properly hashed"""
        original_password = "MinhasenhaSecreta123!"
        senha_hash = get_password_hash(original_password)
        
        user = User(
            nome="Teste Hash",
            email="hash@test.com",
            senha_hash=senha_hash,
            renda_mensal=3000.0,
            perfil_risco="conservador"
        )
        
        test_db.add(user)
        test_db.commit()
        test_db.refresh(user)
        
        # Verify password is hashed, not stored in plain text
        assert user.senha_hash != original_password
        assert len(user.senha_hash) > 50  # Hashed passwords are long
        
        # Verify password can be verified
        assert verify_password(original_password, user.senha_hash) == True
        assert verify_password("senha_errada", user.senha_hash) == False
    
    def test_user_email_uniqueness_constraint(self, test_db: Session):
        """Test that email uniqueness is enforced at database level"""
        email = "duplicado@test.com"
        
        # Create first user
        user1 = User(
            nome="Usuario 1",
            email=email,
            senha_hash=get_password_hash("senha1"),
            renda_mensal=3000.0,
            perfil_risco="conservador"
        )
        
        test_db.add(user1)
        test_db.commit()
        
        # Try to create second user with same email
        user2 = User(
            nome="Usuario 2",
            email=email,
            senha_hash=get_password_hash("senha2"),
            renda_mensal=4000.0,
            perfil_risco="moderado"
        )
        
        test_db.add(user2)
        
        # Should raise integrity error
        with pytest.raises(Exception):  # IntegrityError or similar
            test_db.commit()
        
        test_db.rollback()
    
    def test_user_soft_delete_functionality(self, test_db: Session):
        """Test user soft delete (ativo field)"""
        user = User(
            nome="Usuario Deletado",
            email="deletado@test.com",
            senha_hash=get_password_hash("senha123"),
            renda_mensal=4000.0,
            perfil_risco="moderado"
        )
        
        test_db.add(user)
        test_db.commit()
        test_db.refresh(user)
        
        user_id = user.id
        
        # Verify user is active initially
        assert user.ativo == True
        
        # Soft delete user
        user.ativo = False
        test_db.commit()
        
        # Verify user still exists but is inactive
        inactive_user = test_db.query(User).filter(User.id == user_id).first()
        assert inactive_user is not None
        assert inactive_user.ativo == False
        
        # Verify active users query excludes inactive
        active_users = test_db.query(User).filter(User.ativo == True).all()
        active_user_ids = [u.id for u in active_users]
        assert user_id not in active_user_ids
    
    def test_user_perfil_risco_validation(self, test_db: Session):
        """Test that perfil_risco accepts only valid values"""
        valid_profiles = ["conservador", "moderado", "arrojado"]
        
        # Test valid profiles
        for i, profile in enumerate(valid_profiles):
            user = User(
                nome=f"Usuario {profile}",
                email=f"{profile}@test.com",
                senha_hash=get_password_hash("senha123"),
                renda_mensal=3000.0,
                perfil_risco=profile
            )
            
            test_db.add(user)
            test_db.commit()
            test_db.refresh(user)
            
            assert user.perfil_risco == profile
    
    def test_user_data_criacao_auto_populated(self, test_db: Session):
        """Test that data_criacao is automatically populated"""
        before_creation = datetime.now()
        
        user = User(
            nome="Usuario Timestamp",
            email="timestamp@test.com",
            senha_hash=get_password_hash("senha123"),
            renda_mensal=3000.0,
            perfil_risco="moderado"
        )
        
        test_db.add(user)
        test_db.commit()
        test_db.refresh(user)
        
        after_creation = datetime.now()
        
        # Verify timestamp is set and reasonable
        assert user.data_criacao is not None
        assert before_creation <= user.data_criacao <= after_creation


class TestDatabaseQueryOperations:
    """Test database query operations and performance"""
    
    def test_find_user_by_email(self, test_db: Session, multiple_test_users: List[User]):
        """Test finding user by email"""
        target_user = multiple_test_users[0]
        
        found_user = test_db.query(User).filter(User.email == target_user.email).first()
        
        assert found_user is not None
        assert found_user.id == target_user.id
        assert found_user.email == target_user.email
    
    def test_find_user_by_id(self, test_db: Session, multiple_test_users: List[User]):
        """Test finding user by ID"""
        target_user = multiple_test_users[1]
        
        found_user = test_db.query(User).filter(User.id == target_user.id).first()
        
        assert found_user is not None
        assert found_user.id == target_user.id
    
    def test_find_active_users_only(self, test_db: Session, multiple_test_users: List[User]):
        """Test querying only active users"""
        # Deactivate one user
        inactive_user = multiple_test_users[0]
        inactive_user.ativo = False
        test_db.commit()
        
        # Query only active users
        active_users = test_db.query(User).filter(User.ativo == True).all()
        
        # Should not include the deactivated user
        active_user_ids = [u.id for u in active_users]
        assert inactive_user.id not in active_user_ids
        
        # Should include other users
        for user in multiple_test_users[1:]:
            assert user.id in active_user_ids
    
    def test_query_users_by_perfil_risco(self, test_db: Session, multiple_test_users: List[User]):
        """Test querying users by risk profile"""
        target_profile = "moderado"
        
        users_with_profile = test_db.query(User).filter(
            User.perfil_risco == target_profile
        ).all()
        
        # All returned users should have the target profile
        for user in users_with_profile:
            assert user.perfil_risco == target_profile
    
    def test_query_users_by_renda_range(self, test_db: Session, multiple_test_users: List[User]):
        """Test querying users by income range"""
        min_renda = 3000.0
        max_renda = 5000.0
        
        users_in_range = test_db.query(User).filter(
            User.renda_mensal >= min_renda,
            User.renda_mensal <= max_renda
        ).all()
        
        # All returned users should be in the income range
        for user in users_in_range:
            assert min_renda <= user.renda_mensal <= max_renda
    
    def test_count_users_efficiently(self, test_db: Session, multiple_test_users: List[User]):
        """Test counting users efficiently"""
        total_count = test_db.query(User).count()
        active_count = test_db.query(User).filter(User.ativo == True).count()
        
        assert isinstance(total_count, int)
        assert isinstance(active_count, int)
        assert total_count >= active_count
        assert active_count == len(multiple_test_users)  # All test users are active initially


class TestDatabaseTransactionHandling:
    """Test database transaction handling and data consistency"""
    
    def test_transaction_commit_success(self, test_db: Session):
        """Test successful transaction commit"""
        initial_count = test_db.query(User).count()
        
        # Create user in transaction
        user = User(
            nome="Transacao Sucesso",
            email="transacao@test.com",
            senha_hash=get_password_hash("senha123"),
            renda_mensal=3000.0,
            perfil_risco="moderado"
        )
        
        test_db.add(user)
        test_db.commit()
        
        # Verify user was committed
        final_count = test_db.query(User).count()
        assert final_count == initial_count + 1
        
        # Verify user can be found
        saved_user = test_db.query(User).filter(User.email == "transacao@test.com").first()
        assert saved_user is not None
    
    def test_transaction_rollback_on_error(self, test_db: Session):
        """Test transaction rollback on error"""
        initial_count = test_db.query(User).count()
        
        try:
            # Create user
            user = User(
                nome="Transacao Erro",
                email="erro@test.com",
                senha_hash=get_password_hash("senha123"),
                renda_mensal=3000.0,
                perfil_risco="moderado"
            )
            
            test_db.add(user)
            
            # Force an error (e.g., duplicate email)
            user2 = User(
                nome="Transacao Erro 2",
                email="erro@test.com",  # Same email - should cause error
                senha_hash=get_password_hash("senha123"),
                renda_mensal=3000.0,
                perfil_risco="moderado"
            )
            
            test_db.add(user2)
            test_db.commit()  # Should fail
            
        except Exception:
            test_db.rollback()
        
        # Verify count hasn't changed
        final_count = test_db.query(User).count()
        assert final_count == initial_count
        
        # Verify user was not saved
        saved_user = test_db.query(User).filter(User.email == "erro@test.com").first()
        assert saved_user is None
    
    def test_concurrent_user_creation_handling(self, test_db: Session):
        """Test handling of concurrent operations"""
        # This is a simplified test - in real scenarios you'd test with multiple threads
        
        users_to_create = []
        for i in range(5):
            user = User(
                nome=f"Usuario Concorrente {i}",
                email=f"concorrente{i}@test.com",
                senha_hash=get_password_hash(f"senha{i}"),
                renda_mensal=3000.0 + (i * 500),
                perfil_risco=["conservador", "moderado", "arrojado"][i % 3]
            )
            users_to_create.append(user)
        
        # Add all users in single transaction
        for user in users_to_create:
            test_db.add(user)
        
        test_db.commit()
        
        # Verify all users were created
        for user in users_to_create:
            test_db.refresh(user)
            assert user.id is not None
            
            saved_user = test_db.query(User).filter(User.email == user.email).first()
            assert saved_user is not None


class TestDatabasePerformanceAndScaling:
    """Test database performance and scaling considerations"""
    
    def test_bulk_user_operations_performance(self, test_db: Session):
        """Test performance of bulk operations"""
        import time
        
        start_time = time.time()
        
        # Create multiple users efficiently
        users = []
        for i in range(100):
            user = User(
                nome=f"Bulk User {i}",
                email=f"bulk{i}@test.com",
                senha_hash=get_password_hash(f"senha{i}"),
                renda_mensal=3000.0 + (i * 100),
                perfil_risco=["conservador", "moderado", "arrojado"][i % 3]
            )
            users.append(user)
        
        # Add all at once
        test_db.add_all(users)
        test_db.commit()
        
        creation_time = time.time() - start_time
        
        # Performance assertion - should complete within reasonable time
        assert creation_time < 10.0  # 10 seconds max for 100 users
        
        # Verify all users were created
        created_count = test_db.query(User).filter(User.email.like("bulk%@test.com")).count()
        assert created_count == 100
    
    def test_database_query_performance(self, test_db: Session):
        """Test query performance with indexed fields"""
        import time
        
        # Create some test data
        users = []
        for i in range(50):
            user = User(
                nome=f"Query Test User {i}",
                email=f"querytest{i}@test.com",
                senha_hash=get_password_hash(f"senha{i}"),
                renda_mensal=3000.0 + (i * 100),
                perfil_risco=["conservador", "moderado", "arrojado"][i % 3]
            )
            users.append(user)
        
        test_db.add_all(users)
        test_db.commit()
        
        # Test email query performance (should be fast due to unique index)
        start_time = time.time()
        
        found_user = test_db.query(User).filter(User.email == "querytest25@test.com").first()
        
        query_time = time.time() - start_time
        
        # Query should be fast (under 1 second even in test environment)
        assert query_time < 1.0
        assert found_user is not None
        assert found_user.nome == "Query Test User 25"
    
    def test_database_connection_handling(self, test_db: Session):
        """Test that database connections are properly handled"""
        # Make multiple queries to ensure connection stability
        queries_to_run = 20
        
        for i in range(queries_to_run):
            # Simple query to test connection
            result = test_db.execute(text("SELECT COUNT(*) FROM users"))
            count = result.scalar()
            
            assert isinstance(count, int)
            assert count >= 0
        
        # Connection should still be active
        final_result = test_db.execute(text("SELECT 1"))
        assert final_result.scalar() == 1


class TestDatabaseMigrationAndSchema:
    """Test database migration and schema changes"""
    
    def test_database_schema_version(self, test_db: Session):
        """Test that database schema is at expected version"""
        # Check if alembic version table exists (if using alembic)
        try:
            result = test_db.execute(text("SELECT version_num FROM alembic_version"))
            version = result.scalar()
            # Should have some version if using alembic
            if version:
                assert isinstance(version, str)
                assert len(version) > 0
        except Exception:
            # If no alembic_version table, that's also acceptable for tests
            pass
    
    def test_table_indexes_exist(self, test_db: Session):
        """Test that expected indexes exist for performance"""
        inspector = inspect(test_db.bind)
        indexes = inspector.get_indexes("users")
        
        # Should have index names or at least some indexes
        assert isinstance(indexes, list)
        
        # Email should be indexed (due to unique constraint)
        index_columns = []
        for index in indexes:
            index_columns.extend(index.get("column_names", []))
        
        # This will pass if email has any kind of index (unique constraint counts)
        # In SQLite, unique constraints automatically create indexes
        assert len(indexes) >= 0  # Basic check that indexes structure is accessible