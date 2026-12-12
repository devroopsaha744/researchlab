"""Request identity.

Phase 1 runs single-tenant: every request resolves to a user row (created on first use). The `X-User-Email`
header lets several local users be simulated. All repositories filter by `user_id`, so plugging real auth
(e.g. NextAuth/JWT) into `current_user` later is the only change needed for multi-user isolation.
"""

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.database import get_session
from app.models.user import User


async def current_user(
    session: AsyncSession = Depends(get_session),
    x_user_email: str | None = Header(default=None),
) -> User:
    email = (x_user_email or get_settings().default_user_email).strip().lower()
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None:
        user = User(email=email, display_name=email.split("@")[0])
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user
