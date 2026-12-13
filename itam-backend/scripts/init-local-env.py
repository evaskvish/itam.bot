#!/usr/bin/env python3
"""Create local demo config with a random DB password; preserve existing secrets."""

import argparse
import secrets
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".env"))
    args = parser.parse_args()
    payload = (
        "ITAM_ENVIRONMENT=demo\n"
        "# Add a TEST bot token for real Telegram sign-in; blank token disables auth.\n"
        "ITAM_BOT_TOKEN=\n"
        "ITAM_ADMIN_TELEGRAM_IDS=[]\n"
        'ITAM_CORS_ORIGINS=["http://localhost:5173"]\n'
        f"ITAM_DB_PASSWORD={secrets.token_urlsafe(32)}\n"
    )
    try:
        with args.output.open("x") as output:
            args.output.chmod(0o600)
            output.write(payload)
    except FileExistsError:
        parser.exit(1, "Configuration already exists; refusing to overwrite.\n")
    print(
        "Local configuration created. Authentication stays disabled until a test bot is configured."
    )


if __name__ == "__main__":
    main()
