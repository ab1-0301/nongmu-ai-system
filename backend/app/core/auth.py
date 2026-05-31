"""简易认证与角色权限控制。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Optional

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


AUTH_SECRET = os.environ.get("AGRI_AI_AUTH_SECRET", "agri-ai-demo-secret")
TOKEN_TTL_SECONDS = int(os.environ.get("AGRI_AI_TOKEN_TTL", "43200"))

ROLE_LABELS = {
    "admin": "系统管理员",
    "operator": "流程操作员",
    "data_admin": "数据管理员",
    "viewer": "只读访客",
}

DEMO_USERS = [
    {"username": "admin", "password": "admin123", "role": "admin", "name": "系统管理员"},
    {"username": "operator", "password": "operator123", "role": "operator", "name": "流程操作员"},
    {"username": "data_admin", "password": "data123", "role": "data_admin", "name": "数据管理员"},
    {"username": "viewer", "password": "viewer123", "role": "viewer", "name": "只读访客"},
]

security = HTTPBearer(auto_error=False)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * ((4 - len(value) % 4) % 4)
    return base64.urlsafe_b64decode((value + padding).encode("utf-8"))


def _sign(value: str) -> str:
    digest = hmac.new(AUTH_SECRET.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).digest()
    return _b64url(digest)


def authenticate_user(username: str, password: str) -> Optional[dict[str, Any]]:
    for user in DEMO_USERS:
        if user["username"] == username and user["password"] == password:
            return {
                "username": user["username"],
                "role": user["role"],
                "name": user["name"],
                "role_label": ROLE_LABELS.get(user["role"], user["role"]),
            }
    return None


def create_access_token(user: dict[str, Any]) -> str:
    payload = {
        "sub": user["username"],
        "role": user["role"],
        "name": user["name"],
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    payload_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    payload_b64 = _b64url(payload_text.encode("utf-8"))
    return f"{payload_b64}.{_sign(payload_b64)}"


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload_b64, signature = token.split(".", 1)
    except ValueError as exc:
        raise HTTPException(401, "无效令牌") from exc

    if not hmac.compare_digest(_sign(payload_b64), signature):
        raise HTTPException(401, "令牌签名无效")

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(401, "令牌解析失败") from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(401, "令牌已过期")

    return {
        "username": payload["sub"],
        "role": payload["role"],
        "name": payload["name"],
        "role_label": ROLE_LABELS.get(payload["role"], payload["role"]),
    }


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[dict[str, Any]]:
    if credentials is None:
        return None
    return decode_access_token(credentials.credentials)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict[str, Any]:
    if credentials is None:
        raise HTTPException(401, "请先登录")
    return decode_access_token(credentials.credentials)


def require_roles(*roles: str):
    allowed = set(roles)

    def dependency(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user["role"] == "admin" or user["role"] in allowed:
            return user
        raise HTTPException(403, "当前账号没有此操作权限")

    return dependency
