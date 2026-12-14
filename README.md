# itam.bot

Обновлённый Telegram Mini App для сообщества **IT at MISIS (ITAM)** — единая точка входа для студентов любых факультетов МИСИС к курсам, клубам, мероприятиям, менторам (`ITAM.Alumni`) и сервисам сообщества.

## Идея и какие задачи решает

Мы не придумывали функции с нуля, а переосмыслили UX действующего `ITAM.BOT` на основе опроса студентов (`n = 33`, подробнее — в [docs/pm_analytics_and_management.md](./docs/pm_analytics_and_management.md)):
- **Единый главный экран** вместо разнесённых вкладок: ближайшие планы, быстрый вход в каталог, подбор по намерению («Что хочется?») и сервисы ITAM в одном окне.
- **Каталог с поиском и фильтром по факультету/типу:** помогает студентам любого института МИСИС сразу увидеть доступные активности.
- **Прозрачная запись и чекин:** явные статусы заявок (`confirmed`, `pending`, `rejected`, `cancelled`), чекин через QR на смартфоне или ручной ввод кода на ПК и Паспорт участия с начислением `+10 XP` и коллекционными стикерами.
- **Единый доступ к сервисам ITAM:** клубы (`https://itatmisis.ru`), Telegram-канал (`https://t.me/itatmisis`), портал/база знаний (`https://info.itatmisis.ru`), менторы `ITAM.Alumni` и поиск участников.
- **Кабинет организатора:** создание активностей/сессий, модерация заявок и выпуск чекин-токенов прямо в интерфейсе (`OrganizerPage`).

## Рабочее демо и бот

