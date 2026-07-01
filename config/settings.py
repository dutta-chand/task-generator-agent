"""
Configuration management for the Task Generation Agent.
All settings are loaded from environment variables.
"""

import os
from pathlib import Path
from dotenv import load_dotenv


# Load environment variables from .env file
ENV_FILE = Path(__file__).parent.parent / '.env'
load_dotenv(ENV_FILE)


class Config:
    """Base configuration class."""
    
    # Flask Configuration
    DEBUG = False
    TESTING = False
    
    # Database Configuration
    MYSQL_HOST = os.getenv('MYSQL_HOST', 'localhost')
    MYSQL_PORT = int(os.getenv('MYSQL_PORT', 3306))
    MYSQL_USER = os.getenv('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', '')
    MYSQL_DATABASE = os.getenv('MYSQL_DATABASE', 'leads')
    
    # SQLAlchemy Configuration
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@"
        f"{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
    )
    SQLALCHEMY_ECHO = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,
        'pool_recycle': 3600,
        'pool_pre_ping': True,
        'max_overflow': 20,
        'echo_pool': False,
    }
    
    # Groq API Configuration
    GROQ_API_KEY = os.getenv('GROQ_API_KEY', '')
    GROQ_MODEL = os.getenv('GROQ_MODEL', 'mixtral-8x7b-32768')
    GROQ_TIMEOUT = int(os.getenv('GROQ_TIMEOUT', 30))
    GROQ_MAX_RETRIES = int(os.getenv('GROQ_MAX_RETRIES', 3))
    GROQ_RETRY_DELAY = int(os.getenv('GROQ_RETRY_DELAY', 2))
    
    # Task Generation Configuration
    TASK_PRIORITY_LEVELS = ['high', 'medium', 'low']
    MAX_TASKS_PER_CUSTOMER = int(os.getenv('MAX_TASKS_PER_CUSTOMER', 5))
    MIN_CONVERSATION_LENGTH = int(os.getenv('MIN_CONVERSATION_LENGTH', 2))
    
    # Logging Configuration
    LOG_DIR = Path(__file__).parent.parent / 'logs'
    LOG_DIR.mkdir(exist_ok=True)
    LOG_FILE = LOG_DIR / 'task_generation_agent.log'
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    
    # Scheduler Configuration
    SCHEDULER_TIMEZONE = os.getenv('SCHEDULER_TIMEZONE', 'UTC')
    
    @classmethod
    def validate(cls):
        """Validate critical configuration values."""
        if not cls.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY environment variable is not set")
        if not cls.MYSQL_USER:
            raise ValueError("MYSQL_USER environment variable is not set")
        return True


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True
    SQLALCHEMY_ECHO = True


class ProductionConfig(Config):
    """Production configuration."""
    pass


class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    SQLALCHEMY_ECHO = False


def get_config():
    """Return appropriate config based on environment."""
    env = os.getenv('FLASK_ENV', 'production').lower()
    
    if env == 'development':
        return DevelopmentConfig
    elif env == 'testing':
        return TestingConfig
    else:
        return ProductionConfig