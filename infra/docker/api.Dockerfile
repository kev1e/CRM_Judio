# One image for every Python process: API (gunicorn), worker (Celery), the Telegram
# bot and migrations.
# Build context: repository root.
ARG PYTHON_VERSION=3.14.10

FROM python:${PYTHON_VERSION}-slim-trixie AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

RUN pip install --no-cache-dir --disable-pip-version-check uv==0.13.7

WORKDIR /app

# Third-party dependencies first: this layer is rebuilt only when the lockfile changes.
COPY pyproject.toml uv.lock .python-version ./
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY apps/worker/pyproject.toml apps/worker/pyproject.toml
COPY apps/telegram-bot/pyproject.toml apps/telegram-bot/pyproject.toml
RUN uv sync --locked --no-dev --all-packages --no-install-workspace

COPY apps/api apps/api
COPY apps/worker apps/worker
COPY apps/telegram-bot apps/telegram-bot
RUN uv sync --locked --no-dev --all-packages --no-editable


FROM python:${PYTHON_VERSION}-slim-trixie AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:${PATH}" \
    DJANGO_SETTINGS_MODULE=crm.settings \
    CRM_ENV_FILE=""

RUN groupadd --system --gid 10001 crm \
    && useradd --system --uid 10001 --gid crm --no-create-home --shell /usr/sbin/nologin crm

# Uploads in progress and local file storage; a volume is mounted here.
RUN mkdir -p /var/lib/crm/files /var/lib/crm/upload-tmp && chown -R crm:crm /var/lib/crm

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY apps/api/manage.py /app/manage.py

USER 10001:10001
EXPOSE 8000

# Threaded workers: a slow 100 MB upload or download must not look like a hung worker.
# Two processes: a screen asks the API several things at once, and one Python
# process answers them one after another on a single core (D066). A process is
# replaced after some thousands of requests, so its memory does not keep growing.
CMD ["gunicorn", "crm.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--max-requests", "5000", "--max-requests-jitter", "500", "--worker-class", "gthread", "--threads", "4", "--timeout", "120", "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-"]
