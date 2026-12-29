#!/usr/bin/env python3
"""Stands in for restic in tests. FAKE_RESTIC_MODE picks the scenario."""
import json
import os
import sys

mode = os.environ.get("FAKE_RESTIC_MODE", "ok")
with open(os.environ["FAKE_RESTIC_LOG"], "a") as fh:
    fh.write(json.dumps(sys.argv[1:]) + "\n")

if sys.argv[1] == "forget":
    print(json.dumps([{"tags": ["set:home"], "keep": [], "remove": []}]))
    sys.exit(0)

print(json.dumps({"message_type": "status", "percent_done": 0.5}))
if mode == "partial":
    print(json.dumps({"message_type": "error", "item": "/data/locked.db",
                      "error": {"message": "permission denied"}, "during": "archival"}))
if mode == "fatal":
    print("Fatal: unable to open repository", file=sys.stderr)
    sys.exit(1)
print(json.dumps({"message_type": "summary", "files_new": 3, "files_changed": 1,
                  "data_added": 2048, "snapshot_id": "abc12345"}))
sys.exit(3 if mode == "partial" else 0)
