# Подготовка публичного демо

Поставлены конфигурация и проверки Backend. Публичный сервер **не развёрнут**: домен, VPS, Telegram-бот и Frontend пока отсутствуют. Backend с `/docs` не является готовым Telegram Mini App. Локальный preflight проверяет конфигурацию, а не существование DNS или работоспособность интерфейса.

## Что нужно подготовить

1. VPS с поддерживаемым Docker Engine и Docker Compose V2, публичным IP и доступом администратора. Цена и наличие бесплатных тарифов не предполагаются. Достаточность ресурсов проверяется на выбранном VPS; конкретный провайдер не требуется.
2. Собственный DNS hostname для API; A-запись на VPS, AAAA — только если IPv6 тоже обслуживается. Входящие TCP 80/443 должны доходить до Caddy. Порты 5432, 8000 и 8081 не публикуются. Проверить, что локальная сеть/другие Docker-сети не используют `172.30.80.0/28`.
3. Отдельно развёрнутый HTTPS Frontend, который получает `Telegram.WebApp.initData`, передаёт его Backend и использует выданный Bearer-токен. Здесь нет Frontend-ассетов, Telegram login bypass или фиктивной авторизации. Не передавать токены и initData в URL/query string.
4. Реальный отдельный демо-бот и Telegram user ID организаторов. `ITAM_ENVIRONMENT=demo` разрешает синтетический seed, но не отключает проверку Telegram подписи. Для настоящего каталога убрать синтетическое наполнение и согласовать реальные данные.

Конфигурация `compose.public.yaml` самостоятельная: **не объединять** с локальным `compose.yaml`, иначе можно унаследовать его порты. Только Caddy публикует 80/443. Все сервисы используют фиксированную private subnet; api/migrate используют один runtime-образ. API запускается без дополнительных capabilities, с `no-new-privileges` и read-only filesystem. Данные PostgreSQL и сертификаты Caddy сохраняются в именованных volumes.

## Конфигурация без раскрытия секретов

Все команды выполнять из каталога Backend на предназначенном сервере. Сейчас их запуск для публичного развёртывания заблокирован отсутствующими ресурсами. Создание VPS/домена и фактический запуск требуют отдельного решения владельца.

```sh
cp .env.public.example .env.public
chmod 600 .env.public
```

Заполнить `.env.public` в редакторе: `ITAM_PUBLIC_HOST` — настоящий DNS hostname без схемы и порта; `ITAM_FRONTEND_URL` — URL отдельно размещённого интерфейса; `ITAM_CORS_ORIGINS` — JSON-массив его точных HTTPS origins, без путей, `*`, завершающего `/` и явного `:443`. Frontend должен иметь другой origin, поскольку этот Caddy обслуживает только API. Например, формат origin — `https://app.<ваш-домен>`; шаблон с угловыми скобками нельзя использовать буквально.

`ITAM_FRONTEND_READY=true` — явное подтверждение оператора после ручной проверки реального Frontend. Это декларация, а не сетевое доказательство. JSON `ITAM_ADMIN_TELEGRAM_IDS` должен содержать хотя бы один настоящий положительный числовой user ID; ID бота не подходит.

`ITAM_DB_PASSWORD` должен иметь 32–128 символов из `A-Z a-z 0-9 _ -`. Генерация нового пароля непосредственно в файл без вывода значения:

```sh
python3 - <<'PY'
from pathlib import Path
import secrets
path = Path('.env.public')
text = path.read_text()
text = '\n'.join('ITAM_DB_PASSWORD=' + secrets.token_urlsafe(32)
                 if line.startswith('ITAM_DB_PASSWORD=') else line
                 for line in text.splitlines()) + '\n'
path.write_text(text)
path.chmod(0o600)
PY
```

Не запускать этот генератор после инициализации PostgreSQL: изменение переменной не меняет пароль уже существующей БД. Backend URL собирается Compose внутри сети; `ITAM_DATABASE_URL` в env-файле лучше не задавать. Секреты не помещать в Git, команды shell или отчёты. `docker compose config` без `--quiet` печатает подставленные секреты — такой вывод не сохранять и не публиковать.

По умолчанию env-файл сервиса — `${ITAM_ENV_FILE:-.env.public}`. При другом пути использовать один и тот же **абсолютный** путь в `ITAM_ENV_FILE`, `--env-file` Compose и preflight. Проверка отклоняет несовпадающий выбор. Переменные shell для host/password/environment/image имеют приоритет при Compose-интерполяции; bot/admin/CORS берутся из env-файла сервиса. Избегать наследованных `ITAM_*` из локальных тестов.

```sh
python3 scripts/preflight.py --env-file .env.public
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml config --quiet
```

Шаблон намеренно не проходит preflight, пока не введены реальные значения. Проверка offline: формат токена не доказывает его действительность. Опционально выполнить только читающий `getMe`:

```sh
python3 scripts/preflight.py --env-file .env.public --verify-bot
```

Этот флаг обращается к Telegram API и не отправляет сообщения, не настраивает webhook и не изменяет бота. Токен, URL запроса и тело ответа не выводятся. Передача через HTTPS остаётся реальным внешним запросом; токен находится в стандартном URL Bot API. Redirects и proxy-переменные окружения отключены в этой проверке.

## BotFather — действия владельца вручную

