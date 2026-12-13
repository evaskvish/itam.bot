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
