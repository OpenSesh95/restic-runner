"""restic-runner list | plan | backup | forget. Nothing runs without --apply."""

from __future__ import annotations

import argparse
import sys

from . import config as cfgmod
from .plan import backup_argv, forget_argv, show
from .run import EXIT_FATAL, execute, human_bytes, write_receipt


def _set(cfg, name):
    if name not in cfg.sets:
        sys.exit(f"restic-runner: unknown set {name!r}; known: {', '.join(sorted(cfg.sets)) or 'none'}")
    return cfg.sets[name]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="restic-runner")
    p.add_argument("-c", "--config", default="restic-runner.toml")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for name in ("plan", "backup", "forget"):
        sp = sub.add_parser(name)
        sp.add_argument("set")
        if name != "plan":
            sp.add_argument("--apply", action="store_true", help="actually run (default: print only)")
        if name == "forget":
            sp.add_argument("--prune", action="store_true")
    args = p.parse_args(argv)
    cfg = cfgmod.load(args.config)

    if args.cmd == "list":
        for s in cfg.sets.values():
            keep = ", ".join(f"{k}={v}" for k, v in s.keep.items()) or "no keep policy"
            print(f"{s.name:<16} {len(s.paths)} path(s) · {len(s.excludes)} exclude(s) · {keep}")
        return 0

    s = _set(cfg, args.set)
    if args.cmd == "plan":
        print(show(backup_argv(cfg, s)))
        if s.keep:
            print(show(forget_argv(cfg, s)))
        return 0

    try:
        argv_ = backup_argv(cfg, s) if args.cmd == "backup" else forget_argv(cfg, s, prune=args.prune)
    except ValueError as exc:
        print(f"restic-runner: {exc}", file=sys.stderr)
        return EXIT_FATAL
    print(f"$ {show(argv_)}")
    if not args.apply:
        print("(print only: add --apply to run)")
        return 0

    result = execute(argv_)
    sm = result.summary
    if args.cmd == "backup":
        print(f"{result.verdict}: snapshot {sm.get('snapshot_id', '-')}, "
              f"{sm.get('files_new', '?')} new, {sm.get('files_changed', '?')} changed, "
              f"{human_bytes(sm.get('data_added'))} added")
    else:
        print(f"{result.verdict}: forget finished with exit {result.exit_code}")
    for line in result.skipped:
        print(f"  skipped {line}")
    for line in result.other_errors[:20]:
        print(f"  restic: {line}", file=sys.stderr)
    if cfg.receipts:
        write_receipt(cfg.receipts, s.name, args.cmd, result)
    return result.exit_code  # propagate restic's own code: 0 ok, 1 fatal, 3 partial


if __name__ == "__main__":
    sys.exit(main())
