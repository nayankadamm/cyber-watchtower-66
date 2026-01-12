# Nmap Scanner Container
# Runs real port scanning and vulnerability detection using Nmap
FROM alpine:3.19

# Install Nmap and Python for wrapper script
RUN apk add --no-cache \
    nmap \
    nmap-scripts \
    python3 \
    py3-pip \
    && pip3 install --no-cache-dir --break-system-packages python-nmap

WORKDIR /app

# Copy the wrapper script
COPY nmap_wrapper.py .

# The scanner will write output to /output directory (mounted volume)
# Usage: docker run -v /path/on/host:/output nmap-scanner:latest <target_url> <scan_id>
ENTRYPOINT ["python3", "nmap_wrapper.py"]
