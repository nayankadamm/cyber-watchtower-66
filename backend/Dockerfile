FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Configure pip globally to trust PyPI hosts
RUN pip config set global.trusted-host "pypi.org files.pythonhosted.org pypi.python.org"

# Install Python packages with trusted hosts
RUN pip install --no-cache-dir \
    --trusted-host pypi.org \
    --trusted-host files.pythonhosted.org \
    --trusted-host pypi.python.org \
    -r requirements.txt

# Create non-root user whose UID matches a typical host user (1000).
# This ensures files written to bind-mounted volumes are owned by the
# host user instead of root.
RUN groupadd -g 1000 appuser && useradd -u 1000 -g appuser -m appuser

# Copy application code
COPY --chown=appuser:appuser . .

# Copy alembic files
COPY --chown=appuser:appuser alembic ./alembic
COPY --chown=appuser:appuser alembic.ini .

# Pre-create the runtime data directory so it exists even before first run
RUN mkdir -p /app/data && chown appuser:appuser /app/data

USER appuser

# Run migrations and start server
CMD alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000
