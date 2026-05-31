"""认证与最小角色权限 API。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import DEMO_USERS, authenticate_user, create_access_token, get_current_user

router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(req: LoginRequest):
    user = authenticate_user(req.username, req.password)
    if not user:
        from fastapi import HTTPException

        raise HTTPException(401, "用户名或密码错误")

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": user,
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user


@router.get("/demo-users")
def demo_users():
    return [
        {
            "username": user["username"],
            "password": user["password"],
            "role": user["role"],
            "name": user["name"],
        }
        for user in DEMO_USERS
    ]
