"""JWT token creation, validation, and refresh."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from loguru import logger

from config import settings


class JWTManager:
    def __init__(self):
        self.secret = settings.auth.jwt_secret
        self.algorithm = settings.auth.jwt_algorithm
        self.expire_minutes = settings.auth.access_token_expire_minutes

    def create_token(
        self,
        user_id: int,
        username: str,
        role: str,
        session_id: str,
        extra: Optional[dict] = None,
    ) -> str:
        now = datetime.now(timezone.utc)
        expire = now + timedelta(minutes=self.expire_minutes)

        payload = {
            "sub": str(user_id),
            "username": username,
            "role": role,
            "session_id": session_id,
            "iat": now,
            "exp": expire,
        }
        if extra:
            payload.update(extra)

        return jwt.encode(payload, self.secret, algorithm=self.algorithm)

    def verify_token(self, token: str) -> Optional[dict]:
        try:
            payload = jwt.decode(token, self.secret, algorithms=[self.algorithm])
            return payload
        except JWTError as e:
            logger.debug(f"JWT verification failed: {e}")
            return None

    def decode_token(self, token: str) -> dict:
        payload = self.verify_token(token)
        if not payload:
            raise ValueError("Invalid or expired token")
        return payload

    def create_api_key_token(self, user_id: int, username: str, role: str) -> str:
        payload = {
            "sub": str(user_id),
            "username": username,
            "role": role,
            "type": "api_key",
            "session_id": f"api_{username}",
        }
        return settings.auth.api_key_prefix + jwt.encode(
            payload, self.secret, algorithm=self.algorithm
        )

    def verify_api_key(self, api_key: str) -> Optional[dict]:
        if not api_key.startswith(settings.auth.api_key_prefix):
            return None
        token = api_key[len(settings.auth.api_key_prefix):]
        try:
            payload = jwt.decode(token, self.secret, algorithms=[self.algorithm])
            return payload
        except JWTError:
            return None


jwt_manager = JWTManager()
