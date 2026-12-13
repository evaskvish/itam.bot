# Docker Compose — проверка завершена 11 декабря 2026

## Фактический результат
- Docker Engine29.5.2 в профиле Colima itam-demo; отдельный DOCKER_CONFIG, глобальный context не изменён.
- Runtime и test образы собраны. Полный scripts/check-compose.sh завершился exit0.
- В Linux-контейнере с PostgreSQL17: **104 passed,16 subtests passed**,2.37s; один upstream Starlette/httpx warning.
- В контейнере Ruff, mypy(19 source files), pip check и alembic check прошли.
- Сквозной реальный HTTP: signed synthetic auth → профиль → создание → регистрация/планы → токен → два чекина → одно начисление10XP → история → logout. Cleanup успешен.
- Локальный Compose: PostgreSQL healthy → migrate exit0 → API healthy. Seed создал9 активностей. После restart db/api осталось9, readiness и OpenAPI прошли smoke.
- Caddy config validation прошла. Публичная топология дополнительно запущена как локальный HTTP test на loopback58002: /ready вернул ожидаемый JSON, security headers проверены, подмена X-Forwarded-For/Forwarded дала401,401,429 и не обошла общий limiter.
- pip-audit runtime lock не нашёл известных уязвимостей.

## Дополнительная проверка review-правок
Новая сборка включает миграцию `0002_user_photo`, актуальные migration heads в readiness и PaaS startup. Локальная существующая БД обновилась до `0002_user_photo (head)`, `/ready` вернул `{"status":"ready"}`. `python -m itam.seed --refresh-checkin` подготовил новое окно без удаления истории. Отдельный контейнер с `PORT=18000` вернул ready на этом порту и получил статус healthy; затем удалён. Новый полный лог: `work/review-docker-final.log` (вне поставки). Зависимости не менялись относительно предыдущего pip-audit.

## Исправлено
В compose.public.yaml массив tmpfs содержал незакавыченную запятую. Docker трактовал mode=1777 как отдельный mount и отказывал в запуске. Исправлено на `["/tmp:size=32m,mode=1777"]`; реальный proxy-stack после исправления запустился.
Caddyfile отформатирован штатным caddy fmt; X-Content-Type-Options предоставляет Backend, чтобы не дублировать заголовок прокси.

## Сеть и источники образов
PyPI восстановил доступ. Docker Hub первоначально продолжал давать TLS handshake timeout. Докачан официальный PostgreSQL образ также через public.ecr.aws/docker/library/postgres:17-alpine; итоговые digest Docker Hub и ECR совпали: sha256:69bacad2d537e24ac7f3e54cf875c3f0c2e8a985a40db3f63d27ab777748cd67. Постоянные registry-настройки и SSL-проверки не менялись; compose по-прежнему использует postgres:17-alpine. Официальное подтверждение альтернативного каталога: https://www.docker.com/blog/news-from-aws-reinvent-docker-official-images-on-amazon-ecr-public/.

## Текущее состояние
Оставлен рабочий локальный проект itam-demo: API http://localhost:8000, Swagger /docs, readiness /ready; API и БД healthy. PostgreSQL хранит данные в named volume. Локальный .env содержит случайный DB password, demo mode и пустой bot token: настоящий Telegram login намеренно недоступен до настройки тестового бота. Не публиковать .env. Тестовые Compose-проекты остановлены/удалены; их volumes не затрагивают demo. Colima оставлена запущенной.

Повторная проверка: из workspace `set -a; source work/docker-runtime.env; set +a`, затем из outputs/itam-backend `scripts/check-compose.sh`. Остановка demo без потери данных: `docker compose -p itam-demo down` (без -v). Остановка VM: `colima -p itam-demo stop`.

Логи: work/compose-success.log, work/demo-success.log, work/demo-restart.log, work/demo-count-before.txt/after.txt, work/proxy-final-up.log, work/caddy-validate-complete.log. Запрос proxy проверялся по localhost, соответствующему тестовому Host в Caddy; публичный DNS не использовался.

## Границы проверки
Выполнена локальная HTTP-проверка public proxy topology, а не публичная выдача TLS-сертификата. Реальные DNS/TLS/Telegram getMe/Mini App mobile/desktop и командный frontend не проверены: бот, домен, хостинг и frontend отсутствуют. Публичный deploy не выполнялся. Подготовка: PUBLIC_DEMO.md и .env.public.example; дальнейший шаг — настройка тестового бота/инфраструктуры и реальная интеграция.
