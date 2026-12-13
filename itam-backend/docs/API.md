# Контракт интеграции v1
Источник истины: `openapi.json` рядом с этим файлом и живой `/openapi.json`. Это реализованный контракт нового Backend; согласованность с ещё не предоставленным frontend требует интеграционной проверки. Все прикладные пути начинаются `/api/v1`, все даты ISO8601 с часовым поясом (хранение UTC). Списки: `{items,total,limit,offset}`, `limit`1–100, default20.

## Авторизация
Frontend отправляет **исходную строку** `Telegram.WebApp.initData`, не `initDataUnsafe`:

```http
POST /api/v1/auth/telegram
Content-Type: application/json

{"init_data":"<original signed query string from Telegram>"}
```

Ответ200: `{"access_token":"<opaque secret>","token_type":"bearer","expires_at":"2026-12-11T12:00:00Z"}` (пример даты). Все следующие запросы: `Authorization: Bearer <access_token>`. Сохраняйте сессию в памяти; не передавайте токен в URL/логах. Повторный обмен тем же initData даёт409 `init_data_replayed`, в том числе при перестановке параметров. После потери сессии заново откройте Mini App. `DELETE /api/v1/auth/session` отзывает текущую сессию,204. Нет входа по клиентскому Telegram ID, demo ID или роли.

Общая ошибка:
```json
{"error":{"code":"activity_full","message":"Activity is full"}}
```

401 — сессия/подпись/срок;403 — недостаточно прав/недоступность;404 — отсутствует или скрыто;409 — состояние/места;410 — просроченный чекин-токен;413 — тело >64KiB;422 — валидация;429 — лимит попыток (`Retry-After:60`);503 — временная недоступность БД. Ошибка валидации добавляет `fields` со списком имён полей и сообщений, без значений из запроса. Для диагностики есть `X-Request-ID`.

## Фото Telegram
Nullable `photo_url` приходит только из подписанного Telegram initData и сохраняется при входе. Допускается HTTPS URL длиной до 2048 символов без credentials. Поле доступно в своём профиле и публичной проекции участников, включивших публичность; через PATCH менять его нельзя. Отсутствие фото при следующем входе очищает прежнее значение. Frontend должен поддерживать `null` и недоступное изображение.

## Профиль и каталог
`GET/PATCH /me`: своё имя, Telegram ID/username (только чтение), вуз/факультет/группа/bio/интересы, is_public, notifications_enabled. PATCH обновляет только переданные поля; null/неизвестные/identity поля отвергаются. Интересы нормализуются trim+casefold, максимум30 тегов по50 символов. Публичность defaultfalse.

`GET /activities`: q по названию/краткому и полному описанию, kind(event/course/club), participation(open/one_click/application), tag, university, faculty, available_only, planned_only, sort(upcoming/newest), limit/offset. Фильтры university/faculty выбирают помеченные данным вузом/факультетом активности; available_only включает и неограниченные. Список и `GET /activities/{id}` показывают опубликованное, с сессиями/вопросами, остатком мест, own registration_status и planned. Каталог может показывать информационную карточку недоступной активности; записаться/посетить её сервер не позволит. `available_only=true` и рекомендации исключают недоступное.

Вместимость относится ко всей активности. Pending и confirmed занимают место. `spots_remaining=null` означает без лимита. Это информационный снимок; окончательное решение о месте всегда принимает API регистрации.

## Сквозной сценарий

