import os
import logging
from datetime import timedelta
from dotenv import load_dotenv
from functools import lru_cache

# Load environment variables
load_dotenv()

class BaseConfig:
    """Base configuration with security defaults"""
    
    # Flask
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')
    DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    SECRET_KEY = os.getenv('SECRET_KEY')
    
    # Ensure SECRET_KEY is set
    if not SECRET_KEY:
        raise ValueError("SECRET_KEY environment variable not set")
    
    if len(SECRET_KEY) < 32:
        raise ValueError("SECRET_KEY must be at least 32 characters long")
    
    # Security
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max request size
    PREFERRED_URL_SCHEME = 'http'  # Changed for local development
    SESSION_COOKIE_SECURE = False  # Changed for local development
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    
    # JWT Configuration
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')
    JWT_ALGORITHM = os.getenv('JWT_ALGORITHM', 'HS256')
    JWT_EXPIRATION_HOURS = int(os.getenv('JWT_EXPIRATION_HOURS', 24))
    
    if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 32:
        raise ValueError("JWT_SECRET_KEY must be set and at least 32 characters")
    
    # Encryption
    ENCRYPTION_KEY = os.getenv('ENCRYPTION_KEY_256BIT')
    if not ENCRYPTION_KEY:
        raise ValueError("ENCRYPTION_KEY_256BIT environment variable not set")
    
    # Tableau Desktop Configuration
    TABLEAU_DESKTOP = os.getenv('TABLEAU_DESKTOP', 'False').lower() == 'true'
    TABLEAU_DATA_DIR = os.getenv('TABLEAU_DATA_DIR')
    TABLEAU_WORKBOOKS_DIR = os.getenv('TABLEAU_WORKBOOKS_DIR')
    TABLEAU_EXTRACTS_DIR = os.getenv('TABLEAU_EXTRACTS_DIR')
    
    # Slack (Optional)
    SLACK_WEBHOOK_URL = os.getenv('SLACK_WEBHOOK_URL')
    SLACK_BOT_TOKEN = os.getenv('SLACK_BOT_TOKEN')
    SLACK_TIMEOUT = 10
    
    # Database
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', 5432))
    DB_NAME = os.getenv('DB_NAME', 'crime_detection_db')
    DB_USER = os.getenv('DB_USER')
    DB_PASSWORD = os.getenv('DB_PASSWORD')
    DB_POOL_SIZE = int(os.getenv('DB_POOL_SIZE', 20))
    DB_MAX_OVERFLOW = int(os.getenv('DB_MAX_OVERFLOW', 40))
    
    # SQLAlchemy
    SQLALCHEMY_DATABASE_URI = (
        f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    )
    SQLALCHEMY_POOL_SIZE = DB_POOL_SIZE
    SQLALCHEMY_MAX_OVERFLOW = DB_MAX_OVERFLOW
    SQLALCHEMY_POOL_RECYCLE = 3600
    SQLALCHEMY_POOL_PRE_PING = True
    SQLALCHEMY_ECHO = False
    
    # Data Paths
    DATA_DIR = os.getenv('DATA_DIR', './data')
    HYPER_DIR = os.getenv('HYPER_DIR', './data/hyper_files')
    RAW_DATA_DIR = os.getenv('RAW_DATA_DIR', './data/raw')
    ARCHIVE_DIR = os.getenv('ARCHIVE_DIR', './data/archive')
    
    # Create directories if they don't exist
    for directory in [DATA_DIR, HYPER_DIR, RAW_DATA_DIR, ARCHIVE_DIR]:
        os.makedirs(directory, exist_ok=True)
    
    # Rate Limiting
    RATE_LIMIT_ENABLED = os.getenv('RATE_LIMIT_ENABLED', 'True').lower() == 'true'
    RATE_LIMIT_PER_MINUTE = int(os.getenv('RATE_LIMIT_PER_MINUTE', 60))
    RATE_LIMIT_PER_HOUR = int(os.getenv('RATE_LIMIT_PER_HOUR', 1000))
    RATELIMIT_STORAGE_URL = "memory://"
    
    # API Keys
    API_KEYS = set(os.getenv('API_KEYS', '').split(',')) if os.getenv('API_KEYS') else set()
    
    # ML Models
    MODEL_GNN_PATH = os.getenv('MODEL_GNN_PATH', './models/gnn_fraud_detector.pth')
    MODEL_XGBOOST_PATH = os.getenv('MODEL_XGBOOST_PATH', './models/xgboost_fraud_detector.pkl')
    MODEL_SCALER_PATH = os.getenv('MODEL_SCALER_PATH', './models/feature_scaler.pkl')
    
    # Feature Engineering
    FEATURE_WINDOW_DAYS = int(os.getenv('FEATURE_WINDOW_DAYS', 30))
    FEATURE_AGGREGATION_WINDOW = int(os.getenv('FEATURE_AGGREGATION_WINDOW', 3600))
    MIN_TRANSACTIONS_FOR_GRAPH = int(os.getenv('MIN_TRANSACTIONS_FOR_GRAPH', 10))
    
    # Risk Thresholds
    RISK_SCORE_THRESHOLD_LOW = int(os.getenv('RISK_SCORE_THRESHOLD_LOW', 30))
    RISK_SCORE_THRESHOLD_MEDIUM = int(os.getenv('RISK_SCORE_THRESHOLD_MEDIUM', 60))
    RISK_SCORE_THRESHOLD_HIGH = int(os.getenv('RISK_SCORE_THRESHOLD_HIGH', 80))
    RISK_SCORE_THRESHOLD_CRITICAL = int(os.getenv('RISK_SCORE_THRESHOLD_CRITICAL', 95))
    
    # Monitoring
    PROMETHEUS_PORT = int(os.getenv('PROMETHEUS_PORT', 9090))
    ENABLE_MONITORING = os.getenv('ENABLE_MONITORING', 'True').lower() == 'true'
    
    # Compliance
    GDPR_ENABLED = os.getenv('GDPR_ENABLED', 'True').lower() == 'true'
    PII_ENCRYPTION_ENABLED = os.getenv('PII_ENCRYPTION_ENABLED', 'True').lower() == 'true'
    DATA_RETENTION_DAYS = int(os.getenv('DATA_RETENTION_DAYS', 2555))
    AUDIT_LOGGING_ENABLED = os.getenv('AUDIT_LOGGING_ENABLED', 'True').lower() == 'true'
    
    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'


class DevelopmentConfig(BaseConfig):
    """Development configuration"""
    FLASK_ENV = 'development'
    DEBUG = True
    SESSION_COOKIE_SECURE = False
    PREFERRED_URL_SCHEME = 'http'


class TestingConfig(BaseConfig):
    """Testing configuration"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    DEBUG = True
    WTF_CSRF_ENABLED = False


class ProductionConfig(BaseConfig):
    """Production configuration with enhanced security"""
    FLASK_ENV = 'production'
    DEBUG = False
    PREFERRED_URL_SCHEME = 'https'
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'


@lru_cache(maxsize=1)
def get_config():
    """Get configuration based on environment"""
    env = os.getenv('FLASK_ENV', 'development')
    
    if env == 'development':
        return DevelopmentConfig()
    elif env == 'testing':
        return TestingConfig()
    else:
        return ProductionConfig()


# Global config instance
config = get_config()