- **Telegram-бот с Mini App:** [@ITAMtestMISISBOT](https://t.me/ITAMtestMISISBOT)
- **Публичное HTTPS-демо:** [https://itam-misis-demo.onrender.com](https://itam-misis-demo.onrender.com)
- **Локальный preview без Telegram:** при открытии фронтенда напрямую в браузере включается режим предпросмотра на подготовленных данных ([frontend/src/demo-data.ts](./frontend/src/demo-data.ts)).

## Основные компоненты и архитектура

- **`frontend/`** — клиент Telegram Mini App (`React` + `TypeScript` + `Vite`, дизайн-система `Aurora`, интеграция `Telegram WebApp SDK`, экраны `HomePage`, `CatalogPage`, `PlansPage`, `CommunityPage`, `ProfilePage`, `OrganizerPage`, маскот `Mascot.tsx`, контракты в [frontend/src/api.ts](./frontend/src/api.ts) и [frontend/src/types.ts](./frontend/src/types.ts)).
- **`itam-backend/`** — серверное API (`FastAPI` + `PostgreSQL` + `Alembic`): проверка `Telegram.WebApp.initData` (HMAC + защита от replay), защита мест от конкурентных записей на уровне БД, атомарный чекин + XP-журнал, rate limiter (см. [itam-backend/docs/ARCHITECTURE.md](./itam-backend/docs/ARCHITECTURE.md) и [itam-backend/docs/API.md](./itam-backend/docs/API.md)).
- **`docs/`** — продуктовая аналитика, результаты опроса и структура презентации ([pm_analytics_and_management.md](./docs/pm_analytics_and_management.md), [final_presentation_structure.md](./docs/final_presentation_structure.md)).

## Данные и сценарий для проверки

При запуске с `ITAM_ENVIRONMENT=demo` (по умолчанию в Docker Compose) `python -m itam.seed` наполняет базу подготовленными данными с реальными названиями клубов и ссылками ITAM (`Клубные дни ITAM (Открытая встреча)`, `Встреча Хакатон-клуба`, `Вайбатон ITAM`, `Курс AI Knowledge Club: ML & DL`, `GameDev клуб ITAM`, `Курс по продуктовому дизайну` [ИКН], `CTF клуб ITAM` [ИНМ] и др.):

1. **Поиск и фильтрация:** откройте **Каталог**, проверьте поиск и фильтр по факультету (`ИКН`, `ИНМ`) или типу (`event`, `course`, `club`).
2. **Запись и планы:** добавьте событие в **Мои планы**, запишитесь в 1 клик или подайте заявку с анкетой и проверьте обновление статуса.
3. **Чекин и `+10 XP`:**
   - убедитесь, что окно чекина открыто (при необходимости обновите в контейнере: `docker compose exec api python -m itam.seed --refresh-checkin`);
   - организатор с Telegram ID из `ITAM_ADMIN_TELEGRAM_IDS` выпускает чекин-токен через кабинет организатора (`OrganizerPage`) или API (`POST /api/v1/sessions/{session_id}/checkin-tokens`);
   - участник проходит чекин через QR-сканер на телефоне или ввод токена вручную на ПК и получает `+10 XP` и прогресс стикеров в Паспорте участия.
4. **Сервисы и менторы:** на Главной перейдите к сервисам ITAM или отправьте запрос ментору `ITAM.Alumni`.

## Запуск фронтенда и backend

Нужны Docker Desktop и запущенный Docker Engine. Скопируйте `.env.example` в `.env`,
задайте уникальный локальный пароль БД и вставьте токен Telegram-бота в
`ITAM_BOT_TOKEN`. Токен хранится только у backend — не добавляйте его в `VITE_*`
переменные и не отправляйте в исходный код.

```powershell
docker compose up --build
```

Фронтенд доступен в браузере по адресу `http://localhost:8000`, API напрямую — на
`http://localhost:8001`. Внутри Mini App API автоматически проксируется через
`http://localhost:8000/api/v1`. Первый запуск соберёт образы, поднимет PostgreSQL,
применит миграции и наполнит локальную demo-базу. Данные БД сохраняются при
обычном `docker compose down`; не используйте `docker compose down -v`, если хотите
сохранить их.

### Открытие Mini App в Telegram

Telegram не может обращаться к `localhost` на вашем компьютере, поэтому для
тестирования нужен публичный HTTPS-туннель. Запустите весь стек вместе с
Cloudflare Quick Tunnel:

```powershell
docker compose --profile tunnel up --build
```

В другом терминале получите HTTPS-адрес:

```powershell
docker compose logs -f tunnel
```

Скопируйте адрес `https://…trycloudflare.com` из вывода. В BotFather выберите
своего бота и задайте этот адрес как URL Mini App (например, через настройку
Menu Button). Точный пункт меню зависит от способа запуска Mini App.

Компьютер, Docker-контейнеры и туннель должны оставаться запущенными, пока вы
пользуетесь приложением. Quick Tunnel выдаёт временный адрес; после его смены
обновите URL Mini App в BotFather. Для локальной работы в браузере туннель не
нужен.

Чтобы выпускать организаторские чекин-токены, добавьте свой Telegram numeric ID
в `ITAM_ADMIN_TELEGRAM_IDS` в `.env` (JSON-массив, например `[123456789]`) и
перезапустите Compose. Реальный токен бота никому не отправляйте.

* Подробнее о frontend-разработке и дизайне: [frontend/README.md](./frontend/README.md).
* Подробнее о backend-разработке и API:[itam-backend/README.md](./itam-backend/README.md)

### Кнопка меню через Telegram Bot API

После заполнения локального `.env` пересоздайте API и перезапустите nginx. Выполняйте команды в корне проекта в sh или zsh.

```sh
docker compose up -d --wait --force-recreate api
docker compose restart web
docker compose exec -T api python - < telegram_menu.py
```

Последняя команда только показывает имя бота и тип кнопки. Для изменения общей кнопки меню в личных чатах подставьте имя своего бота и публичный HTTPS-адрес фронтенда.

```sh
docker compose exec -T api python - @your_bot https://your-host.example < telegram_menu.py
```

Скрипт сверяет имя через getMe, проверяет наличие Telegram SDK на странице и считывает кнопку после записи. При смене временного адреса повторите настройку. Откройте личный чат с ботом и нажмите «Открыть ITAM». Проверьте свой профиль и запись на мероприятие. Режим браузерного демо не проверяет вход через Telegram.

Кнопка в профиле бота (Main Mini App) настраивается отдельно через @BotFather с тем же URL. Подробнее в [документации Telegram](https://core.telegram.org/bots/webapps).

## Демо на Render

Подключите репозиторий как Blueprint с файлом `render.yaml`. Проверьте, что оба ресурса на плане Free. Введите `ITAM_BOT_TOKEN` как секрет в Render. При необходимости задайте `ITAM_ADMIN_TELEGRAM_IDS` в настройках сервиса в виде JSON-массива числовых ID. По умолчанию организаторов нет.

Один контейнер отдаёт интерфейс и API на одном домене. При запуске он применяет миграции и в режиме demo выполняет seed. База отдельная, данные из локального Docker не переносятся. Перед показом откройте `/ready` и проверьте вход через Telegram. Для обновления кнопки используйте инструкцию выше с адресом приложения Render. Автодеплой отключён, новую версию запускайте через Manual Deploy.

Бесплатная БД Render истекает через 30 дней. Сохраните нужные данные до этого срока. Веб-сервис засыпает после 15 минут простоя. Условия: https://render.com/docs/free
