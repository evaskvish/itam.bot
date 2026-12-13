#!/usr/bin/env python3
"""Validate public-demo configuration without printing secrets or expanding shell code."""

import argparse
import ipaddress
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit


class PreflightError(ValueError):
    """Safe, fixed diagnostic; never include configuration values."""


def read_env(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise PreflightError("Environment file is missing or unreadable") from exc
    values: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator or not re.fullmatch(r"ITAM_[A-Z0-9_]+", key) or key in values:
            raise PreflightError(f"Invalid or duplicate environment assignment on line {number}")
        if value[:1] in {"'", '"'}:
            if len(value) < 2 or value[-1] != value[0]:
                raise PreflightError(f"Unterminated environment value on line {number}")
            value = value[1:-1]
        if "$" in value or "`" in value or "\x00" in value:
            raise PreflightError(f"Environment interpolation is not allowed on line {number}")
        values[key] = value
    return values


def public_hostname(value: str) -> bool:
    if not value or value != value.strip() or len(value) > 253:
        return False
    try:
        ipaddress.ip_address(value)
        return False
    except ValueError:
        pass
    try:
        hostname = value.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return False
    labels = hostname.split(".")
    if len(labels) < 2 or any(
        not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels
    ):
        return False
    if labels[-1] in {"localhost", "local", "internal", "invalid", "test", "example"}:
        return False
    if "example" in labels or "localhost" in labels:
        return False
    return not any(marker in hostname for marker in ("replace-me", "your-domain", "placeholder"))


def https_origin(value: str, *, allow_path: bool = False) -> str | None:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or not public_hostname(parsed.hostname or "")
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or "*" in value
        or (not allow_path and parsed.path not in {"", "/"})
    ):
        return None
    if port not in {None, 443}:
        return None
    return f"https://{parsed.hostname}"


def json_array(values: Mapping[str, str], key: str, errors: list[str]) -> list:
    try:
        result = json.loads(values.get(key, ""))
    except (json.JSONDecodeError, TypeError):
        result = None
    if not isinstance(result, list):
        errors.append(f"{key} must be a nonempty JSON array")
        return []
    return result


