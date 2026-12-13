"""Pure smoke-client tests: override the suite's PostgreSQL reset fixture."""

import hashlib
import hmac
import importlib.util
import io
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qsl

import pytest

spec = importlib.util.spec_from_file_location(
    "itam_smoke", Path(__file__).parents[1] / "scripts" / "smoke.py"
)
assert spec and spec.loader
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


@pytest.fixture(autouse=True)
def isolated_database():
    # This file uses fake HTTP only; it must not truncate or connect to a DB.
    yield


@pytest.fixture
def exercise_env(monkeypatch):
    monkeypatch.setenv("ITAM_ENVIRONMENT", "test")
    monkeypatch.setenv("ITAM_BOT_TOKEN", "synthetic-test-secret")


@pytest.mark.parametrize(
    "url", ["http://127.0.0.1:8000", "http://localhost:8000/", "http://[::1]:8000"]
)
def test_local_exercise_allowed_only_with_explicit_test_env(url, exercise_env):
    assert smoke.validate_base_url(url, True) == url.rstrip("/")


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:8000",
        "https://example.com",
        "http://example.com",
        "http://127.0.0.1.evil.example",
        "http://user:password@127.0.0.1",
        "http://127.0.0.1?token=secret",
        "http://127.0.0.1/#x",
        "file:///tmp/secret",
        "http://127.0.0.1/api",
    ],
)
def test_local_exercise_rejects_nonloopback_or_unsafe_origins(url, exercise_env):
    with pytest.raises(smoke.SmokeError):
        smoke.validate_base_url(url, True)


def test_local_exercise_rejects_missing_environment_and_token(monkeypatch):
    monkeypatch.setenv("ITAM_ENVIRONMENT", "production")
    monkeypatch.setenv("ITAM_BOT_TOKEN", "secret")
    with pytest.raises(smoke.SmokeError, match="exercise_requires_test_environment"):
        smoke.validate_base_url("http://127.0.0.1:8000", True)
    monkeypatch.setenv("ITAM_ENVIRONMENT", "test")
    monkeypatch.delenv("ITAM_BOT_TOKEN")
    with pytest.raises(smoke.SmokeError, match="exercise_requires_test_bot_token"):
        smoke.validate_base_url("http://127.0.0.1:8000", True)


def test_remote_readonly_checks_use_https():
    assert smoke.validate_base_url("https://example.com") == "https://example.com"
    with pytest.raises(smoke.SmokeError, match="remote_checks_require_https"):
        smoke.validate_base_url("http://example.com")


def test_signed_fake_identity_is_unique_and_has_valid_hmac():
    first = dict(parse_qsl(smoke.signed_test_init_data("synthetic-secret")))
    second = dict(parse_qsl(smoke.signed_test_init_data("synthetic-secret")))
    assert first["query_id"] != second["query_id"]
    assert json.loads(first["user"])["id"] == 900001
    digest = first.pop("hash")
    key = hmac.new(b"WebAppData", b"synthetic-secret", hashlib.sha256).digest()
    canonical = "\n".join(f"{key}={value}" for key, value in sorted(first.items()))
    assert hmac.compare_digest(
        digest, hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
    )


class FakeClient:
    def __init__(self):
        self.token = None
        self.calls = []
        self.passport_calls = 0

    def request(self, method, path, body=None, expected=200):
        self.calls.append((method, path, body, expected))
        if path == "/health":
            return {"status": "ok"}
        if path == "/ready":
            return {"status": "ready"}
        if path == "/openapi.json":
            return {"openapi": "3.1", "paths": {"/api/v1/auth/telegram": {}}}
        if path == "/api/v1/auth/telegram":
            return {"access_token": "private-access-token"}
        if path == "/api/v1/me":
            return None if expected == 401 else {"telegram_id": 900001}
        if path == "/api/v1/me/passport":
            self.passport_calls += 1
            return {
                "xp": 20 if self.passport_calls == 1 else 30,
                "attendance_count": 2 if self.passport_calls == 1 else 3,
            }
        if path == "/api/v1/activities":
            return {"id": 7, "sessions": [{"id": 11}]}
        if path == "/api/v1/activities/7/registration":
            return {"status": "confirmed"}
        if path.startswith("/api/v1/me/plans?"):
            return {"items": [{"activity": {"id": 7}, "planned": True}]}
        if path == "/api/v1/sessions/11/checkin-tokens":
            return {"token": "private-checkin-token"}
        if path == "/api/v1/checkins":
            return {"id": 13, "session_id": 11}
        if path.startswith("/api/v1/me/attendance?"):
            return {"items": [{"id": 13, "session_id": 11}]}
        return {"ok": True}


def test_readonly_mode_never_authenticates_or_mutates():
    client = FakeClient()
    report = smoke.run_checks(client)
    assert report["ok"] is True
    assert [call[:2] for call in client.calls] == [
        ("GET", "/health"),
        ("GET", "/ready"),
        ("GET", "/openapi.json"),
    ]


def test_exercise_idempotence_xp_and_cleanup_report_is_sanitized(exercise_env):
    client = FakeClient()
    report = smoke.run_checks(client, True)
    assert report["ok"] is True
    assert report["marker"] == "[SMOKE]"
    assert "xp_delta_10" in report["checks"]
    assert "logout_revoked_session" in report["checks"]
    assert [row["step"] for row in report["cleanup"]] == [
        "cancel_registration",
        "remove_plan",
        "cancel_activity",
        "logout",
    ]
    assert sum(path == "/api/v1/checkins" for _, path, _, _ in client.calls) == 2
    assert client.token is None
    rendered = json.dumps(report)
    assert "private-access-token" not in rendered
    assert "private-checkin-token" not in rendered
    assert "synthetic-test-secret" not in rendered


def test_exercise_failure_still_cancels_and_logs_out(exercise_env):
    client = FakeClient()
    original = client.request

    def fail_checkin(method, path, body=None, expected=200):
        if path == "/api/v1/checkins":
            raise smoke.SmokeError("http_status_409")
        return original(method, path, body, expected)

    client.request = fail_checkin
    report = smoke.run_checks(client, True)
    assert report["ok"] is False
    assert report["failure"] == {"phase": "checkin", "code": "http_status_409"}
    assert all(row["ok"] for row in report["cleanup"])
    assert any(
        method == "PATCH" and path == "/api/v1/activities/7" and body == {"status": "cancelled"}
        for method, path, body, _ in client.calls
    )


def test_http_errors_do_not_echo_secret_response_bodies():
    client = smoke.HTTPClient("http://127.0.0.1:8000")

    class FailureOpener:
        def open(self, *args, **kwargs):
            raise HTTPError(
                "http://127.0.0.1:8000",
                401,
                "private-response-secret",
                {},
                io.BytesIO(b"private-response-secret"),
            )

    client.opener = FailureOpener()
    with pytest.raises(smoke.SmokeError) as caught:
        client.request("GET", "/health")
    assert str(caught.value) == "http_status_401"


def test_redirects_refused_before_sending_credentials():
    with pytest.raises(smoke.SmokeError, match="redirect_refused"):
        smoke.NoRedirect().redirect_request(None, None, 302, "found", {}, "https://example.com")


def test_cli_rejected_configuration_has_sanitized_nonzero_report(capsys, exercise_env):
    result = smoke.main(["--base-url", "https://user:password@example.com", "--exercise-local"])
    output = capsys.readouterr().out
    assert result == 1
    assert json.loads(output)["ok"] is False
    assert "password" not in output
    assert "synthetic-test-secret" not in output
