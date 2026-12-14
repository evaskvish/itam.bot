"""Run inside the API container. No arguments reads the current menu."""
import json
import os
import re
import sys
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def call(method, **params):
    token = os.environ.get("ITAM_BOT_TOKEN", "")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Заполните ITAM_BOT_TOKEN в .env и пересоздайте api.")
    request = Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with build_opener(NoRedirect).open(request, timeout=12) as response:
            result = json.load(response)
        if result.get("ok"):
            return result["result"]
    except (OSError, ValueError, KeyError):
        pass
    raise SystemExit(f"Telegram не подтвердил {method}. Проверьте сеть и токен.")


def main(args):
    if len(args) not in (0, 2):
        raise SystemExit("Usage: telegram_menu.py [@bot_username https://frontend-host]")
    username = call("getMe")["username"]
    menu = call("getChatMenuButton")
    print(f"@{username}, menu: {menu['type']}")
    if not args:
        return
    name, url = args
    if name.lstrip("@").lower() != username.lower():
        raise SystemExit("Токен принадлежит другому боту.")
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.query or parts.fragment or parts.path not in ("", "/")
            or any(c.isspace() or c == chr(92) for c in url)):
        raise SystemExit("Нужен корневой HTTPS-адрес фронтенда.")
    url = url.rstrip("/") + "/"
    with build_opener(NoRedirect).open(url, timeout=12) as response:
        if b"telegram.org/js/telegram-web-app.js" not in response.read(65536):
            raise SystemExit("На странице нет Telegram SDK.")
    target = {"type": "web_app", "text": "Открыть ITAM", "web_app": {"url": url}}
    if menu != target:
        call("setChatMenuButton", menu_button=target)
        if call("getChatMenuButton") != target:
            raise SystemExit("Telegram вернул другую кнопку. Проверьте BotFather.")
    print(f"Меню подтверждено. https://t.me/{username}")


if __name__ == "__main__":
    main(sys.argv[1:])
