import contextlib
import io
import os
import unittest
from unittest.mock import patch

from scripts import preflight_paas as check


class PaasPreflightTests(unittest.TestCase):
    def valid(self):
        return {
            "ITAM_ENVIRONMENT": "production",
            "PORT": "10000",
            "ITAM_DATABASE_URL": "postgresql+psycopg://user:encoded%40secret@db.provider.internal:5432/itam?sslmode=require",
            "ITAM_BOT_TOKEN": "123456789:synthetic_nonworking_token_abcdefghijk",
            "ITAM_ADMIN_TELEGRAM_IDS": "[123456]",
            "ITAM_CORS_ORIGINS": '["https://app.community.ru"]',
        }

    def test_external_postgresql_and_ssl(self):
        self.assertEqual(check.validate_config(self.valid()), [])
        for url in (
            "postgres://u:p@db/itam",
            "postgresql+psycopg://u:p@db/itam",
            "postgresql+psycopg://u:p@db/itam?sslmode=disable",
            "postgresql+psycopg://u:p@localhost/itam?sslmode=require",
        ):
            with self.subTest(url=url):
                values = self.valid()
                values["ITAM_DATABASE_URL"] = url
                self.assertTrue(check.validate_config(values))

    def test_port_identity_cors_and_proxy_validation(self):
        for key, invalid in (
            ("PORT", "70000"),
            ("PORT", "8000;exit"),
            ("ITAM_ADMIN_TELEGRAM_IDS", "[true]"),
            ("ITAM_BOT_TOKEN", "SENSITIVE_WRONG_TOKEN"),
            ("ITAM_CORS_ORIGINS", '["*"]'),
            ("ITAM_CORS_ORIGINS", '["https://app.community.ru/"]'),
            ("ITAM_TRUSTED_PROXY_IPS", "*"),
            ("ITAM_TRUSTED_PROXY_IPS", "10.0.0.0/8"),
        ):
            values = self.valid()
            values[key] = invalid
            errors = check.validate_config(values)
            self.assertTrue(errors)
            self.assertNotIn("SENSITIVE_WRONG_TOKEN", " ".join(errors))
        values = self.valid()
        values["ITAM_TRUSTED_PROXY_IPS"] = "10.0.0.2,::1"
        self.assertEqual(check.validate_config(values), [])

    def test_runtime_compose_test_and_demo(self):
        values = {
            "ITAM_ENVIRONMENT": "test",
            "ITAM_BOT_TOKEN": "test-only-token",
            "ITAM_DATABASE_URL": "postgresql+psycopg://itam:itam@db:5432/itam_test",
            "ITAM_CORS_ORIGINS": '["http://localhost:5173"]',
        }
        self.assertEqual(check.validate_config(values, runtime=True), [])
        self.assertTrue(check.validate_config(values))
        values.update(ITAM_ENVIRONMENT="demo", ITAM_BOT_TOKEN="")
        self.assertEqual(check.validate_config(values, runtime=True), [])
        values.update(ITAM_ENVIRONMENT="production")
        self.assertTrue(check.validate_config(values, runtime=True))

    def test_cli_redacts_secret(self):
        values = self.valid()
        values["ITAM_DATABASE_URL"] = "SENSITIVE_DATABASE_URL"
        output = io.StringIO()
        with (
            patch.dict(os.environ, values, clear=True),
            patch("sys.argv", ["preflight"]),
            contextlib.redirect_stderr(output),
        ):
            self.assertEqual(check.main(), 1)
        self.assertNotIn("SENSITIVE_DATABASE_URL", output.getvalue())


if __name__ == "__main__":
    unittest.main()
