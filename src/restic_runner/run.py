"""Execute restic, read its JSON stream, and say plainly what happened."""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

# restic's documented exit codes
EXIT_OK, EXIT_FATAL, EXIT_INCOMPLETE = 0, 1, 3


@dataclass
class Result:
    exit_code: int
    summary: dict = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)  # paths restic could not read
    other_errors: list[str] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        if self.exit_code == EXIT_OK:
            return "OK"
        if self.exit_code == EXIT_INCOMPLETE:
            return "PARTIAL"  # a snapshot exists, but some files are missing from it
        return "FAILED"


def parse_stream(lines) -> tuple[dict, list[str], list[str]]:
    summary: dict = {}
    skipped: list[str] = []
    other: list[str] = []
    for raw in lines:
        raw = raw.strip()
        if not raw.startswith("{"):
            if raw:
                other.append(raw)
            continue
        try:
            msg = json.loads(raw)
        except ValueError:
            other.append(raw)
            continue
        kind = msg.get("message_type")
        if kind == "summary":
            summary = msg
        elif kind == "error":
            item = msg.get("item") or ""
            raw_err = msg.get("error")
            err = raw_err.get("message", "") if isinstance(raw_err, dict) else str(raw_err)
            (skipped if item else other).append(f"{item}: {err}" if item else err)
    return summary, skipped, other


def execute(argv: list[str], env: dict | None = None) -> Result:
    proc = subprocess.run(argv, capture_output=True, text=True, env=env)  # noqa: S603 — argv built by plan.py
    summary, skipped, other = parse_stream(proc.stdout.splitlines() + proc.stderr.splitlines())
    return Result(proc.returncode, summary, skipped, other)


def write_receipt(path: str | Path, set_name: str, action: str, result: Result, now: float | None = None) -> dict:
    s = result.summary
    receipt = {
        "ts": now if now is not None else time.time(),
        "set": set_name,
        "action": action,
        "verdict": result.verdict,
        "exit_code": result.exit_code,
        "snapshot_id": s.get("snapshot_id"),
        "files_new": s.get("files_new"),
        "files_changed": s.get("files_changed"),
        "data_added": s.get("data_added"),
        "skipped_count": len(result.skipped),
    }
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as fh:
        fh.write(json.dumps(receipt, sort_keys=True) + "\n")
    return receipt


def human_bytes(n: int | None) -> str:
    if n is None:
        return "?"
    size = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{n} B"
