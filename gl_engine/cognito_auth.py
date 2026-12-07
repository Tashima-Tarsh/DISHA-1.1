"""AWS Cognito authentication for the STRIKE//OS production backend.

Verifies Cognito ID tokens against the user pool JWKS, enforces audience and
issuer claims, and maps authenticated Cognito sub identifiers to platform
scoped sessions. Fail-closed: any verification failure rejects the request.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import jwt
import requests
from fastapi import HTTPException, Header, status
from pydantic import BaseModel, Field

from .provenance import unverified_provenance
@dataclass
class CognitoConfig:
    region: str
    user_pool_id: str
    app_client_id: str
    jwks_url: str
    issuer: str
    cache_ttl_seconds: int = 3600


class CognitoPublicKeys:
    """In-memory JWKS cache with time-bounded refresh and thread-safe access."""

    def __init__(self, config: CognitoConfig) -> None:
        self._config = config
        self._keys: dict[str, dict] = {}
        self._fetched_at: Optional[float] = None
        self._lock = threading.RLock()

    def _is_stale(self) -> bool:
        if self._fetched_at is None:
            return True
        return (time.time() - self._fetched_at) > self._config.cache_ttl_seconds

    def fetch(self) -> dict[str, dict]:
        with self._lock:
            if not self._is_stale() and self._keys:
                return self._keys
            try:
                response = requests.get(self._config.jwks_url, timeout=10)
                response.raise_for_status()
                jwks = response.json()
            except Exception as exc:  # pragma: no cover - network dependent
                if self._keys:
                    return self._keys
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Cognito JWKS unavailable; authentication cannot proceed",
                ) from exc
            self._keys = {k["kid"]: k for k in jwks.get("keys", []) if k.get("kid")}
            self._fetched_at = time.time()
            return self._keys

    def get_key(self, kid: str) -> Optional[dict]:
        keys = self.fetch()
        return keys.get(kid)


class CognitoTokenClaims(BaseModel):
    sub: str
    aud: str
    iss: str
    exp: int
    token_use: str
    email: Optional[str] = None
    username: Optional[str] = None
    auth_time: Optional[int] = None


class CognitoAuthenticator:
    """Verifies Cognito ID tokens and returns authenticated session claims."""

    def __init__(self, config: CognitoConfig) -> None:
        self._config = config
        self._keys = CognitoPublicKeys(config)

    def verify_id_token(self, token: str) -> CognitoTokenClaims:
        try:
            unverified_header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Malformed ID token",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            ) from exc

        kid = unverified_header.get("kid")
        if not kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="ID token missing key identifier",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            )

        jwk = self._keys.get_key(kid)
        if jwk is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="ID token signing key not found in Cognito JWKS",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            )

        try:
            public_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(jwk))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to construct Cognito verification key",
            ) from exc

        try:
            payload = jwt.decode(
                token,
                public_key,
                algorithms=["RS256"],
                audience=self._config.app_client_id,
                issuer=self._config.issuer,
                options={"require": ["exp", "iss", "aud", "sub", "token_use"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="ID token expired",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            ) from exc
        except jwt.InvalidAudienceError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="ID token audience mismatch",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            ) from exc
        except jwt.InvalidIssuerError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="ID token issuer mismatch",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            ) from exc
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="ID token verification failed",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            ) from exc

        if payload.get("token_use") != "id":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token is not an ID token",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            )

        claims = CognitoTokenClaims(
            sub=str(payload["sub"]),
            aud=str(payload["aud"]),
            iss=str(payload["iss"]),
            exp=int(payload["exp"]),
            token_use=str(payload["token_use"]),
            email=payload.get("email"),
            username=payload.get("cognito:username") or payload.get("email"),
            auth_time=payload.get("auth_time"),
        )
        return claims

    def bearer_token(self, authorization: Optional[str]) -> str:
        if not authorization:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing Authorization header",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            )
        parts = authorization.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Authorization header format; expected Bearer <token>",
                headers={"WWW-Authenticate": 'Bearer realm="cognito"'},
            )
        return parts[1]


def cognito_config_from_env() -> CognitoConfig:
    """Build Cognito configuration from environment variables.

    Required: AWS_REGION (default ap-southeast-2), COGNITO_USER_POOL_ID,
    COGNITO_APP_CLIENT_ID.
    """
    import os

    region = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2"))
    user_pool_id = os.getenv("COGNITO_USER_POOL_ID", "")
    app_client_id = os.getenv("COGNITO_APP_CLIENT_ID", "")
    if not user_pool_id or not app_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cognito not configured: set COGNITO_USER_POOL_ID and COGNITO_APP_CLIENT_ID",
        )
    jwks_url = f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}/.well-known/jwks.json"
    issuer = f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}"
    return CognitoConfig(
        region=region,
        user_pool_id=user_pool_id,
        app_client_id=app_client_id,
        jwks_url=jwks_url,
        issuer=issuer,
    )


class AuthSession(BaseModel):
    user_sub: str = Field(..., description="Cognito subject identifier")
    username: Optional[str] = None
    email: Optional[str] = None
    authenticated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    provenance: dict = Field(default_factory=unverified_provenance().model_dump)


def require_auth(authorization: Optional[str] = Header(default=None)) -> AuthSession:
    """FastAPI dependency: verify a Cognito Bearer ID token and return the session."""
    auth = CognitoAuthenticator(cognito_config_from_env())
    token = auth.bearer_token(authorization)
    claims = auth.verify_id_token(token)
    return AuthSession(user_sub=claims.sub, username=claims.username, email=claims.email)