В официальном [BotFather](https://t.me/BotFather) создать отдельного демо-бота через `/newbot`, сохранить выданный токен в защищённый env-файл. Затем через меню управления выбранным ботом настроить кнопку меню/Main Mini App на HTTPS URL **Frontend**, не на `/docs` или `/api/v1` Backend. Имена пунктов BotFather могут меняться; ориентироваться на текущие настройки выбранного бота. Проверить запуск в Telegram на реальном устройстве и актуальные `initData` после каждого открытия. Никаких сообщений от имени владельца этим комплектом не отправляется.

Официальная [документация Telegram Mini Apps](https://core.telegram.org/bots/webapps#initializing-mini-apps) описывает инициализацию и данные пользователя; доверенным источником для Backend служит проверенный `initData`, а не `initDataUnsafe`.

## Сборка и последовательные release gates

Проверки выполнять последовательно: при ошибке не переходить к следующему шагу. Runtime-образ собирается один раз для migrate/api. Задать в env-файле уникальный release tag `ITAM_IMAGE` перед первой сборкой и обновлять его при выпуске. Версии образов в шаблоне ограничены major; перед реальным выпуском зафиксировать проверенные image digests и сохранить их в release-записи.

```sh
set -e
python3 scripts/preflight.py --env-file .env.public
# Не выводит конфигурацию или секреты.
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml config --quiet
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml build api
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml run --rm --no-deps caddy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml up -d --wait --wait-timeout 120 db
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml run --rm --no-deps migrate
# Только после успешной миграции: --no-deps исключает повторный release job.
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml up -d --no-deps --wait --wait-timeout 120 api
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml up -d --no-deps --wait --wait-timeout 120 caddy
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml ps
```

Дополнительно граф `depends_on` обеспечивает DB healthy → migrate success → API healthy → Caddy при обычном `up`. Compose использует [условия `service_healthy` и `service_completed_successfully`](https://docs.docker.com/compose/how-tos/startup-order/). Они являются startup gates; при последующей потере БД Caddy/API readiness должны показать проблему, но Compose не выполняет автоматическое восстановление данных.

Только при согласованном синтетическом демо, после миграции:

```sh
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml run --rm --no-deps api python -m itam.seed
```

Seed не создаёт рабочий Telegram логин за пользователя и не отправляет уведомлений. Перед обновлением сделать проверенный backup и проверить restore в отдельной БД. Не выполнять `down -v`: это удаляет данные и сертификаты. Безопасная остановка без удаления volumes:

```sh
docker compose --env-file .env.public -p itam-public-demo -f compose.public.yaml stop
```

## TLS, клиентские IP и журналы

[Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https) получает/обновляет сертификаты и перенаправляет HTTP на HTTPS; для этого нужны настоящий домен, корректный DNS, доступность портов и постоянное хранилище `/data`. TLS ещё не проверен на реальном домене. HSTS установлен на год без `includeSubDomains` и preload: другие сервисы домена не затрагиваются.

Caddy — прямой Internet boundary, без дополнительного CDN/proxy перед ним. Согласно [правилам reverse_proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy), входящие forwarded-заголовки по умолчанию не являются доверенными; здесь `X-Forwarded-For` дополнительно заменяется на `{remote_host}`, а `Forwarded`/`X-Real-IP` удаляются. Uvicorn принимает proxy identity **только** от `172.30.80.2` Caddy, что соответствует [`--forwarded-allow-ips`](https://uvicorn.dev/settings/). Нельзя ставить `*` или доверять всему Docker subnet. Добавление CDN требует отдельного пересмотра доверенных источников. Иначе все пользователи разделят IP rate limit либо смогут подделать IP.

Access logs Caddy и Uvicorn выключены. Runtime-логи Caddy тоже отправлены в `discard`, потому что reverse proxy ошибки могут содержать URI с query. Это уменьшает диагностическую информацию: для расследования сначала использовать health/ready, TLS-проверку и backend request IDs/фиксированные error codes. Не включать debug/access logs на живых запросах с initData/токенами. Журналы API/БД ограничены ротацией Docker.

## Ручная приёмка перед публикацией ссылки

- Из внешней сети открыть `https://<API-host>/health`, `/ready`, `/docs`; проверить валидный TLS и HTTP→HTTPS. Подставить свой hostname, не выполнять шаблон буквально.
- Проверить HTTP response headers: HSTS и `X-Content-Type-Options`. Убедиться, что внешние порты 5432/8000 закрыты, а Caddy health-порт8081 не опубликован.
- Проверить отдельный Frontend: UI загружается по HTTPS, использует правильный API URL и разрешённый CORS origin. Недоверенный origin не должен получить CORS-разрешение; CORS не заменяет авторизацию.
- Из Telegram открыть Mini App: свежий `initData` даёт Bearer-сессию; подделанный/старый initData отвергается. Обычный пользователь не получает организаторские полномочия; свой/публичный профиль не раскрывают чужие Telegram IDs.
- Выполнить один согласованный полный путь на демо-данных: поиск → план/регистрация → организаторская проверка → чекин в заданном окне → XP участия; отдельно проверить отмену, очередь ментора и приватность. Проверить повтор запроса без дублей.
- Проверить разделение rate limit по двум реальным клиентским IP и невозможность изменить identity подставленным X-Forwarded-For. Провести это на отдельном демо без доступа к реальным пользователям; не считать успешный health доказательством лимитера.
- Сохранить время/commit/image tag и результаты. Только после всех gates и решения владельца публиковать ссылку. На текущем этапе эти публичные проверки **не выполнялись**.
