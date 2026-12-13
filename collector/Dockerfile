FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy TZ=Asia/Seoul PYTHONUNBUFFERED=1
WORKDIR /srv/collector
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra llm --no-install-project
COPY app ./app
RUN useradd --create-home app && mkdir -p /srv/data && chown app /srv/data
USER app
ENV PATH="/srv/collector/.venv/bin:$PATH" RULES_PATH=/srv/config/rules.yaml DATA_DIR=/srv/data
CMD ["python", "-m", "app.cli", "schedule"]
