from collections.abc import AsyncGenerator

import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from motor.motor_asyncio import AsyncIOMotorDatabase
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import decode_token
from backend_db.db import get_db_session
from backend_db.db_interface import DBInterface
from backend_db.db_models import User, UserRole
from backend_db.mongo import get_mongo_database

_bearer_scheme = HTTPBearer()

_redis_pool: aioredis.Redis | None = None


async def get_pg_session() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_db_session():
        yield session


async def get_mongo() -> AsyncGenerator[AsyncIOMotorDatabase, None]:
    async for mongo_db in get_mongo_database():
        yield mongo_db


async def get_redis() -> AsyncGenerator[aioredis.Redis, None]:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(settings.redis_dsn, decode_responses=True)
    yield _redis_pool


async def get_db_interface(
    pg: AsyncSession = Depends(get_pg_session),
    mongo: AsyncIOMotorDatabase = Depends(get_mongo),
) -> DBInterface:
    return DBInterface(pg=pg, mongo=mongo)


async def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
    pg: AsyncSession = Depends(get_pg_session),
    redis: aioredis.Redis = Depends(get_redis),
) -> User:
    token = creds.credentials
    try:
        payload = decode_token(token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    # Check blacklist
    jti = payload.get("jti")
    if jti and await redis.exists(f"token_blacklist:{jti}"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")

    user_id = int(payload["sub"])
    user = await pg.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")
    return user


def require_roles(*roles: UserRole):
    """Dependency factory: raises 403 if the current user's role is not in the allowed set."""
    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return current_user
    return _check
