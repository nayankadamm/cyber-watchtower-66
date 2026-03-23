#!/usr/bin/env python3
"""Poll a test-case generation job until it completes and print a summary."""
import sys, time, json, urllib.request

JOB_ID = sys.argv[1] if len(sys.argv) > 1 else "ag_tc_58608831"
BASE = "http://localhost:8000"

print(f"Polling job {JOB_ID} …", flush=True)

for i in range(1, 121):
    try:
        with urllib.request.urlopen(f"{BASE}/api/v1/ai/jobs/{JOB_ID}", timeout=10) as resp:
            d = json.load(resp)
    except Exception as e:
        print(f"[{i:3d}] fetch error: {e}", flush=True)
        time.sleep(10)
        continue

    status = d.get("status", "?")
    prog   = d.get("progress", 0)
    msg    = (d.get("message") or "")[:90]
    partial_tail = (d.get("partial_content") or "")[-120:].replace("\n", " ")
    print(f"[{i:3d}] {status:12s} {prog:3}%  {msg}  …{partial_tail}", flush=True)

    if status in ("completed", "failed"):
        print("\n=== RESULT ===")
        r = d.get("result") or {}
        print("Agent       :", r.get("agent", "—"))
        print("Error       :", d.get("error", "none"))
        print("tc_count    :", r.get("test_case_count", "?"))
        print("coverage    :", r.get("coverage", {}))
        print("errors      :", r.get("errors", [])[:3])
        inner = r.get("result") or {}
        cases = inner.get("test_cases", [])
        print(f"test_cases  : {len(cases)} items")
        print("summary     :", inner.get("summary", {}))
        for tc in cases[:5]:
            print(f"  - {tc.get('id','?')}: {str(tc.get('title',''))[:65]}  [{tc.get('risk_level','?')}]")
        break

    time.sleep(10)
