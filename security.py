"""Login and tokens for the API. Run this file to make the values for .env."""

import os
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from getpass import getpass

import bcrypt
import jwt
from flask import g, jsonify, request

AUDIENCE = "crime-detection-api"


class Security:
    def __init__(self, secret=None, user=None, password_hash=None):
        # Without a secret in .env, tokens stop working when the app restarts.
        self.secret = secret or os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(48)
        if len(self.secret) < 32:
            raise ValueError("JWT_SECRET_KEY must have at least 32 characters")
        self.user = user or os.getenv("API_USER", "analyst")
        self.password_hash = password_hash or os.getenv("API_PASSWORD_HASH")

    def login(self, user, password):
        """Return a token, or None when the login is wrong or not set up."""
        if not self.password_hash or not isinstance(user, str) or not isinstance(password, str):
            return None
        right = bcrypt.checkpw(password.encode()[:72], self.password_hash.encode())
        if not (right and secrets.compare_digest(user.encode(), self.user.encode())):
            return None
        now = datetime.now(timezone.utc)
        return jwt.encode({"sub": user, "iat": now, "exp": now + timedelta(hours=8), "aud": AUDIENCE},
                          self.secret, algorithm="HS256")

    def required(self, view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            kind, _, token = request.headers.get("Authorization", "").partition(" ")
            try:
                if kind.lower() != "bearer":
                    raise jwt.InvalidTokenError
                claims = jwt.decode(token, self.secret, algorithms=["HS256"], audience=AUDIENCE,
                                    options={"require": ["exp", "sub"]})
            except jwt.InvalidTokenError:
                return jsonify({"error": "Please log in"}), 401
            g.user = claims["sub"]
            return view(*args, **kwargs)
        return wrapped


if __name__ == "__main__":
    password = getpass("Choose an API password (8 to 72 characters): ")
    if not 8 <= len(password.encode()) <= 72:
        raise SystemExit("The password must have 8 to 72 characters")
    print(f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}")
    # Single quotes stop Docker and dotenv from changing the $ signs.
    print(f"API_PASSWORD_HASH='{bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()}'")
