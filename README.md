# Shorty TG — сокращение ссылок с подтверждением через Telegram

Моно-репозиторий: **FastAPI (SQLite) + React/Vite**.

## Как это работает
1. Пользователь вводит **email** и **телефон** на фронте.
2. Жмёт «Получить код» — бэкенд создаёт `auth_session` и показывает код + deep-link на бота.
3. Пользователь отправляет код боту (в группу с ботом). Бот ловит сообщение, помечает сессию подтверждённой и создаёт/обновляет пользователя (email, phone, telegram_id).
4. Фронт пуллит `/auth/status?code=...`, получает JWT и открывает кабинет.
5. В кабинете: создать короткую ссылку (авто/кастомный slug), список, удаление. Редирект `GET /r/{slug}` увеличивает счётчик и ведёт на целевой URL.

## Запуск (Windows PowerShell)

### 1) Backend
```powershell
cd shortener
.\venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
uvicorn backend.main:app --reload
```
Бэкенд: http://localhost:8000

### 2) Frontend
```powershell
cd shortener\frontend
npm install
npm run dev
```
Фронт: обычно http://localhost:5173

## Telegram
- Бот: `@SuperPuperMagaSalppBot`
- Группа (chat_id): `-1003284328559` (зашито в `backend/config.py`)
- В BotFather выключить privacy: `/setprivacy` → `Disable`, чтобы бот видел сообщения в группе.

## Структура
- `backend/` — FastAPI, long-poll Telegram, SQLite
- `frontend/` — React/Vite UI

## Что не коммитить
`.gitignore` уже настроен: не коммитим `venv/`, `frontend/node_modules/`, `*.db`.
