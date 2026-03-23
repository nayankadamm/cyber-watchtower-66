"""
backend/app/core/rag_sources.py
───────────────────────────────
Manages the list of RAG knowledge sources:
  - Which sources are enabled (user-toggleable)
  - Which sources have been ingested into Qdrant
  - Thread-safe read/write to config/rag_sources_config.json

Usage:
    from app.core.rag_sources import get_all_sources, update_source, get_enabled_source_ids

API payload format (one source entry):
    {
        "id": "owasp_top10",
        "label": "OWASP Top 10",
        "description": "...",
        "filename": "owasp_top10.json",
        "builtin": true,
        "enabled": true,
        "ingested": false
    }
"""

from __future__ import annotations

import json
import logging
import threading
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Path to persistent config (relative to repo root, works inside Docker where /app is mounted)
_CONFIG_PATH = Path(__file__).parent.parent.parent.parent / "config" / "rag_sources_config.json"
_lock = threading.Lock()

# ── Default source registry ───────────────────────────────────────────────────

_BUILTIN_DEFAULTS: List[Dict[str, Any]] = [
    {
        "id": "owasp_top10",
        "label": "OWASP Top 10",
        "description": "OWASP Top 10 web application security risks",
        "filename": "owasp_top10.json",
        "builtin": True,
        "enabled": True,
        "ingested": False,
    },
    {
        "id": "cwe_top25",
        "label": "CWE Top 25",
        "description": "Common Weakness Enumeration Top 25 most dangerous software weaknesses",
        "filename": "cwe_top25.json",
        "builtin": True,
        "enabled": True,
        "ingested": False,
    },
    {
        "id": "mitre_attack_techniques",
        "label": "MITRE ATT&CK",
        "description": "MITRE ATT&CK framework tactics, techniques, and procedures for adversary behavior",
        "filename": "mitre_attack_techniques.json",
        "builtin": True,
        "enabled": True,
        "ingested": False,
    },
    {
        "id": "nist_controls",
        "label": "NIST 800-53",
        "description": "NIST SP 800-53 security and privacy controls for federal information systems",
        "filename": "nist_controls.json",
        "builtin": True,
        "enabled": True,
        "ingested": False,
    },
    {
        "id": "pci_dss",
        "label": "PCI-DSS v4.0",
        "description": "Payment Card Industry Data Security Standard requirements for cardholder data protection",
        "filename": "pci_dss.json",
        "builtin": True,
        "enabled": False,
        "ingested": False,
    },
    {
        "id": "iso27001",
        "label": "ISO 27001:2022",
        "description": "ISO/IEC 27001 information security management system controls",
        "filename": "iso27001.json",
        "builtin": True,
        "enabled": False,
        "ingested": False,
    },
    {
        "id": "hipaa",
        "label": "HIPAA",
        "description": "Health Insurance Portability and Accountability Act security safeguard requirements for ePHI",
        "filename": "hipaa.json",
        "builtin": True,
        "enabled": False,
        "ingested": False,
    },
    {
        "id": "soc2",
        "label": "SOC 2",
        "description": "SOC 2 Trust Services Criteria for security, availability, processing integrity, confidentiality, and privacy",
        "filename": "soc2.json",
        "builtin": True,
        "enabled": False,
        "ingested": False,
    },
    {
        "id": "gdpr",
        "label": "GDPR",
        "description": "EU General Data Protection Regulation technical and organisational security requirements",
        "filename": "gdpr.json",
        "builtin": True,
        "enabled": False,
        "ingested": False,
    },
]


# ── Internal helpers ───────────────────────────────────────────────────────────

def _load_config() -> List[Dict[str, Any]]:
    """Read config from disk. Returns default list on any error."""
    try:
        if _CONFIG_PATH.exists():
            data = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
            return data.get("sources", deepcopy(_BUILTIN_DEFAULTS))
    except Exception as exc:
        logger.error("[RAGSources] Failed to load config: %s", exc)
    return deepcopy(_BUILTIN_DEFAULTS)


def _save_config(sources: List[Dict[str, Any]]) -> None:
    """Write sources list to disk."""
    try:
        _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        _CONFIG_PATH.write_text(
            json.dumps({"sources": sources}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception as exc:
        logger.error("[RAGSources] Failed to save config: %s", exc)


def _merge_with_defaults(stored: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Merge stored config with current builtin defaults so newly added builtins
    appear (disabled by default) without losing user settings for existing ones.
    """
    stored_by_id = {s["id"]: s for s in stored}
    result: List[Dict[str, Any]] = []

    # Preserve order from defaults, overlay stored settings
    for default in _BUILTIN_DEFAULTS:
        if default["id"] in stored_by_id:
            merged = deepcopy(default)
            merged.update(stored_by_id[default["id"]])
            result.append(merged)
        else:
            result.append(deepcopy(default))

    # Append any custom (non-builtin) sources that exist in stored config
    for src in stored:
        if not src.get("builtin", False):
            result.append(deepcopy(src))

    return result


# ── Public API ─────────────────────────────────────────────────────────────────

def get_all_sources() -> List[Dict[str, Any]]:
    """Return all sources (builtin + custom) with their current enabled/ingested state."""
    with _lock:
        stored = _load_config()
        sources = _merge_with_defaults(stored)
        # Save back the merged list so new builtins are persisted
        _save_config(sources)
        return deepcopy(sources)


def update_source(source_id: str, enabled: Optional[bool] = None, ingested: Optional[bool] = None) -> Optional[Dict[str, Any]]:
    """
    Update enabled / ingested flag for a source.
    Returns the updated source dict, or None if not found.
    """
    with _lock:
        sources = _merge_with_defaults(_load_config())
        for src in sources:
            if src["id"] == source_id:
                if enabled is not None:
                    src["enabled"] = enabled
                if ingested is not None:
                    src["ingested"] = ingested
                _save_config(sources)
                return deepcopy(src)
        logger.warning("[RAGSources] Source not found: %s", source_id)
        return None


def get_enabled_source_ids() -> List[str]:
    """Return IDs of all enabled sources."""
    return [s["id"] for s in get_all_sources() if s.get("enabled", False)]


def get_source_by_id(source_id: str) -> Optional[Dict[str, Any]]:
    """Return a single source config dict by ID, or None."""
    for src in get_all_sources():
        if src["id"] == source_id:
            return src
    return None


def mark_ingested(source_id: str, ingested: bool = True) -> None:
    """Mark a source as ingested (or not)."""
    update_source(source_id, ingested=ingested)


def reset_all_ingested_flags() -> None:
    """Reset all ingested flags to False (useful after Qdrant collection wipe)."""
    with _lock:
        sources = _merge_with_defaults(_load_config())
        for src in sources:
            src["ingested"] = False
        _save_config(sources)
