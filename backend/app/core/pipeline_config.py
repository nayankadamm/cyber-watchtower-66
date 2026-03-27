"""
pipeline_config.py — Centralised TC pipeline tuning configuration.

Reads/writes ``backend/config/pipeline_config.json``.
All values are re-read on every ``get_pipeline_config()`` call so settings
take effect on the next job run without a server restart.

Usage::

    from app.core.pipeline_config import get_pipeline_config, update_pipeline_config

    cfg = get_pipeline_config()
    chunk_size = cfg.parse_chunk_max_chars   # 8000

    update_pipeline_config({"parse_chunk_max_chars": 6000})
"""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger("pipeline_config")

# Location of the persistent JSON config file.
# In the Docker container the repo is mounted at /app, so this resolves to
# /app/config/pipeline_config.json
_CONFIG_DIR = Path(__file__).parent.parent.parent.parent / "config"
_CONFIG_FILE = _CONFIG_DIR / "pipeline_config.json"

_write_lock = threading.Lock()


# ─────────────────────────────────────────────────────────────────────────────
# Schema
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class PipelineConfig:
    # ── Chunked parser ────────────────────────────────────────────────────
    # Inputs larger than this are split into sections and parsed in multiple
    # sequential LLM calls to avoid KV-cache overflows.
    parse_single_chunk_limit: int = 24_000   # chars — below this: single call

    # Max characters per chunk when input exceeds parse_single_chunk_limit.
    parse_chunk_max_chars: int = 16_000

    # Max output tokens for each parse call (extract components/threats/interfaces).
    parse_max_output_tokens: int = 2_048

    # ── Per-component TC generation ───────────────────────────────────────
    # Max output tokens for each per-component test-case generation call.
    tc_max_tokens: int = 4_096

    # Maximum simultaneous LLM calls in the parallel fan-out node.
    # Lower = less KV-cache pressure on the model server.
    max_parallel_workers: int = 2

    # ── Gap-fill loop ─────────────────────────────────────────────────────
    # Maximum iterations of the coverage → gap-fill loop before the pipeline
    # gives up and assembles whatever it has.
    max_gap_fill_iterations: int = 2

    # ── Coverage ──────────────────────────────────────────────────────────
    # Default minimum fraction of threat IDs that must have test cases.
    # Can be overridden per-request via the coverage_threshold form param.
    default_coverage_threshold: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PipelineConfig":
        # Only pick keys that are valid dataclass fields
        valid = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in d.items() if k in valid and not k.startswith("_")})


# ─────────────────────────────────────────────────────────────────────────────
# Load / save
# ─────────────────────────────────────────────────────────────────────────────


def _load_raw() -> Dict[str, Any]:
    """Load the raw JSON dict from disk; return {} if file missing or corrupt."""
    if not _CONFIG_FILE.exists():
        return {}
    try:
        with open(_CONFIG_FILE, "r") as fh:
            return json.load(fh)
    except Exception as exc:
        logger.warning("[pipeline_config] Failed to read %s: %s — using defaults", _CONFIG_FILE, exc)
        return {}


def get_pipeline_config() -> PipelineConfig:
    """
    Return the current pipeline config, merging persisted values over defaults.
    Re-reads the file on every call so UI changes take effect without restart.
    """
    raw = _load_raw()
    return PipelineConfig.from_dict(raw)


def update_pipeline_config(updates: Dict[str, Any]) -> PipelineConfig:
    """
    Merge ``updates`` into the current config and persist to disk.
    Returns the new full config.
    """
    with _write_lock:
        current = _load_raw()
        # strip internal comment keys
        current = {k: v for k, v in current.items() if not k.startswith("_")}
        current.update({k: v for k, v in updates.items() if not k.startswith("_")})

        _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_FILE, "w") as fh:
            json.dump(current, fh, indent=2)
        logger.info("[pipeline_config] Saved: %s", updates)

    return get_pipeline_config()


def reset_pipeline_config() -> PipelineConfig:
    """Reset to factory defaults by deleting the config file."""
    with _write_lock:
        if _CONFIG_FILE.exists():
            _CONFIG_FILE.unlink()
    return get_pipeline_config()
