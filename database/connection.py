"""
Database connection management using SQLAlchemy.
Handles connection pooling and lifecycle management.
"""

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.pool import QueuePool

from config.settings import Config
from utils.logger import setup_logger


logger = setup_logger(__name__)


class DatabaseManager:
    """Manages database connections and sessions."""
    
    _instance = None
    _engine = None
    _session_factory = None
    
    def __new__(cls):
        """Implement singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize_engine()
        return cls._instance
    
    def _initialize_engine(self):
        """Initialize SQLAlchemy engine with connection pooling."""
        try:
            self._engine = create_engine(
                Config.SQLALCHEMY_DATABASE_URI,
                poolclass=QueuePool,
                **Config.SQLALCHEMY_ENGINE_OPTIONS
            )
            
            self._session_factory = scoped_session(
                sessionmaker(bind=self._engine, expire_on_commit=False)
            )
            
            logger.info("Database engine initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize database engine: {e}")
            raise
    
    @property
    def engine(self):
        """Get SQLAlchemy engine."""
        return self._engine
    
    @property
    def session_factory(self):
        """Get session factory."""
        return self._session_factory
    
    def get_session(self):
        """Get a new database session."""
        return self._session_factory()
    
    def close_session(self):
        """Close the current session."""
        self._session_factory.remove()
    
    def test_connection(self):
        """Test database connectivity."""
        session = None
        try:
            session = self.get_session()
            session.execute(text("SELECT 1"))
            logger.info("Database connection test successful")
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            raise
        finally:
            if session:
                self.close_session()
    
    def table_exists(self, table_name):
        """Check if a table exists in the database."""
        try:
            inspector = inspect(self._engine)
            return table_name in inspector.get_table_names()
        except Exception as e:
            logger.error(f"Failed to check table existence: {e}")
            return False
    
    def dispose(self):
        """Dispose of all connections in the pool."""
        if self._engine:
            self._engine.dispose()
            logger.info("Database connections disposed")


# Create global database manager instance
db_manager = DatabaseManager()