import re
import uuid
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator

from dynaagent.auth.security import (
    AUTH_COOKIE_NAME,
    create_access_token,
    get_current_user,
    hash_password,
    revoke_request_token,
    sanitize_public_user,
    verify_password,
    _get_memory,
)
from dynaagent.utils.config import settings

logger = logging.getLogger("dynaagent.auth.routes")

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_password_strength(pw: str) -> str:
    if len(pw) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(pw.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 bytes.")
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise ValueError("Password must contain at least one letter and one number.")
    return pw


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=72)
    confirm_password: Optional[str] = Field(default=None)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = re.sub(r"\s+", " ", v).strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    current_password: Optional[str] = Field(default=None)
    new_password: Optional[str] = Field(default=None, min_length=8, max_length=72)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = re.sub(r"\s+", " ", v).strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("new_password")
    @classmethod
    def check_new_pw(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validate_password_strength(v)


def _set_auth_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        path="/",
    )


def _register_impl(req: RegisterRequest):
    if req.confirm_password is not None and req.password != req.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    mem = _get_memory()
    existing = mem.sqlite.get_user_by_email(req.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    hashed_pw = hash_password(req.password)
    user = mem.sqlite.create_user(
        user_id=user_id,
        full_name=req.full_name,
        email=req.email,
        hashed_password=hashed_pw,
    )

    return {
        "message": "Account created successfully! Please log in to continue.",
        "user": sanitize_public_user(user),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(req: RegisterRequest):
    return _register_impl(req)


@router.post("/signup", status_code=status.HTTP_201_CREATED)
async def signup_alias(req: RegisterRequest):
    return _register_impl(req)


@router.post("/login")
async def login(req: LoginRequest, response: Response):
    mem = _get_memory()
    user_row = mem.sqlite.get_user_by_email(req.email)
    if not user_row or not verify_password(req.password, user_row.get("hashed_password", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user_row.get("is_active", 1):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    token, _, expires_in = create_access_token(user_id=user_row["id"], email=user_row["email"])
    _set_auth_cookie(response, token, expires_in)

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": sanitize_public_user(user_row),
    }


@router.post("/logout")
async def logout(request: Request, response: Response):
    revoke_request_token(request)
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully."}


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return {"user": current_user}


@router.put("/profile")
@router.patch("/me")
async def update_profile(req: ProfileUpdateRequest, current_user: dict = Depends(get_current_user)):
    mem = _get_memory()
    new_hashed = None

    if req.new_password is not None:
        if not req.current_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is required to set a new password.",
            )
        user_row = mem.sqlite.get_user_by_id(current_user["id"])
        if not user_row or not verify_password(req.current_password, user_row.get("hashed_password", "")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        new_hashed = hash_password(req.new_password)

    updated = mem.sqlite.update_user_profile(
        user_id=current_user["id"],
        full_name=req.full_name,
        hashed_password=new_hashed,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"user": sanitize_public_user(updated)}

