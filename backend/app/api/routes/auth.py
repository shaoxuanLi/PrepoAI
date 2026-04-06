import math

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query, status
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db_interface, get_pg_session, get_redis, require_roles
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    verify_password,
)
from app.schemas.domain import (
    AdminCreateUser,
    ChangePasswordRequest,
    LogoutRequest,
    RefreshTokenRequest,
    Token,
    UpdateActiveRequest,
    UpdatePointsRequest,
    UpdateRoleRequest,
    UserLogin,
    UserRead,
    UserRegister,
    UserUpdateMe,
)
from backend_db.db_interface import DBInterface
from backend_db.db_models import User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 2.1 POST /register
# -------------------------------------------------------------------------
@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register_user(
    payload: UserRegister,
    dbi: DBInterface = Depends(get_db_interface),
):
    # Verify organization exists
    org = await dbi.get_organization(org_id=payload.organization_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    if await dbi.check_user_exists(username=payload.username, email=payload.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User already exists")

    user = await dbi.create_user(
        username=payload.username,
        email=payload.email,
        password_hash=get_password_hash(payload.password),
        role=UserRole.ANNOTATOR,
        organization_id=payload.organization_id,
    )
    return user


# -------------------------------------------------------------------------
# 2.2 POST /login
# -------------------------------------------------------------------------
@router.post("/login")
async def login_user(
    payload: UserLogin,
    pg: AsyncSession = Depends(get_pg_session),
):
    stmt = select(User).where(User.username == payload.username)
    user = (await pg.execute(stmt)).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    access = create_access_token(subject=str(user.id), role=user.role.value, org_id=user.organization_id)
    refresh = create_refresh_token(subject=str(user.id), role=user.role.value, org_id=user.organization_id)

    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
    }


# -------------------------------------------------------------------------
# 2.3 POST /refresh
# -------------------------------------------------------------------------
@router.post("/refresh")
async def refresh_token(
    payload: RefreshTokenRequest,
    pg: AsyncSession = Depends(get_pg_session),
    redis: aioredis.Redis = Depends(get_redis),
):
    try:
        data = decode_token(payload.refresh_token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    if data.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    user_id = int(data["sub"])
    user = await pg.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    access = create_access_token(subject=str(user.id), role=user.role.value, org_id=user.organization_id)
    refresh = create_refresh_token(subject=str(user.id), role=user.role.value, org_id=user.organization_id)

    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
    }


# -------------------------------------------------------------------------
# 2.4 POST /logout
# -------------------------------------------------------------------------
@router.post("/logout")
async def logout(
    payload: LogoutRequest,
    current_user: User = Depends(get_current_user),
    redis: aioredis.Redis = Depends(get_redis),
):
    # Blacklist the refresh token
    try:
        data = decode_token(payload.refresh_token)
        ttl = max(int(data.get("exp", 0) - __import__("time").time()), 1)
        jti = data.get("jti", payload.refresh_token[:32])
        await redis.setex(f"token_blacklist:{jti}", ttl, "1")
    except JWTError:
        pass

    return {"message": "Successfully logged out"}


# -------------------------------------------------------------------------
# 2.5 GET /me
# -------------------------------------------------------------------------
@router.get("/me", response_model=UserRead)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


# -------------------------------------------------------------------------
# 2.6 PATCH /me
# -------------------------------------------------------------------------
@router.patch("/me", response_model=UserRead)
async def update_me(
    payload: UserUpdateMe,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    if payload.email is not None:
        if await dbi.check_email_in_use(email=payload.email, exclude_user_id=current_user.id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already in use")
        current_user = await dbi.update_user_email(user=current_user, email=payload.email)
    return current_user


# -------------------------------------------------------------------------
# 2.7 POST /me/change-password
# -------------------------------------------------------------------------
@router.post("/me/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    if not verify_password(payload.old_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Old password is incorrect")
    if payload.old_password == payload.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must differ from old")
    await dbi.update_user_password(user=current_user, password_hash=get_password_hash(payload.new_password))
    return {"message": "Password changed successfully"}


# -------------------------------------------------------------------------
# 2.8 GET /me/stats
# -------------------------------------------------------------------------
@router.get("/me/stats")
async def get_my_stats(
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
):
    from datetime import datetime
    sd = datetime.fromisoformat(start_date) if start_date else None
    ed = datetime.fromisoformat(end_date) if end_date else None
    return await dbi.get_user_stats(user_id=current_user.id, start_date=sd, end_date=ed)


# -------------------------------------------------------------------------
# 2.9 GET /users
# -------------------------------------------------------------------------
@router.get("/users")
async def list_users(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    role: UserRole | None = Query(None),
    is_active: bool | None = Query(None),
    search: str | None = Query(None),
    sort_by: str = Query("id"),
    order: str = Query("asc"),
):
    users, total = await dbi.list_users(
        organization_id=current_user.organization_id,
        page=page,
        page_size=page_size,
        role=role,
        is_active=is_active,
        search=search,
        sort_by=sort_by,
        order=order,
    )
    return {
        "items": [UserRead.model_validate(u) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 2.10 GET /users/{user_id}
# -------------------------------------------------------------------------
@router.get("/users/{user_id}", response_model=UserRead)
async def get_user(
    user_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    user = await dbi.get_user(user_id=user_id)
    if not user or user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


# -------------------------------------------------------------------------
# 2.11 PATCH /users/{user_id}/role
# -------------------------------------------------------------------------
@router.patch("/users/{user_id}/role", response_model=UserRead)
async def update_user_role(
    user_id: int,
    payload: UpdateRoleRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change own role")
    user = await dbi.get_user(user_id=user_id)
    if not user or user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return await dbi.update_user_role(user=user, role=payload.role)


# -------------------------------------------------------------------------
# 2.12 PATCH /users/{user_id}/active
# -------------------------------------------------------------------------
@router.patch("/users/{user_id}/active", response_model=UserRead)
async def update_user_active(
    user_id: int,
    payload: UpdateActiveRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot disable own account")
    user = await dbi.get_user(user_id=user_id)
    if not user or user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return await dbi.update_user_active(user=user, is_active=payload.is_active)


# -------------------------------------------------------------------------
# 2.13 PATCH /users/{user_id}/points
# -------------------------------------------------------------------------
@router.patch("/users/{user_id}/points", response_model=UserRead)
async def update_user_points(
    user_id: int,
    payload: UpdatePointsRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    user = await dbi.get_user(user_id=user_id)
    if not user or user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    try:
        return await dbi.adjust_user_points(user=user, delta=payload.delta, reason=payload.reason)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# -------------------------------------------------------------------------
# 2.14 DELETE /users/{user_id}
# -------------------------------------------------------------------------
@router.delete("/users/{user_id}", status_code=status.HTTP_200_OK)
async def delete_user(
    user_id: int,
    hard: bool = Query(False),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete own account")
    user = await dbi.get_user(user_id=user_id)
    if not user or user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await dbi.delete_user(user=user, hard=hard)
    return {"message": "User deleted"}


# -------------------------------------------------------------------------
# 2.15 GET /users/{user_id}/stats
# -------------------------------------------------------------------------
@router.get("/users/{user_id}/stats")
async def get_user_stats(
    user_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
):
    user = await dbi.get_user(user_id=user_id)
    if not user or user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    from datetime import datetime
    sd = datetime.fromisoformat(start_date) if start_date else None
    ed = datetime.fromisoformat(end_date) if end_date else None
    stats = await dbi.get_user_stats(user_id=user_id, start_date=sd, end_date=ed)
    stats.pop("earnings", None)
    return stats


# -------------------------------------------------------------------------
# 2.16 POST /users (admin create user)
# -------------------------------------------------------------------------
@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def admin_create_user(
    payload: AdminCreateUser,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    org = await dbi.get_organization(org_id=payload.organization_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    if await dbi.check_user_exists(username=payload.username, email=payload.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User already exists")
    return await dbi.create_user(
        username=payload.username,
        email=payload.email,
        password_hash=get_password_hash(payload.password),
        role=payload.role,
        organization_id=payload.organization_id,
    )
