FROM python:3.11-slim

WORKDIR /app
COPY sqlmap/ /opt/sqlmap/
COPY sqlmap_wrapper.py .

ENTRYPOINT ["python", "sqlmap_wrapper.py"]
