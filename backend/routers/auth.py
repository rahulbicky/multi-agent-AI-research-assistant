"""Authentication router — user registration, login, and session profile."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.deps import get_user_id
from core import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])


class AuthCredentials(BaseModel):
    username: str = Field(..., min_length=3, max_length=48)
    password: str = Field(..., min_length=8, max_length=128)


@router.post("/register")
def register(req: AuthCredentials):
    try:
        user = auth.register_user(req.username, req.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    token = auth.create_access_token(user["user_id"], user["username"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/login")
def login(req: AuthCredentials):
    user = auth.authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = auth.create_access_token(user["user_id"], user["username"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me")
def me(user_id: str = Depends(get_user_id)):
    if user_id == "local":
        return {"user_id": "local", "username": "local", "authenticated": False, "mode": "local"}
    user = auth.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    return {**user, "authenticated": True, "mode": "token"}


@router.post("/logout")
def logout():
    return {"ok": True}
