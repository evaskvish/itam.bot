#!/usr/bin/env python3
"""Validate effective PaaS environment using stdlib; never prints configuration values."""

import argparse
import ipaddress
import json
import os
import re
import sys
from collections.abc import Mapping
from urllib.parse import parse_qsl, urlsplit


def validate_config(values: Mapping[str, str], *, runtime: bool = False) -> list[str]:
    errors: list[str] = []
    mode = values.get("ITAM_ENVIRONMENT", "production")
    if mode not in ({"demo", "production", "test"} if runtime else {"demo", "production"}):
        errors.append("ITAM_ENVIRONMENT must be demo or production")
    try:
        port = values.get("PORT", "8000")
        if not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
            raise ValueError
    except ValueError:
        errors.append("PORT must be an integer from 1 to 65535")
    try:
        raw = values.get("ITAM_DATABASE_URL", "")
        parsed = urlsplit(raw)
        query = parse_qsl(parsed.query, strict_parsing=True)
        if (
            parsed.scheme != "postgresql+psycopg"
            or not parsed.hostname
            or (not runtime and parsed.hostname in {"localhost", "127.0.0.1", "::1"})
            or not parsed.username
            or not parsed.password
            or parsed.path in {"", "/"}
            or parsed.fragment
            or any(c.isspace() for c in raw)
            or (parsed.port is not None and not 1 <= parsed.port <= 65535)
            or len(dict(query)) != len(query)
        ):
            raise ValueError
        sslmode = dict(query).get("sslmode")
        if (not runtime or mode == "production") and sslmode not in {
            "require",
            "verify-ca",
            "verify-full",
        }:
            raise ValueError
    except (ValueError, TypeError):
        errors.append(
            "ITAM_DATABASE_URL must be an external postgresql+psycopg URL with credentials, database and sslmode=require/verify-ca/verify-full"
        )
    token = values.get("ITAM_BOT_TOKEN", "")
    if mode != "test" and (token or mode == "production"):
        if not re.fullmatch(r"[0-9]{6,16}:[A-Za-z0-9_-]{30,64}", token) or any(
            word in token.lower() for word in ("placeholder", "replace", "yourtoken")
        ):
            errors.append("ITAM_BOT_TOKEN must have Telegram bot-token format")
    for key in ("ITAM_ADMIN_TELEGRAM_IDS", "ITAM_CORS_ORIGINS"):
        try:
            items = json.loads(values.get(key, "[]"))
            if not isinstance(items, list) or (mode == "production" and not items):
                raise ValueError
            if key == "ITAM_ADMIN_TELEGRAM_IDS":
                if any(type(item) is not int or not 0 < item <= 2**63 - 1 for item in items):
                    raise ValueError
            else:
                for item in items:
                    if not isinstance(item, str):
                        raise ValueError
                    origin = urlsplit(item)
                    if (
                        origin.scheme
                        not in (
                            {"http", "https"} if runtime and mode != "production" else {"https"}
                        )
                        or not origin.hostname
                        or origin.username
                        or origin.password
                        or origin.query
                        or origin.fragment
                        or origin.path
                        or "*" in item
                        or any(c.isspace() for c in item)
                        or (origin.port is not None and (not runtime or mode == "production"))
                        or (not runtime and "." not in origin.hostname)
                        or origin.hostname.endswith((".localhost", ".local", ".invalid"))
                    ):
                        raise ValueError
        except (ValueError, TypeError):
            errors.append(
                f"{key} must be a JSON array of positive IDs or exact HTTPS origins; production requires nonempty arrays"
            )
    proxies = values.get("ITAM_TRUSTED_PROXY_IPS", "")
    if proxies:
        try:
            for address in proxies.split(","):
                ipaddress.ip_address(address)
        except ValueError:
            errors.append(
                "ITAM_TRUSTED_PROXY_IPS must contain only comma-separated exact IP addresses; wildcard trust is prohibited"
            )
    for key, default, low, high in (
        ("ITAM_SESSION_TTL_SECONDS", "86400", 300, 604800),
        ("ITAM_INIT_DATA_TTL_SECONDS", "300", 30, 3600),
        ("ITAM_AUTH_REQUESTS_PER_MINUTE", "20", 1, 100),
        ("ITAM_CHECKIN_REQUESTS_PER_MINUTE", "30", 1, 100),
    ):
        try:
            if not low <= int(values.get(key, default)) <= high:
                raise ValueError
        except ValueError:
            errors.append(f"{key} is outside the supported numeric range")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runtime", action="store_true", help="Allow explicit test/local demo Docker configuration"
    )
    args = parser.parse_args()
    errors = validate_config(os.environ, runtime=args.runtime)
    for error in errors:
        print(f"FAIL: {error}", file=sys.stderr)
    if errors:
        return 1
    print("PASS: PaaS environment validated; secrets omitted")
    if os.environ.get("ITAM_ENVIRONMENT") == "demo" and not os.environ.get("ITAM_BOT_TOKEN"):
        print("NOTICE: demo has no bot token; Telegram login is unavailable, health checks only")
    if not os.environ.get("ITAM_TRUSTED_PROXY_IPS"):
        print("NOTICE: forwarded client identity is disabled; proxy peers share IP rate limits")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
