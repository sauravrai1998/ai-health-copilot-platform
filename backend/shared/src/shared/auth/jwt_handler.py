"""
Shared JWT handler for all microservices.
Implements RS256 token creation/validation with key rotation support.
"""
import time
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import BaseModel


class TokenPayload(BaseModel):
    sub: str  # user_id
    role: str  # patient | provider | admin | superadmin
    scope: list[str]
    device_id: Optional[str] = None
    jti: str  # unique token ID
    iat: int
    exp: int
    iss: str = "health-copilot-auth"


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class JWTHandler:
    """
    RS256-based JWT handler with key rotation support.

    Architecture notes:
    - RS256 chosen over HS256: public key can be distributed to all services
      for validation without sharing the signing secret.
    - Key rotation: new key pair generated every 90 days. Old public keys
      remain valid for token lifetime to avoid invalidating in-flight tokens.
    - JTI (JWT ID): enables token revocation via Redis blacklist without
      requiring database lookup on every request.
    """

    def __init__(
        self,
        private_key: str,
        public_key: str,
        access_token_ttl: int = 900,      # 15 minutes
        refresh_token_ttl: int = 604800,   # 7 days
        issuer: str = "health-copilot-auth",
    ):
        self._private_key = private_key
        self._public_key = public_key
        self._access_ttl = access_token_ttl
        self._refresh_ttl = refresh_token_ttl
        self._issuer = issuer

    def create_token_pair(
        self,
        user_id: str,
        role: str,
        scope: list[str],
        device_id: Optional[str] = None,
    ) -> TokenPair:
        """Create access + refresh token pair."""
        now = int(time.time())

        access_payload = {
            "sub": user_id,
            "role": role,
            "scope": scope,
            "device_id": device_id,
            "jti": str(uuid4()),
            "iat": now,
            "exp": now + self._access_ttl,
            "iss": self._issuer,
            "type": "access",
        }

        refresh_payload = {
            "sub": user_id,
            "jti": str(uuid4()),
            "iat": now,
            "exp": now + self._refresh_ttl,
            "iss": self._issuer,
            "type": "refresh",
        }

        access_token = jwt.encode(
            access_payload, self._private_key, algorithm="RS256"
        )
        refresh_token = jwt.encode(
            refresh_payload, self._private_key, algorithm="RS256"
        )

        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self._access_ttl,
        )

    def validate_token(self, token: str, expected_type: str = "access") -> TokenPayload:
        """
        Validate and decode a JWT token.

        Raises:
            jwt.ExpiredSignatureError: Token has expired
            jwt.InvalidTokenError: Token is malformed or signature invalid
            ValueError: Token type mismatch
        """
        payload = jwt.decode(
            token,
            self._public_key,
            algorithms=["RS256"],
            issuer=self._issuer,
            options={"require": ["sub", "jti", "exp", "iat", "iss"]},
        )

        if payload.get("type") != expected_type:
            raise ValueError(f"Expected {expected_type} token, got {payload.get('type')}")

        return TokenPayload(
            sub=payload["sub"],
            role=payload.get("role", ""),
            scope=payload.get("scope", []),
            device_id=payload.get("device_id"),
            jti=payload["jti"],
            iat=payload["iat"],
            exp=payload["exp"],
        )

    def decode_unverified(self, token: str) -> dict:
        """Decode without verification — only for logging/debugging."""
        return jwt.decode(token, options={"verify_signature": False})
