FROM python:3.11-slim

# Install nmap
RUN apt-get update && \
    apt-get install -y --no-install-recommends nmap && \
    rm -rf /var/lib/apt/lists/*

# Configure pip to bypass SSL
RUN pip config set global.trusted-host "pypi.org files.pythonhosted.org pypi.python.org"

# Install python-nmap
RUN pip install --no-cache-dir python-nmap

WORKDIR /app
COPY nmap_wrapper.py .

ENTRYPOINT ["python3", "nmap_wrapper.py"]
