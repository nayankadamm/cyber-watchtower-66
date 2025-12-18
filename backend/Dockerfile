FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy Wipro certificate
COPY wipro-root-ca.crt.cer /usr/local/share/ca-certificates/wipro-root-ca.crt
RUN update-ca-certificates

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

# Copy application code
COPY . .

# Copy alembic files
COPY alembic ./alembic
COPY alembic.ini .

# Run migrations and start server
CMD alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000
