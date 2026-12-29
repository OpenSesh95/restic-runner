"""Turn a set into exact argv lists. Pure functions: what you print is what runs."""

from __future__ import annotations

import shlex

from .config import BackupSet, Config


def backup_argv(cfg: Config, s: BackupSet, dry_run: bool = False) -> list[str]:
    argv = [cfg.restic, "backup", "--json", "--tag", f"set:{s.name}"]
    for t in s.tags:
        argv += ["--tag", t]
    for pattern in (*cfg.global_excludes, *s.excludes):
        argv += ["--exclude", pattern]
    for marker in s.exclude_if_present:
        argv += ["--exclude-if-present", marker]
    if s.exclude_caches:
        argv.append("--exclude-caches")
    if s.one_file_system:
        argv.append("--one-file-system")
    if dry_run:
        argv.append("--dry-run")
    argv += list(s.paths)
    return argv


def forget_argv(cfg: Config, s: BackupSet, prune: bool = False) -> list[str]:
    if not s.keep:
        raise ValueError(f"set {s.name} has no keep policy; refusing to forget anything")
    argv = [cfg.restic, "forget", "--json", "--tag", f"set:{s.name}", "--group-by", "host,tags"]
    for k, v in s.keep.items():
        argv += [f"--keep-{k}", str(v)]
    if prune:
        argv.append("--prune")
    return argv


def show(argv: list[str]) -> str:
    return " ".join(shlex.quote(a) for a in argv)
