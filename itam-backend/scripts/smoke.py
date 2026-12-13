#!/usr/bin/env python3
"""Read-only HTTP readiness checks and explicitly gated synthetic local exercise.

Uses only the Python standard library. No database or live Telegram calls.
"""

import argparse
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import sys
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MARKER = "[SMOKE]"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class SmokeError(Exception):
    """Contains only an operator-safe fixed error code, never a response body."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SmokeError("redirect_refused")


def is_loopback(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_base_url(base_url: str, exercise: bool = False) -> str:
    try:
        parts = urlsplit(base_url)
        port = parts.port
    except ValueError:
        raise SmokeError("invalid_base_url") from None
    if (
        parts.scheme not in ("http", "https")
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or parts.path not in ("", "/")
        or (port is not None and not 1 <= port <= 65535)
        or any(character.isspace() for character in base_url)
    ):
        raise SmokeError("invalid_base_url")
    loopback = is_loopback(parts.hostname)
    if exercise:
        if parts.scheme != "http" or not loopback:
            raise SmokeError("exercise_requires_loopback_http")
        if os.environ.get("ITAM_ENVIRONMENT") != "test":
            raise SmokeError("exercise_requires_test_environment")
        if not os.environ.get("ITAM_BOT_TOKEN", "").strip():
            raise SmokeError("exercise_requires_test_bot_token")
    elif parts.scheme != "https" and not loopback:
        raise SmokeError("remote_checks_require_https")
    return base_url.rstrip("/")


def signed_test_init_data(bot_token: str) -> str:
    fields = {
        "auth_date": str(int(time.time())),
        "query_id": "smoke-" + secrets.token_urlsafe(24),
        "user": json.dumps(
            {"id": 900001, "first_name": "[SMOKE] Synthetic organizer"}, separators=(",", ":")
        ),
    }
    key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    canonical = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    fields["hash"] = hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


class HTTPClient:
    def __init__(self, base_url: str, timeout: float = 10):
        self.base_url = base_url
        self.timeout = timeout
        self.token: str | None = None
        # Local exercises must never send credentials through a configured proxy.
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, method: str, path: str, body: dict | None = None, expected: int = 200) -> Any:
        headers = {"Accept": "application/json", "User-Agent": "ITAM-local-smoke/1"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        request = Request(self.base_url + path, data=data, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                status = response.status
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            status = exc.code
            exc.close()
            if status == expected:
                return None
            raise SmokeError(f"http_status_{status}") from None
        except (URLError, TimeoutError, OSError):
            raise SmokeError("connection_failed") from None
        if status != expected:
            raise SmokeError(f"http_status_{status}")
        if len(raw) > MAX_RESPONSE_BYTES:
            raise SmokeError("response_too_large")
        if expected == 204:
            return None
        try:
            return json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise SmokeError("invalid_json_response") from None


def require(condition: bool, code: str):
    if not condition:
        raise SmokeError(code)


def run_checks(client: HTTPClient, exercise: bool = False) -> dict:
    report: dict[str, Any] = {
        "marker": MARKER,
        "mode": "local_exercise" if exercise else "read_only",
        "ok": False,
        "checks": [],
        "cleanup": [],
    }
    activity_id: int | None = None
    phase = "health"
    try:
        require(client.request("GET", "/health").get("status") == "ok", "health_not_ok")
        report["checks"].append("health")
        phase = "ready"
        require(client.request("GET", "/ready").get("status") == "ready", "not_ready")
        report["checks"].append("ready")
        phase = "openapi"
        schema = client.request("GET", "/openapi.json")
        require(
            "openapi" in schema and "/api/v1/auth/telegram" in schema.get("paths", {}),
            "openapi_contract_missing",
        )
        report["checks"].append("openapi")
        if not exercise:
            report["ok"] = True
            return report
        phase = "authentication"
        login = client.request(
            "POST",
            "/api/v1/auth/telegram",
            {"init_data": signed_test_init_data(os.environ["ITAM_BOT_TOKEN"])},
        )
        require(
            isinstance(login.get("access_token"), str) and bool(login["access_token"]),
            "auth_token_missing",
        )
        client.token = login["access_token"]
        profile = client.request("GET", "/api/v1/me")
        require(profile.get("telegram_id") == 900001, "unexpected_synthetic_identity")
        baseline = client.request("GET", "/api/v1/me/passport")
        report["checks"].extend(["authentication", "profile"])
        phase = "create_activity"
        now = datetime.now(UTC)
        activity = client.request(
            "POST",
            "/api/v1/activities",
            {
                "title": f"{MARKER} Synthetic local activity {secrets.token_hex(5)}",
                "summary": "[SMOKE] Synthetic HTTP exercise; not a real community event.",
                "description": "Synthetic local smoke fixture. Attendance history intentionally retained.",
                "kind": "event",
                "participation": "one_click",
                "status": "published",
                "capacity": 1,
                "sessions": [
                    {
                        "starts_at": (now - timedelta(minutes=1)).isoformat(),
                        "ends_at": (now + timedelta(minutes=30)).isoformat(),
                        "checkin_opens_at": (now - timedelta(minutes=2)).isoformat(),
                        "checkin_closes_at": (now + timedelta(minutes=5)).isoformat(),
                    }
                ],
            },
            expected=201,
        )
        activity_id = activity["id"]
        report["activity_id"] = activity_id
        session_id = activity["sessions"][0]["id"]
        report["checks"].append("organizer_create_activity")
        phase = "registration_and_plan"
        registration = client.request("PUT", f"/api/v1/activities/{activity_id}/registration", {})
        require(registration.get("status") == "confirmed", "registration_not_confirmed")
        client.request("PUT", f"/api/v1/me/plans/{activity_id}")
        plans = client.request("GET", "/api/v1/me/plans?limit=100")
        require(
            any(row["activity"]["id"] == activity_id and row["planned"] for row in plans["items"]),
            "plan_missing",
        )
        report["checks"].extend(["registration", "plans"])
        phase = "checkin"
        issued = client.request(
            "POST",
            f"/api/v1/sessions/{session_id}/checkin-tokens",
            {"ttl_seconds": 120},
            expected=201,
        )
        first = client.request("POST", "/api/v1/checkins", {"token": issued["token"]})
        second = client.request("POST", "/api/v1/checkins", {"token": issued["token"]})
        require(first["id"] == second["id"], "duplicate_attendance")
        report["checks"].extend(["issue_checkin_token", "checkin", "idempotent_checkin"])
        phase = "passport_and_history"
        passport = client.request("GET", "/api/v1/me/passport")
        require(passport["xp"] - baseline["xp"] == 10, "xp_delta_not_ten")
        require(
            passport["attendance_count"] - baseline["attendance_count"] == 1,
            "attendance_delta_not_one",
        )
        history = client.request("GET", "/api/v1/me/attendance?limit=100")
        require(
            any(
                row["id"] == first["id"] and row["session_id"] == session_id
                for row in history["items"]
            ),
            "attendance_history_missing",
        )
        report["checks"].extend(["xp_delta_10", "attendance_history"])
        report["ok"] = True
    except (SmokeError, KeyError, TypeError, ValueError, AttributeError) as exc:
        report["failure"] = {
            "phase": phase,
            "code": str(exc) if isinstance(exc, SmokeError) else "unexpected_response_shape",
        }
    finally:
        if exercise and client.token:
            cleanup = []
            if activity_id is not None:
                cleanup.extend(
                    [
                        (
                            "cancel_registration",
                            "DELETE",
                            f"/api/v1/activities/{activity_id}/registration",
                            None,
                            200,
                        ),
                        ("remove_plan", "DELETE", f"/api/v1/me/plans/{activity_id}", None, 200),
                        (
                            "cancel_activity",
                            "PATCH",
                            f"/api/v1/activities/{activity_id}",
                            {"status": "cancelled"},
                            200,
                        ),
                    ]
                )
            cleanup.append(("logout", "DELETE", "/api/v1/auth/session", None, 204))
            for name, method, path, body, expected in cleanup:
                try:
                    client.request(method, path, body, expected=expected)
                    report["cleanup"].append({"step": name, "ok": True})
                except SmokeError:
                    report["cleanup"].append({"step": name, "ok": False})
                    report["ok"] = False
            try:
                client.request("GET", "/api/v1/me", expected=401)
                report["checks"].append("logout_revoked_session")
            except SmokeError:
                report["ok"] = False
                report["cleanup"].append({"step": "verify_logout", "ok": False})
            client.token = None
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="Origin only; remote read-only checks require HTTPS",
    )
    parser.add_argument(
        "--exercise-local",
        action="store_true",
        help="Mutate synthetic local test data; requires ITAM_ENVIRONMENT=test and ITAM_BOT_TOKEN",
    )
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args(argv)
    try:
        require(0 < args.timeout <= 60, "invalid_timeout")
        base_url = validate_base_url(args.base_url, args.exercise_local)
        report = run_checks(HTTPClient(base_url, args.timeout), args.exercise_local)
    except SmokeError as exc:
        report = {
            "marker": MARKER,
            "ok": False,
            "failure": {"phase": "configuration", "code": str(exc)},
        }
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
