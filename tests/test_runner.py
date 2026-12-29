import json
import sys
from pathlib import Path

import pytest

from restic_runner import config as cfgmod
from restic_runner.cli import main
from restic_runner.plan import backup_argv, forget_argv
from restic_runner.run import human_bytes, parse_stream

FAKE = Path(__file__).with_name("fake_restic.py")


@pytest.fixture
def conf(tmp_path, monkeypatch):
    wrapper = tmp_path / "restic"
    wrapper.write_text(f"#!/bin/sh\nexec {sys.executable} {FAKE} \"$@\"\n")
    wrapper.chmod(0o755)
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("FAKE_RESTIC_LOG", str(log))
    p = tmp_path / "rr.toml"
    p.write_text(f"""
[general]
restic = "{wrapper}"
receipts = "{tmp_path / 'receipts.jsonl'}"
excludes = ["*.tmp"]

[sets.home]
paths = ["/home/me"]
excludes = ["/home/me/.cache", "node_modules"]
tags = ["laptop"]
keep = {{ daily = 7, weekly = 4, monthly = 6 }}

[sets.scratch]
paths = ["/scratch"]
exclude_caches = false
""")
    return p, log, tmp_path


def test_backup_argv_is_complete(conf):
    cfg = cfgmod.load(conf[0])
    argv = backup_argv(cfg, cfg.sets["home"])
    assert argv[1:4] == ["backup", "--json", "--tag"]
    assert "set:home" in argv and "laptop" in argv
    assert argv.count("--exclude") == 3 and "*.tmp" in argv
    assert "--exclude-caches" in argv and argv[-1] == "/home/me"


def test_forget_refuses_without_keep(conf):
    cfg = cfgmod.load(conf[0])
    with pytest.raises(ValueError, match="no keep policy"):
        forget_argv(cfg, cfg.sets["scratch"])
    argv = forget_argv(cfg, cfg.sets["home"], prune=True)
    assert "--keep-daily" in argv and argv[-1] == "--prune"


def test_print_only_by_default(conf, capsys):
    p, log, _ = conf
    assert main(["-c", str(p), "backup", "home"]) == 0
    assert "print only" in capsys.readouterr().out
    assert not log.exists()


def test_apply_ok_writes_receipt(conf, capsys, monkeypatch):
    p, log, tmp = conf
    monkeypatch.setenv("FAKE_RESTIC_MODE", "ok")
    assert main(["-c", str(p), "backup", "home", "--apply"]) == 0
    assert "OK: snapshot abc12345, 3 new, 1 changed, 2.0 KiB added" in capsys.readouterr().out
    receipt = json.loads((tmp / "receipts.jsonl").read_text())
    assert receipt["verdict"] == "OK" and receipt["snapshot_id"] == "abc12345"


def test_partial_names_skipped_files_and_propagates_3(conf, capsys, monkeypatch):
    p, _, tmp = conf
    monkeypatch.setenv("FAKE_RESTIC_MODE", "partial")
    assert main(["-c", str(p), "backup", "home", "--apply"]) == 3
    out = capsys.readouterr().out
    assert "PARTIAL" in out and "skipped /data/locked.db: permission denied" in out
    assert json.loads((tmp / "receipts.jsonl").read_text())["skipped_count"] == 1


def test_fatal_propagates_1(conf, capsys, monkeypatch):
    p, _, _ = conf
    monkeypatch.setenv("FAKE_RESTIC_MODE", "fatal")
    assert main(["-c", str(p), "backup", "home", "--apply"]) == 1
    assert "unable to open repository" in capsys.readouterr().err


def test_unknown_set_exits(conf):
    with pytest.raises(SystemExit):
        main(["-c", str(conf[0]), "plan", "nope"])


@pytest.mark.parametrize("bad", [
    '[sets.Bad]\npaths=["/x"]',
    '[sets.empty]\npaths=[]',
    '[sets.k]\npaths=["/x"]\nkeep={ forever = 1 }',
])
def test_bad_config(tmp_path, bad):
    p = tmp_path / "c.toml"
    p.write_text(bad)
    with pytest.raises(ValueError):
        cfgmod.load(p)


def test_parse_stream_tolerates_noise():
    summary, skipped, other = parse_stream(["", "not json", '{"message_type":"summary","files_new":1}', "{bad"])
    assert summary["files_new"] == 1 and skipped == [] and len(other) == 2


def test_human_bytes():
    assert human_bytes(512) == "512 B" and human_bytes(1536) == "1.5 KiB" and human_bytes(None) == "?"
