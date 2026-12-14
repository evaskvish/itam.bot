FROM python:3.14-slim AS dependencies
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock

FROM dependencies AS application
LABEL org.opencontainers.image.title="ITAM.BOT Backend" org.opencontainers.image.version="0.1.0"
COPY pyproject.toml alembic.ini ./
COPY itam ./itam
COPY migrations ./migrations
COPY scripts/start-paas.sh scripts/preflight_paas.py ./scripts/
RUN sed -i 's/\r$//' ./scripts/start-paas.sh
RUN useradd --create-home --uid 10001 itam
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:' + __import__('os').environ.get('PORT', '8000') + '/ready', timeout=3)"]
CMD ["sh", "/app/scripts/start-paas.sh"]

FROM application AS test
USER root
COPY requirements-dev.lock ./
RUN pip install --no-cache-dir -r requirements-dev.lock
COPY tests ./tests
COPY scripts ./scripts
COPY docs/openapi.json ./docs/openapi.json
ENV MYPY_CACHE_DIR=/tmp/mypy RUFF_CACHE_DIR=/tmp/ruff
USER 10001:10001
CMD ["python", "-m", "pytest", "-q", "-o", "cache_dir=/tmp/pytest"]

# Default docker build produces the lean runtime image, never the test image.
FROM application AS runtime
