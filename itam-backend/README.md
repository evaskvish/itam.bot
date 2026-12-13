# ITAM.BOT Backend

Автономный сервер для Telegram Mini App студенческого сообщества: каталог активностей и сессий, планы, регистрация и анкеты, чекин и история, менторы, публичные профили, рекомендации и XP за участие. Backend не оценивает знания и не формирует учебные траектории.

Python3.14 · FastAPI · PostgreSQL17 · SQLAlchemy2 · Alembic. Интерфейс и production-интеграции не создавались. Точные итоги проверки и ограничения: [STATUS](docs/STATUS.md).

Успешная проверка Docker Compose и текущее состояние: [DOCKER_CHECK](docs/DOCKER_CHECK.md). Комплект публичного демо: [PUBLIC_DEMO](docs/PUBLIC_DEMO.md).

## Быстрый локальный запуск через Docker

Нужен работающий Docker Engine/Compose. Если Compose установлен отдельным бинарником, замените `docker compose` на `docker-compose`. `.env.example` не содержит секретов.

```sh
cp .env.example .env
```

Заполните `.env`:

- `ITAM_DB_PASSWORD`: новый случайный пароль из URL-safe символов; используется Compose.
- `ITAM_BOT_TOKEN`: токен **тестового** Telegram-бота, привязанного к вашей Mini App.
- `ITAM_ADMIN_TELEGRAM_IDS`: JSON-массив Telegram ID организаторов, например `[123456789]`.
- `ITAM_CORS_ORIGINS`: JSON-массив точных адресов командного frontend.

```sh
docker compose up --build -d
docker compose run --rm api python -m itam.seed
curl http://localhost:8000/ready
```

Compose ждёт PostgreSQL, выполняет миграции отдельным контейнером и запускает API. Снаружи доступен только `127.0.0.1:8000`; БД использует именованный volume. Для остановки `docker compose down` (без `-v`, чтобы сохранить данные).

[Swagger](http://localhost:8000/docs) · [OpenAPI](http://localhost:8000/openapi.json) · [Зафиксированный контракт](docs/openapi.json).

Seed разрешён только в `demo/test`, воспроизводим и помечен `[ДЕМО]`. Синтетические персоны не имеют bearer-сессий; получить сессию можно только через подписанный Telegram initData. Реальный каталог/ссылки/менторы пока не предоставлены.

Для показа чекина после перерыва: `docker compose exec api python -m itam.seed --refresh-checkin`. Подробности и ограничения: [демонстрационные данные](docs/DEMO_DATA.md).

Альтернативный деплой с внешним PostgreSQL и переменной `PORT`: [PaaS](docs/PAAS.md), `.env.paas.example`. VPS с Caddy остаётся отдельным вариантом.

## Запуск без Docker

Нужен отдельный PostgreSQL17. Создайте БД `itam`, задайте её URL в `.env` (параметр `ITAM_DATABASE_URL`, например `postgresql+psycopg://user:password@localhost:5432/itam`). Для пароля с особыми символами необходимо URL-encoding.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
pip install -r requirements.lock
pip install --no-deps .
alembic upgrade head
python -m itam.seed
uvicorn itam.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

В production установите `ITAM_ENVIRONMENT=production`. Seed заблокирован, отсутствие bot token останавливает запуск. Для командного Telegram демо нужен публичный HTTPS-адрес, это отдельный разрешённый этап развёртывания; здесь он не опубликован.

## Проверки

Используйте **отдельную одноразовую БД с именем, оканчивающимся `_test`**. Тесты очищают все прикладные таблицы в этой БД. Никогда не задавайте production URL.

```sh
pip install -r requirements-dev.lock
export ITAM_ENVIRONMENT=test
export ITAM_DATABASE_URL='postgresql+psycopg://user:password@localhost:5432/itam_test'
export ITAM_BOT_TOKEN='local-test-token-not-real'
export ITAM_ADMIN_TELEGRAM_IDS='[900001]'
alembic upgrade head
alembic check
python -m pytest -q
ruff check .
mypy itam migrations scripts
pip-audit -r requirements.lock --no-deps --disable-pip --progress-spinner off
```

Тесты проверяют реальные PostgreSQL-инварианты, параллельную борьбу за место, повторы чекина/XP и атомарный откат, auth/replay, доступ и приватность, формы и расписание, рекомендации и seed. GitHub Actions повторяет проверки, roundtrip миграции и сборку контейнера.

## Интеграция и развитие

- [API и примеры](docs/API.md), [развёртывание](docs/DEPLOYMENT.md).
- [Контекст и допущения](docs/PROJECT_CONTEXT.md), [архитектура](docs/ARCHITECTURE.md), [решения](docs/DECISIONS.md).
- [Безопасность](docs/SECURITY.md), [полный backlog и сроки](docs/ROADMAP.md), [источники и инструменты](docs/SOURCES.md).

При появлении существующего репозитория сначала сопоставьте этот контракт с API команды. Не подключайте базу оригинального ITAM.BOT и не переносите синтетические данные в production.
