import time
import uuid
import logging
from typing import Optional, Dict, Any, Tuple

import bcrypt
import jwt
from fastapi import HTTPException, Request, status

from dynaagent.utils.config import settings

logger = logging.getLogger("dynaagent.auth.security")

AUTH_COOKIE_NAME = "dynaagent_access_token"

# Shared memory reference set during FastAPI startup
_auth_memory = None


def set_auth_memory(memory_manager) -> None:
    """Bind the HierarchicalMemory instance used for user lookup and token revocation."""
    global _auth_memory
    _auth_memory = memory_manager


def _get_memory():
    if _auth_memory is None:
        raise RuntimeError("Authentication memory store has not been initialized.")
    return _auth_memory


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    pw_bytes = password.encode("utf-8")
    if len(pw_bytes) > 72:
        raise ValueError("Password must not exceed 72 bytes.")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not hashed_password:
        return False
    pw_bytes = plain_password.encode("utf-8")
    if len(pw_bytes) > 72:
        return False
    try:
        return bcrypt.checkpw(pw_bytes, hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    user_id: str,
    email: str,
    expires_delta_minutes: Optional[int] = None,
) -> Tuple[str, str, int]:
    """Create a signed JWT access token. Returns (token, jti, expires_in_seconds)."""
    minutes = expires_delta_minutes if expires_delta_minutes is not None else settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    ttl_seconds = max(60, int(minutes * 60))
    now = int(time.time())
    exp = now + ttl_seconds
    jti = uuid.uuid4().hex
    payload = {
        "sub": user_id,
        "email": email,
        "jti": jti,
        "iat": now,
        "exp": exp,
        "type": "access",
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, ttl_seconds


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "jti"]},
        )
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def extract_token_from_request(request: Request, allow_query_token: bool = False) -> Optional[str]:
    """Extract JWT from Authorization Bearer header, HttpOnly cookie, or optional query param."""
    auth_header = request.headers.get("Authorization")
    if auth_header is not None:
        parts = auth_header.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Authorization header format. Expected 'Bearer <token>'.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return parts[1].strip()

    cookie_token = request.cookies.get(AUTH_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()

    if allow_query_token:
        q_token = request.query_params.get("token")
        if q_token:
            return q_token.strip()

    return None


def _is_revoked(jti: str) -> bool:
    mem = _get_memory()
    if mem.redis.is_token_jti_revoked(jti):
        return True
    return mem.sqlite.is_token_revoked(jti)


def sanitize_public_user(user_row: Dict[str, Any]) -> Dict[str, Any]:
    """Return user fields safe for API responses (never exposing password hashes)."""
    return {
        "id": user_row["id"],
        "full_name": user_row["full_name"],
        "email": user_row["email"],
        "is_active": bool(user_row.get("is_active", 1)),
        "created_at": user_row.get("created_at"),
        "updated_at": user_row.get("updated_at"),
    }


def validate_and_load_user(token: str) -> Dict[str, Any]:
    payload = decode_access_token(token)
    jti = payload.get("jti", "")
    user_id = payload.get("sub", "")

    if _is_revoked(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been terminated. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    mem = _get_memory()
    user_row = mem.sqlite.get_user_by_id(user_id)
    if not user_row or not user_row.get("is_active", 1):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return sanitize_public_user(user_row)


def revoke_request_token(request: Request) -> None:
    """Revoke the token attached to the incoming request (used on logout)."""
    try:
        token = extract_token_from_request(request)
    except HTTPException:
        return
    if not token:
        return
    try:
        payload = decode_access_token(token)
    except HTTPException:
        return

    jti = payload.get("jti")
    exp = float(payload.get("exp", time.time() + 60))
    if not jti:
        return

    mem = _get_memory()
    ttl = max(1, int(exp - time.time()))
    mem.redis.revoke_token_jti(jti, ttl=ttl)
    mem.sqlite.revoke_token(jti, expires_at=exp)


async def get_current_user(request: Request) -> Dict[str, Any]:
    """FastAPI dependency that strictly requires a valid authenticated user."""
    token = extract_token_from_request(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return validate_and_load_user(token)


async def get_optional_current_user(request: Request) -> Optional[Dict[str, Any]]:
    """
    FastAPI dependency for backward-compatible endpoints:
    - Returns None when no credentials are supplied (legacy/unauthenticated scope).
    - Raises 401 if credentials ARE supplied but are invalid, expired, or revoked.
    - Returns the public user dict when valid credentials are supplied.
    """
    allow_query = request.url.path.startswith("/api/stream/")
    token = extract_token_from_request(request, allow_query_token=allow_query)
    if not token:
        return None
    return validate_and_load_user(token)

