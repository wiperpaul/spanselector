# Use uv base image with Python 3.13
FROM ghcr.io/astral-sh/uv:python3.13-trixie

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1001 appuser

# Set working directory
WORKDIR /app
RUN chown -R appuser:appuser /app

# Copy only pyproject.toml and lock file first (leverages Docker cache)
COPY --chown=appuser:appuser pyproject.toml uv.lock* ./

# Install Python dependencies (cached layer)
RUN uv sync --locked

# Copy source code (frequently changes)
COPY --chown=appuser:appuser src/ ./src/

# Install the project into the venv for reliable imports
RUN uv pip install -e .

# Switch to non-root user
USER appuser

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PATH="/app/.venv/bin:$PATH"

# Expose port for NiceGUI
EXPOSE 8080

# Default command to run the application
CMD ["python", "-m", "spanselector.main"]
