import asyncio
import logging
from typing import Optional
import datetime as dt

import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .database import AsyncSessionLocal
from .models import AuthSession, AuthStatus, BotState, User

logger = logging.getLogger("telegram_poller")


class TelegramPoller:
    def __init__(self) -> None:
        self.base_url = f"https://api.telegram.org/bot{settings.bot_token}"
        self._task: Optional[asyncio.Task] = None
        self._client = httpx.AsyncClient(timeout=30)

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run())
        logger.info("Telegram poller started")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self._client.aclose()
        logger.info("Telegram poller stopped")

    async def _run(self) -> None:
        while True:
            try:
                async with AsyncSessionLocal() as session:
                    state = await self._get_state(session)
                    await self._process_updates(session, state)
            except Exception as exc:  # pragma: no cover - background resilience
                logger.exception("Telegram poller error: %s", exc)
            await asyncio.sleep(settings.poll_idle_seconds)

    async def _get_state(self, session: AsyncSession) -> BotState:
        result = await session.execute(select(BotState).where(BotState.id == 1))
        state = result.scalar_one_or_none()
        if not state:
            state = BotState(id=1, last_update_id=0, running=True)
            session.add(state)
            await session.commit()
            await session.refresh(state)
        return state

    async def _process_updates(self, session: AsyncSession, state: BotState) -> None:
        params = {"timeout": 15, "offset": state.last_update_id + 1}
        resp = await self._client.get(f"{self.base_url}/getUpdates", params=params)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            logger.warning("Telegram API returned not ok: %s", data)
            return
        updates = data.get("result", [])
        if not updates:
            return

        max_update_id = state.last_update_id
        for upd in updates:
            max_update_id = max(max_update_id, upd.get("update_id", 0))
            message = upd.get("message") or upd.get("edited_message")
            if not message:
                continue
            text = (message.get("text") or "").strip()
            if not text:
                continue
            tokens = text.split()
            code = tokens[1] if tokens and tokens[0].startswith("/start") and len(tokens) > 1 else tokens[0]
            if not code:
                continue
            await self._confirm_code(session, code, message)

        if max_update_id != state.last_update_id:
            await session.execute(
                update(BotState).where(BotState.id == state.id).values(last_update_id=max_update_id)
            )
            await session.commit()

    async def _confirm_code(self, session: AsyncSession, code: str, message: dict) -> None:
        result = await session.execute(
            select(AuthSession).where(AuthSession.code == code, AuthSession.status == AuthStatus.pending)
        )
        auth_session = result.scalar_one_or_none()
        if not auth_session:
            return

        if auth_session.expires_at < dt.datetime.utcnow():
            auth_session.status = AuthStatus.expired
            await session.commit()
            return

        tg_user = message.get("from", {})
        tg_id = str(tg_user.get("id"))
        username = tg_user.get("username")

        result = await session.execute(select(User).where(User.telegram_id == tg_id))
        user = result.scalar_one_or_none()
        if not user:
            user = User(telegram_id=tg_id, username=username)
            session.add(user)
            await session.flush()

        auth_session.user_id = user.id
        auth_session.status = AuthStatus.confirmed
        await session.commit()

        chat_id = tg_user.get("id")
        if chat_id:
            await self._send_message(
                chat_id,
                f"✅ Вход подтвержден. Можете вернуться в браузер.\n\nКод: {code}",
            )

    async def _send_message(self, chat_id: int, text: str) -> None:
        payload = {"chat_id": chat_id, "text": text}
        try:
            await self._client.post(f"{self.base_url}/sendMessage", data=payload)
        except Exception as exc:  # pragma: no cover - background resilience
            logger.warning("Failed to send message: %s", exc)

