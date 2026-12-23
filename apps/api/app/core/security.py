from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.models.domain import AuditLog, TenantModule, User

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1)
    return f"scrypt${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt, expected_hex = stored.split("$")
        if algo != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.id,
        "tenant_id": user.tenant_id,
        "role": user.role,
        "email": user.email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-Id"),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is not None:
        try:
            payload = jwt.decode(credentials.credentials, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            user_id = payload.get("sub")
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc
        result = await db.execute(select(User).where(User.id == user_id, User.is_active.is_(True)))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        if x_tenant_id and user.role in ("SUPER_ADMIN", "BILLING_BUREAU_ADMIN"):
            user._effective_tenant_id = x_tenant_id  # type: ignore[attr-defined]
        else:
            user._effective_tenant_id = user.tenant_id  # type: ignore[attr-defined]
        return user

    # Demo convenience fallback: default to Practice Owner in active/requested tenant
    stmt = select(User).where(User.is_active.is_(True))
    if x_tenant_id:
        stmt = stmt.where(User.tenant_id == x_tenant_id)
    stmt = stmt.order_by(User.created_at.asc())
    result = await db.execute(stmt)
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    user._effective_tenant_id = x_tenant_id or user.tenant_id  # type: ignore[attr-defined]
    return user


def effective_tenant_id(user: User) -> str:
    return getattr(user, "_effective_tenant_id", user.tenant_id)


async def log_audit(
    db: AsyncSession,
    *,
    tenant_id: str,
    actor_user_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    is_break_glass: bool = False,
    break_glass_reason: str | None = None,
    metadata: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    entry = AuditLog(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        is_break_glass=is_break_glass,
        break_glass_reason=break_glass_reason,
        ip_address=request.client.host if request and request.client else "127.0.0.1",
        details=metadata or {},
    )
    db.add(entry)
    await db.flush()
    return entry


def require_module(module_key: str):
    async def _check(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        tid = effective_tenant_id(user)
        res = await db.execute(
            select(TenantModule).where(
                TenantModule.tenant_id == tid,
                TenantModule.module_key == module_key,
                TenantModule.is_enabled.is_(True),
            )
        )
        if not res.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Module '{module_key}' is not active in this practice's subscription package.",
            )
        return user

    return _check
