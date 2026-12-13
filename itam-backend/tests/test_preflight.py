"""Standalone preflight checks: `python -m unittest discover -s tests -p test_preflight.py`."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import preflight


class PreflightTests(unittest.TestCase):
    def valid(self):
        # Synthetic, non-working fixture; never sent to any external service.
        return {
            "ITAM_ENVIRONMENT": "demo",
            "ITAM_PUBLIC_HOST": "api.itam-demo.ru",
            "ITAM_FRONTEND_URL": "https://app.itam-demo.ru/miniapp/",
            "ITAM_FRONTEND_READY": "true",
            "ITAM_DB_PASSWORD": "synthetic_db_password_32_characters_only",
            "ITAM_BOT_TOKEN": "123456789:synthetic_nonworking_token_abcdefghijk",
            "ITAM_ADMIN_TELEGRAM_IDS": "[100001]",
            "ITAM_CORS_ORIGINS": '["https://app.itam-demo.ru"]',
        }

    def test_valid_config(self):
        self.assertEqual(preflight.validate_config(self.valid()), [])

    def test_missing_and_placeholder_values_fail_without_echoing_secrets(self):
        self.assertGreater(len(preflight.validate_config({})), 5)
        values = self.valid()
        values["ITAM_BOT_TOKEN"] = "SENSITIVE_INVALID_TOKEN"
        errors = " ".join(preflight.validate_config(values))
        self.assertIn("ITAM_BOT_TOKEN", errors)
        self.assertNotIn(values["ITAM_BOT_TOKEN"], errors)
        values = self.valid()
        values["ITAM_DB_PASSWORD"] = "weak"
        self.assertTrue(preflight.validate_config(values))

    def test_hostname_rejects_nonpublic_or_url_inputs(self):
        for host in (
            "localhost",
            "api.localhost",
            "127.0.0.1",
            "10.0.0.2",
            "::1",
            "example.com",
            "api.example.org",
            "api.invalid",
            "api.local",
            "https://api.itam-demo.ru",
            "api.itam-demo.ru:443",
            "*.itam-demo.ru",
        ):
            with self.subTest(host=host):
                values = self.valid()
                values["ITAM_PUBLIC_HOST"] = host
                self.assertTrue(preflight.validate_config(values))

    def test_cors_frontend_must_be_https_explicit_and_declared_ready(self):
        for origins in (
            "[]",
            '["*"]',
            '["http://app.itam-demo.ru"]',
            '["https://app.itam-demo.ru/path"]',
            '["https://app.itam-demo.ru/"]',
            '["https://user:pass@app.itam-demo.ru"]',
            '"https://app.itam-demo.ru"',
            '["https://api.itam-demo.ru"]',
            '["https://app.itam-demo.ru:443"]',
        ):
            values = self.valid()
            values["ITAM_CORS_ORIGINS"] = origins
            self.assertTrue(preflight.validate_config(values))
        values = self.valid()
        values["ITAM_FRONTEND_READY"] = "false"
        self.assertTrue(preflight.validate_config(values))
        values = self.valid()
        values["ITAM_FRONTEND_URL"] = "https://api.itam-demo.ru"
        values["ITAM_CORS_ORIGINS"] = '["https://api.itam-demo.ru"]'
        self.assertTrue(preflight.validate_config(values))

    def test_admin_identity_database_and_numeric_configuration(self):
        for admins in ("[]", "[true]", '["100001"]', "[0]", "[-1]", "null", "bad"):
            values = self.valid()
            values["ITAM_ADMIN_TELEGRAM_IDS"] = admins
            self.assertTrue(preflight.validate_config(values))
        values = self.valid()
        values["ITAM_DATABASE_URL"] = "postgresql+psycopg://user:secret@remote/prod"
        errors = " ".join(preflight.validate_config(values))
        self.assertIn("ITAM_DATABASE_URL", errors)
        self.assertNotIn("secret", errors)
        values = self.valid()
        values["ITAM_INIT_DATA_TTL_SECONDS"] = "0"
        self.assertTrue(preflight.validate_config(values))

    def test_env_parser_is_inert_and_rejects_duplicates_or_expansion(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config"
            path.write_text(
                "# Comment\nITAM_ENVIRONMENT=demo\nITAM_CORS_ORIGINS='[\"https://app.itam-demo.ru\"]'\n"
            )
            self.assertEqual(
                preflight.read_env(path)["ITAM_CORS_ORIGINS"], '["https://app.itam-demo.ru"]'
            )
            for content in (
                "ITAM_BOT_TOKEN=$(whoami)",
                "ITAM_BOT_TOKEN=`whoami`",
                "ITAM_ENVIRONMENT=demo\nITAM_ENVIRONMENT=production",
                "bad assignment",
            ):
                path.write_text(content)
                with self.assertRaises(preflight.PreflightError):
                    preflight.read_env(path)

    def test_cli_effective_environment_no_secret_output_and_no_network_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config"
            values = self.valid()
            path.write_text("\n".join(f"{key}={value}" for key, value in values.items()))
            output = io.StringIO()
            with (
                patch.dict(os.environ, {}, clear=True),
                contextlib.redirect_stdout(output),
                patch.object(preflight, "verify_bot") as verify,
            ):
                self.assertEqual(preflight.main(["--env-file", str(path)]), 0)
                verify.assert_not_called()
            self.assertNotIn(values["ITAM_BOT_TOKEN"], output.getvalue())
            self.assertNotIn(values["ITAM_DB_PASSWORD"], output.getvalue())
            with (
                patch.dict(os.environ, {"ITAM_ENVIRONMENT": "test"}, clear=True),
                contextlib.redirect_stderr(output),
            ):
                self.assertEqual(preflight.main(["--env-file", str(path)]), 1)

    def test_shell_bot_token_does_not_override_service_env_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config"
            values = self.valid()
            output = io.StringIO()
            path.write_text("\n".join(f"{key}={value}" for key, value in values.items()))
            with (
                patch.dict(os.environ, {"ITAM_BOT_TOKEN": "invalid-shell-token"}, clear=True),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(preflight.main(["--env-file", str(path)]), 0)
            working_fixture_token = values["ITAM_BOT_TOKEN"]
            values["ITAM_BOT_TOKEN"] = ""
            path.write_text("\n".join(f"{key}={value}" for key, value in values.items()))
            with (
                patch.dict(os.environ, {"ITAM_BOT_TOKEN": working_fixture_token}, clear=True),
                contextlib.redirect_stderr(output),
            ):
                self.assertEqual(preflight.main(["--env-file", str(path)]), 1)
            with (
                patch.dict(os.environ, {"ITAM_ENV_FILE": str(path) + ".different"}, clear=True),
                contextlib.redirect_stderr(output),
            ):
                self.assertEqual(preflight.main(["--env-file", str(path)]), 1)
            self.assertNotIn(working_fixture_token, output.getvalue())

    def test_missing_file_fails_safely(self):
        output = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), contextlib.redirect_stderr(output):
            self.assertEqual(preflight.main(["--env-file", "/does-not-exist/config"]), 1)
        self.assertIn("missing or unreadable", output.getvalue())

    def test_readonly_getme_success_and_failure_are_mocked(self):
        token = self.valid()["ITAM_BOT_TOKEN"]
        with patch.object(preflight.urllib.request, "build_opener") as build:
            response = build.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps(
                {"ok": True, "result": {"id": 123456789, "is_bot": True}}
            ).encode()
            preflight.verify_bot(token)
            request_url = build.return_value.open.call_args.args[0]
            self.assertTrue(request_url.endswith("/getMe"))
            self.assertNotIn("sendMessage", request_url)
        with patch.object(preflight.urllib.request, "build_opener") as build:
            build.return_value.open.side_effect = OSError(f"sensitive URL /bot{token}/getMe")
            with self.assertRaises(preflight.PreflightError) as error:
                preflight.verify_bot(token)
            self.assertNotIn(token, str(error.exception))


if __name__ == "__main__":
    unittest.main()
