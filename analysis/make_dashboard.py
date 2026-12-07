#!/usr/bin/env python3
"""make_dashboard.py - inject the analysis payload into the dashboard template."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tpl = open(os.path.join(ROOT, "dashboard", "template.html")).read()
payload = json.load(open(os.path.join(ROOT, "data", "dashboard_payload.json")))
html = tpl.replace("__PAYLOAD__", json.dumps(payload, separators=(",", ":")))
out = os.path.join(ROOT, "index.html")
open(out, "w").write(html)
print(f"wrote {out} ({os.path.getsize(out)/1e6:.2f} MB)")