1. `PUT /me/plans/{activity_id}` / `DELETE` — личное намерение; запись и план независимы.
2. `PUT /activities/{id}/registration` с `{}` для one_click либо `{"answers":{"motivation":"Хочу участвовать"}}` для application. Ключи/обязательность/максимальная длина задаются `questions` карточки. One_click → confirmed, application → pending. Повтор активной записи возвращает прежнюю запись; изменение анкеты отдельным PATCH.
3. `PATCH /activities/{id}/registration` с полным новым `answers` редактирует **только свою pending** заявку. Неизвестные/пропущенные обязательные/слишком длинные ответы дают422; редактирование confirmed даёт409. `DELETE` отменяет свою запись; повтор идемпотентен.
4. `GET /me/registrations` возвращает свои статусы и ответы. `GET /me/plans` объединяет явные планы и записи, с отдельными planned и registration_status; отменённая запись сохраняет историю, не считается подтверждением.
5. `GET /me/schedule?from=<aware ISO>&to=<aware ISO>` — занятия активностей из планов/записей с пересечением диапазона; Query `from` — зарезервированное английское слово только в Python, в HTTP именно `from`. Для ближайших передайте текущий момент и горизонт (например7 дней). Draft исключены; cancelled видны с явным статусом.
6. Организатор получает `POST /sessions/{id}/checkin-tokens` с `{"ttl_seconds":300}` внутри окна чекина. Ответ201 содержит одно секретное `token`, expires_at и session_id. В QR кодируется **сырой token**. Пользователь либо сканирует QR, либо вставляет то же значение на ПК.
7. `POST /checkins` с `{"token":"<scanned or pasted token>"}`. Сервер проверяет активность, вуз/факультет, окно, срок и confirmed регистрацию (кроме open). Ответ200 содержит id посещения, session_id, created_at и xp_awarded. Повтор возвращает прежнее посещение и не начисляет XP заново; retry уже успешного посещения может вернуть прежний результат после истечения токена.
8. `GET /me/attendance`, `GET /me/passport`: история, сумма XP и число посещений. Сейчас10 XP на чекин, `participation-v1`; это участие, не подтверждение навыков.

## Сообщество и рекомендации
`GET /members` — только opt-in участники, фильтры q(имя/bio, включая описанные запросы), interest, university, faculty + пагинация. `GET /members/{id}` не выдаёт Telegram ID, username, группу, настройки или список интересов. Для скрытого профиля404.

`GET /services`: информационные карточки, возможный url, synthetic. `GET /mentors?specialization=python&available=true`, `GET /mentors/{id}`. `POST /me/mentor-requests` с `{"mentor_id":null,"message":"Нужен наставник по Python"}` направляет координатору; конкретный mentor_id — запрос ментору. Ответ201 submitted; `GET /me/mentor-requests` — история; `PATCH /me/mentor-requests/{id}` с `{"status":"cancelled"}` отменяет ещё не решённую свою заявку.

`GET /recommendations?intent=beginner`: intent grow/team/social/beginner/explore, страницы с activity/score/reasons/cold_start. Ранжирование:3×совпадение интересов +1×теги понравившегося +2×теги намерения; порядок score desc, ближайшая будущая сессия, id. Объяснения описывают сигналы, не результат обучения. Рекомендации исключают dislike, заполненное, завершённое, draft/cancelled, неподходящий вуз/факультет. Профиль новичка получает актуальную cold-start выдачу. `GET /recommendations/random?seed=42` — воспроизводимый выбор из доступных; null при отсутствии кандидатов. `PUT /activities/{id}/reaction` с `{"value":"like"}`/dislike, DELETE удаляет свою реакцию. Это не регистрация и не план.

## Организатор (allowlist Telegram IDs)
- `POST /activities` с title/kind/participation, status draft/published, tags/questions/sessions и полями описания. Даты с timezone; полные схемы в OpenAPI.
- `PATCH /activities/{id}` — ограниченное изменение статуса и вместимости; ниже занятых мест409.
- `POST /activities/{id}/sessions` — добавить занятие с четырьмя timestamp-полями.
- `GET /activities/{id}/registrations?status=pending` — очередь анкет с user_id и ответами; обычному участнику403.
- `PATCH /registrations/{id}` `{"status":"confirmed"}`/rejected — решение pending заявки.
- `GET /mentor-requests?status=submitted` — очередь координатора с user_id; `PATCH /mentor-requests/{id}` accepted/rejected. Это не бронирование встречи.
- `POST /sessions/{id}/checkin-tokens` — QR/manual токен. Никакой admin-панели Backend не создаёт.