def validate_config(values: Mapping[str, str]) -> list[str]:
    errors: list[str] = []
    if values.get("ITAM_ENVIRONMENT") not in {"demo", "production"}:
        errors.append("ITAM_ENVIRONMENT must be demo or production")
    hostname = values.get("ITAM_PUBLIC_HOST", "")
    if not public_hostname(hostname):
        errors.append("ITAM_PUBLIC_HOST must be an actual public DNS hostname")
    password = values.get("ITAM_DB_PASSWORD", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", password):
        errors.append("ITAM_DB_PASSWORD must contain 32–128 URL-safe characters")
    token = values.get("ITAM_BOT_TOKEN", "")
    if not re.fullmatch(r"[0-9]{6,16}:[A-Za-z0-9_-]{30,64}", token):
        errors.append("ITAM_BOT_TOKEN must have Telegram bot-token format")
    if any(marker in token.lower() for marker in ("replace", "placeholder", "yourtoken")):
        errors.append("ITAM_BOT_TOKEN must not be a placeholder")
    admins = json_array(values, "ITAM_ADMIN_TELEGRAM_IDS", errors)
    if not admins or any(type(value) is not int or value <= 0 for value in admins):
        errors.append("ITAM_ADMIN_TELEGRAM_IDS must contain positive integer Telegram user IDs")
    origins = json_array(values, "ITAM_CORS_ORIGINS", errors)
    valid_origins = [https_origin(value) if isinstance(value, str) else None for value in origins]
    if not origins or any(value is None for value in valid_origins):
        errors.append(
            "ITAM_CORS_ORIGINS must contain explicit public HTTPS origins without wildcards"
        )
    # CORS compares exact origins, so trailing slash and explicit :443 are disallowed.
    if any(
        isinstance(raw, str) and raw != normalized
        for raw, normalized in zip(origins, valid_origins, strict=True)
    ):
        errors.append(
            "ITAM_CORS_ORIGINS entries must be canonical origins without trailing slash or port"
        )
    frontend = https_origin(values.get("ITAM_FRONTEND_URL", ""), allow_path=True)
    if frontend is None or frontend not in valid_origins:
        errors.append("ITAM_FRONTEND_URL must be a public HTTPS frontend covered by CORS")
    if frontend == f"https://{hostname.lower()}":
        errors.append(
            "ITAM_FRONTEND_URL must identify the separately deployed frontend, not this API"
        )
    if values.get("ITAM_FRONTEND_READY", "").lower() != "true":
        errors.append(
            "ITAM_FRONTEND_READY=true requires a separately deployed and verified frontend"
        )
    expected_database = f"postgresql+psycopg://itam:{password}@db:5432/itam"
    if values.get("ITAM_DATABASE_URL", expected_database) != expected_database:
        errors.append(
            "ITAM_DATABASE_URL must match the private Compose database; omit the override"
        )
    for key, default, minimum, maximum in (
        ("ITAM_SESSION_TTL_SECONDS", "86400", 300, 604800),
        ("ITAM_INIT_DATA_TTL_SECONDS", "300", 30, 3600),
        ("ITAM_AUTH_REQUESTS_PER_MINUTE", "20", 1, 100),
        ("ITAM_CHECKIN_REQUESTS_PER_MINUTE", "30", 1, 100),
    ):
        try:
            valid = minimum <= int(values.get(key, default)) <= maximum
        except ValueError:
            valid = False
        if not valid:
            errors.append(f"{key} is outside the supported numeric range")
    return errors


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def verify_bot(token: str) -> None:
    """Only Telegram getMe; suppress URL-bearing network exceptions and response bodies."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(f"https://api.telegram.org/bot{token}/getMe", timeout=10) as response:
            raw = response.read(65537)
        if len(raw) > 65536:
            raise PreflightError("Telegram getMe returned an invalid response")
        payload = json.loads(raw)
        bot = payload.get("result", {})
        if (
            payload.get("ok") is not True
            or bot.get("is_bot") is not True
            or str(bot.get("id")) != token.split(":", 1)[0]
        ):
            raise PreflightError("Telegram getMe did not verify this bot identity")
    except PreflightError:
        raise
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        raise PreflightError(
            "Telegram getMe verification failed; token/network details omitted"
        ) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file", type=Path, default=Path(os.getenv("ITAM_ENV_FILE", ".env.public"))
    )
    parser.add_argument(
        "--verify-bot", action="store_true", help="Read-only Telegram getMe network request"
    )
    args = parser.parse_args(argv)
    try:
        values = read_env(args.env_file)
        # Only YAML-interpolated values are overridden by the shell. Service env_file
        # values (bot/admin/CORS) deliberately remain those in the chosen file.
        selected_file = os.environ.get("ITAM_ENV_FILE")
        if selected_file and Path(selected_file).resolve() != args.env_file.resolve():
            raise PreflightError("ITAM_ENV_FILE and --env-file must select the same file")
        values.update(
            {
                key: os.environ[key]
                for key in (
                    "ITAM_ENVIRONMENT",
                    "ITAM_DB_PASSWORD",
                    "ITAM_PUBLIC_HOST",
                    "ITAM_IMAGE",
                )
                if key in os.environ
            }
        )
        errors = validate_config(values)
        if errors:
            for error in errors:
                print(f"FAIL: {error}", file=sys.stderr)
            return 1
        if args.verify_bot:
            verify_bot(values["ITAM_BOT_TOKEN"])
    except PreflightError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print("PASS: public deployment configuration is valid; secrets omitted")
    if args.verify_bot:
        print("PASS: Telegram getMe verified the bot identity")
    print("DNS, TLS, frontend behavior and real Mini App login still require release smoke checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
