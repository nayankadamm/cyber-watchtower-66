import json
import os
import time
from typing import Dict, Any, Optional
from pathlib import Path


class AIJobManager:
    """
    Lightweight manager to track async AI tasks (Threat Modeling, Test Cases)
    without requiring database migrations.
    Stores jobs in a local JSON file to survive server reloads.
    """

    def __init__(self, data_dir: str = "data"):
        self.data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), data_dir)
        os.makedirs(self.data_dir, exist_ok=True)
        self.jobs_file = os.path.join(self.data_dir, "ai_jobs.json")
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._partial_cache: Dict[str, str] = {}
        self._load_jobs()

    def _load_jobs(self):
        if os.path.exists(self.jobs_file):
            try:
                with open(self.jobs_file, 'r', encoding='utf-8') as f:
                    self._cache = json.load(f)
            except Exception as e:
                print(f"Error loading AI jobs: {e}")
                self._cache = {}

    def _save_jobs(self):
        try:
            with open(self.jobs_file, 'w', encoding='utf-8') as f:
                json.dump(self._cache, f, indent=2)
        except Exception as e:
            print(f"Error saving AI jobs: {e}")

    def create_job(self, job_id: str, job_type: str, metadata: dict = None) -> dict:
        job = {
            "id": job_id,
            "type": job_type, # "threat_model" or "test_cases"
            "status": "running",
            "progress": 0,
            "result": None,
            "error": None,
            "metadata": metadata or {},
            "created_at": time.time(),
            "updated_at": time.time(),
        }
        self._cache[job_id] = job
        self._save_jobs()
        return job

    def append_job_partial(self, job_id: str, chunk: str):
        if job_id not in self._partial_cache:
            self._partial_cache[job_id] = ""
        self._partial_cache[job_id] += chunk

    def get_job(self, job_id: str) -> Optional[dict]:
        job = self._cache.get(job_id)
        if job:
            job_copy = job.copy()
            job_copy["partial_content"] = self._partial_cache.get(job_id, "")
            return job_copy
        return None

    def update_job_success(self, job_id: str, result: dict):
        if job_id in self._cache:
            self._cache[job_id]["status"] = "completed"
            self._cache[job_id]["progress"] = 100
            self._cache[job_id]["result"] = result
            self._cache[job_id]["updated_at"] = time.time()
            self._save_jobs()

    def update_job_error(self, job_id: str, error: str):
        if job_id in self._cache:
            self._cache[job_id]["status"] = "failed"
            self._cache[job_id]["error"] = error
            self._cache[job_id]["updated_at"] = time.time()
            self._save_jobs()

    def cleanup_old_jobs(self, max_age_seconds: int = 86400):
        # Clean jobs older than 24 hours
        now = time.time()
        to_delete = []
        for j_id, job in self._cache.items():
            if now - job.get("created_at", 0) > max_age_seconds:
                to_delete.append(j_id)
        
        if to_delete:
            for j_id in to_delete:
                del self._cache[j_id]
                if j_id in self._partial_cache:
                    del self._partial_cache[j_id]
            self._save_jobs()

ai_job_manager = AIJobManager()
