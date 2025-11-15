# Test Scanner Dockerfile
# This is a simple test container that simulates a security scan
FROM python:3.11-slim

WORKDIR /app

# Copy the scanner script
COPY test_scanner.py .

# The scanner will write output to /output directory (mounted volume)
# Usage: docker run -v /path/on/host:/output test-scanner:latest <target_url>
ENTRYPOINT ["python", "test_scanner.py"]
