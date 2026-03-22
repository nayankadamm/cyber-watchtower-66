#!/usr/bin/env python3
"""Quick end-to-end test for the component-wise threat analysis API."""

import json
import os
import time
import sys
import pathlib
import urllib.request
import urllib.error

BASE = "http://localhost:8000"
# Accept arch from env var (set by caller) or fallback path
ARCH_TEXT_ENV = os.environ.get("ARCH_TEXT")
ARCH_FILE = pathlib.Path(__file__).parent.parent / "input" / "simple_architecture.md"


def post(path, payload, token=None):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
        method="POST",
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def get(path, token=None):
    req = urllib.request.Request(
        f"{BASE}{path}",
        headers={"Authorization": f"Bearer {token}"} if token else {},
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


# ── 1. Login ────────────────────────────────────────────────────────────────
print("1. Logging in...")
auth = post("/api/v1/auth/login", {"email": "admin@cyberwatchtower.com", "password": "SecurePassword123!"})
token = auth["access_token"]
print(f"   token: {token[:40]}...")

# ── 2. Submit analysis ───────────────────────────────────────────────────────
print("\n2. Submitting component analysis...")
if ARCH_TEXT_ENV:
    arch = ARCH_TEXT_ENV
elif ARCH_FILE.exists():
    arch = ARCH_FILE.read_text()
else:
    print(f"   ERROR: cannot find arch file at {ARCH_FILE} and ARCH_TEXT not set")
    sys.exit(1)
job = post("/api/v1/threat-analysis/run", {
    "architecture_text": arch,
    "backend": "lmstudio",
    "model": "meta-llama-3.1-8b-instruct",
    "lmstudio_url": "http://ip-172-31-42-159:1234",
    "domain": "general",
    "compliance": [],
    "enable_rag": False,
}, token)
print(f"   job_id:      {job['job_id']}")
print(f"   analysis_id: {job['analysis_id']}")
print(f"   status:      {job['status']}")

job_id = job["job_id"]
analysis_id = job["analysis_id"]

# ── 3. Poll until done ───────────────────────────────────────────────────────
print("\n3. Polling job status...")
for i in range(120):  # up to 4 min
    time.sleep(5)
    try:
        status = get(f"/api/v1/ai/jobs/{job_id}", token)
    except urllib.error.HTTPError as e:
        print(f"   poll error: {e}")
        continue
    s = status.get("status", "?")
    progress = status.get("progress", 0)
    msg = status.get("message") or status.get("partial_content", [{}])[-1] if status.get("partial_content") else ""
    print(f"   [{i*5:3d}s] {s:10s} {progress:3d}%  {str(msg)[:60]}")
    if s in ("completed", "failed", "error"):
        break

print(f"\n   Final status: {s}")
if s != "completed":
    print("   Errors:", status.get("error"))
    sys.exit(1)

# ── 4. Fetch result ──────────────────────────────────────────────────────────
print("\n4. Fetching analysis result...")
result = get(f"/api/v1/threat-analysis/{analysis_id}", token)
print(f"   status:           {result.get('status')}")
print(f"   total_components: {result.get('total_components')}")
print(f"   total_threats:    {result.get('total_threats')}")
print(f"   total_flaws:      {result.get('total_design_flaws')}")
print(f"   errors:           {result.get('errors')}")

# ── 5. Fetch threats ─────────────────────────────────────────────────────────
print("\n5. Fetching normalised threats...")
threats = get(f"/api/v1/threat-analysis/{analysis_id}/threats", token)
print(f"   Returned {len(threats)} threat(s)")
for t in threats[:3]:
    print(f"   - [{t.get('risk_level','?'):6s}] {t.get('title','?')[:60]}")

# ── 6. Fetch components ──────────────────────────────────────────────────────
print("\n6. Fetching components...")
comps = get(f"/api/v1/threat-analysis/{analysis_id}/components", token)
print(f"   Returned {len(comps)} component(s)")
for c in comps[:5]:
    print(f"   - {c.get('name','?'):20s}  threats={c.get('threat_count',0)}")

print("\n=== TEST PASSED ===")
