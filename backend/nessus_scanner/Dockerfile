# Nessus Scanner Container
# Wrapper for Tenable Nessus vulnerability scanner
FROM python:3.11-slim

# Install dependencies
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Install Python packages
RUN pip install --no-cache-dir requests python-dotenv

WORKDIR /app

# Copy the wrapper script
COPY nessus_wrapper.py .

# The scanner will write output to /output directory (mounted volume)
# Usage: docker run -v /path/on/host:/output nessus-scanner:latest <target_url> <scan_id>
ENTRYPOINT ["python3", "nessus_wrapper.py"]
