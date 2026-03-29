import os
from datetime import timedelta
from typing import Dict, Any

class Config:
    """
    Base Configuration.
    Common settings for all environments.
    """
    # Security
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-prod'
    
    # Database
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # JWT Authentication
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-change-in-prod'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=60)
    
class DevelopmentConfig(Config):
    """
    Development specific configuration.
    Enables debugging and uses local SQLite DB.
    """
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(Config.BASE_DIR, 'hospital.db')

class ProductionConfig(Config):
    """
    Production specific configuration.
    Requires environment variables for critical secrets.
    """
    DEBUG = False
    # In production, use a robust DB like PostgreSQL
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///' + os.path.join(Config.BASE_DIR, 'hospital.db')

# Dictionary to map environment names to config objects
config_map: Dict[str, Any] = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
