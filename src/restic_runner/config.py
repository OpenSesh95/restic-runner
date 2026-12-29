"""Backup sets from TOML. The repository and password stay in restic's own env variables."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
KEEP_KEYS = ("last", "hourly", "daily", "weekly", "monthly", "yearly")


@dataclass(frozen=True)
class BackupSet:
    name: str
    paths: tuple[str, ...]
    excludes: tuple[str, ...] = ()
    exclude_if_present: tuple[str, ...] = (".nobackup",)
    exclude_caches: bool = True
    one_file_system: bool = False
    tags: tuple[str, ...] = ()
    keep: dict[str, int] = field(default_factory=dict)


@dataclass
class Config:
    restic: str = "restic"
    receipts: str | None = None
    global_excludes: tuple[str, ...] = ()
    sets: dict[str, BackupSet] = field(default_factory=dict)


def load(path: str | Path) -> Config:
    with open(path, "rb") as fh:
        raw = tomllib.load(fh)
    general = raw.get("general", {})
    sets: dict[str, BackupSet] = {}
    for name, spec in raw.get("sets", {}).items():
        if not NAME_RE.match(name):
            raise ValueError(f"set name {name!r}: use a-z 0-9 _ -")
        paths = tuple(spec.get("paths", ()))
        if not paths:
            raise ValueError(f"set {name}: needs at least one path")
        keep = {k: int(v) for k, v in spec.get("keep", {}).items()}
        bad = set(keep) - set(KEEP_KEYS)
        if bad:
            raise ValueError(f"set {name}: unknown keep keys {sorted(bad)}")
        if any(v < 0 for v in keep.values()):
            raise ValueError(f"set {name}: keep counts must be >= 0")
        sets[name] = BackupSet(
            name=name,
            paths=paths,
            excludes=tuple(spec.get("excludes", ())),
            exclude_if_present=tuple(spec.get("exclude_if_present", (".nobackup",))),
            exclude_caches=bool(spec.get("exclude_caches", True)),
            one_file_system=bool(spec.get("one_file_system", False)),
            tags=tuple(spec.get("tags", ())),
            keep=keep,
        )
    return Config(
        restic=general.get("restic", "restic"),
        receipts=general.get("receipts"),
        global_excludes=tuple(general.get("excludes", ())),
        sets=sets,
    )
