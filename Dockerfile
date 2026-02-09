FROM ghcr.io/astral-sh/uv:python3.13-trixie

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

ENV UV_LINK_MODE=copy

RUN useradd -m -u 1001 appuser

WORKDIR /app
RUN chown -R appuser:appuser /app

COPY --chown=appuser:appuser pyproject.toml uv.lock* ./

RUN uv pip install --system -r pyproject.toml

COPY --chown=appuser:appuser src/ ./src/
COPY --chown=appuser:appuser tests/ ./tests/

RUN uv pip install --system --no-deps -e .

USER appuser

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 8080

CMD ["python", "-m", "spanselector.main"]
