"""
Celery Application Configuration
"""
from celery import Celery
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get Redis URL from environment or use default
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Create Celery application
celery_app = Celery(
    "cyber_watchtower",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["app.tasks.scan_tasks", "app.tasks.test_tasks"]  # Include all task modules
)

# Celery Configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    
    # Task execution settings
    task_track_started=True,
    task_time_limit=600,  # 10 minutes max per task
    task_soft_time_limit=540,  # 9 minutes soft limit
    
    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    result_backend_transport_options={
        "visibility_timeout": 3600,
    },
    
    # Worker settings
    worker_prefetch_multiplier=1,  # One task at a time per worker
    worker_max_tasks_per_child=100,  # Restart worker after 100 tasks
    
    # Task routing
    task_routes={
        "app.tasks.scan_tasks.*": {"queue": "scans"},
    },
    
    # Broker settings
    broker_connection_retry_on_startup=True,
)

# Optional: Configure task result backend
celery_app.conf.result_backend = REDIS_URL

if __name__ == "__main__":
    celery_app.start()
