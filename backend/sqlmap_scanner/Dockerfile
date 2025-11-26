# SQLMap Scanner Container
# Runs SQL injection detection and exploitation using SQLMap
FROM python:3.11-slim

# Create directory for SQLMap
RUN mkdir -p /opt

WORKDIR /app

# Copy local SQLMap installation (add sqlmap to build context)
# Build command: docker build -t sqlmap-scanner:latest -f Dockerfile .
COPY sqlmap/ /opt/sqlmap/

# Copy the wrapper script
COPY sqlmap_wrapper.py .

# The scanner will write output to /output directory (mounted volume)
# Usage: docker run -v /path/on/host:/output sqlmap-scanner:latest <target_url> <scan_id>
ENTRYPOINT ["python3", "sqlmap_wrapper.py"]
