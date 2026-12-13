# Проверенная модель угроз
Границы доверия: Telegram-клиент → HTTP API → PostgreSQL; организатор — подписанный Telegram ID из серверного allowlist. Ни frontend, ни QR-код не принимают решений о местах, начислениях или правах. Это инженерная проверка текущего кода, не сертификат безопасности.

| Угроза | Реализованная защита | Проверка / остающееся ограничение |
|---|---|---|
| Подмена Telegram (S) | HMAC-SHA256 WebAppData, constant-time digest, auth_date <=300s, будущее <=30s, duplicate query keys отвергаются, строгая схема identity | Поддельные/старые/будущие/повторные/переставленные initData в тестах. TLS обеспечивает хостинг; утечка bot token компрометирует auth |
| Повтор обмена initData (S/T) | Одноразовый fingerprint подписанного hash, уникальность в БД | Повтор409; frontend сохраняет сессию либо заново открывает Mini App |
| Подмена user_id и прав (E) | Identity только из текущей сессии, extra fields запрещены, organizer allowlist | Пользователь не решает чужие заявки и не выдаёт чекин-токены |
| Переполнение мест (T) | Parent lock, DB trigger для INSERT/UPDATE/DELETE и уменьшения лимита, unique user/activity | Конкуренция8 пользователей, direct SQL READ COMMITTED/REPEATABLE READ; pending резервирует место |
| Повтор посещения/XP (T) | Unique user/session и XP/attendance, общий transaction, версия правила | Параллельные повторы и искусственный сбой XP: посещение откатывается вместе с XP |
| Чекин по украденному коду (S) | 256-bit случайность, hash-at-rest, <=300s/окно/доступность/confirmed registration | QR/manual одна логика. Пересланный действующий токен не доказывает физического присутствия |
| IDOR/утечка профиля (I/E) | /me из сессии, private default, directory opt-in, отдельная проекция без Telegram/контактов/группы | Проверки чужих заявок, непубличного участника, own/public полей. Поиск интересов допустим только для opt-in каталога |
| SQL injection / массовое присваивание (T) | SQLAlchemy bind params, разрешённые схемы/статусы, literal escaped search | Проверки unknown input keys и поиска `%/_`. Права БД у оператора — привилегированная граница |
| Отказ под нагрузкой (D) | Body64KiB, списки<=100, DB timeouts, durable rate buckets auth/checkin, отдельный limiter pool | Исправлено воспроизведённое истощение общего пула; регрессионный тест держит все10 бизнес-соединений. Хостинг должен ограничивать HTTP connections/timeouts |
| Отрицание операций (R) | Request ID, JSON журнал route/status/time без тела/токенов, хронология заявок/посещений/XP | Полноценный неизменяемый admin audit trail отложен; это не юридическое non-repudiation |

## Секреты и эксплуатация
Bot token — SecretStr/env, session/checkin tokens — только digests в БД. .env не коммитится. Compose не публикует PostgreSQL-порт, API по умолчанию слушает loopback на хосте. Контейнер запускается непривилегированным uid10001; production auth без bot token не стартует. Нет auth bypass и отправки Telegram-сообщений даже в demo.

Оператор production обязан задать HTTPS, отдельные тестовые/боевые bot tokens, точные CORS origins, надёжный DB password, DB backups и срок хранения персональных данных. Поля вуза/факультета самоописаны: если событие действительно закрыто, требуется отдельная доверенная верификация. Учитывать stop/revoke при утечке токена; bearer хранить в памяти frontend, не в публичной ссылке.

Аудит зависимостей pip-audit выполнен по реально установленным пакетам; результат и точные проверки — STATUS.md. Lock-файлы фиксируют версии, а не гарантируют отсутствие будущих CVE. Полный SAST/DAST, нагрузочное тестирование хостинга и внешний pentest не выполнялись.
