#!/bin/sh
# Build and test a separate disposable stack; never touches local/public demo volumes.
set -eu
script_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$script_root"
if docker compose version >/dev/null 2>&1; then
    compose() { docker compose "$@"; }
elif command -v docker-compose >/dev/null 2>&1; then
    compose() { docker-compose "$@"; }
else
    echo 'Docker Compose is required.' >&2
    exit 1
fi
task_project=${ITAM_TEST_PROJECT:-itam-container-tests}
case "$task_project" in
    *test*) ;;
    *) echo 'Test project name must contain test.' >&2; exit 1 ;;
esac
cleanup() {
    task_status=$?
    if [ "$task_status" -ne 0 ]; then
        compose -p "$task_project" -f compose.test.yaml logs --tail=80 >&2 || true
    fi
    compose -p "$task_project" -f compose.test.yaml down --remove-orphans >/dev/null 2>&1 || true
    return "$task_status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
compose -p "$task_project" -f compose.test.yaml build migrate tests
compose -p "$task_project" -f compose.test.yaml up -d --wait --wait-timeout 180 api
compose -p "$task_project" -f compose.test.yaml run --rm tests
compose -p "$task_project" -f compose.test.yaml run --rm tests ruff check itam tests scripts
compose -p "$task_project" -f compose.test.yaml run --rm tests mypy itam migrations scripts
compose -p "$task_project" -f compose.test.yaml run --rm tests pip check
compose -p "$task_project" -f compose.test.yaml run --rm tests alembic check
# Exercise the real network listener from inside the isolated API container.
# Runtime image does not include smoke/test tooling, so copy the script over stdin.
compose -p "$task_project" -f compose.test.yaml exec -T api python - --base-url http://127.0.0.1:8000 --exercise-local < scripts/smoke.py
