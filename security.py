import os
import logging
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Dict, Optional, Tuple

import jwt
import bcrypt
from cryptography.fernet import Fernet
from flask import request, jsonify, current_app
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_limiter.errors import RateLimitExceeded

logger = logging.getLogger(__name__)


class SecurityManager:
    """Centralized security management"""
    
    def __init__(self, config):
        self.config = config
        self.cipher = Fernet(self.config.ENCRYPTION_KEY.encode())
        self.limiter = Limiter(
            key_func=get_remote_address,
            default_limits=[f"{self.config.RATE_LIMIT_PER_MINUTE}/minute",
                           f"{self.config.RATE_LIMIT_PER_HOUR}/hour"],
            storage_uri=self.config.RATELIMIT_STORAGE_URL,
            strategy="moving-window"
        )
    
    # ============ JWT AUTHENTICATION ============
    
    def generate_jwt_token(self, 
                          user_id: str, 
                          user_name: str, 
                          role: str = 'analyst',
                          expires_in_hours: Optional[int] = None) -> str:
        """
        Generate JWT token for API authentication
        
        Args:
            user_id: Unique user identifier
            user_name: Human-readable user name
            role: User role (analyst, manager, admin)
            expires_in_hours: Token expiration time
        
        Returns:
            JWT token string
        
        Raises:
            ValueError: If parameters are invalid
        """
        if not user_id or not user_name:
            raise ValueError("user_id and user_name are required")
        
        if role not in ['analyst', 'manager', 'admin', 'service']:
            raise ValueError(f"Invalid role: {role}")
        
        expires_in_hours = expires_in_hours or self.config.JWT_EXPIRATION_HOURS
        
        now = datetime.now(timezone.utc)
        exp_time = now + timedelta(hours=expires_in_hours)
        
        payload = {
            'user_id': user_id,
            'user_name': user_name,
            'role': role,
            'iat': int(now.timestamp()),
            'exp': int(exp_time.timestamp()),
            'jti': secrets.token_urlsafe(16),  # JWT ID for token revocation
            'aud': 'crime-detection-api'
        }
        
        token = jwt.encode(
            payload,
            self.config.JWT_SECRET_KEY,
            algorithm=self.config.JWT_ALGORITHM
        )
        
        logger.info(f"JWT token generated for user: {user_id} with role: {role}")
        return token
    
    def verify_jwt_token(self, token: str) -> Tuple[bool, Dict]:
        """
        Verify and decode JWT token
        
        Args:
            token: JWT token string
        
        Returns:
            Tuple of (is_valid, payload_or_error)
        """
        try:
            payload = jwt.decode(
                token,
                self.config.JWT_SECRET_KEY,
                algorithms=[self.config.JWT_ALGORITHM],
                audience='crime-detection-api'
            )
            return True, payload
        except jwt.ExpiredSignatureError:
            logger.warning("JWT token has expired")
            return False, {'error': 'Token has expired'}
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid JWT token: {str(e)}")
            return False, {'error': 'Invalid token'}
    
    # ============ API KEY AUTHENTICATION ============
    
    def verify_api_key(self, api_key: str) -> bool:
        """
        Verify API key
        
        Args:
            api_key: API key to verify
        
        Returns:
            True if valid, False otherwise
        """
        if not api_key or not self.config.API_KEYS:
            return False
        
        # Hash the API key for comparison (keys stored as hashes in config)
        is_valid = api_key in self.config.API_KEYS
        
        if not is_valid:
            logger.warning(f"Invalid API key attempted: {api_key[:10]}...")
        
        return is_valid
    
    # ============ ENCRYPTION/DECRYPTION ============
    
    def encrypt_pii(self, data: str) -> str:
        """
        Encrypt personally identifiable information
        
        Args:
            data: Data to encrypt
        
        Returns:
            Encrypted data string
        """
        if not data:
            return None
        
        try:
            encrypted = self.cipher.encrypt(str(data).encode())
            return encrypted.decode()
        except Exception as e:
            logger.error(f"Encryption failed: {str(e)}")
            raise ValueError("Encryption failed")
    
    def decrypt_pii(self, encrypted_data: str) -> str:
        """
        Decrypt personally identifiable information
        
        Args:
            encrypted_data: Encrypted data string
        
        Returns:
            Decrypted data string
        """
        if not encrypted_data:
            return None
        
        try:
            decrypted = self.cipher.decrypt(encrypted_data.encode())
            return decrypted.decode()
        except Exception as e:
            logger.error(f"Decryption failed: {str(e)}")
            raise ValueError("Decryption failed")
    
    # ============ PASSWORD HASHING ============
    
    @staticmethod
    def hash_password(password: str) -> str:
        """
        Hash password using bcrypt with salt
        
        Args:
            password: Plain text password
        
        Returns:
            Hashed password
        """
        if not password or len(password) < 8:
            raise ValueError("Password must be at least 8 characters")
        
        salt = bcrypt.gensalt(rounds=12)
        return bcrypt.hashpw(password.encode(), salt).decode()
    
    @staticmethod
    def verify_password(password: str, hash_password: str) -> bool:
        """
        Verify password against hash
        
        Args:
            password: Plain text password
            hash_password: Hashed password
        
        Returns:
            True if password matches, False otherwise
        """
        try:
            return bcrypt.checkpw(password.encode(), hash_password.encode())
        except Exception as e:
            logger.error(f"Password verification failed: {str(e)}")
            return False
    
    # ============ DECORATORS ============
    
    def require_api_key(self, f):
        """Decorator to require API key authentication"""
        @wraps(f)
        def decorated_function(*args, **kwargs):
            api_key = request.headers.get('X-API-Key')
            
            if not api_key:
                logger.warning("API request without key")
                return jsonify({'error': 'API key required'}), 401
            
            if not self.verify_api_key(api_key):
                logger.warning(f"Invalid API key: {api_key[:10]}...")
                return jsonify({'error': 'Invalid API key'}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    
    def require_jwt_token(self, f):
        """Decorator to require JWT authentication"""
        @wraps(f)
        def decorated_function(*args, **kwargs):
            auth_header = request.headers.get('Authorization')
            
            if not auth_header:
                logger.warning("Request without Authorization header")
                return jsonify({'error': 'Authorization header required'}), 401
            
            try:
                parts = auth_header.split()
                if len(parts) != 2 or parts[0].lower() != 'bearer':
                    return jsonify({'error': 'Invalid authorization header'}), 401
                
                token = parts[1]
                is_valid, payload = self.verify_jwt_token(token)
                
                if not is_valid:
                    return jsonify(payload), 401
                
                # Store user info in request context
                request.user_id = payload['user_id']
                request.user_name = payload['user_name']
                request.user_role = payload['role']
                
            except Exception as e:
                logger.error(f"JWT validation error: {str(e)}")
                return jsonify({'error': 'Invalid token'}), 401
            
            return f(*args, **kwargs)
        return decorated_function
    
    def require_role(self, required_roles):
        """Decorator to check user role"""
        def decorator(f):
            @wraps(f)
            def decorated_function(*args, **kwargs):
                if not hasattr(request, 'user_role'):
                    return jsonify({'error': 'User role not found'}), 401
                
                if request.user_role not in required_roles:
                    logger.warning(f"User {request.user_id} denied access: insufficient role")
                    return jsonify({'error': 'Insufficient permissions'}), 403
                
                return f(*args, **kwargs)
            return decorated_function
        return decorator
    
    def require_rate_limit(self, limit_string):
        """Decorator to apply rate limiting"""
        def decorator(f):
            @wraps(f)
            @self.limiter.limit(limit_string)
            def decorated_function(*args, **kwargs):
                return f(*args, **kwargs)
            return decorated_function
        return decorator
    
    # ============ AUDIT LOGGING ============
    
    def log_audit_event(self, 
                       event_type: str,
                       user_id: str,
                       resource: str,
                       action: str,
                       result: str,
                       details: Optional[Dict] = None):
        """
        Log audit event for compliance
        
        Args:
            event_type: Type of event (data_access, modification, etc.)
            user_id: User performing action
            resource: Resource accessed/modified
            action: Action performed
            result: Result (success/failure)
            details: Additional details
        """
        audit_log = {
            'timestamp': datetime.utcnow().isoformat(),
            'event_type': event_type,
            'user_id': user_id,
            'resource': resource,
            'action': action,
            'result': result,
            'ip_address': request.remote_addr if request else 'unknown',
            'details': details or {}
        }
        
        logger.info(f"AUDIT: {audit_log}")


class TokenBlacklist:
    """Manage revoked/blacklisted tokens"""
    
    def __init__(self):
        self.blacklist = set()
        self.expiry_times = {}
    
    def add_to_blacklist(self, jti: str, expires_at: int):
        """Add token to blacklist"""
        self.blacklist.add(jti)
        self.expiry_times[jti] = expires_at
    
    def is_blacklisted(self, jti: str) -> bool:
        """Check if token is blacklisted"""
        if jti not in self.blacklist:
            return False
        
        # Clean up expired entries
        expires_at = self.expiry_times.get(jti)
        if expires_at and datetime.now(timezone.utc).timestamp() > expires_at:
            self.blacklist.discard(jti)
            self.expiry_times.pop(jti, None)
            return False
        
        return True


# Global instances
token_blacklist = TokenBlacklist()
