import asyncio
import datetime as dt
import logging
import secrets
import string
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_access_token, get_current_user
from .bot import TelegramPoller
from .config import settings
from .database import Base, engine, get_session
from .models import AuthSession, AuthStatus, ShortLink, User
from .schemas import (
    AuthRequestResponse,
    AuthStatusResponse,
    ShortLinkCreate,
    ShortLinkListResponse,
    ShortLinkResponse,
    StatsResponse,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("shorty")

poller = TelegramPoller()


def generate_slug(length: int = 7) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def build_bot_link(code: str) -> str:
    return f"https://t.me/{settings.bot_username}?start={code}"


async def init_models() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:
    await init_models()
    await poller.start()


@app.on_event("shutdown")
async def on_shutdown() -> None:
    await poller.stop()


@app.post("/auth/request", response_model=AuthRequestResponse)
async def auth_request(session: AsyncSession = Depends(get_session)) -> AuthRequestResponse:
    code = secrets.token_urlsafe(8)
    now = dt.datetime.utcnow()
    expires_at = now + dt.timedelta(seconds=settings.login_ttl_seconds)
    auth_session = AuthSession(code=code, status=AuthStatus.pending, created_at=now, expires_at=expires_at)
    session.add(auth_session)
    await session.commit()
    return AuthRequestResponse(code=code, bot_link=build_bot_link(code), expires_at=expires_at)


@app.get("/auth/status", response_model=AuthStatusResponse)
async def auth_status(code: str, session: AsyncSession = Depends(get_session)) -> AuthStatusResponse:
    result = await session.execute(select(AuthSession).where(AuthSession.code == code))
    auth_session = result.scalar_one_or_none()
    if not auth_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Code not found")
    if auth_session.status == AuthStatus.confirmed and auth_session.user_id:
        token = create_access_token(auth_session.user_id)
        return AuthStatusResponse(status=auth_session.status, access_token=token, token_type="bearer")
    if auth_session.expires_at < dt.datetime.utcnow() and auth_session.status == AuthStatus.pending:
        auth_session.status = AuthStatus.expired
        await session.commit()
    return AuthStatusResponse(status=auth_session.status)


@app.get("/users/me")
async def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "telegram_id": user.telegram_id, "username": user.username}


@app.post("/links", response_model=ShortLinkResponse)
async def create_link(
    payload: ShortLinkCreate,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ShortLinkResponse:
    slug = payload.slug or generate_slug()
    link = ShortLink(slug=slug, target_url=str(payload.target_url), user_id=user.id)
    session.add(link)
    try:
        await session.commit()
        await session.refresh(link)
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Slug already exists")
    return ShortLinkResponse.model_validate(link)


@app.get("/links", response_model=ShortLinkListResponse)
async def list_links(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ShortLinkListResponse:
    result = await session.execute(select(ShortLink).where(ShortLink.user_id == user.id))
    links = result.scalars().all()
    return ShortLinkListResponse(items=[ShortLinkResponse.model_validate(l) for l in links])


@app.delete("/links/{link_id}")
async def delete_link(
    link_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    result = await session.execute(
        select(ShortLink).where(ShortLink.id == link_id, ShortLink.user_id == user.id)
    )
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    await session.delete(link)
    await session.commit()
    return {"status": "ok"}


@app.get("/links/{link_id}/stats", response_model=StatsResponse)
async def link_stats(
    link_id: int,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> StatsResponse:
    result = await session.execute(
        select(ShortLink).where(ShortLink.id == link_id, ShortLink.user_id == user.id)
    )
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    return StatsResponse.model_validate(link)


@app.get("/r/{slug}")
async def redirect(slug: str, session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(ShortLink).where(ShortLink.slug == slug))
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    link.click_count += 1
    await session.commit()
    return RedirectResponse(url=link.target_url)


@app.get("/")
async def root():
    return {"service": settings.app_name, "status": "ok"}


if __name__ == "__main__":  # pragma: no cover - manual start
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

