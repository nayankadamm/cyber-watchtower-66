# SQLMap Scanner Container
# Runs SQL injection detection and exploitation using SQLMap
FROM python:3.11-slim

# Install any additional dependencies if needed
RUN apt-get update && apt-get install -y \
    && rm -rf /var/lib/apt/lists/*

# Create directory for SQLMap
RUN mkdir -p /opt/sqlmap /output

WORKDIR /app

# Copy local SQLMap installation from sqlmap-master directory
# The sqlmap-master folder should be copied into this build context
# Build command from backend/sqlmap_scanner/:
#   cp -r ../../sqlmap-master ./sqlmap-master
#   docker build -t sqlmap-scanner:latest .
COPY sqlmap-master/ /opt/sqlmap/

# Copy the wrapper script
COPY sqlmap_wrapper.py .

# Make sqlmap.py executable
RUN chmod +x /opt/sqlmap/sqlmap.py

# The scanner will write output to /output directory (mounted volume)
# Usage: docker run -v /path/on/host:/output sqlmap-scanner:latest <target_url> <scan_id>
ENTRYPOINT ["python3", "sqlmap_wrapper.py"]
