# itam.bot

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
